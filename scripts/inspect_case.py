#!/usr/bin/env python3
"""Inspect a Fluent CFF snapshot offline and optionally export a verified wall distribution."""
from __future__ import annotations

import argparse
import json
from pathlib import Path, PureWindowsPath
import re

# Match the numeric mesh family as well as the exact name and type in thread settings.
TYPES = {
    2: ("interior",), 3: ("wall",), 4: ("pressure-inlet", "inlet-vent", "intake-fan"),
    5: ("pressure-outlet", "exhaust-fan", "outlet-vent"), 7: ("symmetry",),
    8: ("periodic-shadow",), 9: ("pressure-far-field",), 10: ("velocity-inlet",),
    12: ("periodic",), 14: ("fan", "porous-jump", "radiator"), 20: ("mass-flow-inlet",),
    24: ("interface",), 31: ("parent",), 36: ("outflow",), 37: ("axis",),
}
FIELDS = ("SV_WALL_YPLUS", "SV_WALL_YPLUS_UTAU")
THREAD = re.compile(
    r'\((?:39|45)\s+\(\s*(\d+)\s+([^\s()]+)\s+("[^"]*"|[^\s()"]+)(?:\s+\d+)?\s*\)'
)


def string(group, name):
    if name not in group:
        return ""
    raw = group[name][()]
    if hasattr(raw, "size"):
        if raw.size != 1:
            raise ValueError(f"Expected a single text value for {name}")
        raw = raw.item()
    return raw.decode("utf-8").rstrip("\x00") if isinstance(raw, bytes) else str(raw)


def number(group, attr):
    value = group.attrs[attr]
    if value.size != 1 or value.dtype.kind not in "iu":
        raise ValueError(f"Expected integer {attr} on {group.name}")
    return int(value.item())


def read_zones(mesh, settings, face_count):
    table = mesh["faces/zoneTopology"]
    names = string(table, "name").rstrip(";").split(";")
    records = {}
    for zid, kind, name in THREAD.findall(string(settings, "Thread Variables")):
        records.setdefault(int(zid), []).append((kind, name.strip('"')))
    cols = [table[key][:] for key in ("id", "zoneType", "minId", "maxId")]
    if any(col.shape != (len(names),) or col.dtype.kind not in "iu" for col in cols):
        raise ValueError("Face topology columns disagree or contain non-integer IDs")
    if not all(names) or len(set(names)) != len(names) or len(set(cols[0])) != len(names):
        raise ValueError("Missing or duplicated face zone names or IDs")
    zones = []
    for name, *row in zip(names, *cols):
        zid, code, lo, hi = map(int, row)
        if not (zid > 0 and 1 <= lo <= hi <= face_count):
            raise ValueError(f"Invalid face range or zone ID for {name}")
        entry = records.get(zid, [])
        kind = None
        if len(entry) == 1 and entry[0][1] == name and entry[0][0] in TYPES.get(code, ()):
            kind = entry[0][0]
        zones.append(dict(id=zid, name=name, mesh_type_code=code, type=kind,
                          type_verified=kind is not None, first_face=lo, last_face=hi))
    ordered = sorted(zones, key=lambda z: z["first_face"])
    if any(a["last_face"] >= b["first_face"] for a, b in zip(ordered, ordered[1:])):
        raise ValueError("Overlapping face zone ranges")
    return zones


def chunks(group, count):
    """Return sorted non-overlapping inclusive ranges without loading the field."""
    pieces = []
    for arr in group.values():
        lo, hi = number(arr, "minId"), number(arr, "maxId")
        if not (1 <= lo <= hi <= count) or not arr.shape or arr.shape[0] != hi - lo + 1:
            raise ValueError(f"Inconsistent field size or ID range in {arr.name}")
        pieces.append((lo, hi, arr))
    pieces.sort(key=lambda row: row[0])
    if any(a[1] >= b[0] for a, b in zip(pieces, pieces[1:])):
        raise ValueError(f"Overlapping chunks in {group.name}")
    return pieces


def paired_phase(data, case_name, version, counts, phase):
    claimed = PureWindowsPath(string(data["settings"], "Case File")).name
    if not claimed or claimed != case_name:
        raise ValueError("settings/Case File is absent or does not match the case basename")
    data_version = string(data["settings"], "Version")
    if not version or version != data_version:
        raise ValueError("Missing or mismatched case/data Fluent versions")
    available = [key for key in data["results/1"] if key.startswith("phase-")]
    if not phase and len(available) == 1:
        phase = available[0]
    if phase not in available:
        raise ValueError(f"Choose --phase from {available}")
    group = data["results/1"][phase]
    coverage = {}
    for location in ("cells", "faces"):
        total = counts[location]
        for name, field in group[location].items():
            if not name.startswith("SV_"):
                continue
            spans = chunks(field, total)
            if sum(hi - lo + 1 for lo, hi, _ in spans) == total:
                coverage[location] = name
    if "cells" not in coverage:
        raise ValueError("Cannot corroborate mesh size from complete cell-field coverage")
    return group, dict(status="consistent_metadata", referenced_case=claimed, version=data_version,
                       phase=phase, complete_field_examples=coverage,
                       limitation="Matching names, versions and ID ranges do not prove file identity.")


