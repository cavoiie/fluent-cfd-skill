"""Offline physical checks, CLI integration and invalid-data handling."""

import json
import math
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from calculators import dimensionless, inflation, time_step, turbulence, y_plus


class CalculatorTests(unittest.TestCase):
    def test_examples_run_as_cli(self):
        for example in (ROOT / "examples" / "calculators").glob("*.json"):
            with self.subTest(example=example):
                name = "y-plus" if example.stem == "wall-distribution" else example.stem
                cmd = [sys.executable, "-B", str(ROOT / "scripts" / "calculators"), name, str(example)]
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
                self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
                self.assertTrue(json.loads(proc.stdout)["ok"])

    def test_errors_are_json(self):
        for raw in ('{"velocity":NaN}', '{"velocity":2,"velocity":3}', '[]', '{}', '{'):
            with self.subTest(raw=raw):
                cmd = [sys.executable, "-B", str(ROOT / "scripts" / "calculators"), "dimensionless", "-"]
                proc = subprocess.run(cmd, input=raw, capture_output=True, text=True, timeout=10)
                self.assertEqual(proc.returncode, 2, proc.stderr)
                self.assertFalse(json.loads(proc.stdout)["ok"])

    def test_center_distance_is_half_prism_height(self):
        data = {"method": "wall_shear", "wall_shear": 10, "density": 1000,
                "dynamic_viscosity": {"value": 1, "unit": "cP"}, "target_y_plus": 1,
                "first_height": {"value": 0.04, "unit": "mm"}}
        result = y_plus.calculate(data)
        self.assertAlmostEqual(result["center_distance_m"], 1e-5)
        self.assertAlmostEqual(result["estimated_first_height_m"], 2e-5)
        self.assertAlmostEqual(result["estimated_current_y_plus"], 2)
        via_cf = y_plus.calculate({"method": "skin_friction", "velocity": 2,
                                    "skin_friction_coefficient": 0.005, "target_y_plus": 1,
                                    "kinematic_viscosity": 1e-6})
        self.assertAlmostEqual(via_cf["center_distance_m"], result["center_distance_m"])

    def test_blasius_requires_valid_pipe_reynolds(self):
        data = {"method": "smooth_pipe", "diameter": 0.01, "velocity": 1,
                "kinematic_viscosity": 1e-6, "target_y_plus": 1}
        self.assertAlmostEqual(y_plus.calculate(data)["darcy_friction_factor"], 0.03164)
        with self.assertRaises(ValueError):
            y_plus.calculate(dict(data, velocity=0.1))

    def test_area_coverage_and_resizing(self):
        data = {"method": "distribution", "zone_type": "wall", "zone": "side",
                "coverage_verified": True, "values": [0, 1, 4], "areas": [1, 6, 3],
                "target_range": [0.5, 2], "first_height": 9e-5, "target_y_plus": 1}
        result = y_plus.calculate(data)
        self.assertAlmostEqual(result["mean"], 1.8)
        self.assertAlmostEqual(result["estimated_first_height_m"], 5e-5)
        self.assertEqual(result["fractions"], {"below": 0.1, "within": 0.6, "above": 0.3})
        self.assertNotIn("estimated_first_height_m", y_plus.calculate(dict(data, values=[0, 0, 0])))
        for change in ({"zone_type": "inlet"}, {"coverage_verified": False}, {"areas": [1]},
                       {"areas": [1, -1, 1]}, {"target_range": [2, 1]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                y_plus.calculate(dict(data, **change))

    def test_turbulence_intensity_units_and_omega(self):
        data = {"velocity": 10, "intensity": 0.05, "length_scale": 0.007}
        result = turbulence.calculate(data)
        self.assertEqual(result, turbulence.calculate(dict(data, intensity={"value": 5, "unit": "%"})))
        self.assertAlmostEqual(result["k_m2_s2"], 0.375)
        self.assertAlmostEqual(result["epsilon_m2_s3"], 0.09 * 0.375 * result["omega_s_inv"])
        with self.assertRaises(ValueError):
            turbulence.calculate(dict(data, intensity=5))
        pipe = turbulence.calculate({"method": "developed_pipe", "velocity": 1,
                                     "hydraulic_diameter": 0.1, "kinematic_viscosity": 1e-5})
        self.assertAlmostEqual(pipe["length_scale_m"], 0.007)
        self.assertAlmostEqual(pipe["intensity_fraction"], 0.16 / math.sqrt(10))

    def test_time_resolution(self):
        data = {"angular_speed": {"value": 1800, "unit": "rpm"}, "blades": 10,
                "samples_per_passage": 30, "frequency": 20, "samples_per_period": 50,
                "max_rotation": {"value": 3, "unit": "deg"}}
        result = time_step.calculate(data)
        self.assertAlmostEqual(result["blade_passing_frequency_hz"], 300)
        self.assertAlmostEqual(result["constraints_s"]["rotation"], 1 / 3600)
        self.assertAlmostEqual(result["initial_step_s"], 1 / 9000)
        acoustic = time_step.calculate({"velocity": 10, "cell_size": 0.0035, "sound_speed": 340, "cfl": 1})
        self.assertAlmostEqual(acoustic["initial_step_s"], 1e-5)
        with self.assertRaises(ValueError):
            time_step.calculate(dict(data, interface_speed=4))

    def test_dimensionless_groups(self):
        data = {"velocity": 2, "length": 0.1, "kinematic_viscosity": 1e-6,
                "thermal_diffusivity": 2e-7, "density": 1000, "sound_speed": 1500,
                "surface_tension": 0.08, "gravity": 10, "expansion_coefficient": 2e-4,
                "temperature_difference": 10, "frequency": 4}
        result = dimensionless.calculate(data)
        for group, value in {"Re": 2e5, "Ma": 2 / 1500, "Pr": 5, "Gr": 2e7,
                             "Ra": 1e8, "Pe": 1e6, "We": 5000, "Fr": 2, "St": 0.2}.items():
            self.assertTrue(math.isclose(result[group], value), group)
        buoyant = {key: data[key] for key in ("length", "kinematic_viscosity", "thermal_diffusivity",
                                              "gravity", "expansion_coefficient", "temperature_difference")}
        self.assertTrue(math.isclose(dimensionless.calculate(buoyant)["Ra"], 1e8))
        with self.assertRaises(ValueError):
            dimensionless.calculate(dict(data, dynamic_viscosity=0.01))

    def test_inflation_forward_and_inverses(self):
        for r in (1, 1.00000001, 1.2, 2):
            total = sum(1e-5 * r**i for i in range(20))
            data = {"first_height": 1e-5, "layers": 20, "growth_rate": r, "total_height": total}
            for missing in data:
                with self.subTest(r=r, missing=missing):
                    result = inflation.calculate({k: v for k, v in data.items() if k != missing})
                    self.assertEqual(result["layers"], 20)
                    self.assertAlmostEqual(result["growth_rate"], r)
                    self.assertTrue(math.isclose(result["total_height_m"], total))
        rounded = inflation.calculate({"first_height": 0.001, "total_height": 0.0031, "growth_rate": 1})
        self.assertEqual(rounded["layers"], 4)
        self.assertEqual(rounded["total_height_m"], 0.004)

    def test_invalid_physical_inputs(self):
        for patch in ({"first_height": {"value": 1, "unit": "Pa"}}, {"layers": True},
                      {"growth_rate": 0.9}, {"first_height": 0}, {"layers": 2.4}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                inflation.calculate(dict({"first_height": 1, "growth_rate": 1.1, "layers": 10}, **patch))


if __name__ == "__main__":
    unittest.main()
