"""Offline preflight and tool-routing regressions. No live solver or MCP connection."""
from __future__ import annotations

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import audit_environment as environment
from mcp_catalog import classify
from validate_case_contract import load_contract, validate

STEADY = ROOT / "assets/case-contract.template.json"
TRANSIENT = ROOT / "assets/transient-contract.template.json"


class ContractTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        (self.base / "input.cas.h5").write_bytes(b"file for path validation only")
        self.contract = self.ready(STEADY)

    def ready(self, path):
        c = load_contract(path)
        c.pop("template")
        c["case"]["id"] = "duct"
        c["physics"]["models"][0]["selection"] = "laminar"
        c["acceptance"]["residuals"]["per_equation"] = {"continuity": 1e-5}
        return c

    def rejects(self, reason):
        errors, _ = validate(self.contract, base=self.base)
        self.assertIn(reason, "\n".join(errors))

    def test_draft_is_never_ready(self):
        for path in (STEADY, TRANSIENT):
            draft = load_contract(path)
            errors, warnings = validate(draft, draft=True, base=self.base)
            self.assertFalse(errors)
            self.assertTrue(warnings)
            self.assertTrue(validate(draft, base=self.base)[0])
            self.assertFalse(validate(self.ready(path), base=self.base)[0])

    def test_null_and_wrong_types(self):
        for v in (None, [], "", 42):
            self.assertTrue(validate(v)[0])
            for key in ("case", "run", "physics", "mesh", "acceptance", "boundaries", "deliverables"):
                self.assertTrue(validate({**self.contract, key: v})[0])
        self.contract["run"]["mode"] = ["steady"]
        self.rejects("run.mode")

    def test_missing_limits_or_negative_budget(self):
        run = self.contract["run"]
        run.update(smoke_test={}, hard_stop={})
        self.rejects("maximum_wall_time_minutes")
        self.rejects("smoke_test.iterations")
        run.update(smoke_test={"iterations": 100}, hard_stop={"maximum_iterations": 2, "maximum_wall_time_minutes": -1})
        self.rejects("exceeds hard stop")
        self.rejects("expected positive minutes")
        run["hard_stop"]["maximum_iterations"] = True
        self.rejects("expected positive integer")

    def test_transient_duration_and_controls(self):
        self.contract["run"]["mode"] = "transient"
        self.rejects("time_steps")
        self.rejects("regimes")
        self.contract = self.ready(TRANSIENT)
        run = self.contract["run"]
        run.update(time_step_seconds=0.1, smoke_test={"time_steps": 3})
        run["hard_stop"]["maximum_physical_time_seconds"] = 0.3
        self.assertFalse(validate(self.contract, base=self.base)[0])
        run["hard_stop"]["maximum_physical_time_seconds"] = 0.2999999999999
        self.rejects("exceeds physical duration")

    def test_empty_or_overwritten_paths(self):
        self.contract["case"]["output_directory"] = "input.cas.h5"
        self.rejects("output_directory")
        (self.base / "input.cas.h5").write_bytes(b"")
        self.rejects("missing or empty")
        self.contract["case"]["input_path"] = "missing.cas"
        self.rejects("missing or empty")

    def test_acceptance_is_quantitative(self):
        ac = self.contract["acceptance"]
        ac["residuals"]["per_equation"] = {}
        ac["monitors"][0].pop("maximum_relative_drift")
        ac["conservation"]["mass_imbalance_relative_limit"] = None
        for message in ("no equation limits", "drift", "mass_imbalance_relative_limit"):
            self.rejects(message)

    def test_near_zero_monitor(self):
        m = self.contract["acceptance"]["monitors"][0]
        del m["maximum_relative_range"], m["maximum_relative_drift"]
        m.update(maximum_absolute_range=0.01, maximum_absolute_drift=0.001)
        self.assertFalse(validate(self.contract, base=self.base)[0])
        m["reference_scale"] = 0
        self.rejects("reference_scale")

    def test_physical_evidence_scope(self):
        ac = self.contract["acceptance"]["physical_validation"]
        ac.update(independent_reference="comparison", comparison_metric="absolute error (Pa)",
                  tolerance=.1, reference_kind="simulation")
        self.rejects("reference_kind")
        ac["reference_kind"] = "experiment"
        self.assertFalse(validate(self.contract, base=self.base)[0])

    def test_zone_input_and_duplicate(self):
        zones = self.contract["boundaries"]["expected_zones"]
        zones[0]["inputs"][0]["profile"] = "velocity-profile"
        zones.append(zones[0])
        self.rejects("duplicate zone")
        self.rejects("named profile")

    def test_invalid_json_constants_or_duplicate_fields(self):
        path = self.base / "contract.json"
        for value in ('{"a":1,"a":2}', '{"a":NaN}', '{"a":1e999}', '{"a":Infinity}', '['):
            path.write_text(value, encoding="utf-8")
            with self.assertRaises(ValueError):
                load_contract(path)


