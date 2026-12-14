"""Compare the actual switch states and setpoints with a hand-written truth table."""


def check(outputs, parameters):
    try:
        observed = [
            [point["time_s"], point["controls"]["oveHeaPumY_u"], point["controls"]["oveTSet_u"]]
            for point in outputs["result"]["schedule"]
        ]
        return observed == parameters["reference"]["switches"]
    except (TypeError, KeyError):
        return False
