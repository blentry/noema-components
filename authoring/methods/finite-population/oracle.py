"""Exact fixed probabilities are stated separately from either counting program."""


def check(values, parameters):
    report, reference = values["report"], parameters["reference"]
    return (
        report["decision"]["verdict"] == reference["verdict"]
        and all(
            report["certificate"][key] == value
            for key, value in reference["certificate"].items()
        )
        and (
            len(report["decision"].get("conditions", [])) == 2
            if reference["verdict"] == "pass"
            else "conditions" not in report["decision"]
        )
    )
