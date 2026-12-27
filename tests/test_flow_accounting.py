"""Flow-time and signed outlet accounting independent of Fluent."""

from pathlib import Path
import math
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from calculators import flow_time, reverse_flux


class FlowTimeTests(unittest.TestCase):
    def test_physical_time_and_cap(self):
        x = dict(step_s={"value": 1, "unit": "μs"}, steps=10000, max_iterations=20,
                 start_s=2, target_duration_s=1)
        r = flow_time.calculate(x)
        self.assertEqual(r["duration_s"], .01)
        self.assertEqual(r["end_time_s"], 2.01)
        self.assertEqual(r["inner_iteration_upper_bound"], 200000)
        self.assertEqual(r["steps_to_reach_target"], 1000000)
        self.assertEqual(r["additional_steps"], 990000)
        self.assertEqual(r["remaining_duration_s"], .99)
        self.assertFalse(r["target_reached"])
        self.assertEqual(flow_time.calculate(dict(x, max_iterations=1))["end_time_s"], 2.01)

    def test_exact_duration_and_partial_steps(self):
        for target, steps in [(.07, 7), (.070000000000001, 8), (.069, 7), (.071, 8)]:
            with self.subTest(target=target):
                r = flow_time.calculate(dict(step_s=.01, steps=7, target_duration_s=target))
                self.assertEqual(r["steps_to_reach_target"], steps)
                self.assertEqual(r["additional_steps"], steps - 7)
                self.assertEqual(r["target_reached"], steps == 7)

    def test_zero_steps(self):
        r = flow_time.calculate(dict(step_s=1, steps=0, start_s={"value": 2, "unit": "min"}))
        self.assertEqual(r["duration_s"], 0)
        self.assertEqual(r["end_time_s"], 120)
        self.assertNotIn("inner_iteration_upper_bound", r)

    def test_accepted_step_history(self):
        x = dict(step_sizes_s=[.1, {"value": 200, "unit": "ms"}], start_s=.25,
                 max_iterations=30, target_duration_s=.4)
        r = flow_time.calculate(x)
        self.assertEqual(r["end_time_s"], .55)
        self.assertEqual(r["duration_s"], .3)
        self.assertEqual(r["inner_iteration_upper_bound"], 60)
        self.assertIsNone(r["additional_steps"])
        self.assertNotIn("steps_to_reach_target", r)
        self.assertEqual(flow_time.calculate(dict(x, target_duration_s=.3))["additional_steps"], 0)

    def test_invalid_times(self):
        for data in [{}, dict(step_sizes_s=[]), dict(step_s=1, steps=1, step_sizes_s=[1]),
                     dict(step_sizes_s=[1, False]), dict(step_sizes_s=[0]), dict(step_sizes_s=[math.inf]),
                     dict(step_s=.1, steps=-1), dict(step_s=1, steps=1.5), dict(step_s=True, steps=1),
                     dict(step_s=.1, steps=10, max_iterations=0), dict(step_s=.1, steps=10, start_s=-1),
                     dict(step_s={"value": 1, "unit": "m"}, steps=4), dict(step_sizes_s=[1], foo=1),
                     dict(step_sizes_s=[{"value": 5e-324, "unit": "ms"}])]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                flow_time.calculate(data)


class ReverseFluxTests(unittest.TestCase):
    def test_area_and_mass_fractions_differ(self):
        r = reverse_flux.calculate(dict(outward_kg_s=[.09, -.01, 0], areas_m2=[.1, .8, .1]))
        self.assertEqual(r["reverse_faces"], 1)
        self.assertAlmostEqual(r["net_outward_kg_s"], .08)
        self.assertAlmostEqual(r["reverse_area_fraction"], .8)
        self.assertAlmostEqual(r["reverse_fraction_of_gross"], .1)

    def test_zero_net_and_no_movement(self):
        r = reverse_flux.calculate(dict(outward_kg_s=[2, -2]))
        self.assertEqual(r["reverse_fraction_of_gross"], .5)
        self.assertEqual(r["net_outward_kg_s"], 0)
        self.assertNotIn("reverse_area_fraction", r)
        r = reverse_flux.calculate(dict(outward_kg_s=[0, 0], areas_m2=[1, 1]))
        self.assertIsNone(r["reverse_fraction_of_gross"])
        self.assertEqual(r["reverse_area_fraction"], 0)

    def test_signed_and_near_cancelled(self):
        r = reverse_flux.calculate(dict(outward_kg_s=[-4, 0]))
        self.assertEqual(r["reverse_inflow_kg_s"], 4)
        self.assertEqual(r["net_outward_kg_s"], -4)
        self.assertEqual(r["reverse_fraction_of_gross"], 1)
        self.assertEqual(reverse_flux.calculate(dict(outward_kg_s=[1e18, 1, -1e18]))["net_outward_kg_s"], 1)

    def test_invalid_flux(self):
        for data in [{}, dict(outward_kg_s=[]), dict(outward_kg_s=[None]), dict(outward_kg_s=[True]),
                     dict(outward_kg_s=[math.nan]), dict(outward_kg_s=[1], areas_m2=[]),
                     dict(outward_kg_s=[1], areas_m2=[0]), dict(outward_kg_s=[1], areas_m2=[False]),
                     dict(outward_kg_s=[1], outward_m_s=[3])]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                reverse_flux.calculate(data)


if __name__ == "__main__":
    unittest.main()
