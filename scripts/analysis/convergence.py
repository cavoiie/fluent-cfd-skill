"""Check one uninterrupted steady segment or the inner history of one step.

The CLI uses the detailed report. Library callers retain strict missing-data
exceptions unless they request partial results explicitly.
"""
from __future__ import annotations

from fractions import Fraction
from math import fsum, ulp
from pathlib import Path

from .common import MissingEvidence, count, number, positive, read_rows, required, text


def _named(items: list, section: str):
    names = set()
    for spec in items:
        if not isinstance(spec, dict):
            raise ValueError(f"Each {section} entry must be an object")
        name = text(spec.get("name"), f"{section}.name")
        if name in names:
            raise ValueError(f"Duplicate {section} name {name!r}")
        names.add(name)
        yield name, spec


def _finish(failed: bool, gaps: list[str], **facts) -> dict:
    """A known violation survives missing evidence. Never infer a pass from a subset."""
    status = "FAIL" if failed else "NOT_EVALUATED" if gaps else "PASS"
    facts.update(status=status, passed=False if failed else None if gaps else True)
    if gaps:
        facts["missing_evidence"] = list(dict.fromkeys(gaps))
    return facts


def _samples(rows, key):
    # Preserve the row positions of gaps. Never shift a window or impute a zero.
    return [None if row.get(key) in (None, "") else number(row[key], f"rows[{i}].{key}")
            for i, row in enumerate(rows)]


def _limits(spec, name):
    limits, gaps = {}, []
    for metric in ("range", "drift"):
        keys = [f"maximum_{basis}_{metric}" for basis in ("relative", "absolute")]
        if not any(k in spec for k in keys):
            gaps.append(f"Missing {name} {metric} criterion")
        for key in keys:
            if key in spec:
                try:
                    limits[key] = number(spec[key], f"{name}.{key}", minimum=0)
                except MissingEvidence as exc:
                    gaps.append(str(exc))
    return limits, gaps


def _exact_window_value(values, key, scale):
    """Resolve close comparisons using the recorded decimals without relaxing a limit."""
    exact = [Fraction(str(x)) for x in values]
    width = len(exact)
    if key.endswith("_range"):
        observed = max(exact) - min(exact)
    else:
        observed = abs(6 * sum((2 * i - width + 1) * x for i, x in enumerate(exact))
                       / (width * (width + 1)))
    if "_relative_" in key:
        denominator = Fraction(str(scale)) if scale is not None else abs(sum(exact) / width)
        observed /= denominator
    return observed


def _window(values, limits, scale):
    width = len(values)
    mean = fsum(values) / width
    # OLS slope multiplied by the window span for uniform sampling.
    cross = fsum((i - (width - 1) / 2) * (v - mean) for i, v in enumerate(values))
    drift = abs(12 * cross / (width * (width + 1)))
    span = max(values) - min(values)
    denominator = scale if scale is not None else abs(mean)
    unsafe = scale is None and denominator <= 1e-12 * max(abs(v) for v in values)
    evaluated, failed, gaps = {}, [], []
    resolution = 16 * ulp(max(abs(v) for v in values))
    for key, threshold in limits.items():
        measured = span if key.endswith("_range") else drift
        if "_relative_" in key:
            if unsafe:
                gaps.append("Mean near zero. Supply reference_scale or use absolute limits")
                continue
            measured /= denominator
        uncertainty = resolution / denominator if "_relative_" in key else resolution
        exceeded = measured > threshold
        if abs(measured - threshold) <= uncertainty + 8 * ulp(measured):
            exact = _exact_window_value(values, key, scale)
            exceeded = exact > Fraction(str(threshold))
            measured = float(exact)
            if "_absolute_" in key:
                if key.endswith("_range"):
                    span = measured
                else:
                    drift = measured
        evaluated[key] = measured
        if exceeded:
            failed.append(key)
    return span, drift, evaluated, failed, gaps


