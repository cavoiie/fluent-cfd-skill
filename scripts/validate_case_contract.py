"""Validate a Fluent case draft or its pre-execution requirements. Never launch Fluent."""
from __future__ import annotations

import argparse
import json
import math
from fractions import Fraction
from pathlib import Path


def number(x):
    return type(x) in (float, int) and -1e308 <= x <= 1e308 and math.isfinite(x)


def text(x):
    return isinstance(x, str) and x.strip().lower() not in ("", "todo", "tbd", "replace-me", "unknown")


def positive(x):
    return number(x) and x > 0


def count(x):
    return type(x) is int and x > 0


def nonnegative(x):
    return number(x) and x >= 0


def unique_fields(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON field {key!r}")
        obj[key] = value
    return obj


def finite_number(value):
    n = float(value)
    if not math.isfinite(n):
        raise ValueError(f"Nonfinite JSON number {value}")
    return n


def load_contract(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=unique_fields,
                      parse_constant=finite_number, parse_float=finite_number)


def validate(contract, *, draft=False, base=None):
    """Return errors and warnings. Set base to check local input paths in execution mode."""
    errors, warnings = [], []
    if not isinstance(contract, dict):
        return ["$ must be a JSON object"], []

    def check(ok, path, reason):
        if not ok:
            errors.append(f"{path}: {reason}")

    def obj(parent, key, path=""):
        v = parent.get(key)
        check(isinstance(v, dict), path + key, "expected object")
        return v if isinstance(v, dict) else {}

    def items(parent, key, path, *, allow_empty=False):
        v = parent.get(key)
        check(isinstance(v, list) and (allow_empty or v), path + key, "expected list" if allow_empty else "expected nonempty list")
        return v if isinstance(v, list) else []

    def fields(v, path, keys):
        for k in keys.split():
            check(text(v.get(k)), path + k, "expected nonempty text")

    def integer(v, key, path):
        x = v.get(key)
        check(count(x), path + key, "expected positive integer")
        return x if count(x) else None

    check(type(contract.get("schema_version")) is int and contract["schema_version"] == 1, "schema_version", "expected 1")
    case = obj(contract, "case")
    fields(case, "case.", "id objective input_path output_directory")
    check(case.get("dimensionality") in ("2d", "3d"), "case.dimensionality", "expected 2d or 3d")
    check(case.get("precision") in ("single", "double"), "case.precision", "expected single or double")
    integer(case, "max_processors", "case.")
    if contract.get("template", False) is not False or case.get("id") == "example-case":
        (warnings if draft else errors).append("template: replace example settings and remove the template flag")
    if not draft and base is not None and text(case.get("input_path")):
        try:
            inp = (Path(base) / case["input_path"]).resolve()
            check(inp.is_file() and inp.stat().st_size > 0, "case.input_path", "missing or empty input")
            if text(case.get("output_directory")):
                out = (Path(base) / case["output_directory"]).resolve()
                check(out != inp and (not out.exists() or out.is_dir()), "case.output_directory", "expected separate output directory")
        except (OSError, ValueError, RuntimeError) as exc:
            errors.append(f"case paths: {exc}")

    physics = obj(contract, "physics")
    regimes = items(physics, "regimes", "physics.")
    check(all(text(r) for r in regimes), "physics.regimes", "expected named regimes")
    for key, names in (("materials", "name property_source"), ("models", "name selection reason")):
        for i, row in enumerate(items(physics, key, "physics.")):
            path = f"physics.{key}[{i}]."
            if not isinstance(row, dict):
                errors.append(path + " expected object")
                continue
            fields(row, path, names)
            if not draft and row.get("selection") == "laminar-or-turbulent":
                errors.append(path + "selection: choose a model")
    assumptions = items(physics, "assumptions", "physics.", allow_empty=True)
    check(all(text(a) for a in assumptions), "physics.assumptions", "expected text entries")
    seen = set()
    for i, z in enumerate(items(obj(contract, "boundaries"), "expected_zones", "boundaries.")):
        zp = f"boundaries.expected_zones[{i}]."
        if not isinstance(z, dict):
            errors.append(zp + " expected object")
            continue
        fields(z, zp, "name type")
        if text(z.get("name")):
            check(z["name"] not in seen, zp + "name", "duplicate zone")
            seen.add(z["name"])
        for j, v in enumerate(items(z, "inputs", zp, allow_empty=True)):
            path = f"{zp}inputs[{j}]."
            if not isinstance(v, dict):
                errors.append(path + " expected object")
                continue
            fields(v, path, "quantity unit")
            check((number(v.get("value")) and "profile" not in v) or
                  (text(v.get("profile")) and "value" not in v), path + "value", "choose a finite value or a named profile")

    mesh = obj(contract, "mesh")
    quality = obj(mesh, "quality_limits", "mesh.")
    check(type(quality.get("negative_cell_volume_count")) is int and quality["negative_cell_volume_count"] == 0,
          "mesh.quality_limits.negative_cell_volume_count", "must be 0")
    for k in ("minimum_orthogonal_quality", "maximum_skewness"):
        v = quality.get(k)
        check(number(v) and 0 <= v <= 1, "mesh.quality_limits." + k, "expected value in [0, 1]")
    check(type(quality.get("limits_are_provisional", True)) is bool,
          "mesh.quality_limits.limits_are_provisional", "expected boolean")
    if quality.get("limits_are_provisional", True):
        warnings.append("mesh.quality_limits: confirm provisional limits before final acceptance")
    wall = obj(mesh, "wall_resolution", "mesh.")
    fields(wall, "mesh.wall_resolution.", "policy")
    if wall.get("target_y_plus") is not None:
        check(positive(wall["target_y_plus"]), "mesh.wall_resolution.target_y_plus", "expected positive target")
    refine = obj(mesh, "refinement_plan", "mesh.")
    run = obj(contract, "run")
    mode = run.get("mode")
    check(mode in ("steady", "transient"), "run.mode", "expected steady or transient")
    check(mode in regimes and not ("steady" in regimes and "transient" in regimes), "physics.regimes", "must agree with run.mode")
    smoke = obj(run, "smoke_test", "run.")
    hard = obj(run, "hard_stop", "run.")
    cp = obj(run, "checkpoints", "run.")
    check(positive(hard.get("maximum_wall_time_minutes")), "run.hard_stop.maximum_wall_time_minutes", "expected positive minutes")
    transient = mode == "transient"
    key = "time_steps" if transient else "iterations"
    n = integer(smoke, key, "run.smoke_test.")
    limit = integer(hard, "maximum_" + key, "run.hard_stop.")
    integer(cp, "time_step_interval" if transient else "iteration_interval", "run.checkpoints.")
    if n and limit:
        check(n <= limit, "run.smoke_test." + key, "exceeds hard stop")
    if transient:
        dt, end = run.get("time_step_seconds"), hard.get("maximum_physical_time_seconds")
        integer(run, "max_iterations_per_step", "run.")
        check(positive(dt), "run.time_step_seconds", "expected positive physical time step")
        check(positive(end), "run.hard_stop.maximum_physical_time_seconds", "expected positive duration")
        if n and positive(dt) and positive(end):
            check(n * Fraction(str(dt)) <= Fraction(str(end)), "run.smoke_test.time_steps", "exceeds physical duration")

    ac = obj(contract, "acceptance")
    residual = obj(ac, "residuals", "acceptance.")
    fields(residual, "acceptance.residuals.", "normalization")
    integer(residual, "consecutive_checks", "acceptance.residuals.")
    equations = obj(residual, "per_equation", "acceptance.residuals.")
    if not equations:
        (warnings if draft else errors).append("acceptance.residuals.per_equation: no equation limits")
    for name, value in equations.items():
        check(text(name) and positive(value), f"acceptance.residuals.per_equation.{name}", "expected positive threshold")
    names = set()
    for i, m in enumerate(items(ac, "monitors", "acceptance.")):
        path = f"acceptance.monitors[{i}]."
        if not isinstance(m, dict):
            errors.append(path + " expected object")
            continue
        fields(m, path, "name" if draft else "name unit")
        if text(m.get("name")):
            check(m["name"] not in names, path + "name", "duplicate monitor")
            names.add(m["name"])
        w = integer(m, "window", path)
        if w:
            check(w >= 2, path + "window", "need at least two samples")
        if "reference_scale" in m:
            check(positive(m["reference_scale"]), path + "reference_scale", "expected positive reference")
        for metric in ("range", "drift"):
            limits = [f"maximum_{kind}_{metric}" for kind in ("relative", "absolute")]
            if not any(k in m for k in limits):
                (warnings if draft else errors).append(path + "missing absolute or relative " + metric + " limit")
            for k in limits:
                if k in m:
                    check(nonnegative(m[k]), path + k, "expected nonnegative limit")
    cons = obj(ac, "conservation", "acceptance.")
    fields(cons, "acceptance.conservation.", "reference")
    check(nonnegative(cons.get("mass_imbalance_relative_limit")), "acceptance.conservation.mass_imbalance_relative_limit", "expected nonnegative limit")
    bounds = obj(ac, "boundedness", "acceptance.")
    for k in ("fatal_solver_errors", "unexplained_clipping_events"):
        check(type(bounds.get(k)) is int and bounds[k] == 0, "acceptance.boundedness." + k, "must be 0")
    sens = obj(ac, "sensitivity", "acceptance.")
    for k in ("mesh_required", "time_step_required"):
        check(type(sens.get(k)) is bool, "acceptance.sensitivity." + k, "expected boolean")
    if transient and not sens.get("time_step_required"):
        warnings.append("No time-step verification planned; transient verification unavailable")
    if sens.get("mesh_required"):
        levels = integer(refine, "levels", "mesh.refinement_plan.")
        if levels:
            check(levels >= 2, "mesh.refinement_plan.levels", "at least two levels required")
        check(positive(refine.get("objective_relative_change_limit")), "mesh.refinement_plan.objective_relative_change_limit", "expected positive limit")
    physical = obj(ac, "physical_validation", "acceptance.")
    if physical.get("independent_reference") is not None:
        fields(physical, "acceptance.physical_validation.", "independent_reference comparison_metric")
        check(physical.get("reference_kind") in ("experiment", "observation"),
              "acceptance.physical_validation.reference_kind", "expected experiment or observation")
        check(nonnegative(physical.get("tolerance")), "acceptance.physical_validation.tolerance", "expected nonnegative tolerance")
    else:
        warnings.append("No independent physical reference. Physical validation unavailable.")
    required = items(obj(contract, "deliverables"), "required", "deliverables.")
    check(all(text(x) for x in required), "deliverables.required", "expected named outputs")
    return errors, warnings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract", type=Path)
    parser.add_argument("--draft", action="store_true", help="Allow template markers, incomplete thresholds and unavailable paths.")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        contract = load_contract(args.contract)
        errors, warnings = validate(contract, draft=args.draft, base=args.contract.resolve().parent)
        code = int(bool(errors))
    except (OSError, ValueError, RecursionError) as exc:
        errors, warnings, code = [str(exc)], [], 2
    mode = "draft" if args.draft else "execution_inputs"
    result = {"valid": not errors, "scope": mode, "errors": errors, "warnings": warnings}
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(mode, "VALID" if not errors else "INVALID")
        for message in errors + warnings:
            print(message)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
