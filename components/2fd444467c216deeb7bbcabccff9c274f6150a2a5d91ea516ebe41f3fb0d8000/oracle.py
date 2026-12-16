"""Unit-twist and unit-load-torque checks from the given reference inertias."""

from math import isclose


def check(outputs, parameters):
    ref, result = parameters["reference"], outputs["result"]
    nominal = result["design"]["nominal"]
    return (
        isclose(nominal["A"][1][0], ref["drive_twist_acceleration"])
        and isclose(nominal["A"][3][0], ref["load_twist_acceleration"])
        and all(isclose(c["plant"]["e"][3], a) for c, a in zip(
            result["bench"]["cases"], ref["load_acceleration_per_torque"], strict=True))
    )
