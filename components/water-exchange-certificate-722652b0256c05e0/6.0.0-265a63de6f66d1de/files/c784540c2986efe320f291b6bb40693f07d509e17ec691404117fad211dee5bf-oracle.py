"""Reference prices come from direct exchange costs for two fixed states."""


def check(outputs, parameters):
    try:
        result = outputs["result"]
        return (
            parameters["scope"] == "water-exchange-certificate"
            and all(
                outputs[k] == parameters["inputs"][k] for k in ("request", "schedule")
            )
            and parameters["reference"]
            == {k: result[k] for k in ("cost_form", "optimal_prices", "corners")}
            and result["supply"]["verdict"] == result["feasible"]["verdict"] == "pass"
        )
    except (KeyError, TypeError):
        return False
