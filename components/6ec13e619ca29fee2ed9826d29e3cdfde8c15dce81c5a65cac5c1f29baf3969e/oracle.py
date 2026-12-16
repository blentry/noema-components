"""Require exact agreement with unique, hand-derived primal and dual solutions."""

import json


def check(outputs, parameters):
    return (
        parameters["scope"] == "finite-linear-solve"
        and outputs["request"] == parameters["inputs"]["request"]
        and json.dumps(outputs["result"], sort_keys=True)
        == json.dumps(parameters["reference"], sort_keys=True)
    )
