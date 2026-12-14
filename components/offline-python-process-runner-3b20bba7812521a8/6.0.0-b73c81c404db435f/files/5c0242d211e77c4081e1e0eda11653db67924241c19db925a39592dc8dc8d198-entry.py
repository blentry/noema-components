"""Fixture entry for a digest-pinned subprocess run."""


def run(inputs, parameters):
    request = inputs["request"]
    return {"value": request["value"] * parameters["multiply_by"]}
