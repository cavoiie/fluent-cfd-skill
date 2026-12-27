"""Constant-ratio prism stack. Infer exactly one of height, count, growth or total."""

import math

from .common import integer, only, quantity


def factor(n, r):
    if r == 1:
        return n
    return math.expm1(n * math.log1p(r - 1)) / (r - 1)


def calculate(data):
    keys = {"first_height", "layers", "growth_rate", "total_height"}
    only(data, *keys)
    if len(data) != 3:
        raise ValueError("Supply exactly three of first_height, layers, growth_rate, total_height")
    missing = (keys - data.keys()).pop()
    if "first_height" in data:
        first = quantity(data, "first_height", "m")
    if "total_height" in data:
        total = quantity(data, "total_height", "m")
    if "growth_rate" in data:
        ratio = float(quantity(data, "growth_rate"))
        if ratio < 1:
            raise ValueError("This tool requires nondecreasing layers (growth_rate >= 1)")
    if "layers" in data:
        layers = integer(data, "layers")
    result = {"solved_for": missing}
    if missing == "first_height":
        first = total / factor(layers, ratio)
    elif missing == "layers":
        # Choose the smallest integer stack reaching the requested thickness.
        if total < first:
            raise ValueError("Total thickness cannot be smaller than the first layer")
        count = (total / first if ratio == 1 else
                 math.log1p(total / first * (ratio - 1)) / math.log1p(ratio - 1))
        layers = max(1, math.ceil(count))
        if layers > 1 and math.isclose(first * factor(layers - 1, ratio), total, rel_tol=1e-13):
            layers -= 1
        result["requested_total_m"] = total
    elif missing == "growth_rate":
        if layers == 1:
            raise ValueError("One layer does not uniquely determine growth_rate")
        if total < layers * first and not math.isclose(total, layers * first, rel_tol=1e-14):
            raise ValueError("Requested total requires shrinking layers")
        lo, hi = 1.0, 2.0
        target = total / first
        if not math.isfinite(target):
            raise ValueError("Thickness ratio is outside the supported numerical range")
        # Work in log space to avoid overflow for large stacks.
        log_target = math.log(target)
        def log_factor(r):
            x = layers * math.log(r)
            return (x + math.log(-math.expm1(-x)) - math.log(r - 1)) if r > 1 else math.log(layers)
        while log_factor(hi) < log_target:
            hi *= 2
            if not math.isfinite(hi):
                raise ValueError("Growth ratio is outside the supported numerical range")
        for _ in range(65):
            mid = (lo + hi) / 2
            if log_factor(mid) < log_target:
                lo = mid
            else:
                hi = mid
        ratio = 1.0 if math.isclose(target, layers, rel_tol=1e-14) else (lo + hi) / 2
    result.update(first_height_m=first, layers=layers, growth_rate=ratio,
                  last_height_m=first * ratio ** (layers - 1),
                  total_height_m=first * factor(layers, ratio),
                  basis="Ideal geometric layers. Check local truncation, collisions and achieved coverage on the mesh.")
    return result
