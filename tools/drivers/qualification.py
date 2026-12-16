"""Apply a fixed scientific oracle and verify its reference sensitivity."""

import comparator


def corrupt(value):
    if isinstance(value, dict):
        return {key: corrupt(item) for key, item in value.items()}
    if isinstance(value, list):
        return [corrupt(item) for item in value]
    if isinstance(value, bool):
        return not value
    if isinstance(value, (int, float)):
        return value + 10 * (abs(value) + 1)
    if isinstance(value, str):
        return value + "-invalid"
    return value


def check(inputs, parameters):
    report = inputs["report"]
    original = parameters["inputs"]
    request = original["request"]
    extra = {key: value for key, value in original.items() if key != "request"}
    if report.get("inputs", {}) != extra:
        return False
    if parameters["scope"] != parameters["case_scope"]:
        raise ValueError("The fixed case and oracle refer to different scopes")
    actual = report["request"]
    if parameters.get("acquisition"):
        acquisition = request["acquisition"]
        segment = actual["acquired_segment"]
        if (
            segment["record"] != acquisition["record"]
            or len(segment["samples"]) != acquisition["sample_count"]
            or segment["samples"][0]["sample_index"] != acquisition["start_sample"]
            or actual != dict(request["signal_chain"], acquired_segment=segment)
        ):
            return False
    elif actual != request:
        return False
    supplied = {"request": actual, **extra}
    values = {**supplied, "result": report["value"]}
    configured = {**parameters, "inputs": supplied, "scope": parameters["comparison"]}
    if comparator.check(values, configured) is not True:
        return False
    try:
        rejected = (
            comparator.check(
                values, dict(configured, reference=corrupt(configured["reference"]))
            )
            is False
        )
    except (ValueError, KeyError, IndexError):
        rejected = True
    if not rejected:
        raise ValueError("The scientific oracle accepted a corrupted reference")
    return True
