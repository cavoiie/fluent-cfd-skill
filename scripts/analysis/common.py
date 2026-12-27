"""Typed input checks shared by the two offline analyzers."""
from __future__ import annotations

import csv
import math
from pathlib import Path


class MissingEvidence(ValueError):
    """Required observations are unavailable."""


def number(value, path: str, *, minimum=None) -> float:
    if value is None or value == "":
        raise MissingEvidence(f"Missing value at {path}")
    if isinstance(value, bool) or not isinstance(value, (str, float, int)):
        raise ValueError(f"{path} must be a number")
    try:
        result = float(value)
    except ValueError:
        raise ValueError(f"Invalid number at {path}") from None
    if not math.isfinite(result):
        raise ValueError(f"{path} must be finite")
    if minimum is not None and result < minimum:
        raise ValueError(f"{path} must be >= {minimum}")
    return result


def positive(value, path: str) -> float:
    result = number(value, path)
    if result <= 0:
        raise ValueError(f"{path} must be positive")
    return result


def count(value, path: str, minimum: int = 1) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        raise ValueError(f"{path} must be an integer >= {minimum}")
    return value


def text(value, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{path} must be a nonempty string")
    return value


def required(obj: dict, name: str, kind, path: str = ""):
    item = obj.get(name)
    if item is None or item == [] or item == {}:
        raise MissingEvidence(f"Missing {path}{name}")
    if not isinstance(item, kind):
        raise ValueError(f"Invalid type at {path}{name}")
    return item


def read_rows(config: dict, directory: Path) -> list[dict]:
    if "csv" in config and "rows" in config:
        raise ValueError("Supply exactly one of csv or rows")
    if "csv" in config:
        path = directory / text(config["csv"], "csv")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            header = reader.fieldnames or []
            if not header or len(set(header)) != len(header) or any(not k.strip() for k in header):
                raise ValueError("CSV needs unique, nonempty column names")
            rows = list(reader)
            if any(None in row or None in row.values() for row in rows):
                raise ValueError("CSV rows must match the header width")
    else:
        rows = required(config, "rows", list)
    if not rows:
        raise MissingEvidence("No samples")
    if not all(isinstance(row, dict) for row in rows):
        raise ValueError("Every row must be an object")
    return rows
