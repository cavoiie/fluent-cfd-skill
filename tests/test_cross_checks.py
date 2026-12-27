"""Cases beyond the worked examples. Exercise public functions and the CLI."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

SK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SK / "scripts"))
from calculators import pressure, sector
import topic


class CrossTopicTests(unittest.TestCase):
    def test_priority_and_matching(self):
        cases = [
            ("VOF pump suction showing severe air entrainment", "intake_control", "phases boundary"),
            ("overset grid rigid body loads unstable", "motion_loop", "motion numerics"),
            ("热熔化时温度不变", "latent_feedback", "phases heat"),
            ("CHT temperature jump at a thermal contact", "thermal_path", "heat materials"),
            ("DEFINE_SOURCE: nonlinear heat source diverges", "source_loop", "udf heat"),
            ("mixture model steam quality", "phase_flux", "phases field"),
            ("太阳辐射吸收率有多个波段", "radiative_property", "heat materials"),
            ("pressure drop in a packed bed", "porous_law", "materials pressure"),
            ("mesh length units for a rescaled geometry", "mesh_scale", "numerics"),
            ("TUI time step after a restart", "script_clock", "api transient"),
            ("蒸发模型饱和温度", "phase_energy", "phases heat"),
            ("transient time statistics", "time_average", "transient field"),
            ("System Coupling iteration vs physical step", "coupling_clock", "udf transient"),
            ("VOF periodic boundary with extra mass flow inlet velocity", "periodic_phases", "pressure phases"),
            ("slurm exit code 0 after AMG diverged", "job_validity", "api numerics"),
            ("jupyter 获取多个面报告的流率", "report_api", "api field"),
            ("fan blade passage mass flow or velocity inlet", "sector_stations", "motion boundary"),
            ("vapor pressure vs gauge in cavitation", "phase_pressure", "phases pressure"),
            ("lift coefficient for a wing", "forces", "field"),
            ("竖直水柱的进出口压差", "hydrostatic", "pressure materials"),
            ("upwind for laminar flow in fully developed ducts", "advection_balance", "numerics transition"),
            ("turbine second-order accuracy", "high_order", "numerics motion"),
            ("滑网格每步转几度", "rotor_clock", "motion transient"),
            ("free surface and time-step", "interfacial_step", "phases transient"),
            ("平均壁温换算对流系数", "wall_heat", "heat field"),
            ("DEFINE_SOURCE in scalar transport", "scalar_hook", "species udf"),
        ]
        self.assertEqual({row[0] for row in topic.LINKS}, {x[1] for x in cases})
        for question, name, required in cases:
            with self.subTest(question=question):
                plan = topic.plan(question)
                self.assertEqual(plan["link"], name)
                self.assertTrue(set(required.split()) <= set(plan["topics"]))
                self.assertIn(topic.read_extras()[name], topic.retrieve(question)["text"])

    def test_units_and_fallback(self):
        for q, key in [
            ("出口 0.2 MPa", "check_datum"), ("2barg", "check_datum"),
            ("怎样把扭矩换算成轴功率？", "check_sector"),
            ("操作压力对平移周期压降有影响吗？", "check_gradient"),
            ("入口湍强计算", "check_turbulence"),
            ("PyFluent restart", "check_observation"),
            ("热流密度和导热率", "check_thermal"),
            ("流量入口 kg/s", "check_accounting")
        ]:
            with self.subTest(q=q):
                self.assertEqual(topic.plan(q)["check"], key)
                self.assertIn(topic.read_extras()[key], topic.retrieve(q)["text"])
        for q in ("1 bar chart", "an ordinary bar chart", "an AMP regulation", "看一下目录", "打开某个文件"):
            self.assertEqual(topic.retrieve(q)["text"], "")

    def test_respect_callback_and_unrelated_clues(self):
        plan = topic.plan("DEFINE_GRID_MOTION FSI time step heat transfer coefficient")
        self.assertEqual(set(plan["topics"]), {"motion", "udf"})
        self.assertIsNone(plan["link"])
        self.assertNotEqual(topic.plan("静压周期性振荡，VOF")["link"], "periodic_phases")
        self.assertNotEqual(topic.plan("PyFluent: plot a contour")["link"], "report_api")
        self.assertNotEqual(topic.plan("monitors at a fixed frequency")["link"], "coupling_clock")
        self.assertEqual(topic.plan("VOF in a periodic pipe")["link"], "periodic_phases")
        self.assertEqual(topic.plan("两相周期管道怎么指定流量")["link"], "periodic_phases")
        self.assertIsNone(topic.plan("PyFluent 报错，怎么导出网格文件")["link"])
        self.assertIsNone(topic.plan("PyFluent AttributeError: solver.monitors")["link"])
        self.assertNotEqual(topic.plan("mass flow in a steady full wheel")["link"], "sector_stations")

    def test_bounded_and_non_reflecting(self):
        all_keys = [t[0] for t in topic.LINKS+topic.CHECKS]
        self.assertEqual(len(all_keys), len(set(all_keys)))
        base = sorted(map(len, topic.read_sections().values()), reverse=True)
        extra = topic.read_extras()
        limit = sum(base[:2]) + sum(max(len(extra[x[0]]) for x in rules)
                                     for rules in (topic.LINKS, topic.CHECKS)) + 6
        self.assertLessEqual(limit, 1300)
        q = "VOF 周期边界 $(echo never_reflect_me) " * 100
        self.assertNotIn("never_reflect_me", topic.retrieve(q)["text"])
        self.assertEqual(topic.plan(q), topic.plan("VOF 周期边界"))
        self.assertLessEqual(len(topic.retrieve(q)["text"]), limit)

    def test_trace_and_json(self):
        q = "satellite: 一阶迎风和二阶迎风的涡轮残差"
        for arg in ("--trace", "--json"):
            p = subprocess.run([sys.executable, "-B", str(SK/"scripts"/"topic.py"), arg],
                               input=q.encode("utf-8-sig"), capture_output=True, check=True, timeout=10)
            self.assertEqual(json.loads(p.stdout), (topic.plan if arg == "--trace" else topic.retrieve)(q))


class IndependentChecks(unittest.TestCase):
    def test_switch_datum(self):
        r = pressure.calculate({"method":"datum", "gauge":-1250, "operating":{"value":1,"unit":"atm"},
                                "new_operating":100000})
        self.assertEqual(r["absolute_Pa"], 100075)
        self.assertEqual(r["new_gauge_Pa"], 75)
        self.assertEqual(r["gauge_shift_Pa"], 1325)
        self.assertEqual(r["reconstructed_absolute_Pa"], r["new_reconstructed_absolute_Pa"])

    def test_small_difference_and_zero(self):
        r = pressure.calculate({"method":"datum", "absolute":{"value":1.000001,"unit":"bar"},
                                "operating":{"value":0.1,"unit":"MPa"}, "new_operating":0})
        self.assertEqual(r["gauge_Pa"], .1)
        self.assertEqual(r["new_gauge_Pa"], 100000.1)
        self.assertEqual(pressure.calculate(dict(method="datum", operating=50, gauge=0))["absolute_Pa"],50)

    def test_gradient(self):
        for sign in (-1, 0, 1):
            r = pressure.calculate(dict(method="gradient", drop={"unit":"kPa","value":sign*.09},
                                        span=.6, repeat_length={"value":5,"unit":"cm"}))
            self.assertEqual(r["dp_ds_Pa_per_m"], -150*sign)
            self.assertEqual(r["repeat_drop_Pa"], 7.5*sign)
            self.assertEqual(r["reconstructed_drop_Pa"], sign*90)

    def test_bad_pressure(self):
        for d in [
            {}, dict(method="total", absolute=2), dict(method="datum", absolute=1),
            dict(method="datum", operating=-1, absolute=5),
            dict(method="datum", operating=0, gauge=-3),
            dict(method="datum", operating=1, absolute=2, gauge=1),
            dict(method="datum", operating=0, absolute=True),
            dict(method="datum", operating=1e21, absolute=1),
            dict(method="datum", operating=0, absolute={"unit":"barg","value":12}),
            dict(method="datum", operating=0, absolute={"unit":"kg","value":25}),
            dict(method="datum", operating=0, absolute=2, new_operating=-1),
            dict(method="gradient", span=0, repeat_length=1, drop=2),
            dict(method="gradient", span=1, repeat_length=1, drop=float("inf")),
            dict(method="gradient", span=1, repeat_length=1, drop=float("nan")),
            dict(method="gradient", span=1, repeat_length=1, drop=10, absolute=1),
        ]:
            with self.subTest(d=d), self.assertRaises(ValueError):
                pressure.calculate(d)

    def test_sector(self):
        for u in ("kg/s", "m³/s", "m3/s"):
            for sign in (-1,0,1):
                a = sector.calculate(dict(sectors=12, basis="sector", flow=sign*0.25, unit=u))
                b = sector.calculate(dict(sectors=12, basis="full", flow=a["full_flow"], unit=u))
                self.assertEqual(a["angle_deg"], 30)
                self.assertEqual(a["full_flow"], 3*sign)
                self.assertEqual(a["sector_flow"], b["sector_flow"])
                self.assertEqual(b["reconstructed_full_flow"], 3*sign)

    def test_invalid_sector_input(self):
        good = dict(sectors=4, basis="full", flow=1, unit="kg/s")
        for patch in ({"sectors": True}, {"sectors": 2.5}, {"sectors": 0},
                      {"flow": float('nan')}, {"basis": "intensive"}, {"unit":"Pa"},
                      {"unit":"m/s"}, {"unit":"kg/m2/s"}, {"flow":False}, {"speed":1}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                sector.calculate({**good, **patch})


if __name__ == "__main__":
    unittest.main()