def area_weights(mesh, lo, hi):
    """Polygon area vectors for a single 3-D connectivity and coordinate block."""
    import numpy as np

    blocks, coords = mesh["faces/nodes"], mesh["nodes/coords"]
    if len(blocks) != 1 or len(coords) != 1:
        raise ValueError("Multi-block geometry")
    faces, points = next(iter(blocks.values())), next(iter(coords.values()))
    if number(faces, "minId") != 1 or number(faces, "maxId") < hi:
        raise ValueError("Unknown connectivity offset")
    counts = faces["nnodes"]
    if counts.dtype.kind not in "iu" or counts.ndim != 1 or counts.size < hi:
        raise ValueError("Invalid face node counts")
    offset = sum(int(counts[k:min(k + 65536, lo - 1)].sum())
                 for k in range(0, lo - 1, 65536))
    n = counts[lo - 1:hi].astype(np.int64)
    if (n < 3).any() or (n > 65536).any():
        raise ValueError("Unsupported polygon")
    end = offset + int(n.sum())
    nodes = faces["nodes"]
    if (nodes.dtype.kind not in "iu" or nodes.ndim != 1 or end > nodes.size
            or points.ndim != 2 or points.shape[1] != 3):
        raise ValueError("Invalid connectivity or coordinates")
    indices = nodes[offset:end].astype(np.int64) - number(points, "minId")
    if indices.min() < 0 or indices.max() >= len(points):
        raise ValueError("Invalid node references")
    # Read only coordinate blocks touched by this wall.
    idx, inverse = np.unique(indices, return_inverse=True)
    xyz = np.empty((len(idx), 3))
    start = 0
    while start < len(idx):
        base = idx[start]
        stop = idx.searchsorted(base + 65536)
        xyz[start:stop] = points[base:idx[stop - 1] + 1][idx[start:stop] - base]
        start = stop
    vertices = xyz[inverse]
    first = np.cumsum(n) - n
    vertices -= np.repeat(vertices[first], n, axis=0)
    # The next polygon starts at a translated zero vector, closing the previous polygon.
    vector = np.add.reduceat(np.cross(vertices, np.roll(vertices, -1, axis=0)), first)
    weights = np.linalg.norm(vector, axis=1) * 0.5
    if not np.all(np.isfinite(weights) & (weights > 0)):
        raise ValueError("Invalid face areas")
    return weights


def wall_values(zone, pieces):
    import numpy as np

    lo, hi = zone["first_face"], zone["last_face"]
    spans = [(max(lo, a) - a, min(hi, b) - a + 1, arr)
             for a, b, arr in pieces if a <= hi and lo <= b]
    covered = sum(b - a for a, b, _ in spans)
    if not covered:
        return {"status": "missing", "covered_faces": 0}, None
    if covered != hi - lo + 1:
        return {"status": "partial", "covered_faces": covered}, None
    if any(arr.ndim != 1 or arr.dtype.kind not in "fiu" for _, _, arr in spans):
        raise ValueError("Expected real scalar y+ datasets")
    values = np.concatenate([arr[a:b] for a, b, arr in spans]).astype(float)
    if not np.all(np.isfinite(values) & (values >= 0)):
        return {"status": "invalid", "covered_faces": covered}, None
    return dict(status="covered", covered_faces=covered, minimum=float(values.min()),
                maximum=float(values.max()), face_mean=float(values.mean())), values