class EnvironmentTests(unittest.TestCase):
    def test_declared_versions_and_legacy_bound(self):
        p = dict(launch_api=True, pyfluent="0.37.2", declared_versions=["241", "242"])
        candidate = environment.compatible_candidate
        self.assertTrue(candidate(p, "241"))
        self.assertFalse(candidate(p, "251"))
        self.assertFalse(candidate(dict(p, pyfluent="0.38.0"), "241"))
        self.assertFalse(candidate(dict(p, launch_api=False), "242"))
        self.assertFalse(candidate(dict(p, pyfluent=None), "241"))

    def test_offline_runtime_is_distinct(self):
        probes = [dict(executable="offline", offline_hdf5=True),
                  dict(executable="pyfluent", pyfluent="0.37.2", declared_versions=["241"], launch_api=True)]
        with patch.object(environment, "candidates", return_value=["a", "b"]), \
             patch.object(environment, "inspect_python", side_effect=probes), \
             patch.object(environment, "installations", return_value=[{"fluent_executable": "f", "version": "241"}]):
            result = environment.audit()
        self.assertEqual(result["offline_readers"], ["offline"])
        self.assertEqual(result["ansys_roots"][0]["candidate_interpreters"], ["pyfluent"])
        for key in ("license_checkout_tested", "mcp_tools_tested", "live_solver_verified"):
            self.assertFalse(result["assessment"][key])


class CatalogTests(unittest.TestCase):
    def test_example_and_incomplete_schema(self):
        catalog = json.loads((ROOT / "examples/mcp/catalog.json").read_text(encoding="utf-8"))
        result = classify({"result": catalog})
        self.assertEqual(result["candidates"]["connect"]["role"], "connect_or_launch")
        self.assertEqual(result["candidates"]["run_code"]["required"], ["code"])
        self.assertEqual(result["missing_or_unusable_schema"], ["read_case"])
        self.assertFalse(result["tools_called"])
        self.assertFalse(result["solver_verified"])

    def test_namespace_duplicates_and_session_ownership(self):
        tools = [{"name": "ansys__" + s, "inputSchema": {"type": "object"}} for s in
                 ("disconnect", "exit_fluent", "read_case", "read_case", "foo_iterate")]
        tools.append({"name": "other__iterate", "inputSchema": {"type": "object"}})
        result = classify(tools, prefix="ansys__")
        self.assertEqual(result["ambiguous"], ["ansys__read_case"])
        self.assertEqual(len(result["candidates"]), 2)
        self.assertEqual(result["candidates"]["ansys__disconnect"]["role"], "disconnect")
        self.assertEqual(result["candidates"]["ansys__exit_fluent"]["role"], "exit")

    def test_incomplete_pages_or_bad_schema(self):
        with self.assertRaises(ValueError):
            classify({"nextCursor": "more", "tools": []})
        bad = {"name": "iterate", "input_schema": {"type": "object", "required": ["n"]}}
        self.assertEqual(classify([bad])["missing_or_unusable_schema"], ["iterate"])


if __name__ == "__main__":
    unittest.main()
