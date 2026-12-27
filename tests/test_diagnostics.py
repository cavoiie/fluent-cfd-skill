"""Regression tests for independent evidence and the difference between history and acceptance."""
from copy import deepcopy
import csv
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from analysis.convergence import convergence
from analysis.common import MissingEvidence


class DiagnosisTests(unittest.TestCase):
    def setUp(self):
        self.table = ROOT / "examples" / "analysis"
        self.config = json.loads((self.table / "convergence.json").read_text(encoding="utf8"))
        with (self.table / self.config.pop("csv")).open(encoding="utf8", newline="") as table:
            self.rows = list(csv.DictReader(table))
        self.config["rows"] = self.rows

    def evaluate(self):
        return convergence(self.config, partial=True)

    def cli(self, input_data):
        p = subprocess.run([sys.executable, "-B", "-X", "utf8", str(ROOT / "scripts/analysis"),
                            "convergence", "-"], input=json.dumps(input_data).encode("utf8"),
                           capture_output=True, timeout=10)
        return p.returncode, json.loads(p.stdout)

    def test_short_history_keeps_independent_failure_and_warning(self):
        self.rows.pop()
        self.rows[1]["outlet"] = 1.03
        self.rows[4]["outlet"] = 1.04
        self.rows[-1]["outlet"] = 1.05
        self.config["warnings"]["unexplained_warnings"] = 2
        with self.assertRaises(MissingEvidence):
            convergence(self.config)
        code, result = self.cli(self.config)
        self.assertEqual(code, 0)
        self.assertEqual(result["status"], "CRITERIA_FAILED")
        self.assertEqual(result["failed_criteria"], ["conservation.mass", "warnings.unexplained_warnings"])
        self.assertEqual(result["unevaluated_criteria"], ["monitors.dp"])
        monitor = result["monitors"]["dp"]
        self.assertEqual(monitor["missing_samples"], 1)
        self.assertEqual([w["indices"] for w in monitor["windows"]], [[11, 15], [12, 16]])
        self.assertIsNone(monitor["passed"])
        mass = result["conservation"]["mass"]
        self.assertEqual(mass["first_observed_failure_index"], 12)
        self.assertEqual((mass["worst"]["row"], mass["worst"]["index"]), (5, 16))
        self.assertIsNone(result["warnings"]["unexplained_warnings"]["first_observed_failure_index"])

    def test_complete_windows_only_and_real_indices(self):
        self.config["sample_interval"] = 5
        for i, row in enumerate(self.rows):
            row["iteration"] = i * 5
            row["dp"] = 10 + 0.05 * i
        self.config["monitors"][0] = dict(name="dp", unit="Pa", window=4,
                                            maximum_absolute_range=0.16, maximum_absolute_drift=0.11)
        m = self.evaluate()["monitors"]["dp"]
        self.assertEqual(m["first_observed_failure_index"], 15)
        self.assertEqual(m["windows"][0]["indices"], [5, 20])
        self.assertEqual(m["windows"][-1]["indices"], [15, 30])
        self.assertEqual(m["failed_windows"], 3)
        for w in m["windows"]:
            self.assertAlmostEqual(w["range"], .15)
            self.assertAlmostEqual(w["drift"], .15)
            self.assertEqual(w["exceeded"], ["maximum_absolute_drift"])

    def test_early_issues_recovered_before_final_checks(self):
        self.config["monitors"][0]["window"] = 3
        self.rows[0].update(outlet=1.2, dp=100)
        result = self.evaluate()
        self.assertEqual(result["status"], "NUMERICALLY_CONVERGED")
        self.assertEqual(result["conservation"]["mass"]["first_observed_failure_index"], 11)
        self.assertEqual(result["monitors"]["dp"]["first_observed_failure_index"], 13)
        self.assertEqual(result["residuals"]["x_velocity"]["first_observed_failure_index"], 11)
        self.assertFalse(result["failed_criteria"])
        self.assertFalse(result["unevaluated_criteria"])

    def test_missing_data_without_any_violation(self):
        self.rows.pop(0)
        r = self.evaluate()
        self.assertEqual(r["status"], "NOT_EVALUATED")
        self.assertEqual(r["failed_criteria"], [])
        self.assertEqual(r["unevaluated_criteria"], ["monitors.dp"])
        self.assertEqual(r["monitors"]["dp"]["required_samples"], 7)
        self.assertEqual(r["monitors"]["dp"]["available_windows"], 2)
        self.assertEqual(r["monitors"]["dp"]["status"], "NOT_EVALUATED")

    def test_gapped_column_does_not_shift_or_impute(self):
        self.rows[-1]["dp"] = None
        self.rows[0]["dp"] = 105
        r = self.evaluate()
        m = r["monitors"]["dp"]
        self.assertIn("monitors.dp", r["failed_criteria"])
        self.assertIn("monitors.dp", r["unevaluated_criteria"])
        self.assertEqual([w["status"] for w in m["windows"]], ["FAIL", "PASS", "NOT_EVALUATED"])
        self.assertEqual(m["first_observed_failure_index"], 15)

    def test_missing_groups_and_one_known_fatal_count(self):
        self.config.pop("residuals")
        self.config.pop("boundedness")
        self.config["warnings"] = {"fatal_errors": 1}
        self.config["warning_first_indices"] = {"fatal_errors": 12}
        r = self.evaluate()
        self.assertEqual(r["status"], "CRITERIA_FAILED")
        self.assertCountEqual(r["unevaluated_criteria"], ["residuals", "boundedness", "warnings.unexplained_warnings"])
        self.assertEqual(r["warnings"]["fatal_errors"]["first_observed_failure_index"], 12)
        self.assertFalse(r["warnings"]["fatal_errors"]["passed"])

    def test_invalid_warning_position_is_never_silently_accepted(self):
        for idx in (10, 18, True, "11", -1):
            with self.subTest(idx=idx), self.assertRaises(ValueError):
                self.config["warnings"]["fatal_errors"] = 1
                self.config["warning_first_indices"] = {"fatal_errors": idx}
                self.evaluate()
        self.config["warnings"]["fatal_errors"] = 0
        self.config["warning_first_indices"] = {"fatal_errors": 11}
        with self.assertRaises(ValueError):
            self.evaluate()
        self.config["warning_first_indices"] = {"unknown": 14}
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_valid_warning_cannot_be_dated_from_count(self):
        self.config["warnings"]["unexplained_warnings"] = 1
        r = self.evaluate()
        self.assertIsNone(r["warnings"]["unexplained_warnings"]["first_observed_failure_index"])
        self.config["warning_first_indices"] = {"unexplained_warnings": 15}
        self.assertEqual(self.evaluate()["warnings"]["unexplained_warnings"]["first_observed_failure_index"], 15)

    def test_too_few_rows_can_still_show_blockers(self):
        self.config["rows"] = self.rows[-2:]
        self.rows[-1].update(continuity=0.001, T_max_K=407, outlet=1.1)
        r = self.evaluate()
        self.assertEqual(r["status"], "CRITERIA_FAILED")
        self.assertCountEqual(r["failed_criteria"], ["residuals.continuity", "conservation.mass", "boundedness.T_max_K"])
        self.assertIsNone(r["monitors"]["dp"]["passed"])
        self.assertEqual(r["monitors"]["dp"]["windows"], [])
        self.assertIn("conservation.mass", r["unevaluated_criteria"])

    def test_gap_and_independent_failure_in_same_criterion(self):
        self.rows[-2].update(continuity="", outlet="", T_max_K=None)
        self.rows[-1].update(continuity=0.002, outlet=1.1, T_max_K=402)
        r = self.evaluate()
        for item in ("residuals.continuity", "conservation.mass", "boundedness.T_max_K"):
            self.assertIn(item, r["failed_criteria"])
            self.assertIn(item, r["unevaluated_criteria"])

    def test_relative_near_zero_does_not_hide_absolute_or_independent_failure(self):
        for row in self.rows:
            row["dp"] = 0
        self.rows[0]["dp"], self.rows[1]["dp"] = -1, 1
        self.config["monitors"][0]["maximum_absolute_range"] = .5
        self.rows[-1]["T_max_K"] = 402
        r = self.evaluate()
        self.assertCountEqual(r["failed_criteria"], ["monitors.dp", "boundedness.T_max_K"])
        self.assertIn("monitors.dp", r["unevaluated_criteria"])
        self.assertEqual(r["monitors"]["dp"]["windows"][0]["exceeded"], ["maximum_absolute_range"])

    def test_parallel_monitors(self):
        extra = deepcopy(self.config["monitors"][0])
        extra.update(name="lift", window=8)
        self.config["monitors"].append(extra)
        for row in self.rows:
            row["lift"] = 20
        self.rows[0]["dp"] = 90
        result = self.evaluate()
        self.assertEqual(result["failed_criteria"], ["monitors.dp"])
        self.assertEqual(result["unevaluated_criteria"], ["monitors.lift"])
        self.assertEqual(result["monitors"]["lift"]["missing_samples"], 3)

    def test_invalid_structure_is_not_a_partial_result(self):
        self.config["warnings"]["unexplained_warnings"] = 1
        self.rows.pop()
        for key, v in [("iteration", 90), ("dp", "nan"), ("continuity", -1), ("outlet", -1)]:
            patch = deepcopy(self.config)
            patch["rows"][-1][key] = v
            with self.subTest(key=key):
                code, r = self.cli(patch)
                self.assertEqual((code, r["status"]), (2, "INVALID_INPUT"))

    def test_inner_convergence_is_local(self):
        self.config.update(mode="transient_inner", step_column="step")
        for row in self.rows:
            row["step"] = 8
        r = self.evaluate()
        self.assertEqual((r["status"], r["step"]), ("INNER_STEP_PASSED", 8))
        self.rows[1]["step"] = 9
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_missing_drift_limit_cannot_suppress_range_failure(self):
        del self.config["monitors"][0]["maximum_relative_drift"]
        self.rows[0]["dp"] = 100
        r = self.evaluate()
        self.assertIn("monitors.dp", r["failed_criteria"])
        self.assertIn("monitors.dp", r["unevaluated_criteria"])

    def test_no_observations_does_not_establish_failure_or_success(self):
        self.config["rows"] = []
        code, r = self.cli(self.config)
        self.assertEqual((code, r["status"]), (0, "NOT_EVALUATED"))


if __name__ == "__main__":
    unittest.main()
