"""Physical flow time from a fixed step or an accepted step history."""

from fractions import Fraction
import math

from .common import integer, number, only, UNITS


def _seconds(x, name, *, allow_zero=False):
    scale = 1
    if isinstance(x, dict):
        if set(x) != {"unit", "value"} or not isinstance(x["unit"], str):
            raise ValueError(f"{name} needs a time value and unit")
        unit = x["unit"]
        if unit != "s":
            scale = UNITS["s"].get(unit)
            if scale is None:
                raise ValueError(f"Unsupported unit for {name}: {unit}")
        x = x["value"]
    # Preserve decimal step boundaries, including 0.07/0.01 and 0.14/0.02.
    seconds = Fraction(str(number(x, name, allow_zero=allow_zero))) * Fraction(str(scale))
    if seconds and not float(seconds):
        raise ValueError(f"{name} underflows seconds")
    return seconds


def calculate(data):
    only(data, "step_s", "steps", "step_sizes_s", "start_s", "target_duration_s", "max_iterations")
    start = _seconds(data.get("start_s", 0), "start_s", allow_zero=True)
    variable = "step_sizes_s" in data
    if variable:
        history = data["step_sizes_s"]
        if "steps" in data or "step_s" in data or not isinstance(history, list) or not history:
            raise ValueError("Supply a nonempty step_sizes_s alone or use step_s with steps")
        n = len(history)
        duration = sum(_seconds(x, f"step_sizes_s[{i}]") for i, x in enumerate(history))
    else:
        dt = _seconds(data.get("step_s"), "step_s")
        n = integer(data, "steps", minimum=0)
        duration = dt * n
    result = {"mode": "history" if variable else "fixed", "steps": n,
              "start_s": float(start), "duration_s": float(duration),
              "end_time_s": float(start + duration)}
    if "max_iterations" in data:
        result["inner_iteration_upper_bound"] = n * integer(data, "max_iterations")
    if "target_duration_s" in data:
        target = _seconds(data["target_duration_s"], "target_duration_s")
        result["target_reached"] = duration >= target
        result["remaining_duration_s"] = float(max(0, target - duration))
        if variable:
            result["additional_steps"] = 0 if duration >= target else None
        else:
            required = math.ceil(target / dt)
            result["steps_to_reach_target"] = required
            result["additional_steps"] = max(0, required - n)
    return result
