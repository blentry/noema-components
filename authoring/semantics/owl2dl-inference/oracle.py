"""Compare with the separately stated mathematical expectations of the fixed cases."""


def check(inputs, parameters):
    result = inputs["report"]
    expected = parameters["reference"]
    return (
        result["status"] == expected["status"]
        and result["verdict"] == expected["verdict"]
        and result["query"] == parameters["query"]
        and result["scope"]["used"] == expected["used"]
        and result["scope"]["missing"] == expected.get("missing", [])
        and result["scope"]["scientific_scope"]
        == inputs["request"].get(
            "scientific_scope", "No domain applicability was supplied."
        )
        and inputs["request"].get("basis", "No caller-specific basis was supplied.")
        in result["basis"]
        and result["proof"] is None
        and bool(result["basis"])
    )
