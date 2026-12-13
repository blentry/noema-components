"""Compare the independent arithmetic probe and the complete expected file set."""


def check(outputs, parameters):
    try:
        actual = outputs["result"]
        reference = parameters["reference"]
        return (actual["observed"] == reference["observed"]
                and sorted(actual["manifest"]["digests"]) == reference["members"]
                and actual["filename"] == parameters["inputs"]["request"]["filename"])
    except (KeyError, TypeError):
        return False
