"""One outlet snapshot. Input sign is positive out of the domain."""

import math

from .common import only, number


def calculate(data):
    only(data, "outward_kg_s", "areas_m2")
    rates = data.get("outward_kg_s")
    if not isinstance(rates, list) or not rates:
        raise ValueError("Supply a nonempty array of signed per-face rates in outward_kg_s")
    for i, x in enumerate(rates):
        if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
            raise ValueError(f"outward_kg_s[{i}] must be a finite signed number")
    positive = math.fsum(x for x in rates if x > 0)
    reverse = math.fsum(-x for x in rates if x < 0)
    gross = math.fsum(abs(x) for x in rates)
    result = {"faces": len(rates), "reverse_faces": sum(x < 0 for x in rates),
              "outflow_kg_s": positive, "reverse_inflow_kg_s": reverse,
              "net_outward_kg_s": math.fsum(rates), "gross_kg_s": gross,
              "reverse_fraction_of_gross": reverse / gross if gross else None}
    if "areas_m2" in data:
        areas = data["areas_m2"]
        if not isinstance(areas, list) or len(areas) != len(rates):
            raise ValueError("Supply one positive area in m2 per face, in the same order")
        for i, a in enumerate(areas):
            number(a, f"areas_m2[{i}]")
        result["reverse_area_fraction"] = math.fsum(
            a for a, rate in zip(areas, rates) if rate < 0) / math.fsum(areas)
    return result
