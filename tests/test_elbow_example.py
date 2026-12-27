"""Opt-in end-to-end check against a local, hash-verified Ansys elbow snapshot."""
from hashlib import sha256
from importlib.util import find_spec
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = os.environ.get("FLUENT_ELBOW_EXAMPLE")


@unittest.skipUnless(SOURCE, "set FLUENT_ELBOW_EXAMPLE to the local elbow1 folder")
@unittest.skipUnless(find_spec("h5py") and find_spec("numpy"), "elbow inspection needs h5py and numpy")
class ElbowRegression(unittest.TestCase):
    def test_inspect_then_calculate(self):
        sample = json.loads((ROOT / "examples/offline/elbow1.json").read_text(encoding="utf-8"))
        folder = Path(SOURCE).resolve()
        expected = sample["expected"]
        for name, digest in sample["files_sha256"].items():
            self.assertEqual(sha256((folder / name).read_bytes()).hexdigest(), digest, name)
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "wall.json"

            def cli(script, *args):
                return json.loads(subprocess.check_output(
                    [sys.executable, "-B", str(ROOT / "scripts" / script), *map(str, args)],
                    cwd=tmp, timeout=60))

            result = cli("inspect_case.py", folder / "elbow1.cas.h5", "--data", folder / "elbow1.dat.h5",
                         "--zone", "wall", "--export-y-plus", out, "--json")
            for key in ("fluent_version", "dimension", "precision", "counts", "field", "stored_face_ranges", "convergence"):
                self.assertEqual(result[key], expected[key], key)
            zones = result["face_zones"]
            self.assertEqual({z["name"]: z["type"] for z in zones}, expected["types"])
            self.assertEqual(result["unverified_zones"], [])
            for zone in zones:
                stats = zone["y_plus"]
                if zone["type"] != "wall":
                    self.assertEqual(stats["status"], expected["nonwall_y_plus_status"])
                else:
                    self.assertEqual(stats["status"], "covered")
                    for key, value in expected["wall"].items():
                        self.assertAlmostEqual(stats[key], value, places=8)
            wall = cli("calculators", "y-plus", out)["result"]
            self.assertEqual(wall["face_count"], expected["wall"]["covered_faces"])
            self.assertEqual(wall["weighting"], "area")
            self.assertAlmostEqual(wall["mean"], expected["wall"]["area_weighted_mean"], places=8)


if __name__ == "__main__":
    unittest.main()