def _monitor(spec, values, positions, checks):
    name = spec["name"]
    unit = text(spec.get("unit"), f"{name}.unit")
    width = count(spec.get("window"), f"{name}.window", minimum=2)
    limits, criteria_gaps = _limits(spec, name)
    scale = positive(spec["reference_scale"], f"{name}.reference_scale") if "reference_scale" in spec else None
    relative = any("_relative_" in k for k in limits)
    needed = width + checks - 1
    gaps = list(criteria_gaps)
    if len(values) < needed:
        gaps.append(f"{name} needs at least {needed} samples")
    windows, worst = [], {}
    # Search earlier complete windows only for the first observed crossing.
    # Earlier crossings do not change the decision over the final checks.
    first = None
    tail = max(width, len(values) - checks + 1)
    for end in range(width, len(values) + 1):
        if end < tail and first is not None:
            continue
        w = values[end - width:end]
        indices = [positions[end - width], positions[end - 1]]
        if None in w:
            if end >= tail:
                note = f"{name} missing samples in window {indices[0]}..{indices[1]}"
                gaps.append(note)
                windows.append(_finish(False, [note], indices=indices))
            continue
        span, drift, measured, exceeded, missing = _window(w, limits, scale)
        if exceeded and first is None:
            first = indices[1]
        if end < tail:
            continue
        for key, value in measured.items():
            worst[key] = max(worst.get(key, 0.0), value)
        windows.append(_finish(bool(exceeded), criteria_gaps + missing, indices=indices,
                               range=span, drift=drift, exceeded=exceeded))
        gaps.extend(missing)
    failed = sum(w["passed"] is False for w in windows)
    return _finish(bool(failed), gaps, unit=unit, window=width, limits=limits, worst=worst,
                   reference_scale=scale if scale is not None else ("abs(window mean)" if relative else None),
                   required_samples=needed, missing_samples=max(0, needed - len(values)),
                   available_windows=max(0, len(values) - width + 1), windows=windows,
                   failed_windows=failed, first_observed_failure_index=first)


def _balance(spec, rows, positions, checks):
    name = spec["name"]
    unit = text(spec.get("unit"), f"{name}.unit")
    limit = number(spec.get("limit"), f"{name}.limit", minimum=0)
    inlet = text(spec.get("inlet"), f"{name}.inlet")
    outlet = text(spec.get("outlet"), f"{name}.outlet")
    if inlet == outlet:
        raise ValueError(f"{name} inlet and outlet must be distinct columns")

    def value(row, term):
        key = required(spec, term, (str, int, float), f"{name}.")
        if isinstance(key, str):
            return number(row.get(key), f"{name}.{term} column {key}")
        return number(key, f"{name}.{term}")

    first = worst = None
    gaps = [] if len(rows) >= checks else [f"Need {checks} consecutive checks"]
    failed = 0
    for i, row in enumerate(rows):
        try:
            incoming, outgoing = value(row, "inlet"), value(row, "outlet")
            if min(incoming, outgoing) < 0:
                raise ValueError(f"{name} inlet/outlet must be nonnegative directional totals")
            source, accumulation = value(row, "source"), value(row, "accumulation")
            reference = value(row, "reference")
            if reference <= 0:
                raise MissingEvidence(f"{name} needs a positive reference throughput")
        except MissingEvidence as exc:
            if i >= len(rows) - checks:
                gaps.append(f"Index {positions[i]}: {exc}")
            continue
        defect = fsum([incoming, -outgoing, source, -accumulation])
        relative = abs(defect) / reference
        exceeded = relative > limit
        magnitude = max(incoming, outgoing, abs(source), abs(accumulation))
        if abs(relative - limit) <= 8 * (ulp(magnitude) / reference + ulp(relative)):
            signed = sum(Fraction(str(x)) for x in (incoming, -outgoing, source, -accumulation))
            exact = abs(signed) / Fraction(str(reference))
            exceeded = exact > Fraction(str(limit))
            defect, relative = float(signed), float(exact)
        if exceeded and first is None:
            first = positions[i]
        if i < len(rows) - checks:
            continue
        if worst is None or relative > worst["relative"]:
            worst = {"row": i, "index": positions[i], "signed_defect": defect,
                     "reference": reference, "relative": relative}
        failed += int(exceeded)
    return _finish(bool(failed), gaps, unit=unit, limit=limit, worst=worst, failed_checks=failed,
                   first_observed_failure_index=first)


def _residual(key, threshold, values, positions, checks):
    limit = positive(threshold, f"residuals.{key}")
    if any(x is not None and x < 0 for x in values):
        raise ValueError(f"{key} requires raw nonnegative residual magnitudes")
    known = [x for x in values[-checks:] if x is not None]
    gaps = [] if len(known) == checks else [f"{key} needs {checks} complete final residuals"]
    first = next((i for i, x in zip(positions, values) if x is not None and x > limit), None)
    worst = max(known, default=None)
    return _finish(worst is not None and worst > limit, gaps, worst=worst, limit=limit,
                   first_observed_failure_index=first)