def inspect_case(case_path, data_path=None, *, phase=None, field=FIELDS[0], zone=None, export=None):
    import h5py
    import numpy as np

    case_path = Path(case_path)
    if not case_path.name.lower().endswith(".cas.h5"):
        raise ValueError("Expected a Fluent .cas.h5 case")
    if field not in FIELDS:
        raise ValueError(f"Choose a field from {FIELDS}")
    if export and (not data_path or not zone or Path(export).suffix.lower() != ".json"):
        raise ValueError("--export-y-plus needs --data, --zone and a new .json path")
    if not data_path and (phase or zone):
        raise ValueError("--phase and --zone require --data")
    with h5py.File(case_path, "r") as case:
        if list(case["meshes"]) != ["1"]:
            raise ValueError("Only one mesh indexed by 1 is supported")
        mesh, settings = case["meshes/1"], case["settings"]
        version = string(settings, "Version")
        counts = {s+"s": number(mesh, s+"Count") for s in ("cell", "face", "node")}
        if min(counts.values()) < 1 or any(number(mesh, k) != 0 for k in
                ("cellOffset", "faceOffset", "nodeOffset") if k in mesh.attrs):
            raise ValueError("Empty mesh or nonzero mesh offsets are unsupported")
        zones = read_zones(mesh, settings, counts["faces"])
        dim = number(mesh, "dimension")
        rp = string(settings, "Rampant Variables")
        flag = re.search(r"\(rp-double\?\s+\.\s+#([tf])\)", rp)
        precision = ("double" if flag[1] == "t" else "single") if flag else None
        result = dict(status="inspected", source="Fluent CFF HDF5 offline", h5py=h5py.__version__,
                      case_file=case_path.name, fluent_version=version, dimension=dim,
                      precision=precision, counts=counts, face_zones=zones,
                      zone_sources=["meshes/1/faces/zoneTopology", "settings/Thread Variables"],
                      unverified_zones=[z["name"] for z in zones if not z["type_verified"]],
                      convergence="NOT_EVALUATED", physical_validation="NOT_EVALUATED")
        if not data_path:
            return result
        data_path = Path(data_path)
        if not data_path.name.lower().endswith(".dat.h5"):
            raise ValueError("Expected a Fluent .dat.h5 solution")
        if zone and zone not in {z["name"] for z in zones}:
            raise ValueError(f"Unknown zone {zone}")
        with h5py.File(data_path, "r") as data:
            group, evidence = paired_phase(data, case_path.name, version, counts, phase)
            faces = group["faces"]
            result.update(data_file=data_path.name, pairing=evidence, field=field,
                          available_y_plus=[k for k in FIELDS if k in faces])
            pieces = chunks(faces[field], counts["faces"]) if field in faces else []
            result["stored_face_ranges"] = [[a, b] for a, b, _ in pieces]
            payload = None
            for z in zones:
                if z["type"] != "wall":
                    z["y_plus"] = {"status": "not_applicable" if z["type"] else "unverified_zone"}
                    continue
                if zone and z["name"] != zone:
                    z["y_plus"] = {"status": "not_selected"}
                    continue
                y, values = wall_values(z, pieces)
                z["y_plus"] = y
                if values is None:
                    continue
                weights = None
                try:
                    if dim != 3:
                        raise ValueError("Area weights require 3-D coordinates")
                    weights = area_weights(mesh, z["first_face"], z["last_face"])
                except (KeyError, IndexError, ValueError, TypeError) as exc:
                    y["area_unavailable"] = str(exc)
                if weights is not None:
                    y.update(area_m2=float(weights.sum()),
                             area_weighted_mean=float(np.average(values, weights=weights)))
                if export:
                    payload = dict(method="distribution", zone=z["name"], zone_type="wall",
                                   coverage_verified=True, field=field, phase=evidence["phase"],
                                   case_file=case_path.name, values=values.tolist())
                    if weights is not None:
                        payload["areas"] = weights.tolist()
            if export:
                if payload is None:
                    raise ValueError("Export needs a verified wall with complete and valid y+ coverage")
                encoded = json.dumps(payload, allow_nan=False)
                with Path(export).open("x", encoding="utf-8") as target:
                    target.write(encoded + "\n")
                result["distribution_file"] = str(export)
    return result


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def main(argv=None):
    parser = Parser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("--data", type=Path)
    parser.add_argument("--field", choices=FIELDS, default=FIELDS[0])
    parser.add_argument("--phase", help="Exact phase key. Required when multiple phases exist.")
    parser.add_argument("--zone", help="Exact wall name for targeted statistics or export.")
    parser.add_argument("--export-y-plus", type=Path, help="New JSON for the y-plus calculator.")
    parser.add_argument("--json", action="store_true", help="Pretty-print JSON.")
    try:
        args = parser.parse_args(argv)
        result = inspect_case(args.case, args.data, phase=args.phase, field=args.field,
                              zone=args.zone, export=args.export_y_plus)
        print(json.dumps(result, indent=2 if args.json else None, allow_nan=False))
        return 0
    except ImportError as exc:
        error = f"Offline reading needs h5py and numpy in this Python environment. {exc}"
    except (ValueError, OSError, TypeError, KeyError, AttributeError, IndexError,
            RuntimeError, OverflowError) as exc:
        error = str(exc)
    print(json.dumps({"status": "error", "error": error}, allow_nan=False))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
