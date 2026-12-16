"""Compare certified tariffs against fixed, externally worked alternatives."""


def check(outputs, parameters):
    try:
        r = outputs["result"]
        reference = dict(parameters["reference"])
        threshold = reference.pop("threshold", None)
        if threshold is not None:
            (request,) = r["optimal"]["questions"]
            if (
                request["given"] != {"urn:noema:concept:SecondDayWaterPriceThreshold": threshold}
                or request["condition"]["relation"] != "urn:noema:relation:at-least"
                or any(request["branches"][v]["verdict"] != v for v in ("pass", "fail"))
            ):
                return False
        elif any("condition" in q for q in r["optimal"].get("questions", [])):
            return False
        return (
            parameters["scope"] == "water-price-proof"
            and all(outputs[k] == v for k, v in parameters["inputs"].items())
            and {
                "cost": r["cost"],
                "all_prices": r["all_prices"]["verdict"],
                "optimal": r["optimal"]["verdict"],
                "counterexample": r["counterexample"],
                "tie": r["tie"],
            }
            == reference
        )
    except (AttributeError, KeyError, TypeError, ValueError):
        return False
