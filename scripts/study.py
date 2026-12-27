"""Create, resume and summarize a serial Fluent study. No solver starts by default."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import copy
import csv
from datetime import datetime, timezone
import hashlib
import io
import itertools
import json
import math
from pathlib import Path
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parent
CALCULATORS = ("dimensionless", "flow-time", "inflation", "pressure", "reverse-flux",
               "sector", "time-step", "turbulence", "y-plus")
ANALYZERS = ("convergence", "grid")
SCHEMA = 1


def encoded(obj):
    return json.dumps(obj, sort_keys=True, allow_nan=False, ensure_ascii=False, indent=2)


def digest(value):
    return hashlib.sha256(encoded(value).encode("utf-8")).hexdigest()


def file_hash(path):
    h = hashlib.sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()


def unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate key in study or result JSON")
    return data


def read(path):
    doc = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(doc, dict):
        raise ValueError(f"{path} must contain a JSON object")
    encoded(doc)
    return doc


def save(path, data):
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    tmp.write_text(encoded(data) + "\n", encoding="utf-8")
    tmp.replace(path)


def lookup(obj, key):
    if isinstance(obj, list) and key.isdecimal() and int(key) < len(obj):
        return int(key)
    if isinstance(obj, dict) and key in obj:
        return key
    raise ValueError(f"Unknown parameter or output field {key!r}")


def substitute(base, params):
    result = copy.deepcopy(base)
    for path, value in params.items():
        keys = path.split(".")
        obj = result
        for key in keys[:-1]:
            obj = obj[lookup(obj, key)]
        key = lookup(obj, keys[-1])
        if isinstance(obj[key], (dict, list)) or type(value) not in (int, float, str, bool):
            raise ValueError(f"Vary scalar leaves only: {path}")
        obj[key] = value
    return result


def design(path):
    config = read(path)
    tool = config.get("tool")
    if tool not in (*CALCULATORS, *ANALYZERS, "external"):
        raise ValueError("Unknown tool. Custom Fluent drivers must use external.")
    if set(config) - {"tool", "base", "axes", "cases", "metrics", "files"}:
        raise ValueError("Unexpected study option")
    base = config.get("base")
    metrics = config.get("metrics", [])
    files = config.get("files", [])
    if not isinstance(base, dict) or not base:
        raise ValueError("base must be a nonempty input object")
    for items in (metrics, files):
        if not isinstance(items, list) or not all(isinstance(s, str) and s.strip() for s in items) or len(items) != len(set(items)):
            raise ValueError("metrics and files must be lists of unique, nonempty strings")
    if ("axes" in config) == ("cases" in config):
        raise ValueError("Choose either axes (Cartesian product) or cases (explicit combinations)")
    if "axes" in config:
        axes = config["axes"]
        if not isinstance(axes, dict) or not axes or not all(isinstance(v, list) and v for v in axes.values()):
            raise ValueError("Each axis needs one or more values")
        if math.prod(map(len, axes.values())) > 10000:
            raise ValueError("Split Cartesian products larger than 10000 into smaller studies")
        cases = [dict(zip(axes, values)) for values in itertools.product(*axes.values())]
    else:
        cases = config["cases"]
    if not isinstance(cases, list) or not cases or not all(isinstance(p, dict) and p for p in cases):
        raise ValueError("Provide at least one parameter row")
    if any(set(p) != set(cases[0]) for p in cases):
        raise ValueError("Every case must vary the same set of parameters")
    if len({digest(p) for p in cases}) != len(cases):
        raise ValueError("Duplicate parameter combinations")
    file_hashes = {s: file_hash(path.parent / s) for s in files}
    rows = []
    for params in cases:
        payload = substitute(base, params)
        inputs = dict(file_hashes)
        if tool in ANALYZERS and "csv" in payload:
            if not isinstance(payload["csv"], str):
                raise ValueError("csv must be a path")
            csv_path = (path.parent / payload["csv"]).resolve()
            payload["csv"] = str(csv_path)
            inputs[str(csv_path)] = file_hash(csv_path)
        rows.append({"id": digest(params)[:16], "parameters": params, "input": payload, "files": inputs})
    return tool, metrics, rows


@contextmanager
def lock(folder):
    """Advisory process lock, released by the OS on interruption."""
    with (folder/".study.lock").open("a+b") as stream:
        stream.seek(0)
        try:
            if sys.platform == "win32":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError(f"Study is already running or cannot be locked: {folder}") from exc
        yield


def worker_command(tool, script):
    if tool == "external":
        if not script or not script.is_file() or script.suffix.lower() != ".py":
            raise ValueError("run with tool external needs --worker pointing to a trusted Python driver")
        return [sys.executable, "-B", str(script.resolve())], file_hash(script)
    if script:
        raise ValueError("--worker only applies to external studies")
    directory = ROOT / ("calculators" if tool in CALCULATORS else "analysis")
    code = {p.name: file_hash(p) for p in directory.glob("*.py")}
    return [sys.executable, "-B", str(directory), tool], digest(code)


def values_for(result, metrics):
    values = {}
    for path in metrics:
        entry = result
        for key in path.split("."):
            entry = entry[lookup(entry, key)]
        if type(entry) not in (str, float, int, bool):
            raise ValueError(f"Summary metric {path} must be a non-null scalar")
        values[path] = entry
    return values


def run_one(row, tool, metrics, folder, command, state, timeout):
    work = folder / row["id"] / f"attempt-{uuid.uuid4().hex[:12]}"
    work.mkdir(parents=True, exist_ok=False)
    save(work / "input.json", row["input"])
    state.update(status="RUNNING", attempt=str(work.relative_to(folder)), metrics={},
                 started=datetime.now(timezone.utc).isoformat())
    save(folder/row["id"]/"state.json", state)
    try:
        with (work/"stdout.txt").open("xb") as stdout, (work/"stderr.txt").open("xb") as stderr:
            proc = subprocess.run([*command, str(work/"input.json")], cwd=work, timeout=timeout,
                                  stdout=stdout, stderr=stderr, stdin=subprocess.DEVNULL)
        if proc.returncode:
            raise ValueError(f"Worker exited {proc.returncode}. See stdout.txt and stderr.txt.")
        result = read(work/"stdout.txt")
        if tool in CALCULATORS and result.get("ok") is not True:
            raise ValueError("Calculator failed")
        outcome = result.get("status", "CALCULATED" if tool in CALCULATORS else None)
        if not isinstance(outcome, str) or not outcome.strip():
            raise ValueError("Expected a status from worker")
        save(work/"result.json", result)
        state.update(outcome=outcome, result_sha256=file_hash(work/"result.json"))
        if outcome in ("INTERRUPTED", "RUNNING", "TIMEOUT") or result.get("state_uncertain") is True:
            state.update(status="INTERRUPTED", error="Worker did not establish a terminal state. Inspect before recovery.")
        elif outcome in ("PENDING", "STOPPED", "NOT_EVALUATED", "INVALID_INPUT", "FAILED", "PREFLIGHT_FAILED", "NOT_TRUSTED", "ERROR"):
            raise ValueError(f"Worker outcome is {outcome}")
        elif tool == "external" and result.get("completed") is not True:
            raise ValueError("External driver did not confirm completed=true")
        else:
            state.update(status="DONE", metrics=values_for(result, metrics))
    except subprocess.TimeoutExpired:
        state.update(status="INTERRUPTED", error="Timeout. Inspect any live solver and checkpoints before recovery.")
    except (OSError, ValueError, RecursionError) as exc:
        state.update(status="FAILED", error=str(exc))
    state["finished"] = datetime.now(timezone.utc).isoformat()
    save(folder/row["id"]/"state.json", state)


def spreadsheet_value(value):
    """Keep numeric quantities numeric and escape formula-like text in the CSV only."""
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def summarize(folder, states, metrics):
    rows = [{"id": s["id"], "status": s["status"], "outcome": s.get("outcome", ""),
             "attempt": s.get("attempt", ""), **{"input." + k: v for k, v in s["parameters"].items()},
             **{"metric." + k: v for k, v in s.get("metrics", {}).items()}, "error": s.get("error", "")}
            for s in states]
    columns = list(dict.fromkeys([*rows[0], *("metric." + k for k in metrics)]))
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=columns)
    writer.writeheader()
    for row in rows:
        writer.writerow({key: spreadsheet_value(value) for key, value in row.items()})
    temp = folder / f".summary-{uuid.uuid4().hex}.tmp"
    temp.write_text(buf.getvalue(), encoding="utf-8-sig", newline="")
    temp.replace(folder/"summary.csv")
    return {"directory": str(folder), "total": len(rows), "counts": {
        status: sum(row["status"] == status for row in rows) for status in sorted(set(r["status"] for r in rows))
    }}


def execute(args):
    path = args.study.resolve()
    if args.action != "run" and (args.worker is not None or args.retry_failed or args.recover_interrupted or args.timeout is not None):
        raise ValueError("Worker, timeout and retry flags apply only to run")
    if args.action != "plan" and args.out is None:
        raise ValueError("--out is required for run and summary")
    tool, metrics, rows = design(path)
    if args.action == "plan":
        return {"tool": tool, "total": len(rows), "parameters": [r["parameters"] for r in rows]}
    folder = args.out.resolve()
    command, code = worker_command(tool, args.worker) if args.action == "run" else (None, None)
    if args.timeout is not None and (not math.isfinite(args.timeout) or args.timeout <= 0 or tool == "external"):
        raise ValueError("Positive --timeout is for offline tools. Live drivers must manage solver timeouts.")
    if args.action == "summary" and not (folder / "study.json").is_file():
        raise ValueError("summary requires an existing study directory with study.json")
    folder.mkdir(parents=True, exist_ok=True)
    with lock(folder):
        marker = folder / "study.json"
        identity = {"schema": SCHEMA, "tool": tool, "metrics": metrics,
                    "cases": [r["id"] for r in rows], "source": str(path),
                    "inputs_sha256": digest(rows)}
        upgrade_marker = False
        if marker.exists():
            previous = read(marker)
            upgrade_marker = "inputs_sha256" not in previous
            if upgrade_marker:
                previous["inputs_sha256"] = identity["inputs_sha256"]
            if previous != identity:
                raise ValueError("Study design or inputs changed. Choose a new --out directory.")
        elif args.action != "run" or any(p.name != ".study.lock" for p in folder.iterdir()):
            raise ValueError("Expected an empty directory for a new study or an existing study.json")
        else:
            save(marker, identity)
        states = []
        for row in rows:
            case_dir = folder / row["id"]
            fp = case_dir / "state.json"
            if case_dir.exists() and (not fp.is_file() or case_dir.resolve() != case_dir):
                raise ValueError(f"Missing state or redirected case directory for {row['id']}. Inspect before recovery.")
            saved = read(fp) if fp.exists() else {}
            state = {"id": row["id"], "parameters": row["parameters"], "status": "PENDING",
                     "input_hash": digest(row), "worker_hash": code}
            if fp.exists():
                if (saved.get("id") != row["id"] or saved.get("parameters") != row["parameters"]
                        or saved.get("status") not in ("DONE", "RUNNING", "INTERRUPTED", "FAILED")):
                    raise ValueError(f"Invalid state for {row['id']}. Inspect before recovery.")
                if saved.get("input_hash") != state["input_hash"] or (code and saved.get("worker_hash") != code):
                    raise ValueError(f"Input or worker changed for {row['id']}. Use a new --out directory.")
                if saved["status"] == "DONE":
                    result_path = (folder / saved["attempt"] / "result.json").resolve()
                    if not result_path.is_relative_to(case_dir) or not result_path.is_file() or file_hash(result_path) != saved["result_sha256"]:
                        saved.update(status="FAILED", metrics={}, error="Result file missing or changed")
                    else:
                        result = read(result_path)
                        saved.update(metrics=values_for(result, metrics), outcome=result.get("status", "CALCULATED"))
                state = saved
            states.append(state)
        if command:
            if upgrade_marker:
                # All recorded per-case inputs and worker hashes have been checked.
                save(marker, identity)
            if tool == "external":
                # Scan the entire queue before launching even the first pending worker.
                blocked = [s["id"] for s in states if s["status"] in ("RUNNING", "INTERRUPTED")]
                failed = [s["id"] for s in states if s["status"] == "FAILED"]
                if blocked and not args.recover_interrupted:
                    return {**summarize(folder, states, metrics), "blocked": blocked,
                            "reason": "Inspect solver and checkpoints before --recover-interrupted"}
                if failed and not args.retry_failed:
                    return {**summarize(folder, states, metrics), "blocked": failed,
                            "reason": "Inspect failed workers before --retry-failed"}
            for state, row in zip(states, rows):
                status = state["status"]
                if status == "DONE" or (status == "FAILED" and not args.retry_failed):
                    continue
                if status in ("RUNNING", "INTERRUPTED") and not args.recover_interrupted:
                    continue
                for key in ("error", "outcome", "finished", "result_sha256"):
                    state.pop(key, None)
                run_one(row, tool, metrics, folder, command, state, args.timeout)
                if tool == "external" and state["status"] != "DONE":
                    break
        return summarize(folder, states, metrics)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["plan", "run", "summary"])
    p.add_argument("study", type=Path)
    p.add_argument("--out", type=Path, help="Study directory. Required for run and summary.")
    p.add_argument("--worker", type=Path, help="Trusted external Python driver. Never read from study JSON.")
    p.add_argument("--retry-failed", action="store_true")
    p.add_argument("--recover-interrupted", action="store_true")
    p.add_argument("--timeout", type=float, help="Wall seconds per offline worker")
    try:
        args = p.parse_args()
        result = execute(args)
        print(encoded(result))
        return int(args.action == "run" and result["counts"].get("DONE", 0) != result["total"])
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError, RecursionError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
