"""Run python scripts/calculators TOOL INPUT.json, or use - for standard input."""

import json
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from calculators import dimensionless, flow_time, inflation, pressure, reverse_flux, sector, time_step, turbulence, y_plus

TOOLS = {
    "y-plus": y_plus.calculate,
    "turbulence": turbulence.calculate,
    "time-step": time_step.calculate,
    "flow-time": flow_time.calculate,
    "reverse-flux": reverse_flux.calculate,
    "dimensionless": dimensionless.calculate,
    "inflation": inflation.calculate,
    "pressure": pressure.calculate,
    "sector": sector.calculate,
}


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Repeated key: {key}")
        obj[key] = value
    return obj


def main(args):
    tool = args[0] if args else None
    usage = f"python scripts/calculators <{'|'.join(TOOLS)}> INPUT.json (or - for stdin)"
    if args in (["--help"], ["-h"]):
        print(json.dumps({"usage": usage, "reference": "references/calculators.md"}))
        return 0
    try:
        if len(args) != 2 or tool not in TOOLS:
            raise ValueError(usage)
        source = args[1]
        raw = sys.stdin.buffer.read() if source == "-" else Path(source).read_bytes()
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_object)
        if not isinstance(data, dict):
            raise ValueError("Input must be a JSON object")
        result = TOOLS[tool](data)
        print(json.dumps({"ok": True, "tool": tool, "result": result}, allow_nan=False))
        return 0
    except (ValueError, ArithmeticError, OSError, RecursionError) as exc:
        print(json.dumps({"ok": False, "tool": tool, "error": str(exc)}))
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
