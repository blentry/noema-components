"""Check the two hand-computed budget exercises without calling the implementation."""


def check(outputs, parameters):
    try:
        result, reference = outputs["result"], parameters["reference"]
        return (
            parameters["scope"] == "storage-cost-ceiling"
            and all(outputs[k] == parameters["inputs"][k] for k in ("request", "bill"))
            and result["decision"]["verdict"] == reference["verdict"]
            and all(
                type(result[k]) in (int, float) and result[k] == reference[k]
                for k in ("active_cost", "max_active_cost", "headroom")
            )
        )
    except (KeyError, TypeError):
        return False
