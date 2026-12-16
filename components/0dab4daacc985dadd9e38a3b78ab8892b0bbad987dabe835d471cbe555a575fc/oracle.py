"""Inspect the independent accounting example, including its fixed-action bounds."""

import math


def check(outputs, parameters):
    try:
        r, ref = outputs["result"], parameters["reference"]
        v = r["model"]["variables"]["b1"]
        return (
            parameters["scope"] == "water-horizon-model"
            and all(outputs[k] == parameters["inputs"][k] for k in ("request", "price"))
            and [v["lower"], v["upper"]] == ref["first_purchase_bounds"]
            and r["schedule"] == ref["schedule"]
            and all(
                math.isclose(a, b, abs_tol=1e-9)
                for a, b in zip(r["storage_m3"], ref["storage_m3"], strict=True)
            )
        )
    except (KeyError, TypeError, ValueError):
        return False
