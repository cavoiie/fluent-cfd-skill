"""Pressure datum conversions and signed drop per repeated length, in SI."""
from fractions import Fraction
from math import isclose, isfinite

from .common import UNITS, only


def _quantity(data, key, unit):
    if key not in data:
        raise ValueError(f"Missing {key}")
    value = data[key]
    factor = 1
    if isinstance(value, dict):
        if set(value) != {"value", "unit"} or not isinstance(value["unit"], str):
            raise ValueError(f"Expected {key} as a number in {unit} or a value/unit pair")
        given = value["unit"]
        if given != unit:
            factor = UNITS[unit].get(given)
            if factor is None:
                raise ValueError(f"Unsupported {given!r} for {key} in {unit}")
        value = value["value"]
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError(f"{key} must be a finite number")
    # Preserve the input decimal when subtracting close pressures.
    return Fraction(str(value)) * Fraction(str(factor))


def _float(exact):
    value = float(exact)
    if not isfinite(value) or (value == 0 and exact):
        raise ValueError("Quantity outside floating point range")
    return value


def _datum(d):
    only(d, "method", "absolute", "gauge", "operating", "new_operating")
    if ("absolute" in d) == ("gauge" in d):
        raise ValueError("Supply exactly one of absolute and gauge")
    op = _quantity(d, "operating", "Pa")
    change = "new_operating" in d
    other = _quantity(d, "new_operating", "Pa") if change else op
    absolute = (_quantity(d, "absolute", "Pa") if "absolute" in d
                else op + _quantity(d, "gauge", "Pa"))
    if min(op, other) < 0 or absolute <= 0:
        raise ValueError("Use nonnegative reference pressures and a positive absolute pressure")
    a, p, g, p2, g2 = map(_float, (absolute, op, absolute-op, other, absolute-other))
    if not all(isclose(x, a, rel_tol=1e-12) for x in (p+g, p2+g2)):
        raise ValueError("Pressure cancellation loses precision. Choose a closer reference.")
    result = dict(absolute_Pa=a, operating_Pa=p, gauge_Pa=g, reconstructed_absolute_Pa=p+g,
                  basis="Same physical pressure and location. Recheck operating-pressure dependent properties and gravity corrections.")
    if change:
        result.update(new_operating_Pa=p2, new_gauge_Pa=g2,
                      new_reconstructed_absolute_Pa=p2+g2, gauge_shift_Pa=_float(op-other))
    return result


def _gradient(d):
    only(d, "method", "drop", "span", "repeat_length")
    drop = _quantity(d, "drop", "Pa")
    length = _quantity(d, "span", "m")
    repeat = _quantity(d, "repeat_length", "m")
    if min(length, repeat) <= 0:
        raise ValueError("span and repeat_length must both be positive")
    slope = _float(-drop/length)
    dp = _float(drop)
    l, r = _float(length), _float(repeat)
    periodic = _float(drop*repeat/length)
    recovered = -slope*l
    if not (isclose(recovered, dp, rel_tol=1e-12) and isclose(-slope*r, periodic, rel_tol=1e-12)):
        raise ValueError("Pressure check failed at this precision")
    return dict(drop_Pa=dp, span_m=l, dp_ds_Pa_per_m=slope, repeat_length_m=r,
                repeat_drop_Pa=periodic, reconstructed_drop_Pa=recovered,
                basis="Developed linear trend only. Positive drop = upstream minus downstream along increasing s. Check solver sign and model support.")


def calculate(data):
    method = data.get("method")
    if method == "datum":
        return _datum(data)
    if method == "gradient":
        return _gradient(data)
    raise ValueError("method must be datum or gradient")
