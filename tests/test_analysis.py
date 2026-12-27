"""Reference values, negative evidence and the actual CLI boundary."""
import csv
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "examples" / "analysis"
sys.path.insert(0, str(ROOT / "scripts"))
from analysis.common import MissingEvidence
from analysis.convergence import convergence
from analysis.grid import grid


def example(stem):
    return json.loads((SAMPLES / f"{stem}.json").read_text(encoding="utf-8"))


class ConvergenceTests(unittest.TestCase):
    def setUp(self):
        self.case = example("convergence")
        with (SAMPLES / self.case.pop("csv")).open(newline="", encoding="utf-8") as stream:
            self.rows = list(csv.DictReader(stream))
        self.case["rows"] = self.rows

    def test_full_history_vs_trailing_checks(self):
        self.assertEqual(convergence(self.case)["status"], "NUMERICALLY_CONVERGED")
        self.rows[-3]["continuity"] = 0.001
        self.rows[0]["T_max_K"] = 410
        self.case["warnings"]["unexplained_warnings"] = 1
        result = convergence(self.case)
        self.assertEqual(result["status"], "CRITERIA_FAILED")
        self.assertCountEqual(result["failed_criteria"],
                              ["residuals.continuity", "boundedness.T_max_K", "warnings.unexplained_warnings"])

    def test_trend_fails_even_with_small_range(self):
        for i, row in enumerate(self.rows):
            row["dp"] = 80 + i * 0.12
        monitor = convergence(self.case)["monitors"]["dp"]
        self.assertEqual(monitor["failed_windows"], 3)
        self.assertLess(monitor["worst"]["maximum_relative_range"], 0.01)
        self.assertGreater(monitor["worst"]["maximum_relative_drift"], 0.005)

    def test_spike_only_in_first_window(self):
        self.rows[0]["dp"] = 90
        self.assertEqual(convergence(self.case)["monitors"]["dp"]["failed_windows"], 1)

    def test_zero_monitor_needs_absolute_criteria_or_external_reference(self):
        for row in self.rows:
            row["dp"] = 0
        with self.assertRaises(MissingEvidence):
            convergence(self.case)
        self.case["monitors"][0]["reference_scale"] = 100
        self.assertEqual(convergence(self.case)["status"], "NUMERICALLY_CONVERGED")

    def test_transient_accumulation_and_source(self):
        self.case.update(mode="transient_inner", step_column="step")
        for row in self.rows:
            row.update(step=2, storage=0.03, outlet=0.99)
        self.assertEqual(convergence(self.case)["status"], "INNER_STEP_PASSED")
        self.rows[-1]["storage"] = 0
        self.assertIn("conservation.mass", convergence(self.case)["failed_criteria"])
        self.rows[-1]["step"] = 3
        with self.assertRaises(ValueError):
            convergence(self.case)

    def test_missing_and_invalid_evidence(self):
        for key in ("monitors", "residuals", "boundedness", "warnings", "conservation"):
            with self.subTest(key=key), self.assertRaises(MissingEvidence):
                convergence({**self.case, key: None})
        with self.assertRaises(MissingEvidence):
            convergence({**self.case, "rows": self.rows[:-1]})
        with self.assertRaises(ValueError):
            convergence({**self.case, "rows": self.rows + self.rows})
        self.rows[-1]["continuity"] = "nan"
        with self.assertRaises(ValueError):
            convergence(self.case)


class GridTests(unittest.TestCase):
    def test_nasa_pressure_recovery(self):
        estimate = grid(example("grid"))
        self.assertAlmostEqual(estimate["apparent_order"], 1.78617, places=5)
        self.assertAlmostEqual(estimate["richardson"], 0.97130, places=5)
        self.assertAlmostEqual(100 * estimate["gci_fine_fraction"], 0.103083, places=6)
        self.assertAlmostEqual(100 * estimate["gci_medium_fraction"], 0.356249, places=6)
        self.assertTrue(estimate["within_limit"])

    def test_unequal_grid_ratios_and_decreasing_objective(self):
        for factor in (-0.2, 0.2):
            rows = [{"h": h, "q": 30 + factor * h ** 1.6} for h in [4, 1, 2.5]]
            result = grid({**example("grid"), "quantity": "q", "rows": rows})
            self.assertAlmostEqual(result["apparent_order"], 1.6)
            self.assertAlmostEqual(result["richardson"], 30)
            self.assertAlmostEqual(result["gci_fine_absolute"], 0.25)
            self.assertFalse(result["within_limit"])

    def test_cells_same_domain(self):
        rows = [{"cells": n, "q": 100 + 1/n} for n in (100, 400, 1600)]
        result = grid({**example("grid"), "dimensions": 2, "rows": rows, "quantity": "q"})
        self.assertAlmostEqual(result["apparent_order"], 2.0)
        self.assertAlmostEqual(result["richardson"], 100)

    def test_no_relative_gci_for_degenerate_cases(self):
        for values in ([10, 11], [10, 12, 11], [10, 10, 10], [10, 12, 13],
                       [1e-16, 1, 5], [0.01, 0.04, 0.16]):
            rows = [{"h": 2**i, "q": value} for i, value in enumerate(values)]
            result = grid({**example("grid"), "quantity": "q", "rows": rows})
            with self.subTest(values=values):
                self.assertEqual(result["status"], "SENSITIVITY_ONLY")
                self.assertIsNone(result["within_limit"])
                self.assertNotIn("gci_fine_fraction", result)

    def test_insufficient_and_duplicate_grids(self):
        self.assertEqual(grid({**example("grid"), "all_converged": False})["status"], "NOT_EVALUATED")
        cfg = example("grid")
        cfg["rows"][0]["h"] = 2
        with self.assertRaises(ValueError):
            grid(cfg)


class CommandTests(unittest.TestCase):
    @staticmethod
    def run_cli(path):
        p = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "analysis"),
                            "convergence", str(path)], capture_output=True, text=True, timeout=10)
        return p.returncode, json.loads(p.stdout)["status"]

    def test_csv_relative_to_input_and_strict_json(self):
        self.assertEqual(self.run_cli(SAMPLES / "convergence.json"), (0, "NUMERICALLY_CONVERGED"))
        with TemporaryDirectory() as work:
            path = Path(work) / "bad.json"
            for invalid in ['{"mode":"steady","mode":"steady"}', '{"x":NaN}', '[]', '{']:
                path.write_text(invalid, encoding="utf-8")
                self.assertEqual(self.run_cli(path), (2, "INVALID_INPUT"))
            path.write_text('{"mode":"steady","rows":[]}', encoding="utf-8")
            self.assertEqual(self.run_cli(path), (0, "NOT_EVALUATED"))


if __name__ == "__main__":
    unittest.main()