def _bound(key, band, values, positions):
    if not isinstance(band, list) or len(band) != 2:
        raise ValueError(f"{key} must be [min, max]")
    low, high = [number(v, f"boundedness.{key}") for v in band]
    if low > high:
        raise ValueError(f"Reversed bounds for {key}")
    known = [x for x in values if x is not None]
    gaps = [] if len(known) == len(values) else [f"{key} is incomplete in this segment"]
    first = next((i for i, v in zip(positions, values) if v is not None and not low <= v <= high), None)
    observed = [min(known), max(known)] if known else None
    return _finish(first is not None, gaps, observed=observed, limits=band,
                   first_observed_failure_index=first)


def _warning(key, events, starts, positions):
    events = count(required({key: events}, key, int, "warnings."), f"warnings.{key}", minimum=0)
    first = None
    if key in starts:
        first = count(starts[key], f"warning_first_indices.{key}", minimum=0)
        if not events or first not in positions:
            raise ValueError(f"{key} needs a nonzero count and a first index in the selected segment")
    return _finish(bool(events), [], count=events, first_observed_failure_index=first)


def convergence(config: dict, directory: Path = Path("."), *, partial: bool = False) -> dict:
    """Validate the shared time axis once. A gap in one check never imputes a pass."""
    mode = text(config.get("mode"), "mode")
    if mode not in ("steady", "transient_inner"):
        raise ValueError("Mode must be steady or transient_inner for one step only")
    rows = read_rows(config, directory)
    checks = count(config.get("consecutive_checks"), "consecutive_checks")
    index = text(config.get("index"), "index")
    interval = count(config.get("sample_interval", 1), "sample_interval")

    def indices(key):
        raw = [number(row.get(key), f"rows[{i}].{key}") for i, row in enumerate(rows)]
        if any(x < 0 or not x.is_integer() for x in raw):
            raise ValueError(f"{key} must contain nonnegative integer indices")
        return [int(x) for x in raw]

    positions = indices(index)
    if any(b - a != interval for a, b in zip(positions, positions[1:])):
        raise ValueError(f"{index} must increase by sample_interval without gaps or restarts")
    if mode == "transient_inner":
        steps = indices(text(config.get("step_column"), "step_column"))
        if len(set(steps)) != 1:
            raise ValueError("Supply inner iterations of exactly one physical step")
    starts = config.get("warning_first_indices", {})
    if not isinstance(starts, dict):
        raise ValueError("warning_first_indices must map event names to sampled indices")
    if starts and (not isinstance(config.get("warnings"), dict) or set(starts) - set(config["warnings"])):
        raise ValueError("Each warning_first_indices key needs a corresponding event counter")

    evaluators = {
        "residuals": (dict, lambda k, v: _residual(k, v, _samples(rows, k), positions, checks)),
        "monitors": (list, lambda k, v: _monitor(v, _samples(rows, k), positions, checks)),
        "conservation": (list, lambda k, v: _balance(v, rows, positions, checks)),
        "boundedness": (dict, lambda k, v: _bound(k, v, _samples(rows, k), positions)),
        "warnings": (dict, lambda k, v: _warning(k, v, starts, positions)),
    }
    groups, gaps, failures = {}, {}, []
    for group, (kind, evaluate) in evaluators.items():
        groups[group] = {}
        try:
            section = required(config, group, kind)
        except MissingEvidence as exc:
            gaps[group] = [str(exc)]
            continue
        if group == "warnings":
            section = {"fatal_errors": None, "unexplained_warnings": None, **section}
        entries = _named(section, group) if kind is list else section.items()
        for key, spec in entries:
            text(key, group)
            path = f"{group}.{key}"
            try:
                item = evaluate(key, spec)
            except MissingEvidence as exc:
                item = _finish(False, [str(exc)])
            groups[group][key] = item
            if "missing_evidence" in item:
                gaps[path] = item["missing_evidence"]
            if item["passed"] is False:
                failures.append(path)

    if gaps and not partial:
        raise MissingEvidence(next(iter(gaps.values()))[0])
    passed_status = "NUMERICALLY_CONVERGED" if mode == "steady" else "INNER_STEP_PASSED"
    status = "CRITERIA_FAILED" if failures else "NOT_EVALUATED" if gaps else passed_status
    result = dict(status=status, mode=mode, samples=len(rows), consecutive_checks=checks,
                  checked_end_indices=[positions[max(0, len(rows) - checks)], positions[-1]],
                  failed_criteria=failures, unevaluated_criteria=list(gaps), missing_evidence=gaps,
                  **groups)
    if gaps:
        result["reason"] = next(iter(gaps.values()))[0]
    if mode == "transient_inner":
        result["step"] = steps[0]
    return result
