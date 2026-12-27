"""Small, explicit conversion table. Bare numeric quantities are already SI."""

import math


UNITS = {
    "s": {"ms": 1e-3, "us": 1e-6, "µs": 1e-6, "μs": 1e-6, "min": 60, "h": 3600},
    "m": {"mm": 1e-3, "cm": 1e-2, "um": 1e-6, "µm": 1e-6, "μm": 1e-6, "in": 0.0254},
    "m/s": {"km/h": 1 / 3.6, "cm/s": 0.01, "mm/s": 0.001},
    "Pa": {"kPa": 1e3, "MPa": 1e6, "bar": 1e5, "mbar": 1e2, "atm": 101325},
    "kg/m3": {"kg/m³": 1, "g/cm3": 1000},
    "Pa*s": {"Pa·s": 1, "mPa*s": 1e-3, "cP": 1e-3},
    "m2/s": {"m²/s": 1, "mm2/s": 1e-6, "cSt": 1e-6},
    "1": {"%": 0.01},
    "rad/s": {"rpm": math.tau / 60, "deg/s": math.pi / 180},
    "rad": {"deg": math.pi / 180},
    "Hz": {"kHz": 1000},
    "K": {"delta_degC": 1},
    "N/m": {"mN/m": 1e-3},
    "J/(kg*K)": {"kJ/(kg*K)": 1e3},
}


def only(data, *names):
    unknown = set(data) - set(names)
    if unknown:
        raise ValueError("Unexpected input(s) for this method: " + ", ".join(sorted(unknown)))


def number(value, name, *, allow_zero=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    if value < 0 or (not allow_zero and value == 0):
        raise ValueError(f"{name} must be {'nonnegative' if allow_zero else 'positive'}")
    return value


def quantity(data, key, unit=None, *, allow_zero=False):
    if key not in data:
        raise ValueError(f"Missing {key}")
    value = data[key]
    factor = 1
    if unit and isinstance(value, dict):
        if set(value) != {"value", "unit"} or not isinstance(value["unit"], str):
            raise ValueError(f"Expected {key} as a number in {unit} or a value/unit pair")
        given = value["unit"]
        if given != unit:
            factor = UNITS.get(unit, {}).get(given)
            if factor is None:
                raise ValueError(f"{key}: unsupported unit {given!r} for {unit}")
        value = value["value"]
    return number(number(value, key, allow_zero=allow_zero) * factor, key, allow_zero=allow_zero)


def integer(data, key, minimum=1):
    n = data.get(key)
    if type(n) is not int or n < minimum:
        raise ValueError(f"{key} must be an integer >= {minimum}")
    return n


def viscosity(data):
    if ("kinematic_viscosity" in data) == ("dynamic_viscosity" in data):
        raise ValueError("Supply one viscosity: kinematic_viscosity or dynamic_viscosity with density")
    if "kinematic_viscosity" in data:
        if "density" in data:
            quantity(data, "density", "kg/m3")
        return quantity(data, "kinematic_viscosity", "m2/s")
    return quantity(data, "dynamic_viscosity", "Pa*s") / quantity(data, "density", "kg/m3")


FLUID = ("density", "kinematic_viscosity", "dynamic_viscosity")
