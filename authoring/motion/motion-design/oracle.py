from math import isclose


def check(outputs, parameters):
    def matches(actual, reference):
        if isinstance(reference, list):
            return len(actual) == len(reference) and all(matches(x, y) for x, y in zip(actual, reference))
        return isclose(actual, reference, rel_tol=0.0, abs_tol=parameters["atol"])

    cert = outputs["result"]["certificate"]
    return all(matches(cert[key], value) for key, value in parameters["reference"].items())
