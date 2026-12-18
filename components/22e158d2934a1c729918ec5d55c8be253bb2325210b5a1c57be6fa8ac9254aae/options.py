"""Use a supplied optional value exactly when it is present."""


def select(inputs, parameters):
    return {name: value is not None for name, value in inputs.items()}


def check_goal(inputs, parameters):
    verdict = inputs["verification"]["value"]["decision"]["verdict"]
    if inputs["goal"] == "evaluate":
        return verdict in {"pass", "fail"}
    return inputs["goal"] == "obtain_compliant" and verdict == "pass"
