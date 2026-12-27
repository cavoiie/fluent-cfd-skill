"""Run from the skill root via python scripts/analysis <convergence|grid> FILE.json."""
from __future__ import annotations

import csv
from functools import partial
import json
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "analysis"

from .common import MissingEvidence
from .convergence import convergence
from .grid import grid


def object_with_unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def reject_constant(value):
    raise ValueError(f"Invalid JSON number {value}")


def main(argv: list[str]) -> int:
    commands = {"convergence": partial(convergence, partial=True), "grid": grid}
    usage = "python scripts/analysis <convergence|grid> FILE.json (or - for stdin)"
    if argv in (["--help"], ["-h"]):
        print(json.dumps({"usage": usage, "reference": "references/analysis.md"}))
        return 0
    try:
        if len(argv) != 2 or argv[0] not in commands:
            raise ValueError(usage)
        path = Path(argv[1])
        raw = sys.stdin.buffer.read() if argv[1] == "-" else path.read_bytes()
        config = json.loads(raw.decode("utf-8-sig"),
                            object_pairs_hook=object_with_unique_keys, parse_constant=reject_constant)
        if not isinstance(config, dict):
            raise ValueError("Input root must be an object")
        result = commands[argv[0]](config, path.parent)
        print(json.dumps(result, allow_nan=False, indent=2))
    except MissingEvidence as exc:
        print(json.dumps({"status": "NOT_EVALUATED", "reason": str(exc)}))
    except (ValueError, OSError, csv.Error, ArithmeticError, RecursionError) as exc:
        print(json.dumps({"status": "INVALID_INPUT", "error": str(exc)}))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
