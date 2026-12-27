"""Use local file fixtures and a solver double. No solver is launched."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from session_tools import (
    SessionReplacementError, capture_outcome, replace_attached_case,
    resilient_launch_options, rollback_status,
)


# Deliberately tiny signature fixtures. Structural checks belong to verify_checkpoint.
HEADER = b"\x89HDF\r\n\x1a\nfixture"


class SessionTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.case = self.root / "sample.cas.h5"
        self.data = self.root / "sample.dat.h5"
        self.case.write_bytes(HEADER)
        self.data.write_bytes(HEADER)
        self.events = []
        self.files = SimpleNamespace(
            write_case=self.write_case, write_case_data=self.write_pair,
            read_case=lambda **kw: self.events.append(("read_case", kw["file_name"])),
            read_case_data=lambda **kw: self.events.append(("read_pair", kw["file_name"])),
        )
        self.calc = SimpleNamespace(iterating=lambda: False)
        settings = SimpleNamespace(file=self.files, solution=SimpleNamespace(run_calculation=self.calc))
        self.solver = SimpleNamespace(settings=settings)

    def write_case(self, *, file_name):
        path = Path(file_name)
        self.assertFalse(path.exists())
        self.events.append(("checkpoint", file_name))
        path.write_bytes(HEADER)

    def write_pair(self, *, file_name):
        self.write_case(file_name=file_name)
        path = Path(file_name).with_name("resident.dat.h5")
        path.write_bytes(HEADER)
        self.events.append(("saved_data", str(path)))

    def verify_load(self, solver, path, with_data):
        self.assertIs(solver, self.solver)
        self.assertEqual(path, self.case.resolve())
        self.events.append(("readback", with_data))
        return True

    def replace(self, **changes):
        options = dict(authorized=True, current_state="case_data", with_data=False,
                       readback=self.verify_load)
        options.update(changes)
        return replace_attached_case(self.solver, self.case, self.root, **options)

    def test_resident_data_survives_case_only_load_and_names_are_unique(self):
        first = self.replace()
        self.assertEqual([e[0] for e in self.events],
                         ["checkpoint", "saved_data", "read_case", "readback"])
        second = self.replace()
        self.assertNotEqual(first["checkpoint"]["case"], second["checkpoint"]["case"])
        for path in first["checkpoint"].values():
            self.assertEqual(Path(path).read_bytes(), HEADER)
        self.assertEqual(self.case.read_bytes(), HEADER)

    def test_case_only_checkpoint_before_paired_load(self):
        result = self.replace(current_state="case", with_data=True)
        self.assertEqual(set(result["checkpoint"]), {"case"})
        self.assertEqual([e[0] for e in self.events], ["checkpoint", "read_pair", "readback"])
        self.assertEqual(self.events[-1], ("readback", True))

    def test_empty_requires_explicit_confirmation(self):
        for changes in ({"authorized": False}, {"authorized": 1}, {"current_state": None},
                        {"current_state": "unknown"}, {"with_data": 1}, {"readback": None}):
            with self.subTest(changes=changes), self.assertRaises((PermissionError, ValueError)):
                self.replace(**changes)
        self.assertEqual(self.events, [])
        result = self.replace(current_state="empty")
        self.assertEqual(result["checkpoint"], {})
        self.assertEqual([e[0] for e in self.events], ["read_case", "readback"])

    def test_busy_or_missing_pair_stops_before_save(self):
        self.calc.iterating = lambda: True
        with self.assertRaises(ValueError):
            self.replace()
        self.calc.iterating = lambda: False
        self.data.unlink()
        with self.assertRaises(OSError):
            self.replace(with_data=True)
        self.assertEqual(self.events, [])

    def test_unconfirmed_writes_do_not_replace_session(self):
        for writer in (self.write_case, lambda **kw: False,
                       lambda **kw: Path(kw["file_name"]).write_bytes(b"truncated")):
            with self.subTest(writer=writer):
                self.files.write_case_data = writer
                with self.assertRaises(SessionReplacementError) as caught:
                    self.replace()
                self.assertEqual(caught.exception.stage, "checkpoint")
                self.assertFalse(any(e[0].startswith("read") for e in self.events))

    def test_structural_verifier_can_veto_read(self):
        with self.assertRaises(SessionReplacementError) as caught:
            self.replace(verify_checkpoint=lambda files: False)
        self.assertEqual(caught.exception.stage, "checkpoint")
        self.assertEqual([e[0] for e in self.events], ["checkpoint", "saved_data"])

    def test_readback_failure_retains_paths(self):
        with self.assertRaises(SessionReplacementError) as caught:
            self.replace(readback=lambda *args: None)
        self.assertTrue(caught.exception.state_uncertain)
        self.assertEqual(caught.exception.stage, "readback")
        self.assertTrue(caught.exception.checkpoint["data"].is_file())
        self.assertEqual([e[0] for e in self.events].count("read_case"), 1)

    def test_no_automatic_retry_on_timeout(self):
        def timeout(**kw):
            self.events.append(("load_attempt", None))
            raise TimeoutError("unknown state")

        self.files.read_case = timeout
        with self.assertRaises(SessionReplacementError) as caught:
            self.replace()
        self.assertIsInstance(caught.exception.__cause__, TimeoutError)
        self.assertEqual(caught.exception.stage, "read")
        self.assertEqual(self.events.count(("load_attempt", None)), 1)

    def test_optional_launch_arguments(self):
        def launcher(*, resilient_mode=False):
            self.fail("No launch expected")

        options = dict(pyfluent_version="0.45.0", origin="pyfluent_launch",
                       mode="solver", transport="grpc")
        self.assertEqual(resilient_launch_options(launcher, **options), {})
        self.assertEqual(resilient_launch_options(launcher, **options, requested=True),
                         {"resilient_mode": True})
        for patch in ({"pyfluent_version": "0.37.2"}, {"pyfluent_version": "0.45.0rc1"},
                      {"origin": "attached"}, {"mode": "meshing"}, {"transport": "rest"}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                resilient_launch_options(launcher, **dict(options, **patch), requested=True)
        with self.assertRaises(ValueError):
            resilient_launch_options(lambda **kw: None, **options, requested=True)

    def test_rollback_requires_fresh_evidence(self):
        self.assertIsNone(rollback_status(self.solver, None))
        self.solver.resilient = SimpleNamespace(last_outcome=SimpleNamespace(rolled_back=True))
        previous = capture_outcome(self.solver)
        self.assertIsNone(rollback_status(self.solver, previous))
        for flag, expected in ((True, True), (False, False), (1, None), ("yes", None)):
            self.solver.resilient.last_outcome = SimpleNamespace(rolled_back=flag)
            self.assertIs(rollback_status(self.solver, previous), expected)


if __name__ == "__main__":
    unittest.main()
