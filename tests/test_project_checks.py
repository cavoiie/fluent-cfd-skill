"""Engineering thresholds are distinct from solver state or tool success."""
import json
from copy import deepcopy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from analysis.grid import grid
from analysis.convergence import convergence
from calculators.y_plus import calculate


class LimitTests(unittest.TestCase):
    def setUp(self):
        self.q = {"comparable": True, "all_converged": True, "quantity": "dp", "unit": "Pa",
                  "rows": [{"h": h, "dp": v} for h, v in [(1, 201), (2, 204), (4, 216)]],
                  "max_fine_pair_change": .02, "max_gci_fraction": .005}
        self.y = {"method": "friction_velocity", "friction_velocity": .1,
                  "target_y_plus": 2, "kinematic_viscosity": .000001}

    def test_pair_change_inclusive_decimal_limits(self):
        del self.q["max_gci_fraction"]
        self.q["max_fine_pair_change"] = .01
        for value, expected in [(1.009999999999, True), (1.01, True), (1.010000000001, False)]:
            with self.subTest(value=value):
                self.q["rows"] = [{"h": 2, "dp": value}, {"h": 1, "dp": 1}]
                result = grid(self.q)
                checks = result["declared_checks"]
                self.assertEqual(checks["status"], "PASS" if expected else "FAIL")
                self.assertIs(checks["criteria"]["fine_pair_relative_change"]["passed"], expected)
                self.assertIsNone(result["within_limit"])
                if value == 1.01:
                    self.assertEqual(result["fine_pair_relative_change"], .01)

    def test_grid_both_exact_limits_and_tiny_violations(self):
        from math import nextafter
        self.q["rows"] = [{"h": h, "dp": dp} for h, dp in [(1, 1), (2, 1.03), (4, 1.15)]]
        for key, limit, name in [("max_fine_pair_change", .03, "fine_pair_relative_change"),
                                 ("max_gci_fraction", .0125, "gci_fine_fraction")]:
            for v, ok in [(nextafter(limit, 0), False), (limit, True), (nextafter(limit, 1), True)]:
                with self.subTest(key=key, limit=v):
                    self.q.update(max_fine_pair_change=.03, max_gci_fraction=.0125)
                    self.q[key] = v
                    g = grid(self.q)
                    self.assertEqual(g[name], limit)
                    self.assertIs(g["declared_checks"]["criteria"][name]["passed"], ok)
                    self.assertEqual(g["declared_checks"]["status"], "PASS" if ok else "FAIL")
                    self.assertIs(g["within_limit"], ok if key == "max_gci_fraction" else True)

    def test_grid_limit_unequal_ratios_and_negative_quantity(self):
        # dp = -(0.99 + 0.01*h**2). Reverse input order to test sorting.
        self.q.update(max_fine_pair_change=.03, max_gci_fraction=.0125)
        for cells in (False, True):
            with self.subTest(cells=cells):
                self.q["dimensions"] = 2.0
                self.q["rows"] = [{**({"cells": int(360000 / h**2)} if cells else {"h": h}), "dp": -q}
                                  for h, q in [(3, 1.08), (2, 1.03), (1, 1)]]
                g = grid(self.q)
                self.assertEqual(g["gci_fine_fraction"], .0125)
                self.assertEqual(g["declared_checks"]["status"], "PASS")
                self.assertTrue(g["within_limit"])
                self.assertAlmostEqual(g["richardson"], -.99)

    def test_decimal_ratio_just_at_minimum(self):
        self.q.update(max_fine_pair_change=.03, max_gci_fraction=.02)
        self.q["rows"] = [{"h": h, "dp": dp} for h, dp in [(1, 1), (1.1, 1.0021), (1.21, 1.004641)]]
        result = grid(self.q)
        self.assertEqual(result["status"], "GRID_ESTIMATE")
        self.assertEqual(result["declared_checks"]["status"], "PASS")
        self.assertAlmostEqual(result["apparent_order"], 2)
        self.q["rows"][2]["h"] = 1.209999999999
        self.assertEqual(grid(self.q)["status"], "SENSITIVITY_ONLY")

    def test_refinement_criteria_are_independent(self):
        g = grid(self.q)
        c = g["declared_checks"]
        self.assertEqual(c["status"], "FAIL")
        self.assertEqual(c["failed_criteria"], ["gci_fine_fraction"])
        self.assertTrue(c["criteria"]["fine_pair_relative_change"]["passed"])
        self.assertFalse(g["within_limit"])
        self.q.update(max_gci_fraction=.008)
        self.assertEqual(grid(self.q)["declared_checks"]["status"], "PASS")
        self.q.update(max_fine_pair_change=.01)
        g = grid(self.q)
        self.assertTrue(g["within_limit"])
        self.assertEqual(g["declared_checks"]["failed_criteria"], ["fine_pair_relative_change"])

    def test_two_levels_can_only_settle_a_change_limit(self):
        self.q["rows"].pop()
        c = grid(self.q)["declared_checks"]
        self.assertEqual(c["status"], "NOT_EVALUATED")
        self.assertEqual(c["unevaluated_criteria"], ["gci_fine_fraction"])
        self.assertTrue(c["criteria"]["fine_pair_relative_change"]["passed"])
        self.q.update(max_fine_pair_change=.002)
        c = grid(self.q)["declared_checks"]
        self.assertEqual(c["status"], "FAIL")
        self.assertEqual(c["unevaluated_criteria"], ["gci_fine_fraction"])
        self.assertEqual(c["failed_criteria"], ["fine_pair_relative_change"])

    def test_unmatched_grid_settings(self):
        self.q.update(comparable=False)
        g = grid(self.q)
        self.assertEqual(g["status"], "NOT_EVALUATED")
        self.assertEqual(len(g["declared_checks"]["unevaluated_criteria"]), 2)

    def test_grid_defaults_and_bad_thresholds(self):
        del self.q["max_fine_pair_change"], self.q["max_gci_fraction"]
        self.assertNotIn("declared_checks", grid(self.q))
        for x in [-.1, True, "inf", "NaN"]:
            with self.subTest(x=x), self.assertRaises(ValueError):
                grid({**self.q, "max_fine_pair_change": x})

    def test_oscillatory_grid_cannot_pass_two_limits(self):
        self.q["rows"][-1]["dp"] = 203
        g = grid(self.q)
        self.assertIsNone(g["within_limit"])
        self.assertEqual(g["declared_checks"]["status"], "NOT_EVALUATED")
        self.assertNotIn("gci_fine_fraction", g)

    def test_noncentral_wall_and_inverse_use_identical_geometry(self):
        v = calculate({**self.y, "center_fraction": .4, "first_height": {"value": 50, "unit": "um"}})
        self.assertAlmostEqual(v["center_distance_m"], .00002)
        self.assertAlmostEqual(v["estimated_first_height_m"], .00005)
        self.assertAlmostEqual(v["estimated_current_y_plus"], 2)
        self.assertAlmostEqual(calculate(self.y)["estimated_first_height_m"], .00004)

    def test_invalid_center_geometry(self):
        for fraction in (0, -1, 1, 2, "0.5", True, float("nan")):
            with self.subTest(fraction=fraction), self.assertRaises(ValueError):
                calculate({**self.y, "center_fraction": fraction})

    def sample(self):
        return json.loads((ROOT / "examples/analysis/partial-history.json").read_text(encoding="utf8"))

    def test_partial_worked_example(self):
        result = convergence(self.sample(), partial=True)
        self.assertEqual(result["status"], "CRITERIA_FAILED")
        self.assertEqual(result["conservation"]["mass"]["first_observed_failure_index"], 91)
        self.assertEqual(result["warnings"]["unexplained_warnings"]["first_observed_failure_index"], 93)
        self.assertEqual(result["unevaluated_criteria"], ["monitors.dp"])
        windows = result["monitors"]["dp"]["windows"]
        self.assertEqual(len(windows), 2)
        for w, span, drift in zip(windows, (.2, .1), (.12, .06)):
            self.assertAlmostEqual(w["range"], span)
            self.assertAlmostEqual(w["drift"], drift)

    def test_inclusive_absolute_threshold_and_tiny_real_excess(self):
        data = self.sample()
        data["consecutive_checks"] = 2
        data["monitors"][0].update(maximum_absolute_range=.2, maximum_absolute_drift=.12)
        r = convergence(data)
        self.assertTrue(r["monitors"]["dp"]["passed"])
        data["rows"][2]["dp"] = 102.20000000000002
        self.assertFalse(convergence(data)["monitors"]["dp"]["passed"])

    def test_relative_window_equality(self):
        data = self.sample()
        data["consecutive_checks"] = 2
        data["monitors"][0] = dict(name="dp", unit="Pa", window=4,
                                    maximum_relative_range=.002, maximum_relative_drift=.0012,
                                    reference_scale=100)
        self.assertTrue(convergence(data)["monitors"]["dp"]["passed"])
        data["monitors"][0]["maximum_relative_range"] = .00199999999999999
        self.assertFalse(convergence(data)["monitors"]["dp"]["passed"])

    def test_balance_exact_limit_and_above(self):
        data = deepcopy(self.sample())
        data["consecutive_checks"] = 2
        data["conservation"][0]["source"] = 0
        for row in data["rows"]:
            row.update(mass_out=.998, mass_in=1)
        self.assertTrue(convergence(data)["conservation"]["mass"]["passed"])
        data["rows"][-1]["mass_out"] = .9979999999999999
        self.assertFalse(convergence(data)["conservation"]["mass"]["passed"])


if __name__ == "__main__":
    unittest.main()
