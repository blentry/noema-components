"""Verify the delivered model against a frozen, hand-tabulated order."""

import json


def check(outputs, parameters):
    def exact(value):
        return json.dumps(value, sort_keys=True, allow_nan=False)

    return (
        parameters["scope"] == "factory-batch-model"
        and exact(outputs["request"]) == exact(parameters["inputs"]["request"])
        and exact(outputs["result"]) == exact(parameters["reference"])
    )
