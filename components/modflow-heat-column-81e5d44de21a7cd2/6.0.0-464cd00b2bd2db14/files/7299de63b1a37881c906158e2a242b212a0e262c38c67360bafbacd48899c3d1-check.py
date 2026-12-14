"""Check the thermal boundary, sampling grid and reported analytical differences."""

import cmath
import math


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _values(row, size):
    return isinstance(row, list) and len(row) == size and all(_number(v) for v in row)


def _matches_summary(summary, times, depths, temperatures):
    # Solve the harmonic heat equation for the decaying complex wave number.
    omega = math.tau / 31536000
    capacity = 0.65 * 2630 * 800 + 0.35 * 1000 * 4174
    speed = 5e-7 * 1000 * 4174 / (2 * 1.503)
    wave = cmath.sqrt(speed**2 + 1j * omega * capacity / 1.503) - speed
    amplitudes = [5 * cmath.exp(-wave * z) for z in depths]
    errors = []
    for time, row in zip(times, temperatures, strict=True):
        phase = cmath.exp(1j * omega * time)
        for value, amplitude in zip(row, amplitudes, strict=True):
            errors.append(abs(value - (10 + (amplitude * phase).imag)))
    expected = {
        "rmse_c": math.hypot(*errors) / math.sqrt(len(errors)),
        "max_abs_error_c": max(errors),
    }
    return all(
        _number(summary[k]) and abs(summary[k] - value) <= 1e-8
        for k, value in expected.items()
    )


def check(outputs, parameters):
    try:
        if outputs["request"] != {"fixture": "ex-gwt-stallman"}:
            return False
        result = outputs["result"]
        if (
            result["normal_termination"] is not True
            or result["solver"] != "MODFLOW 6.6.1"
            or result["mf6_sha256"]
            != "b0e4f30e0bde8ae19f7541e55edeed74bb98f7a6bb5b6ce4c2879a0d2b7c5961"
            or result["fixture_sha256"]
            != "a7a689b1f1daa2b268908bef3fcebc3da7113bfe27401fa8e9006b343cae3a27"
        ):
            return False
        column = result["profile"]
        series = result["trajectory"]
        times = [525600 * p for p in range(1, 601)]
        depths = [0, 0.1] + [i / 2 for i in range(1, 119)]
        indices = [0, 1, 2, 10, 20, 40, 80, 119]
        probes = [depths[i] for i in indices]
        if (
            series["time_s"] != times
            or series["layer_indices"] != indices
            or not all(type(i) is int for i in series["layer_indices"])
            or not _values(series["depth_m"], 8)
            or series["depth_m"] != probes
            or not _values(column["depth_m"], 120)
            or column["depth_m"] != depths
            or column["time_s"] != 284349600
        ):
            return False
        profile = column["temperature_c"]
        samples = series["temperature_c"]
        if (
            not _values(profile, 120)
            or not isinstance(samples, list)
            or len(samples) != 600
        ):
            return False
        for step, row in enumerate(samples):
            # The imposed surface temperature is held at the period's start.
            boundary = round(10 + 5 * math.sin(math.tau * step / 60), 8)
            if not _values(row, 8) or abs(row[0] - boundary) > 1e-8:
                return False
        if any(abs(v - 10) > 1e-8 for v in samples[0]):
            return False
        if samples[times.index(column["time_s"])] != [profile[i] for i in indices]:
            return False

        diagnostics = result["analytical_discrepancy"]
        return (
            diagnostics["acceptance_threshold_applied"] is False
            and _matches_summary(diagnostics["trajectory"], times, probes, samples)
            and _matches_summary(
                diagnostics["profile"], [column["time_s"]], depths, [profile]
            )
        )
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
