"""Verify both shaft balances directly for a spanning set of states and efforts."""

from math import isclose, sumprod


def physical(data, plant):
    jm, jl = data["drive_inertia"], data["load_inertia"]
    bm, bl = data["drive_damping"], data["load_damping"]
    k, c = data["stiffness"], data["coupling_damping"]
    if (
        min(jm, jl, k) <= 0 or min(bm, bl, c) < 0
        or plant["state_units"] != ["rad", "rad/s", "rad", "rad/s"]
        or plant["position_unit"] != "rad" or plant["command_unit"] != "N m"
        or plant["sense"] != [1, 0, 0, 0] or plant["load"] != [0, 0, 1, 0]
    ):
        return False
    for i in range(6):
        tm, vm, tl, vl, torque, pulse = [float(i == j) for j in range(6)]
        matrix = zip(plant["A"], plant["b"], plant["e"], strict=True)
        wm, am, wl, al = [sumprod(row, [tm, vm, tl, vl]) + u * torque + d * pulse
                          for row, u, d in matrix]
        transfer = k * (tm - tl) + c * (vm - vl)
        if (wm != vm or wl != vl or not isclose(jm * am, torque - bm * vm - transfer)
                or not isclose(jl * al, pulse - bl * vl + transfer)):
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
