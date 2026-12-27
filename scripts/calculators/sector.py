"""Scale an integrated flow over identical sectors of a full wheel."""
from math import isclose, isfinite
from .common import integer, only


def calculate(data):
    only(data, "sectors", "basis", "flow", "unit")
    n = integer(data, "sectors")
    if data.get("basis") not in ("full", "sector"):
        raise ValueError("Specify basis as full or sector")
    if data.get("unit") not in ("kg/s", "m3/s", "m³/s"):
        raise ValueError("Choose integrated kg/s or m3/s, never flux density or velocity")
    q = data.get("flow")
    if type(q) not in (float, int) or not isfinite(q):
        raise ValueError("flow must be a signed finite number")
    sector, full = (q/n, q) if data["basis"] == "full" else (q, float(q)*n)
    angle = 360.0/n
    if not all(map(isfinite, (full, sector, angle))) or angle <= 0 or not isclose(
            sector*n, full, rel_tol=1e-12):
        raise ValueError("Cannot represent the scaled flow or angle reliably")
    return dict(sectors=n, angle_deg=angle, full_flow=full, sector_flow=sector,
                reconstructed_full_flow=sector*n, unit=data["unit"],
                basis="Equal periodic sectors and consistent stations, frame and state. Pressure rise, velocity and flux per area do not scale with sector count.")
