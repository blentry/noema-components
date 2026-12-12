"""Small signed profile errors can satisfy the weaker residual bound."""

import unittest

from check import check
from run import DEFAULT_REQUEST, run


class ProfileTests(unittest.TestCase):
    def test_both_directions_at_equal_residual(self):
        request = dict(DEFAULT_REQUEST, elements=2)
        inputs = {"request": request}
        result = run(inputs, {})["result"]
        self.assertTrue(check(dict(inputs, result=result), {}))
        for perturbation in (-2e-10, 2e-10):
            with self.subTest(perturbation=perturbation):
                center = result["center_velocity_m_per_s"] + perturbation
                width = request["half_gap_m"]
                changed = dict(
                    result,
                    velocity_m_per_s=[0, center, 0],
                    center_velocity_m_per_s=center,
                    flow_per_span_m2_per_s=width * center,
                    linear_residual_inf_pa=2
                    * request["dynamic_viscosity_pa_s"]
                    * abs(perturbation)
                    / width,
                )
                self.assertFalse(check(dict(inputs, result=changed), {}))


if __name__ == "__main__":
    unittest.main()
