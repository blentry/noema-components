"""Compare the numerical trajectory to frozen, independently read MF6 values."""

from math import isfinite


def _finite(value):
    return type(value) in (int, float) and isfinite(value)


def _row(actual, expected, size, atol):
    return (
        isinstance(actual, list)
        and isinstance(expected, list)
        and len(actual) == len(expected) == size
        and all(
            _finite(a) and _finite(e) and abs(a - e) <= atol
            for a, e in zip(actual, expected)
        )
    )


def check(outputs, parameters):
    try:
        atol = parameters.get("atol", 1e-8)
        rtol = parameters.get("rtol", 0)
        if (
            parameters["scope"] != "modflow-heat-column"
            or parameters["inputs"] != {"request": {"fixture": "ex-gwt-stallman"}}
            or outputs["request"] != parameters["inputs"]["request"]
            or not _finite(atol)
            or not 0 <= atol <= 1e-8
            or not _finite(rtol)
            or rtol != 0
        ):
            return False
        result = outputs["result"]
        reference = parameters["reference"]
        if result["normal_termination"] is not True or set(reference) != {
            "trajectory",
            "profile",
        }:
            return False
        series, expected = result["trajectory"], reference["trajectory"]
        profile, column = result["profile"], reference["profile"]
        if (
            not _row(series["layer_indices"], expected["layer_indices"], 8, 0)
            or not _row(series["time_s"], expected["time_s"], 600, 0)
            or not _row(series["depth_m"], expected["depth_m"], 8, 0)
            or profile["time_s"] != column["time_s"]
            or column["time_s"] != 284349600
            or not _row(profile["depth_m"], column["depth_m"], 120, 0)
            or not _row(profile["temperature_c"], column["temperature_c"], 120, atol)
        ):
            return False
        samples, anchors = series["temperature_c"], expected["temperature_c"]
        return (
            isinstance(samples, list)
            and isinstance(anchors, list)
            and len(samples) == len(anchors) == 600
            and all(_row(row, target, 8, atol) for row, target in zip(samples, anchors))
        )
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
