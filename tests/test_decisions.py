"""End-to-end counterexamples for competing topics, units and feedback gates."""
from pathlib import Path
import sys
import unittest

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
import topic


class DecisionTests(unittest.TestCase):
    def test_separate_observations(self):
        cases = [
            ("TUI transient_controls time_step_size 2e-3 s, 90 steps, wrong flow time", "script_clock", "check_progress"),
            ("两相泵吸气振荡，水流量从 2 L/min 降到 1 L/min", "intake_control", "check_phase_rate"),
            ("网格坐标缩小 15% 后如何恢复尺寸", "mesh_scale", "check_scale"),
            ("温度波动，要比较壁温和整体换热量，热流量怎么算？", "wall_heat", "check_thermal"),
            ("水在 3bar 沸腾，用压力入口如何给表压？", "phase_pressure", "check_datum"),
            ("PyFluent 2024 R2 TUI time step 设置界面在哪里？", "script_clock", None),
            ("VOF 反馈引起波动卷气，接口 UDF 已经挂接", "intake_control", None),
            ("冷凝时温度飙升，传质源是 UDF，热流单位为 W/m2", "latent_feedback", None),
        ]
        for question, joint, check in cases:
            with self.subTest(question=question):
                r = topic.plan(question)
                self.assertEqual((r["link"], r["check"]), (joint, check))
                notes = {**topic.read_sections(), **topic.read_extras()}
                expected = r["topics"] + list(filter(None, (joint, check)))
                self.assertEqual(topic.retrieve(question)["text"], "\n\n".join(notes[t] for t in expected))

    def test_purpose_over_incidental_word(self):
        cases = [
            ("mixture boiling heat transfer coefficient vs vapor quality and void fraction", "phases field"),
            ("表面对太阳辐射的吸收率与参与性介质的吸收系数能混用吗", "heat materials"),
            ("填料层的黏性阻力系数怎样拟合压降？", "materials pressure"),
            ("气液泵闭环在吸气后反馈振荡，背压入口 UDF 用了二阶", "phases udf"),
            ("FSI overset body forces spike, DEFINE_CG_MOTION displacement diverges", "motion udf"),
            ("PyFluent 如何从稳态解开始一阶瞬态，每步写数据", "api transient"),
            ("读取 PyFluent 的 get_surface_data 返回值", "api field"),
            ("求瞬态温度的时间平均，只有每十步保存的结果", "transient field"),
            ("DEFINE_DIFFUSIVITY 和 UDS 耦合多相相变", "species udf"),
        ]
        for q, ids in cases:
            with self.subTest(question=q):
                self.assertEqual(set(topic.select(q)), set(ids.split()))

    def test_near_misses_are_not_faults(self):
        cases = (
            "用热流定义换热和温度边界有何区别",
            "electromagnetic pump with a fixed mass flow",
            "PyFluent 2023 R2 能用哪些 UDF 宏",
            "VOF 旋转泵在怎样的条件下用 MRF",
            "只做热交换，耗散率是哪个量",
            "TUI 读取文件的方式",
            "Step 4.2 how to use VOF surface reconstruction",
            "fluid structure interaction with prescribed displacement",
            "thermal contact conductance and temperature sensor",
            "Fluent 版本号 24.1 和 23.1 应该选哪个",
            "VOF water flow in a single pipe",
        )
        for q in cases:
            with self.subTest(question=q):
                self.assertNotIn(topic.plan(q)["link"], {r[0] for r in topic.FAULT_LINKS})
        for q in ("PyFluent 2024 R1 支持 2D 吗", "辐射吸收率 0.9 是哪种参数",
                  "TUI 2023R1 time_step_size 怎么设置", "理想气体模型为什么要操作压力",
                  "用 UDF 自定义浓度源项", "热流和温差的物理含义", "VOF 20000 单元",
                  "激波的位置频繁变化，声速约 300 m/s", "多孔阻力系数和升力系数的定义"):
            with self.subTest(question=q):
                self.assertIsNone(topic.plan(q)["check"])

    def test_version_and_measurement_are_distinct(self):
        a = topic.plan("Python 3.11 PyFluent 0.19.1 用 TUI 改时间步")
        b = topic.plan("Python 3.11 PyFluent 0.19.1 用 TUI 改时间步，给 0.05 s 却没生效")
        self.assertEqual(a["topics"], b["topics"])
        self.assertIsNone(a["check"])
        self.assertEqual(b["check"], "check_progress")
        for q in ("kg/s", "unrelated text", "1 bar graph", "print 42", "change the second line"):
            self.assertEqual(topic.retrieve(q)["text"], "")

    def test_stable_spelling_and_non_reflection(self):
        question = "热流密度和导热率"
        self.assertEqual(topic.select("POroUs Jump Pressure-Drop"),
                         topic.select("porous_jump pressure drop"))
        key = "private_example_574"
        r = topic.retrieve(key + " " + question)
        self.assertNotIn(key, r["text"])
        self.assertEqual(r["topics"], topic.select(question))
        for q in ("重叠网格 UDF 振动不稳定", "动网格振动载荷发散", "受迫位移 6DOF 刚体发散"):
            self.assertEqual(topic.plan(q)["link"], "motion_loop")

    def test_gate_changes_with_fault_not_with_version(self):
        for clean, failed, decision in (
            ("VOF feedback suction pump", "pressure oscillations", "intake_control"),
            ("接触面壁温", "两侧温度不同", "thermal_path"),
            ("overset rigid body motion", "loads diverge and time step fails", "motion_loop"),
            ("相变传质与温度", "发散", "latent_feedback"),
            ("UDF 源项线性化", "不收敛", "source_loop"),
        ):
            self.assertNotEqual(topic.plan(clean + " 2024 R2")["link"], decision)
            self.assertEqual(topic.plan(clean + " " + failed)["link"], decision)


if __name__ == "__main__":
    unittest.main()
