"""Horizontal carriage with a collocated drive, sensor and load."""


def plant(data):
    m, c = data["mass"], data["damping"]
    if m <= 0 or c < 0:
        raise ValueError("Require positive mass and nonnegative viscous damping")
    return {
        "A": [[0, 1], [0, -c / m]], "b": [0, 1 / m], "e": [0, 1 / m],
        "sense": [1, 0], "load": [1, 0], "state_units": ["m", "m/s"],
        "position_unit": "m", "command_unit": "N",
    }


def run(inputs, parameters):
    r = inputs["request"]
    design = {key: r[key] for key in ("dt_s", "limit", "q", "w")}
    design["nominal"] = plant(r["nominal"])
    bench = {key: r[key] for key in ("dt_s", "limit", "limits", "steps")}
    bench["cases"] = [
        {"id": c["id"], "plant": plant(c), "reference": c["reference"], "pulse": c["pulse"]}
        for c in r["cases"]
    ]
    return {"result": {"design": design, "bench": bench}}
