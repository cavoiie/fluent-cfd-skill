"""Bounded, synchronous control of a prepared local PyFluent solver. No implicit launch."""
from __future__ import annotations

from copy import deepcopy
import json
from fractions import Fraction
import math
from pathlib import Path
from time import monotonic
from uuid import uuid4

if __package__:
    from .validate_case_contract import number, validate
    from .session_tools import _check_file, capture_outcome, rollback_status
else:
    from validate_case_contract import number, validate
    from session_tools import _check_file, capture_outcome, rollback_status


def _check_settings(settings, run):
    calc = settings.solution.run_calculation
    if calc.iterating() is not False:
        raise ValueError("Solver is busy or its idle state is unknown")
    mode = settings.setup.general.solver.time.get_state()
    if run["mode"] == "steady":
        if mode != "steady":
            raise ValueError("Expected a steady solver")
        cmd = calc.iterate
    else:
        if mode not in ("unsteady-1st-order", "unsteady-2nd-order", "unsteady-2nd-order-bounded"):
            raise ValueError(f"Unsupported implicit time mode {mode!r}")
        control = calc.transient_controls
        dt = control.time_step_size.get_state()
        if (str(control.type.get_state()).lower() != "fixed" or not number(dt)
                or not math.isclose(dt, run["time_step_seconds"], rel_tol=1e-12)):
            raise ValueError("Fixed physical time step does not match contract")
        cmd = calc.dual_time_iterate
    if not callable(cmd) or not callable(settings.file.write_case_data):
        raise ValueError("Missing solve or checkpoint capability")
    return cmd


def _checkpoint(settings, directory, count):
    stem = directory / f"step-{count:09d}"
    files = [stem.with_suffix(suffix) for suffix in (".cas.h5", ".dat.h5")]
    if any(p.exists() or p.is_symlink() for p in files):
        raise FileExistsError(f"Checkpoint already exists at {stem}")
    written = settings.file.write_case_data(file_name=files[0].as_posix())
    if written is False:
        raise OSError(f"Fluent rejected the checkpoint at {stem}")
    for path in files:
        _check_file(path, hdf5=True)
    if files[0].samefile(files[1]):
        raise OSError(f"Case and data resolve to the same file at {stem}")
    return {"completed": count, "case": str(files[0]), "data": str(files[1])}


def _check_observation(observation, contract, *, initial=False):
    if not isinstance(observation, dict):
        raise ValueError("Expected a fresh observation mapping")
    position = observation.get("position")
    if type(position) is not int or position < 0:
        raise ValueError("Missing or invalid solver counter")
    if observation.get("case_id") != contract["case"]["id"]:
        raise ValueError("Case identity unavailable or changed")
    if contract["run"]["mode"] == "transient" and not number(observation.get("flow_time_seconds")):
        raise ValueError("Missing or invalid physical flow time")
    if initial:
        if observation.get("preflight_ok") is not True or observation.get("stop_requested", False) is not False:
            raise ValueError("Prepared session preflight not confirmed")
        return
    ac = contract["acceptance"]
    for key in ("stable", "bounded", "settings_verified"):
        if observation.get(key) is not True:
            raise ValueError(f"Missing or failed batch check: {key}")
    for key in ("fatal_solver_errors", "unexplained_clipping_events", "unexplained_warnings"):
        if type(observation.get(key)) is not int or observation[key] != 0:
            raise ValueError(f"Missing or nonzero event count: {key}")
    if not isinstance(observation.get("source"), str) or not observation["source"].strip():
        raise ValueError("Missing batch evidence source")
    for group, names in (("residuals", ac["residuals"]["per_equation"]),
                         ("monitors", [m["name"] for m in ac["monitors"]])):
        values = observation.get(group)
        for name in names:
            if not isinstance(values, dict) or not number(values.get(name)):
                raise ValueError(f"Missing or invalid {group}.{name}")
            if group == "residuals" and values[name] < 0:
                raise ValueError(f"Negative residual {name}")
    limit = ac["conservation"]["mass_imbalance_relative_limit"]
    imbalance = observation.get("mass_imbalance_relative")
    if not number(imbalance) or not 0 <= imbalance <= limit:
        raise ValueError("Mass balance missing or outside the contract limit")
    if contract["run"]["mode"] == "transient" and observation.get("all_inner_steps_passed") is not True:
        raise ValueError("Missing or failed inner-step checks")
    if type(observation.get("stop_requested", False)) is not bool:
        raise ValueError("stop_requested must be boolean")


