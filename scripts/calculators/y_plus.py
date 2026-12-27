"""Estimate first cell height, or assess one verified wall zone."""

import math

from .common import FLUID, number, only, quantity, viscosity


def distribution(data):
    provenance = ("field", "phase", "case_file")
    only(data, "method", "zone", "zone_type", "coverage_verified", "values", "areas",
         "target_range", "target_y_plus", "first_height", *provenance)
    if data.get("zone_type") != "wall" or data.get("coverage_verified") is not True:
        raise ValueError("Confirm the wall type independently and verify stored field coverage first")
    if not isinstance(data.get("zone"), str) or not data["zone"].strip():
        raise ValueError("Supply one wall zone name")
    values = data.get("values")
    if not isinstance(values, list) or not values:
        raise ValueError("values must be a nonempty list of face y+ values")
    areas = data.get("areas", [1] * len(values))
    if not isinstance(areas, list) or len(areas) != len(values):
        raise ValueError("areas must contain one positive face area per y+ value")
    for value, area in zip(values, areas):
        number(value, "face y+", allow_zero=True)
        number(area, "face area")
    total = math.fsum(areas)
    mean = math.fsum(v * (a / total) for v, a in zip(values, areas))
    result = {"zone": data["zone"], "face_count": len(values),
              "weighting": "area" if "areas" in data else "face_count",
              "minimum": min(values), "maximum": max(values), "mean": mean}
    for key in provenance:
        if key in data:
            if not isinstance(data[key], str) or not data[key].strip():
                raise ValueError(f"{key} must be a nonempty string")
            result[key] = data[key]
    if "areas" in data:
        result["area_m2"] = total
    if "target_range" in data:
        limits = data["target_range"]
        if not isinstance(limits, list) or len(limits) != 2:
            raise ValueError("target_range must be [minimum, maximum]")
        lo, hi = (number(v, "y+ range", allow_zero=True) for v in limits)
        if lo >= hi:
            raise ValueError("Expected an increasing target_range")
        groups = {"below": lambda v: v < lo, "within": lambda v: lo <= v <= hi,
                  "above": lambda v: v > hi}
        result["target_range"] = limits
        result["fractions"] = {
            label: math.fsum(a for v, a in zip(values, areas) if test(v)) / total
            for label, test in groups.items()
        }
    if "first_height" in data or "target_y_plus" in data:
        h = quantity(data, "first_height", "m")
        target = quantity(data, "target_y_plus")
        if "target_range" in data and not lo <= target <= hi:
            raise ValueError("target_y_plus is outside target_range")
        if mean > 0:
            result["estimated_first_height_m"] = h * target / mean
            result["basis"] = "Mean-based rescaling assumes uniform initial height and unchanged friction velocity and viscosity. Recheck local extremes after solving."
    if mean == 0:
        result["warning"] = "All values are zero. Check field availability and wall shear before resizing."
    return result


def calculate(data):
    method = data.get("method")
    if method == "distribution":
        return distribution(data)
    methods = {
        "wall_shear": ("wall_shear",), "friction_velocity": ("friction_velocity",),
        "skin_friction": ("velocity", "skin_friction_coefficient"),
        "smooth_pipe": ("velocity", "diameter"),
    }
    if not isinstance(method, str) or method not in methods:
        raise ValueError("method must be wall_shear, friction_velocity, skin_friction, smooth_pipe or distribution")
    only(data, *FLUID, *methods[method], "method", "target_y_plus", "first_height", "center_fraction")
    nu = viscosity(data)
    target = quantity(data, "target_y_plus")
    result = {"method": method, "target_y_plus": target}
    if method == "wall_shear":
        u_tau = math.sqrt(quantity(data, "wall_shear", "Pa") / quantity(data, "density", "kg/m3"))
    elif method == "friction_velocity":
        u_tau = quantity(data, "friction_velocity", "m/s")
    elif method == "skin_friction":
        u_tau = quantity(data, "velocity", "m/s") * math.sqrt(quantity(data, "skin_friction_coefficient") / 2)
    else:
        u = quantity(data, "velocity", "m/s")
        re = u * quantity(data, "diameter", "m") / nu
        if not 4000 < re < 100000:
            raise ValueError("Blasius estimate requires 4000 < Re < 100000. Supply shear stress or friction velocity instead")
        f = 0.3164 * re ** -0.25
        result.update(Re=re, darcy_friction_factor=f,
                      correlation="Blasius, fully developed turbulent flow in a smooth round pipe")
        u_tau = u * math.sqrt(f / 8)
    y = target * nu / u_tau
    fraction = number(data.get("center_fraction", 0.5), "center_fraction")
    if fraction >= 1:
        raise ValueError("center_fraction must be the wall-normal center distance divided by the full height, in (0,1)")
    result.update(friction_velocity_m_s=u_tau, center_distance_m=y, center_fraction=fraction,
                  estimated_first_height_m=y / fraction,
                  basis="Use a locally normal prism. The center fraction defaults to one half unless supplied. Verify actual wall distance and solved y+ by wall.")
    if "first_height" in data:
        result["estimated_current_y_plus"] = quantity(data, "first_height", "m") * fraction * u_tau / nu
    return result
