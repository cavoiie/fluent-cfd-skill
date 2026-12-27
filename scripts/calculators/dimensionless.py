"""Compute groups supported by the given scales, including zero-speed natural convection."""

import math

from .common import FLUID, only, quantity, viscosity


def calculate(data):
    only(data, *FLUID, "velocity", "length", "sound_speed", "surface_tension",
         "gravity", "frequency", "thermal_diffusivity", "specific_heat", "conductivity",
         "expansion_coefficient", "temperature_difference")
    result = {}
    u = quantity(data, "velocity", "m/s", allow_zero=True) if "velocity" in data else None
    length = quantity(data, "length", "m") if "length" in data else None
    if u is None and data.keys() & {"sound_speed", "frequency", "surface_tension"}:
        raise ValueError("velocity is required for Ma, St and We")
    if length is None and data.keys() & {"frequency", "surface_tension", "gravity", "expansion_coefficient", "temperature_difference"}:
        raise ValueError("length is required for St, We, Fr or Gr")
    if "sound_speed" in data:
        result["Ma"] = u / quantity(data, "sound_speed", "m/s")
    if "density" in data:
        quantity(data, "density", "kg/m3")
    if "surface_tension" in data:
        result["We"] = quantity(data, "density", "kg/m3") * u**2 * length / quantity(data, "surface_tension", "N/m")
    if "frequency" in data:
        if u == 0:
            raise ValueError("Strouhal requires a positive velocity")
        result["St"] = quantity(data, "frequency", "Hz") * length / u
    if "gravity" in data:
        gravity = quantity(data, "gravity", "m/s2")
        if u is not None:
            result["Fr"] = u / math.sqrt(gravity * length)
    thermal = data.keys() & {"thermal_diffusivity", "specific_heat", "conductivity"}
    buoyancy = data.keys() & {"expansion_coefficient", "temperature_difference"}
    if thermal or buoyancy or data.keys() & {"dynamic_viscosity", "kinematic_viscosity"}:
        nu = viscosity(data)
        if u is not None and length is not None:
            result["Re"] = u * length / nu
        if thermal:
            if "thermal_diffusivity" in data:
                if data.keys() & {"specific_heat", "conductivity"}:
                    raise ValueError("Use either thermal_diffusivity or conductivity and specific_heat")
                alpha = quantity(data, "thermal_diffusivity", "m2/s")
            else:
                alpha = quantity(data, "conductivity", "W/(m*K)") / (
                    quantity(data, "density", "kg/m3") * quantity(data, "specific_heat", "J/(kg*K)"))
            result["Pr"] = nu / alpha
            if "Re" in result:
                result["Pe"] = result["Re"] * result["Pr"]
        if buoyancy:
            g = quantity(data, "gravity", "m/s2")
            beta = quantity(data, "expansion_coefficient", "1/K")
            delta_t = quantity(data, "temperature_difference", "K", allow_zero=True)
            result["Gr"] = g * beta * delta_t * length**3 / nu**2
            if "Pr" in result:
                result["Ra"] = result["Gr"] * result["Pr"]
    if not result:
        raise ValueError("No complete group. For Re specify velocity, length and viscosity")
    return result
