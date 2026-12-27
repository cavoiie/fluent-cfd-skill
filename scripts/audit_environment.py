"""Probe interpreter-specific capabilities and Fluent installations without launching a solver."""
from __future__ import annotations

import argparse
import inspect
import json
import os
import re
import subprocess
import sys
from importlib import metadata
from pathlib import Path


def package(name):
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def probe():
    result = {"executable": sys.executable, "python": sys.version.split()[0],
              "pyfluent": package("ansys-fluent-core"), "mcp_package": package("ansys-fluent-mcp"),
              "core_imported": False, "launch_api": False, "resilient_option": False,
              "declared_versions": [], "offline_hdf5": False, "errors": {}}
    try:
        import h5py
        import numpy
        result.update(offline_hdf5=True, h5py=h5py.__version__, numpy=numpy.__version__)
    except Exception as exc:
        result["errors"]["hdf5"] = f"{type(exc).__name__}: {exc}"
    try:
        import ansys.fluent.core as pf
        result["core_imported"] = True
        result["launch_api"] = callable(getattr(pf, "launch_fluent", None))
        if result["launch_api"]:
            result["resilient_option"] = "resilient_mode" in inspect.signature(pf.launch_fluent).parameters
        result["declared_versions"] = [v.name[1:] for v in getattr(pf, "FluentVersion", ())
                                       if re.fullmatch(r"v\d{3}", v.name)]
    except Exception as exc:
        result["errors"]["core"] = f"{type(exc).__name__}: {exc}"
    return result


def candidates(extra=()):
    paths = [Path(sys.executable), *(Path(p) for p in extra)]
    for env in ("VIRTUAL_ENV", "CONDA_PREFIX"):
        if os.environ.get(env):
            root = Path(os.environ[env])
            paths.extend((root / "python.exe", root / "Scripts/python.exe", root / "bin/python"))
    for root in (Path.home()/".venvs", Path.home()/".virtualenvs", Path.home()/".conda/envs"):
        for venv in sorted(root.glob("*fluent*")):
            paths.extend((venv/"Scripts/python.exe", venv/"bin/python", venv/"python.exe"))
    # Keep the venv entry point even when it is a symlink to the base interpreter.
    return list(dict.fromkeys(p.absolute() for p in paths if p.is_file()))


def installations():
    found = []
    for env, path in sorted(os.environ.items()):
        match = re.fullmatch(r"AWP_ROOT(\d{3})", env)
        if not match or not path:
            continue
        root = Path(path)
        choices = [root/"fluent/ntbin/win64/fluent.exe", root/"fluent/bin/fluent"]
        exe = next((str(p) for p in choices if p.is_file()), None)
        found.append({"variable": env, "path": str(root), "version": match[1], "fluent_executable": exe})
    return found


def inspect_python(executable):
    try:
        child = subprocess.run([str(executable), "-I", "-B", str(Path(__file__).resolve()), "--probe"],
                               capture_output=True, timeout=25, text=True, errors="replace")
        if child.returncode == 0:
            return json.loads(child.stdout.splitlines()[-1])
        error = f"probe exited {child.returncode}"
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired) as exc:
        error = str(exc)
    return {"executable": str(executable), "errors": {"probe": error}}


def compatible_candidate(info, version):
    if not info.get("launch_api") or version not in info.get("declared_versions", []):
        return False
    if int(version) < 242:
        m = re.match(r"^(\d+)\.(\d+)", info.get("pyfluent") or "")
        return bool(m and tuple(map(int, m.groups())) <= (0, 37))
    return True


def audit(extra=()):
    roots = installations()
    probes = [inspect_python(p) for p in candidates(extra)]
    for root in roots:
        root["candidate_interpreters"] = [p["executable"] for p in probes
                                          if root["fluent_executable"] and compatible_candidate(p, root["version"])]
    return {"schema_version": 2, "audit_kind": "local_imports_only", "interpreters": probes,
            "ansys_roots": roots,
            "offline_readers": [p["executable"] for p in probes if p.get("offline_hdf5")],
            "license_environment_configured": any(os.environ.get(k) for k in ("ANSYSLMD_LICENSE_FILE", "LM_LICENSE_FILE")),
            "assessment": {"fluent_detected": any(r["fluent_executable"] for r in roots),
                           "license_checkout_tested": False, "mcp_tools_tested": False,
                           "live_solver_verified": False, "compatibility": "verify against release notes"}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--python", type=Path, action="append", default=[], help="Additional trusted Python executable")
    parser.add_argument("--probe", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.probe:
        print(json.dumps(probe()))
        return 0
    for path in args.python:
        if not path.is_file():
            print(json.dumps({"error": f"Interpreter not found: {path}"}))
            return 2
    result = audit(args.python)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for p in result["interpreters"]:
            print(p["executable"], "PyFluent", p.get("pyfluent"), "core imported", p.get("core_imported"),
                  "HDF5 reader", p.get("offline_hdf5"))
        for root in result["ansys_roots"]:
            print(root["variable"], root["fluent_executable"], root["candidate_interpreters"])
        print("No license checkout, MCP connection or live solver test performed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
