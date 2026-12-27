"""Regression tests for Fluent HDF5 topology and masked face fields."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

try:
    import h5py
except ImportError:
    h5py = None

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from inspect_case import inspect_case, main


def chunk(file, path, lo, data):
    ds = file.create_dataset(path, data=data)
    ds.attrs["minId"] = [lo]
    ds.attrs["maxId"] = [lo + len(data) - 1]
    return ds


@unittest.skipUnless(h5py, "offline reader needs h5py")
class TestInspection(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.case = Path(tmp.name) / "duct.cas.h5"
        self.data = self.case.with_name("duct-001.dat.h5")
        self.out = self.case.with_name("distribution.json")
        self.wall = "results/1/phase-1/faces/SV_WALL_YPLUS"
        with h5py.File(self.case, "w") as f:
            f["settings/Version"] = [b"24.1"]
            f["settings/Thread Variables"] = [b'(39 (8 velocity-inlet inlet 1)()) (39 (9 wall side 1)())']
            mesh = f.create_group("meshes/1")
            mesh.attrs.update(cellCount=2, faceCount=3, nodeCount=5, dimension=3)
            zones = mesh.create_group("faces/zoneTopology")
            zones["name"] = [b"inlet;side"]
            zones["id"] = [8, 9]
            zones["zoneType"] = [10, 3]
            zones["minId"] = [1, 2]
            zones["maxId"] = [1, 3]
            # Faces 2 and 3 have distinct areas of 0.5 and 1.0.
            chunk(mesh, "nodes/coords/1", 1, [[0, 0, 0], [1, 0, 0], [0, 1, 0],
                                             [0, 0, 2], [1, 1, 0]])
            geom = mesh.create_group("faces/nodes/1")
            geom.attrs.update(minId=1, maxId=3)
            geom["nnodes"] = [3, 3, 3]
            geom["nodes"] = [2, 5, 3, 1, 2, 3, 1, 2, 4]
        with h5py.File(self.data, "w") as f:
            f["settings/Case File"] = [b"duct.cas.h5"]
            f["settings/Version"] = [b"24.1"]
            chunk(f, "results/1/phase-1/cells/SV_P/1", 1, [2, 3])
            chunk(f, self.wall + "/2", 2, [0.0])
            chunk(f, self.wall + "/1", 3, [12.0])

    def test_distinguish_stored_zero_from_missing_and_export_by_face_order(self):
        result = inspect_case(self.case, self.data, zone="side", export=self.out)
        inlet, wall = result["face_zones"]
        self.assertEqual(inlet["type"], "velocity-inlet")
        self.assertEqual(inlet["y_plus"], {"status": "not_applicable"})
        self.assertEqual(wall["y_plus"]["area_weighted_mean"], 8.0)
        distribution = json.loads(self.out.read_text())
        self.assertEqual(distribution["values"], [0.0, 12.0])
        self.assertEqual(distribution["areas"], [0.5, 1.0])
        self.assertTrue(distribution["coverage_verified"])
        with self.assertRaises(FileExistsError):
            inspect_case(self.case, self.data, zone="side", export=self.out)
        self.assertEqual(result["convergence"], "NOT_EVALUATED")

    def test_unknown_or_conflicting_type_and_nonwall_cannot_export(self):
        with h5py.File(self.case, "a") as f:
            f["meshes/1/faces/zoneTopology/zoneType"][1] = 5
        self.assertEqual(inspect_case(self.case)["unverified_zones"], ["side"])
        for zone in ["side", "inlet"]:
            with self.assertRaises(ValueError):
                inspect_case(self.case, self.data, zone=zone, export=self.out)
        self.assertFalse(self.out.exists())

    def test_partial_and_missing_have_no_numeric_result(self):
        for key, expected in [("1", "partial"), ("2", "missing")]:
            with h5py.File(self.data, "a") as f:
                del f[self.wall + "/" + key]
            stats = inspect_case(self.case, self.data)["face_zones"][1]["y_plus"]
            self.assertEqual(stats["status"], expected)
            self.assertNotIn("minimum", stats)
            with self.assertRaises(ValueError):
                inspect_case(self.case, self.data, zone="side", export=self.out)

    def test_invalid_yplus_and_overlapping_ids(self):
        with h5py.File(self.data, "a") as f:
            f[self.wall + "/1"][0] = float("nan")
        self.assertEqual(inspect_case(self.case, self.data)["face_zones"][1]["y_plus"]["status"],
                         "invalid")
        with h5py.File(self.data, "a") as f:
            chunk(f, self.wall + "/3", 3, [1.0])
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            inspect_case(self.case, self.data)

    def test_mismatched_case_header_rejected_as_json(self):
        with h5py.File(self.data, "a") as f:
            f["settings/Case File"][0] = b"wrong.cas.h5"
        out = StringIO()
        with redirect_stdout(out):
            code = main([str(self.case), "--data", str(self.data), "--json"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out.getvalue())["status"], "error")

    def test_wrong_mesh_size_rejected_even_if_names_match(self):
        with h5py.File(self.case, "a") as f:
            f["meshes/1"].attrs["cellCount"] = 3
        with self.assertRaisesRegex(ValueError, "cell-field"):
            inspect_case(self.case, self.data)

    def test_require_explicit_multiphase_selection(self):
        with h5py.File(self.data, "a") as f:
            f.create_group("results/1/phase-2")
        with self.assertRaisesRegex(ValueError, "--phase"):
            inspect_case(self.case, self.data)
        result = inspect_case(self.case, self.data, phase="phase-1")
        self.assertEqual(result["pairing"]["phase"], "phase-1")

    def test_no_invented_areas_when_connectivity_missing(self):
        with h5py.File(self.case, "a") as f:
            del f["meshes/1/faces/nodes"]
        result = inspect_case(self.case, self.data, zone="side", export=self.out)
        self.assertIn("area_unavailable", result["face_zones"][1]["y_plus"])
        self.assertNotIn("areas", json.loads(self.out.read_text()))


if __name__ == "__main__":
    unittest.main()
