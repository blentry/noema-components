from math import isclose


def check(outputs, parameters):
    ref, result = parameters["reference"], outputs["result"]
    return (
        isclose(-result["design"]["nominal"]["A"][1][1], ref["decay_per_s"])
        and all(isclose(c["plant"]["b"][1], a) for c, a in zip(
            result["bench"]["cases"], ref["unit_torque_acceleration"], strict=True))
    )
