"""Fixed rational guard-band expectations, independent of prediction code."""


def check(values, parameters):
    report = values["report"]
    return (
        report["decision"] == parameters["reference"]["decision"]
        and report["comparison"] == parameters["reference"]["comparison"]
        and report["physical_validation"]["verdict"] == "unknown"
    )
