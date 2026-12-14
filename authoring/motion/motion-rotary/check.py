"""Check angular momentum balance, signs and torque units."""

from math import isclose


def physical(spec, plant):
    j, drag = spec["inertia"], spec["damping"]
    if (j <= 0 or drag < 0 or plant["state_units"] != ["rad", "rad/s"]
            or plant["position_unit"] != "rad" or plant["command_unit"] != "N m"
            or plant["sense"] != [1, 0] or plant["load"] != [1, 0]):
        return False
    # Each column is tested separately on the angle, angular rate and two torques.
    first, second = plant["A"]
    for row, u, expected in ((first, 1, [0, 1]), (second, j, [0, -drag]),
                             (plant["b"], j, [0, 1]), (plant["e"], j, [0, 1])):
        if not all(isclose(u * a, b) for a, b in zip(row, expected, strict=True)):
            return False
    return True


def check(outputs, parameters):
    try:
        req, result = parameters["inputs"]["request"], outputs["result"]
        design, bench = result["design"], result["bench"]
        return (
            physical(req["nominal"], design["nominal"])
            and all(design[k] == req[k] for k in ("dt_s", "limit", "q", "w"))
            and all(bench[k] == req[k] for k in ("dt_s", "limit", "limits", "steps"))
            and all(physical(c, item["plant"]) and all(c[k] == item[k] for k in ("id", "reference", "pulse"))
                    for c, item in zip(req["cases"], bench["cases"], strict=True))
        )
    except (ValueError, TypeError, KeyError, IndexError):
        return False