def run_controlled(solver, contract, observe, *, base=".", clock=monotonic):
    """Advance a preflighted, initialized solver. See references/controlled-solve.md.

    The synchronous deadline controls dispatch. Bound individual RPCs at the transport
    or scheduler for a hard wall limit. This function never retries a mutation.
    """
    started = clock()
    result = {"status": "PREFLIGHT_FAILED", "confirmed_steps": 0, "events": [],
              "checkpoints": [], "rolled_back": None, "state_uncertain": False,
              "convergence": "NOT_EVALUATED"}
    stage = "preflight"
    try:
        contract = deepcopy(contract)
        errors, warnings = validate(contract, base=base)
        result["warnings"] = warnings
        if errors:
            raise ValueError(" | ".join(errors))
        run = contract["run"]
        hard = run["hard_stop"]
        transient = run["mode"] == "transient"
        unit = "time_steps" if transient else "iterations"
        result["unit"] = unit
        limit = hard["maximum_" + unit]
        if transient:
            duration = Fraction(str(hard["maximum_physical_time_seconds"]))
            dt = Fraction(str(run["time_step_seconds"]))
            limit = min(limit, duration // dt)
        smoke = run["smoke_test"][unit]
        if smoke > limit:
            raise ValueError("Smoke test exceeds the available physical time")
        interval = run["checkpoints"]["time_step_interval" if transient else "iteration_interval"]
        deadline = started + hard["maximum_wall_time_minutes"] * 60
        if not math.isfinite(deadline):
            raise ValueError("Wall-time limit overflows the clock")

        def check_budget():
            if clock() >= deadline:
                raise TimeoutError("Wall-time dispatch limit reached")

        settings = solver.settings
        _check_settings(settings, run)
        first = deepcopy(observe(solver))
        _check_observation(first, contract, initial=True)
        origin = first["position"]
        directory = (Path(base) / contract["case"]["output_directory"]).resolve()
        directory = directory / ("solve-" + uuid4().hex)
        check_budget()
        directory.mkdir(parents=True, exist_ok=False)
        stage = "baseline"
        result["checkpoints"].append(_checkpoint(settings, directory, 0))
        done = 0
        while done < limit:
            stage = "readback"
            check_budget()
            command = _check_settings(settings, run)
            n = min(interval, (smoke if done < smoke else limit) - done)
            event = {"phase": "smoke" if done < smoke else "solve", "requested": n,
                     "start": origin + done}
            before = capture_outcome(solver)
            check_budget()
            stage = "advance"
            result["events"].append(event)
            result["state_uncertain"] = True
            if transient:
                status = command(time_step_count=n, max_iter_per_step=run["max_iterations_per_step"])
            else:
                status = command(iter_count=n)
            if status is False:
                raise RuntimeError("Solver rejected the advance")
            stage = "observe"
            check_budget()
            observation = deepcopy(observe(solver))
            json.dumps(observation, allow_nan=False)
            event["observation"] = observation
            _check_observation(observation, contract)
            advanced = observation["position"] - origin - done
            if advanced != n:
                raise ValueError(f"Expected {n} additional {unit}, observed {advanced}")
            if transient:
                elapsed = observation["flow_time_seconds"] - first["flow_time_seconds"]
                if not math.isclose(elapsed, (done + n) * run["time_step_seconds"], rel_tol=1e-8):
                    raise ValueError("Physical time advanced inconsistently with the fixed step")
            done += advanced
            result["confirmed_steps"] = done
            result["state_uncertain"] = False
            stage = "checkpoint"
            check_budget()
            result["checkpoints"].append(_checkpoint(settings, directory, done))
            check_budget()
            if observation.get("stop_requested"):
                result.update(status="STOPPED", reason="Observer requested a stop")
                break
        else:
            result.update(status="BUDGET_REACHED", reason=f"Completed {limit} requested {unit}")
    except Exception as exc:
        if stage == "advance" and not isinstance(exc, TimeoutError):
            result["rolled_back"] = rollback_status(solver, before)
        status = "TIMEOUT" if isinstance(exc, TimeoutError) else (
            "PREFLIGHT_FAILED" if stage == "preflight" else "STOPPED")
        result.update(status=status, reason=f"{type(exc).__name__}: {exc}", failed_stage=stage)
    result["elapsed_seconds"] = clock() - started
    return result
