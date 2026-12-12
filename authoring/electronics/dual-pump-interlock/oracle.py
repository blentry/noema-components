"""Independent Boolean reference for the dual-pump command interface."""


def _expected_command(vector):
    request = vector["auto_request"] if vector["auto_mode"] else vector["manual_request"]
    return request & (3 if vector["safety_ok"] else 0) & (~vector["pump_fault"] & 3)


def check(outputs, parameters):
    reference = parameters["reference"]
    inputs = parameters["inputs"]
    if outputs.get("request") != inputs.get("request"):
        return False
    if not isinstance(parameters.get("scope"), str) or not parameters["scope"]:
        return False
    vectors = inputs["request"]["vectors"]
    observed = outputs["result"]["observations"]

    if len(vectors) != len(reference["observations"]):
        return False
    if len(observed) != len(vectors):
        return False

    for vector, expected, actual in zip(vectors, reference["observations"], observed):
        command = _expected_command(vector)
        if expected != {"pump_command": command}:
            return False
        if actual != expected:
            return False
    return True
