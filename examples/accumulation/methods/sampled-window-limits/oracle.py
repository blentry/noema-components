"""Compare all fields against the hand-traced synthetic qualification tables."""

from json import dumps


def check(outputs, parameters):
    try:
        return dumps(outputs["report"], sort_keys=True, allow_nan=False) == dumps(
            parameters["reference"], sort_keys=True, allow_nan=False
        )
    except (KeyError, TypeError, ValueError):
        return False
