"""Check a delivered scientific report with its separately staged criterion."""

import criterion


def check(inputs, parameters):
    report = inputs["report"]
    supplied = {"request": report["request"], **report.get("inputs", {})}
    if report["scope"] != parameters["scope"]:
        return False
    if "request" in inputs and any(
        inputs.get(name) != value for name, value in supplied.items()
    ):
        return False
    result = criterion.check(
        {**supplied, "result": report["value"]}, {"inputs": supplied}
    )
    if type(result) is not bool:
        raise TypeError("A scientific invariant must return bool")
    return result
