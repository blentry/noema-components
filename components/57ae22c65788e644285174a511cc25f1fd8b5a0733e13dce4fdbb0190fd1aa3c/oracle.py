"""Fixed-case references do not execute or import the inspected source."""


def check(values, parameters):
    report = values["report"]

    def contains(actual, expected):
        if isinstance(expected, dict):
            return isinstance(actual, dict) and all(
                key in actual and contains(actual[key], value)
                for key, value in expected.items()
            )
        return actual == expected

    return contains(report, parameters["reference"])
