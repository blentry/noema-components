"""Adapt a fixed case to a domain comparator. Verify its sensitivity to a corrupt reference."""

from . import comparator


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


def check(outputs, parameters):
    report = outputs["report"]
    request = parameters["inputs"]["request"]
    extras = {k: v for k, v in parameters["inputs"].items() if k != "request"}
    if report.get("inputs", {}) != extras:
        return False
    if parameters["scope"] != parameters["case_scope"]:
        raise ValueError("The fixed case and the comparator refer to different scopes")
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
    supplied = {"request": actual, **extras}
    values = {**supplied, "result": report["value"]}
    params = {
        **parameters,
        "inputs": supplied,
        "scope": parameters["comparison"],
    }
    if comparator.check(values, params) is not True:
        return False
    damaged = corrupt(params["reference"])
    try:
        rejected = comparator.check(values, dict(params, reference=damaged)) is False
    except (ValueError, KeyError, IndexError):
        rejected = True
    if not rejected:
        raise ValueError("The comparator accepted a corrupt reference")
    return {"passed": True, "scope": parameters["scope"]}
