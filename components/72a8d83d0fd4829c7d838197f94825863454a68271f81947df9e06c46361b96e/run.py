"""Unwrapped rotation of a single inertia under drive and load torque."""


def rotor(data):
    inertia, drag = data["inertia"], data["damping"]
    if inertia <= 0 or drag < 0:
        raise ValueError("Positive moment of inertia and nonnegative damping required")
    return {
        "A": [[0, 1], [0, -drag / inertia]], "b": [0, 1 / inertia], "e": [0, 1 / inertia],
        "sense": [1, 0], "load": [1, 0], "state_units": ["rad", "rad/s"],
        "position_unit": "rad", "command_unit": "N m",
    }


def run(inputs, parameters):
    request = inputs["request"]
    design = {key: request[key] for key in ("dt_s", "limit", "q", "w")}
    design["nominal"] = rotor(request["nominal"])
    bench = {key: request[key] for key in ("dt_s", "limit", "limits", "steps")}
    bench["cases"] = [
        {"id": case["id"], "plant": rotor(case), "reference": case["reference"], "pulse": case["pulse"]}
        for case in request["cases"]
    ]
    return {"result": {"design": design, "bench": bench}}
