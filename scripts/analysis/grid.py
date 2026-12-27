"""Three-grid Richardson extrapolation for monotone, systematic refinement."""
from __future__ import annotations

from decimal import Decimal, localcontext
from pathlib import Path

from .common import MissingEvidence, number, positive, read_rows, text


def _spacing_ratios(points, dimensions):
    """Derive ratios from the input spacings or counts before rounding h to a float."""
    with localcontext() as ctx:
        ctx.prec = 50
        raw = [Decimal(str(x)) for x in points]
        if dimensions is None:
            return [b / a for a, b in zip(raw, raw[1:])]
        return [(a / b) ** (Decimal(1) / int(dimensions)) for a, b in zip(raw, raw[1:])]


def _fit(ratios, deltas):
    """Fit d32/d21 = r21**p * (r32**p - 1)/(r21**p - 1), with guard digits."""
    r21, r32 = ratios
    d21, d32 = deltas
    target = d32 / d21
    if r21 == r32:
        if target <= 1:
            return None
        order = target.ln() / r21.ln()
        factors = (target, target)
    else:
        log21, log32 = r21.ln(), r32.ln()
        if target <= log32 / log21:
            return None

        def model(p):
            a, b = (p * log21).exp(), (p * log32).exp()
            return a * (b - 1) / (a - 1)

        low, high = Decimal(0), Decimal(64)
        if target > model(high):
            return None
        for _ in range(115):
            mid = (low + high) / 2
            if model(mid) < target:
                low = mid
            else:
                high = mid
        order = high
        factors = [(order * x).exp() for x in (log21, log32)]
    if not Decimal("1e-8") < order <= 64:
        return None
    return order, [d / (f - 1) for d, f in zip(deltas, factors)], factors[0]


def grid(config: dict, directory: Path = Path(".")) -> dict:
    """Keep raw fine-pair change and GCI acceptance separate."""
    limits = {k: number(config[k], k, minimum=0)
              for k in ("max_fine_pair_change", "max_gci_fraction") if k in config}
    result = _estimate(config, directory)
    if not limits:
        return result
    criteria = {}
    for key, field in (("max_fine_pair_change", "fine_pair_relative_change"),
                       ("max_gci_fraction", "gci_fine_fraction")):
        if key not in limits:
            continue
        value = result.get(field)
        passed = None if value is None else value <= limits[key]
        criteria[field] = dict(value=value, limit=limits[key], passed=passed)
    failures = [k for k, v in criteria.items() if v["passed"] is False]
    missing = [k for k, v in criteria.items() if v["passed"] is None]
    status = "FAIL" if failures else "NOT_EVALUATED" if missing else "PASS"
    result["declared_checks"] = dict(status=status, criteria=criteria, failed_criteria=failures,
                                     unevaluated_criteria=missing)
    return result


def _estimate(config: dict, directory: Path) -> dict:
    rows = read_rows(config, directory)
    if len(rows) not in (2, 3):
        raise ValueError("Select two or three comparable grids per study")
    if required_comparison(config) is False:
        return {"status": "NOT_EVALUATED", "reason": "Study settings or convergence differ"}
    dimensions = None
    metric = text(config.get("quantity"), "quantity")
    unit = text(config.get("unit"), "unit")
    if metric in ("h", "cells"):
        raise ValueError("quantity must name a separate objective column")
    if all("h" in row and "cells" not in row for row in rows):
        sizes = [positive(row["h"], "h") for row in rows]
        spacing_inputs = sorted(sizes)
        basis = "h"
    elif all("cells" in row and "h" not in row for row in rows):
        dimensions = config.get("dimensions")
        if dimensions not in (2, 3):
            raise ValueError("Supply dimensions 2 or 3 with cell counts")
        cells = [positive(row["cells"], "cells") for row in rows]
        if not all(n.is_integer() for n in cells):
            raise ValueError("Cell counts must be integers")
        sizes = [n ** (-1 / dimensions) for n in cells]
        spacing_inputs = sorted(cells, reverse=True)
        basis = "cells^(-1/d)"
    else:
        raise ValueError("Use h or cells consistently across all grids")
    if len(set(sizes)) != len(rows):
        raise ValueError("Grid sizes must be distinct")
    points = sorted((h, number(row.get(metric), metric)) for h, row in zip(sizes, rows))
    h, values = zip(*points)
    ratios = _spacing_ratios(spacing_inputs, dimensions)
    # Work on the normalized decimal values. Do not weaken a project limit with a tolerance.
    with localcontext() as ctx:
        ctx.prec = 50
        return _evaluate(config, metric, unit, basis, h, values, ratios)


def _evaluate(config, metric, unit, basis, h, values, ratios):
    q = [Decimal(str(v)) for v in values]
    deltas = [b - a for a, b in zip(q, q[1:])]
    specified = number(config.get("absolute_floor", 0), "absolute_floor", minimum=0)
    floor_dec = max(Decimal(str(specified)), Decimal("1e-12") * max(abs(v) for v in q))
    floor = float(floor_dec)
    limit = number(config["max_gci_fraction"], "max_gci_fraction", minimum=0) if "max_gci_fraction" in config else None
    result = {"status": "SENSITIVITY_ONLY", "quantity": metric, "unit": unit,
              "spacing_basis": basis, "spacing_fine_to_coarse": h, "values_fine_to_coarse": values,
              "refinement_ratios": list(map(float, ratios)), "signed_differences": list(map(float, deltas)),
              "fine_pair_relative_change": float(abs(deltas[0] / q[0])) if abs(q[0]) > floor_dec else None,
              "absolute_floor": floor, "max_gci_fraction": limit, "within_limit": None}
    if len(values) == 2:
        return {**result, "reason": "Two levels only. No observed order can be inferred"}
    if min(ratios) < Decimal("1.1"):
        return {**result, "reason": "Refinement ratios below 1.1 are too close for this estimator"}
    if min(abs(d) for d in deltas) <= floor_dec:
        return {**result, "reason": "A difference is at or below the resolution floor"}
    d21, d32 = deltas
    if (d21 > 0) != (d32 > 0):
        return {**result, "reason": "Oscillatory refinement. Check another grid and iterative error"}
    fit = _fit(ratios, deltas)
    if fit is None:
        return {**result, "reason": "No well-conditioned positive apparent order in the supported range"}
    order, corrections, factor21 = fit
    gci_abs = [Decimal("1.25") * abs(c) for c in corrections]
    extrapolate = q[0] - corrections[0]
    result.update(apparent_order=float(order), richardson=float(extrapolate), safety_factor=1.25,
                  gci_fine_absolute=float(gci_abs[0]), gci_medium_absolute=float(gci_abs[1]))
    # A near-zero objective cannot provide a useful relative uncertainty.
    if any(abs(v) <= max(floor_dec, abs(d)) for v, d in zip(q, deltas)) or abs(extrapolate) <= floor_dec:
        return {**result, "reason": "Objective small relative to changes or floor. Use absolute uncertainty"}
    fine, medium = [error / abs(value) for error, value in zip(gci_abs, q)]
    return {**result, "status": "GRID_ESTIMATE", "gci_fine_fraction": float(fine),
            "gci_medium_fraction": float(medium), "within_limit": float(fine) <= limit if limit is not None else None,
            "asymptotic_ratio": float(medium / (factor21 * fine))}


def required_comparison(config: dict) -> bool:
    for key in ("comparable", "all_converged"):
        if key not in config:
            raise MissingEvidence(f"Confirm {key} for the entire grid sequence")
        if not isinstance(config[key], bool):
            raise ValueError(f"{key} must be a boolean")
    return config["comparable"] and config["all_converged"]
