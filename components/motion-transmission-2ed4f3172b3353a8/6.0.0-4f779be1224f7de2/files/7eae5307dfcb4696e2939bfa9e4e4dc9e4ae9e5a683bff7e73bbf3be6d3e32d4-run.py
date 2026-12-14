"""Two inertias with equal and opposite spring and dashpot torques."""


def model(spec):
    jm, jl = spec["drive_inertia"], spec["load_inertia"]
    bm, bl = spec["drive_damping"], spec["load_damping"]
    k, c = spec["stiffness"], spec["coupling_damping"]
    if min(jm, jl, k) <= 0 or min(bm, bl, c) < 0:
        raise ValueError("Use positive inertias and stiffness and nonnegative damping")
    return {
        "A": [
            [0, 1, 0, 0],
            [-k / jm, -(bm + c) / jm, k / jm, c / jm],
            [0, 0, 0, 1],
            [k / jl, c / jl, -k / jl, -(bl + c) / jl],
        ],
        "b": [0, 1 / jm, 0, 0], "e": [0, 0, 0, 1 / jl],
        "sense": [1, 0, 0, 0], "load": [0, 0, 1, 0],
        "state_units": ["rad", "rad/s", "rad", "rad/s"],
        "position_unit": "rad", "command_unit": "N m",
    }


def run(inputs, parameters):
    request = inputs["request"]
    design = {key: request[key] for key in ("dt_s", "limit", "q", "w")}
    design["nominal"] = model(request["nominal"])
    bench = {key: request[key] for key in ("dt_s", "limit", "limits", "steps")}
    bench["cases"] = [
        {"id": case["id"], "plant": model(case), "reference": case["reference"], "pulse": case["pulse"]}
        for case in request["cases"]
    ]
    return {"result": {"design": design, "bench": bench}}
