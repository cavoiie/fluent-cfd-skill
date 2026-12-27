"""No Fluent installation or process is used by these controller tests."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Object
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from controlled_solve import run_controlled

# Minimal marker for a simulated successful write. No solver or HDF5 library required.
HDF5 = b"\x89HDF\r\n\x1a\n"


def leaf(value):
    return Object(get_state=lambda: value)


class PreparedSolver:
    def __init__(self):
        self.position = 100
        self.calls = []
        self.closed = False
        self.busy = False
        self.resilient = Object(last_outcome=None)
        self.calc = Object(
            iterating=lambda: self.busy, iterate=self.iterate, dual_time_iterate=self.transient,
            transient_controls=Object(type=leaf("Fixed"), time_step_size=leaf(.1)))
        self.settings = Object(
            file=Object(write_case_data=self.save),
            setup=Object(general=Object(solver=Object(time=leaf("steady")))),
            solution=Object(run_calculation=self.calc))

    def save(self, *, file_name):
        self.calls.append(("save", self.position))
        Path(file_name).write_bytes(HDF5 + b"case")
        Path(file_name.replace(".cas.h5", ".dat.h5")).write_bytes(HDF5 + b"data")

    def iterate(self, *, iter_count):
        self.calls.append(("steady", iter_count))
        self.position += iter_count

    def transient(self, *, time_step_count, max_iter_per_step):
        self.calls.append(("transient", time_step_count, max_iter_per_step))
        self.position += time_step_count

    def exit(self):
        self.closed = True


def observe(solver):
    return {
        "preflight_ok": True, "case_id": "test-duct", "position": solver.position,
        "stable": True, "bounded": True, "settings_verified": True,
        "fatal_solver_errors": 0, "unexplained_clipping_events": 0, "unexplained_warnings": 0,
        "residuals": {"continuity": .01}, "monitors": {"pressure": 12.0},
        "mass_imbalance_relative": .0001, "source": "test data",
        "all_inner_steps_passed": True, "flow_time_seconds": solver.position * .1,
    }


class TestController(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        (self.base / "input.cas.h5").write_bytes(b"original")
        self.solver = PreparedSolver()
        self.contract = json.loads((ROOT / "assets/case-contract.template.json").read_text(encoding="utf-8"))
        self.contract.pop("template", None)
        self.contract["case"].update(id="test-duct", input_path="input.cas.h5", output_directory="out")
        self.contract["physics"]["models"][0]["selection"] = "laminar"
        self.contract["run"] = dict(mode="steady", smoke_test={"iterations": 2},
                                    hard_stop={"maximum_iterations": 7, "maximum_wall_time_minutes": 1},
                                    checkpoints={"iteration_interval": 3})
        ac = self.contract["acceptance"]
        ac["residuals"]["per_equation"] = {"continuity": .0001}
        ac["monitors"] = [{"name": "pressure", "unit": "Pa", "window": 10,
                           "maximum_relative_range": .01, "maximum_relative_drift": .01}]

    def advance(self, callback=observe, **kw):
        return run_controlled(self.solver, self.contract, callback, base=self.base, **kw)

    def tearDown(self):
        self.assertFalse(self.solver.closed)
        self.assertEqual((self.base / "input.cas.h5").read_bytes(), b"original")

    def trans(self):
        self.solver.settings.setup.general.solver.time = leaf("unsteady-2nd-order")
        self.contract["physics"]["regimes"] = ["transient"]
        self.contract["run"] = dict(
            mode="transient", smoke_test={"time_steps": 1}, time_step_seconds=.1,
            max_iterations_per_step=8, checkpoints={"time_step_interval": 4},
            hard_stop={"maximum_time_steps": 10, "maximum_physical_time_seconds": .3,
                       "maximum_wall_time_minutes": 1})

    def test_smoke_then_capped_batches_never_infer_convergence(self):
        result = self.advance()
        self.assertEqual(result["status"], "BUDGET_REACHED", result)
        self.assertEqual(self.solver.calls, [
            ("save", 100), ("steady", 2), ("save", 102), ("steady", 3), ("save", 105),
            ("steady", 2), ("save", 107)])
        self.assertEqual(result["convergence"], "NOT_EVALUATED")
        self.assertEqual(result["confirmed_steps"], 7)
        self.assertEqual(len(result["checkpoints"]), 4)

    def test_transient_caps_duration_even_with_existing_flow_time(self):
        self.trans()
        result = self.advance()
        self.assertEqual(result["status"], "BUDGET_REACHED", result)
        self.assertEqual(self.solver.calls[1::2], [("transient", 1, 8), ("transient", 2, 8)])

    def test_preflight_and_failed_save_prevent_mutation(self):
        self.solver.busy = True
        self.assertEqual(self.advance()["status"], "PREFLIGHT_FAILED")
        self.solver.busy = False
        self.solver.settings.file.write_case_data = lambda **kwargs: None
        self.assertEqual(self.advance()["failed_stage"], "baseline")
        self.assertEqual(self.solver.calls, [])

    def test_bad_baseline_pair_blocks_first_iteration(self):
        for ext, bad in ((".cas.h5", b"unfinished"), (".dat.h5", HDF5), (".dat.h5", b"data")):
            with self.subTest(ext=ext, size=len(bad)):
                self.solver = PreparedSolver()

                def save(*, file_name):
                    self.solver.save(file_name=file_name)
                    Path(file_name.replace(".cas.h5", ext)).write_bytes(bad)

                self.solver.settings.file.write_case_data = save
                result = self.advance()
                self.assertEqual(result["failed_stage"], "baseline", result)
                self.assertEqual(result["checkpoints"], [])
                self.assertEqual(self.solver.calls, [("save", 100)])

    def test_bad_data_after_smoke_prevents_next_batch(self):
        def save(*, file_name):
            self.solver.save(file_name=file_name)
            if self.solver.position > 100:
                Path(file_name.replace(".cas.h5", ".dat.h5")).write_bytes(b"incomplete")

        self.solver.settings.file.write_case_data = save
        result = self.advance()
        self.assertEqual(result["failed_stage"], "checkpoint", result)
        self.assertEqual(result["confirmed_steps"], 2)
        self.assertEqual(len(result["checkpoints"]), 1)
        self.assertEqual(self.solver.calls, [("save", 100), ("steady", 2), ("save", 102)])

    def test_hdf5_user_block_allowed(self):
        def save(*, file_name):
            self.solver.save(file_name=file_name)
            Path(file_name).write_bytes(b"x" * 512 + HDF5 + b"case")

        self.solver.settings.file.write_case_data = save
        self.assertEqual(self.advance()["status"], "BUDGET_REACHED")

    def test_adaptive_time_step_refused(self):
        self.trans()
        self.solver.calc.transient_controls.type = leaf("Adaptive")
        self.assertEqual(self.advance()["status"], "PREFLIGHT_FAILED")
        self.assertEqual(self.solver.calls, [])

    def test_failed_or_stale_observation_never_continues(self):
        for field, bad in [("stable", False), ("monitors", {}), ("bounded", None),
                           ("mass_imbalance_relative", .4), ("unexplained_warnings", 1),
                           ("position", 100), ("residuals", {"continuity": float("nan")})]:
            with self.subTest(field=field):
                self.solver = PreparedSolver()
                result = self.advance(lambda s: {**observe(s), field: bad})
                self.assertEqual(result["failed_stage"], "observe", result)
                self.assertEqual(self.solver.calls, [("save", 100), ("steady", 2)])
                json.dumps(result, allow_nan=False)

    def test_observer_can_request_an_early_stop(self):
        result = self.advance(lambda s: {**observe(s), "stop_requested": s.position > 100})
        self.assertEqual(result["status"], "STOPPED")
        self.assertEqual(self.solver.calls[-1], ("save", 102))

    def test_no_first_step_if_stop_already_requested(self):
        result = self.advance(lambda s: {**observe(s), "stop_requested": True})
        self.assertEqual(result["status"], "PREFLIGHT_FAILED")
        self.assertEqual(self.solver.calls, [])

    def test_time_progress_must_match_requested_steps(self):
        self.trans()
        result = self.advance(lambda s: {**observe(s), "flow_time_seconds": 5.0})
        self.assertEqual(result["failed_stage"], "observe")
        self.assertTrue(result["state_uncertain"])

    def test_failed_advance_records_new_rollback_and_never_retries(self):
        def fail(**kwargs):
            self.solver.calls.append(("failed", kwargs))
            self.solver.resilient.last_outcome = Object(rolled_back=True)
            raise RuntimeError("solver failure")
        self.solver.calc.iterate = fail
        result = self.advance()
        self.assertTrue(result["rolled_back"])
        self.assertTrue(result["state_uncertain"])
        self.assertEqual(len(self.solver.calls), 2)

    def test_timeout_means_unknown_state_no_second_call(self):
        self.solver.resilient.last_outcome = Object(rolled_back=True)
        def timeout(**kwargs):
            self.solver.calls.append(("timeout", kwargs))
            raise TimeoutError("RPC expired")
        self.solver.calc.iterate = timeout
        result = self.advance()
        self.assertEqual(result["status"], "TIMEOUT")
        self.assertIsNone(result["rolled_back"])
        self.assertTrue(result["state_uncertain"])
        self.assertEqual(len(self.solver.calls), 2)

    def test_deadline_during_smoke_blocks_more_commands(self):
        result = self.advance(clock=lambda: 61 if self.solver.position > 100 else 0)
        self.assertEqual(result["status"], "TIMEOUT")
        self.assertTrue(result["state_uncertain"])
        self.assertEqual(self.solver.calls, [("save", 100), ("steady", 2)])


if __name__ == "__main__":
    unittest.main()
