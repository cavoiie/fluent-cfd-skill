"""Study lifecycle tests. External tests use a local stub with no solver."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "study.py"
STUB = """
import json, sys
from pathlib import Path
base = Path(__file__).parent
payload = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
with (base / "calls.txt").open("a") as stream:
    stream.write(str(payload["speed"]) + "\\n")
flag = base / "response"
status = flag.read_text() if flag.exists() else "READY"
if status == "FAIL":
    sys.exit(7)
print(json.dumps({"completed": status != "INCOMPLETE", "status": status,
                  "label": " =SUM(1,2)", "dp": -payload["speed"]}))
"""


def write(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


class Studies(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.temp = Path(work.name)
        self.study = self.temp / "study-input.json"
        self.folder = self.temp / "results"
        self.worker = self.temp / "stub.py"
        self.worker.write_text(STUB, encoding="utf-8")
        self.external = {"tool": "external", "base": {"speed": 4, "medium": "water"},
                         "axes": {"speed": [4, 8]}, "metrics": ["dp", "label"]}
        write(self.study, self.external)

    def cli(self, action, *flags, rc=0, out=True):
        cmd = [sys.executable, "-B", str(SCRIPT), action, str(self.study)]
        if out:
            cmd.extend(["--out", str(self.folder)])
        proc = subprocess.run([*cmd, *flags], cwd=self.temp, text=True, capture_output=True, timeout=30)
        self.assertEqual(proc.returncode, rc, proc.stderr + proc.stdout)
        return json.loads(proc.stdout)

    def run_stub(self, *flags, **kwargs):
        return self.cli("run", "--worker", str(self.worker), *flags, **kwargs)

    def calls(self):
        return (self.temp / "calls.txt").read_text().splitlines()

    def test_plan_and_required_out(self):
        self.assertEqual(self.cli("plan", out=False)["total"], 2)
        self.assertFalse(self.folder.exists())
        for action in ("run", "summary"):
            self.assertIn("--out", self.cli(action, rc=2, out=False)["error"])
        self.cli("summary", rc=2)
        self.cli("run", rc=2)
        self.assertFalse(self.folder.exists())

    def test_builtin_cartesian_product_and_tampered_result(self):
        example = ROOT / "examples" / "study" / "velocity.json"
        config = json.loads(example.read_text(encoding="utf-8"))
        write(self.study, config)
        self.assertEqual(self.cli("plan", out=False)["total"], 6)
        self.assertEqual(self.cli("run")["counts"], {"DONE": 6})
        stored = next(self.folder.glob("*/attempt-*/result.json"))
        write(stored, {"result": {"Re": 0}})
        self.assertEqual(self.cli("run", rc=1)["counts"], {"DONE": 5, "FAILED": 1})
        self.assertEqual(self.cli("run", "--retry-failed")["counts"], {"DONE": 6})
        self.assertEqual(len(list(self.folder.glob("*/attempt-*"))), 7)
        with (self.folder / "summary.csv").open(encoding="utf-8-sig", newline="") as stream:
            values = list(csv.DictReader(stream))
        self.assertEqual(len(values), 6)
        for row in values:
            expected = float(row["input.velocity"]) * float(row["input.length.value"]) * 0.001 / 1.5e-5
            self.assertAlmostEqual(float(row["metric.result.Re"]), expected)

    def test_additional_calculators_in_serial_studies(self):
        # Use real calculator CLI processes and read the exported metric back.
        cases = (
            ("flow-time", "steps", 50000, "duration_s", .05),
            ("reverse-flux", "outward_kg_s.1", -.02, "net_outward_kg_s", .07),
            ("pressure", "operating", 100000, "gauge_Pa", 140000.0),
            ("sector", "sectors", 4, "sector_flow", .8),
        )
        for tool, axis, value, metric, expected in cases:
            with self.subTest(tool=tool):
                self.folder = self.temp / tool
                example = ROOT / "examples" / "calculators" / (tool + ".json")
                config = dict(tool=tool, base=json.loads(example.read_text(encoding="utf-8")),
                              axes={axis: [value]}, metrics=["result." + metric])
                write(self.study, config)
                self.assertEqual(self.cli("run")["counts"], {"DONE": 1})
                self.assertEqual(self.cli("run")["counts"], {"DONE": 1})
                self.assertEqual(len(list(self.folder.glob("*/attempt-*"))), 1)
                with (self.folder / "summary.csv").open(encoding="utf-8-sig", newline="") as stream:
                    row = next(csv.DictReader(stream))
                self.assertAlmostEqual(float(row["metric.result." + metric]), expected)

    def test_analyzer_csv_hash(self):
        samples = ROOT / "examples" / "analysis"
        original = json.loads((samples / "convergence.json").read_text(encoding="utf-8"))
        data = self.temp / original["csv"]
        data.write_bytes((samples / original["csv"]).read_bytes())
        write(self.study, {"tool": "convergence", "base": original, "cases": [{"consecutive_checks": 2}]})
        self.assertEqual(self.cli("run")["counts"], {"DONE": 1})
        data.write_bytes(data.read_bytes() + b"\n")
        self.assertIn("changed", self.cli("run", rc=2)["error"])

    def test_external_resume_csv_escaping_and_hashes(self):
        dependency = self.temp / "source.txt"
        dependency.write_text("original")
        self.external["files"] = ["source.txt"]
        write(self.study, self.external)
        self.run_stub()
        self.run_stub()
        self.assertEqual(self.calls(), ["4", "8"])
        with (self.folder / "summary.csv").open(encoding="utf-8-sig", newline="") as stream:
            row = next(csv.DictReader(stream))
        self.assertEqual(row["metric.dp"], "-4")
        self.assertEqual(row["metric.label"], "' =SUM(1,2)")
        self.worker.write_text(STUB + "\n# revised")
        self.assertIn("worker changed", self.run_stub(rc=2)["error"])
        self.worker.write_text(STUB)
        dependency.write_text("new")
        self.assertIn("changed", self.run_stub(rc=2)["error"])
        dependency.write_text("original")
        self.external["base"]["medium"] = "air"
        write(self.study, self.external)
        self.assertIn("changed", self.run_stub(rc=2)["error"])
        self.assertEqual(self.calls(), ["4", "8"])

    def test_failure_and_explicit_retry(self):
        flag = self.temp / "response"
        flag.write_text("FAIL")
        self.assertEqual(self.run_stub(rc=1)["counts"], {"FAILED": 1, "PENDING": 1})
        flag.write_text("INCOMPLETE")
        self.run_stub(rc=1)
        self.assertEqual(self.calls(), ["4"])
        self.assertEqual(self.run_stub("--retry-failed", rc=1)["counts"]["FAILED"], 1)
        flag.unlink()
        self.assertEqual(self.run_stub("--retry-failed")["counts"], {"DONE": 2})
        self.assertEqual(self.calls(), ["4", "4", "4", "8"])

    def test_timeout_blocks_queue_even_if_worker_claims_completion(self):
        (self.temp / "response").write_text("TIMEOUT")
        self.assertEqual(self.run_stub(rc=1)["counts"], {"INTERRUPTED": 1, "PENDING": 1})
        self.run_stub("--retry-failed", rc=1)
        self.assertEqual(self.calls(), ["4"])

    def test_interrupt_blocks_entire_external_queue(self):
        flag = self.temp / "response"
        flag.write_text("INTERRUPTED")
        self.assertEqual(self.run_stub(rc=1)["counts"], {"INTERRUPTED": 1, "PENDING": 1})
        flag.unlink()
        self.run_stub("--retry-failed", rc=1)
        statefile = next(self.folder.glob("*/state.json"))
        state = json.loads(statefile.read_text())
        state["status"] = "RUNNING"
        write(statefile, state)
        self.assertEqual(self.run_stub(rc=1)["blocked"], [state["id"]])
        self.assertEqual(self.calls(), ["4"])
        self.assertEqual(self.run_stub("--recover-interrupted")["counts"], {"DONE": 2})
        self.assertEqual(self.calls(), ["4", "4", "8"])

    def test_interrupted_later_case_blocks_earlier_pending(self):
        # Model a prior run where a pending case precedes a stale RUNNING record.
        self.run_stub()
        by_case = {json.loads(p.read_text())["parameters"]["speed"]: p
                   for p in self.folder.glob("*/state.json")}
        first, second = by_case[4], by_case[8]
        first.parent.rename(self.temp / "archived")
        state = json.loads(second.read_text())
        state["status"] = "RUNNING"
        write(second, state)
        self.assertEqual(self.run_stub(rc=1)["counts"], {"PENDING": 1, "RUNNING": 1})
        self.assertEqual(self.calls(), ["4", "8"])


if __name__ == "__main__":
    unittest.main()
