"""Isotropic inlet conversion for two-equation RANS input estimates."""

from .common import FLUID, only, quantity, viscosity


def calculate(data):
    pipe = data.get("method") == "developed_pipe"
    if data.get("method", "specified") not in ("specified", "developed_pipe"):
        raise ValueError("method must be specified or developed_pipe")
    base = ("velocity", "method", "c_mu")
    extra = FLUID if pipe else ("intensity", "length_scale")
    only(data, *base, "hydraulic_diameter", *extra)
    u = quantity(data, "velocity", "m/s")
    c_mu = quantity(data, "c_mu") if "c_mu" in data else 0.09
    result = {"c_mu": c_mu, "intensity_source": "specified"}
    if pipe:
        re = u * quantity(data, "hydraulic_diameter", "m") / viscosity(data)
        if re < 4000:
            raise ValueError("Developed pipe estimate requires turbulent flow. Supply measured turbulence for this Re")
        intensity = 0.16 * re ** (-1 / 8)
        result.update(Re=re, intensity_source="empirical, fully developed turbulent pipe")
    else:
        intensity = quantity(data, "intensity", "1")
        if intensity > 1:
            raise ValueError("Use a fraction up to 1 or explicitly specify % for this inlet estimate")
    if ("length_scale" in data) == ("hydraulic_diameter" in data):
        raise ValueError("Supply one of length_scale or hydraulic_diameter")
    if "length_scale" in data:
        length = quantity(data, "length_scale", "m")
        result["length_source"] = "specified"
    else:
        length = 0.07 * quantity(data, "hydraulic_diameter", "m")
        result["length_source"] = "0.07 Dh estimate for fully developed ducts"
    k = 1.5 * (u * intensity) ** 2
    result.update(intensity_fraction=intensity, intensity_percent=100 * intensity,
                  length_scale_m=length, k_m2_s2=k, epsilon_m2_s3=c_mu ** 0.75 * k ** 1.5 / length,
                  omega_s_inv=k ** 0.5 / (c_mu ** 0.25 * length),
                  basis="Isotropic inlet estimate. Use only the pair appropriate to the selected model.")
    return result
