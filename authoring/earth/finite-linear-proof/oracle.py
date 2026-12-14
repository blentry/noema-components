"""Compare each decision and its supporting numbers with frozen analytic cases."""

import json


def check(outputs, parameters):
    return (
        parameters["scope"] == "finite-linear-proof"
        and all(
            outputs[name] == parameters["inputs"][name]
            for name in ("request", "candidate")
        )
        and json.dumps(outputs["result"], sort_keys=True)
        == json.dumps(parameters["reference"], sort_keys=True)
    )
