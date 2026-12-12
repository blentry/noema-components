"""Structural and signal-unit invariants for an ECG playback result."""

from __future__ import annotations

import math


def check(outputs: dict, parameters: dict) -> bool:
    del parameters
    try:
        request = outputs["request"]
        result = outputs["result"]
        samples = result["samples"]
        leads = result["leads"]
        sampling_hz = result["sampling_hz"]
        start_sample = request["start_sample"]
        requested_count = request["sample_count"]
    except (KeyError, TypeError):
        return False

    if result.get("record") != request.get("record") or result.get("signal_units") != "mV":
        return False
    if result["record"] != "100" or sampling_hz != 360:
        return False
    if leads != ["MLII", "V5"] or not 1 <= requested_count <= 14400 or len(samples) != requested_count:
        return False

    for offset, sample in enumerate(samples):
        if sample.get("sample_index") != start_sample + offset:
            return False
        expected_time = sample["sample_index"] / sampling_hz
        if not math.isclose(sample.get("time_s"), expected_time, rel_tol=0.0, abs_tol=5e-10):
            return False
        values = sample.get("leads_mV")
        if not isinstance(values, dict) or set(values) != set(leads):
            return False
        for value in values.values():
            if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
                return False
            adc = value * 200.0 + 1024.0
            if not 0 <= adc <= 2047 or not math.isclose(adc, round(adc), rel_tol=0.0, abs_tol=1e-8):
                return False
    return True
