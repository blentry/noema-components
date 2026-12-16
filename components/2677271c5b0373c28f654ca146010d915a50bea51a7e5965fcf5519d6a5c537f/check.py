"""Check force balance on the state and input bases in SI units."""

from math import isclose


def physical(spec, p):
    m, c = spec["mass"], spec["damping"]
    return (
        m > 0 and c >= 0 and p["state_units"] == ["m", "m/s"]
        and p["position_unit"] == "m" and p["command_unit"] == "N"
        and p["sense"] == p["load"] == [1, 0] and p["A"][0] == [0, 1]
        and len(p["A"]) == len(p["A"][1]) == len(p["e"]) == 2
        and p["A"][1][0] == 0 and isclose(m * p["A"][1][1], -c)
        and p["b"] == p["e"] and p["b"][0] == 0 and isclose(m * p["b"][1], 1.0)
    )


def check(outputs, parameters):
    try:
        r = parameters["inputs"]["request"]
        d, b = outputs["result"]["design"], outputs["result"]["bench"]
        return (
            physical(r["nominal"], d["nominal"])
            and all(d[key] == r[key] for key in ("q", "w", "dt_s", "limit"))
            and all(b[key] == r[key] for key in ("steps", "limits", "dt_s", "limit"))
            and all(physical(c, item["plant"]) and all(c[k] == item[k] for k in ("id", "reference", "pulse"))
                    for c, item in zip(r["cases"], b["cases"], strict=True))
        )
    except (ValueError, TypeError, KeyError, IndexError):
        return False
