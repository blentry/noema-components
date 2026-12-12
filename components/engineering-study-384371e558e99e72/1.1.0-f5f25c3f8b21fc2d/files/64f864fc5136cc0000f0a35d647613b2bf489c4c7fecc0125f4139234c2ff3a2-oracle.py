def check(outputs, parameters):
    result = outputs["result"]
    reference = parameters["reference"]
    return (
        outputs["request"] == parameters["inputs"]["request"]
        and set(reference)
        == {"status", "frontier", "conflicts", "findings", "affected", "recheck"}
        and all(result[k] == value for k, value in reference.items())
    )
