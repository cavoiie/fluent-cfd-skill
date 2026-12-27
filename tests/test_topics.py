"""Exercise published retrieval through the importable API and the UTF-8 CLI."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import topic


class TopicTests(unittest.TestCase):
    def test_coverage(self):
        samples = {
            "wall": ["y⁺ 分布", "first-cell sizing for an aerofoil"],
            "transition": ["流动转捩", "Is a laminar closure adequate?"],
            "turbulence": ["粗糙度和湍强", "Which wall treatment?"],
            "pressure": ["绝对压力", "gauge versus operating pressure"],
            "boundary": ["出风口倒灌", "back flow on a vent"],
            "motion": ["轴承动网格", "Overset connectivity"],
            "species": ["氮气质量分数", "species mixing"],
            "transient": ["时间步长", "CFL-controlled time step"],
            "heat": ["辐射传热", "Conduction across a gap"],
            "phases": ["雾滴颗粒", "Tracking droplets"],
            "numerics": ["求解发散", "continuity residual"],
            "field": ["质量加权", "Integrating the lift"],
            "api": ["集群续算", "PyFluent AttributeError"],
            "udf": ["自定义函数编译", "parallel hook"],
            "materials": ["多孔压损", "Ideal gas properties"],
        }
        self.assertEqual(set(samples), set(topic.read_sections()))
        for k, phrases in samples.items():
            for phrase in phrases:
                with self.subTest(phrase=phrase):
                    out = topic.retrieve(phrase)
                    self.assertIn(k, out["topics"])
                    self.assertIn(topic.read_sections()[k], out["text"])

    def test_cross_topic(self):
        for phrase, expected in [
            ("UDF DEFINE_GRID_MOTION and heat transfer", {"motion", "udf"}),
            ("内流层流下的第一层", {"transition", "wall"}),
            ("PyFluent report definition", {"api", "field"}),
            ("DEFINE_DIFFUSIVITY for species", {"udf", "species"}),
            ("VOF interface time-step", {"phases", "transient"}),
        ]:
            with self.subTest(phrase=phrase):
                self.assertEqual(set(topic.select(phrase)), expected)

    def test_bound_and_determinism(self):
        text = "辐射 温度 壁面剪切 湍流 回流 动网格 收敛性"
        self.assertEqual(topic.select(text * 120), topic.select(text))
        self.assertEqual(len(topic.select(text)), 2)
        self.assertLess(len(topic.retrieve(text)["text"]), 1100)
        self.assertEqual(topic.select("计算 y +"), topic.select("计算 Y⁺"))

    def test_abstain(self):
        for text in ("改一下文件名", "summarize these legal documents", "csv to tsv", "哪里有问题？"):
            self.assertEqual(topic.retrieve(text), {"topics": [], "text": ""})

    def test_untrusted_input(self):
        a = topic.retrieve("Wall shear $(echo sensitive) ../outside.md")
        self.assertNotIn("sensitive", a["text"])
        for value in ("", " ", "\x00", None, "x" * (topic.LIMIT+1)):
            with self.assertRaises(ValueError):
                topic.select(value)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            def invoke(b, *args):
                return subprocess.run([sys.executable, "-B", str(ROOT/"scripts"/"topic.py"), *args],
                                      input=b, capture_output=True, cwd=d, timeout=20)
            s = "换热和湍流"
            r = invoke(s.encode("utf-8-sig"), "--json")
            self.assertEqual(r.returncode, 0)
            self.assertEqual(json.loads(r.stdout), topic.retrieve(s))
            self.assertEqual(invoke(b"\xff").returncode, 2)
            self.assertEqual(invoke(b"no subject").stdout, b"")
            self.assertEqual(invoke(b"xx", "--list").stdout.count(b"## "), len(topic.TERMS))
            self.assertFalse(os.listdir(d))


if __name__ == "__main__":
    unittest.main()
