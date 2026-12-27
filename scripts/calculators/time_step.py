"""Candidate physical steps from independently specified resolution constraints."""

import math

from .common import integer, only, quantity


def calculate(data):
    only(data, "cell_size", "velocity", "cfl", "sound_speed",
         "frequency", "samples_per_period", "angular_speed", "max_rotation",
         "blades", "samples_per_passage", "interface_speed", "interface_cell_size", "interface_cfl")
    candidates = {}
    result = {"constraints_s": candidates}
    if data.keys() & {"velocity", "cell_size", "cfl", "sound_speed"}:
        u = quantity(data, "velocity", "m/s", allow_zero=True)
        length = quantity(data, "cell_size", "m")
        cfl = quantity(data, "cfl")
        if u:
            candidates["convection"] = cfl * length / u
        if "sound_speed" in data:
            candidates["acoustic"] = cfl * length / (u + quantity(data, "sound_speed", "m/s"))
        elif not u:
            raise ValueError("Zero velocity needs a positive sound_speed to estimate an acoustic step")
    if "frequency" in data or "samples_per_period" in data:
        candidates["period"] = 1 / quantity(data, "frequency", "Hz") / integer(data, "samples_per_period", 3)
    if data.keys() & {"angular_speed", "max_rotation", "blades", "samples_per_passage"}:
        omega = quantity(data, "angular_speed", "rad/s")
        if "max_rotation" in data:
            candidates["rotation"] = quantity(data, "max_rotation", "rad") / omega
        if "blades" in data or "samples_per_passage" in data:
            bpf = omega / math.tau * integer(data, "blades")
            result["blade_passing_frequency_hz"] = bpf
            candidates["blade_passage"] = 1 / bpf / integer(data, "samples_per_passage", 3)
        elif "max_rotation" not in data:
            raise ValueError("Supply max_rotation or both blades and samples_per_passage")
    if data.keys() & {"interface_speed", "interface_cell_size", "interface_cfl"}:
        candidates["interface"] = (quantity(data, "interface_cfl")
                                   * quantity(data, "interface_cell_size", "m")
                                   / quantity(data, "interface_speed", "m/s"))
    if not candidates:
        raise ValueError("Supply at least one physical resolution constraint")
    step = min(candidates.values())
    if step <= 0:
        raise ValueError("Step underflow. Check units and magnitudes")
    result.update(initial_step_s=step, limiting=[k for k, v in candidates.items()
                                              if math.isclose(v, step, rel_tol=1e-12)],
                  basis="Physical time only. Check local CFL, model-specific constraints, inner convergence and step-size sensitivity.")
    return result
