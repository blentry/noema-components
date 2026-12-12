"""Replay a fixed ECG sample through a simple analog-front-end model and detector."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path


_RESOURCES = Path(__file__).resolve().parent / "resources"
_HASHES = {
    "100.dat": "b2ea3c250e56e48f4b7b90697832b8ecd1afa1e0bb31f2dcfea4ed6e1075a639",
    "100.hea": "60ebc904c7bf3e04d142638d3fd5c903e8dc9f10f1ea3264e07926aa089ee75e",
    "record-100-beat-annotations.json": "d77a5ad6acafd4bb8144438946f472846d29873159441970165751cdcb6c15dc",
}
_FS = 360
_GAIN = 200.0
_ADC_ZERO = 1024
_CHANNEL = 0
_HP_CUTOFF_HZ = 0.5
_LP_CUTOFF_HZ = 40.0
_ADC_BITS = 16
_ADC_RANGE_MV = 5.0
_THRESHOLD_MV = 0.35
_REFRACTORY_SAMPLES = 90


def _read_resource(name: str) -> bytes:
    content = (_RESOURCES / name).read_bytes()
    if hashlib.sha256(content).hexdigest() != _HASHES[name]:
        raise ValueError(f"Pinned signal-chain resource digest mismatch: {name}")
    return content


def _read_signal(start: int, end: int) -> list[int]:
    header = _read_resource("100.hea").decode("ascii").splitlines()
    fields = header[0].split()
    if fields != ["100", "2", "360", "650000"]:
        raise ValueError("Unexpected pinned record header")
    for index, line in enumerate(header[1:3]):
        signal = line.split()
        expected_lead = "MLII" if index == 0 else "V5"
        if signal[0:5] != ["100.dat", "212", "200", "11", "1024"] or signal[-1] != expected_lead:
            raise ValueError("Unexpected pinned WFDB signal metadata")

    raw = _read_resource("100.dat")
    values = []
    for index in range(start, end):
        offset = index * 3
        first, packed, second = raw[offset : offset + 3]
        low = first | ((packed & 0x0F) << 8)
        high = second | ((packed & 0xF0) << 4)
        if low & 0x800:
            low -= 4096
        if high & 0x800:
            high -= 4096
        values.append((low, high)[_CHANNEL])
    return values


def _read_annotations() -> list[dict]:
    document = json.loads(_read_resource("record-100-beat-annotations.json"))
    if document.get("record") != "100":
        raise ValueError("Unexpected annotation record")
    beats = document["beats"]
    samples = [item["sample_index"] for item in beats]
    if any(not isinstance(sample, int) or sample < 0 for sample in samples):
        raise ValueError("Invalid pinned beat annotation")
    if any(right <= left for left, right in zip(samples, samples[1:])):
        raise ValueError("Pinned beat annotation samples must be increasing")
    return beats


def _quantize(sample_mv: float) -> tuple[int, float]:
    full_scale_codes = 1 << _ADC_BITS
    raw = round(sample_mv / (2.0 * _ADC_RANGE_MV) * full_scale_codes + full_scale_codes / 2)
    code = max(0, min(full_scale_codes - 1, raw))
    reconstructed = (code - full_scale_codes / 2) * (2.0 * _ADC_RANGE_MV) / full_scale_codes
    return code, reconstructed


def _run_front_end_window(input_millivolts: list[float], scored_start_offset: int) -> list[float]:
    dt = 1.0 / _FS
    high_pass_a = math.exp(-2.0 * math.pi * _HP_CUTOFF_HZ * dt)
    low_pass_a = math.exp(-2.0 * math.pi * _LP_CUTOFF_HZ * dt)
    previous_input = 0.0
    previous_high_pass = 0.0
    previous_low_pass = 0.0
    quantized = []

    for local_index, physical_mv in enumerate(input_millivolts):
        high_pass = high_pass_a * (previous_high_pass + physical_mv - previous_input)
        previous_input = physical_mv
        previous_high_pass = high_pass
        low_pass = low_pass_a * previous_low_pass + (1.0 - low_pass_a) * high_pass
        previous_low_pass = low_pass
        if local_index >= scored_start_offset:
            _, recovered = _quantize(low_pass)
            quantized.append(recovered)
    return quantized


def _detect_peaks(signal: list[float]) -> list[int]:
    peaks = []
    for index in range(1, len(signal) - 1):
        if signal[index] < _THRESHOLD_MV or signal[index] < signal[index - 1] or signal[index] <= signal[index + 1]:
            continue
        if peaks and index - peaks[-1] < _REFRACTORY_SAMPLES:
            if signal[index] > signal[peaks[-1]]:
                peaks[-1] = index
        else:
            peaks.append(index)
    return peaks


def run(inputs: dict, parameters: dict) -> dict:
    del parameters
    request = inputs["request"]
    if not isinstance(request, dict) or set(request) != {
        "start_sample", "sample_count", "match_tolerance_ms", "acquired_segment"
    }:
        raise ValueError("request must contain a window, match tolerance, and acquired_segment")
    start = request["start_sample"]
    count = request["sample_count"]
    tolerance_ms = request["match_tolerance_ms"]
    if isinstance(start, bool) or not isinstance(start, int) or start < 0:
        raise ValueError("start_sample must be a non-negative integer")
    if isinstance(count, bool) or not isinstance(count, int) or not 2 <= count <= 10800:
        raise ValueError("sample_count must be from 2 through 10800")
    if isinstance(tolerance_ms, bool) or not isinstance(tolerance_ms, (int, float)) or not 0 < tolerance_ms <= 500:
        raise ValueError("match_tolerance_ms must be positive and no greater than 500")

    end = start + count
    acquired = request["acquired_segment"]
    if (
        not isinstance(acquired, dict)
        or acquired.get("record") != "100"
        or acquired.get("sampling_hz") != _FS
        or acquired.get("signal_units") != "mV"
        or acquired.get("leads") != ["MLII", "V5"]
        or not isinstance(acquired.get("samples"), list)
    ):
        raise ValueError("acquired_segment must be an MIT-BIH record 100 playback result")
    acquired_samples = acquired["samples"]
    if not acquired_samples:
        raise ValueError("acquired_segment cannot be empty")
    warmup_start = acquired_samples[0].get("sample_index")
    if isinstance(warmup_start, bool) or not isinstance(warmup_start, int) or warmup_start < 0:
        raise ValueError("acquired_segment must start at a valid absolute sample index")
    if warmup_start > start or start - warmup_start > 10 * _FS:
        raise ValueError("acquired_segment must include no more than 10 seconds of filter warmup")
    if warmup_start + len(acquired_samples) != end:
        raise ValueError("acquired_segment must end at the requested window boundary")
    input_millivolts = []
    for expected_index, sample in enumerate(acquired_samples, start=warmup_start):
        if sample.get("sample_index") != expected_index:
            raise ValueError("acquired_segment sample indices must be contiguous")
        lead_values = sample.get("leads_mV")
        if not isinstance(lead_values, dict) or set(lead_values) != {"MLII", "V5"}:
            raise ValueError("acquired_segment must preserve both ECG leads")
        value = lead_values["MLII"]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("Acquired MLII samples must be finite mV values")
        input_millivolts.append(float(value))
    signal = _run_front_end_window(input_millivolts, start - warmup_start)
    detections = [start + peak for peak in _detect_peaks(signal)]

    tolerance_samples = tolerance_ms * _FS / 1000.0
    reference = [beat for beat in _read_annotations() if start <= beat["sample_index"] < end]
    matched_reference = set()
    matches = []
    for detection in detections:
        available = [
            (abs(detection - beat["sample_index"]), position, beat)
            for position, beat in enumerate(reference)
            if position not in matched_reference
            and abs(detection - beat["sample_index"]) <= tolerance_samples
        ]
        if available:
            error, position, annotation = min(available, key=lambda candidate: candidate[0])
            matched_reference.add(position)
            matches.append(
                {
                    "detection_sample": detection,
                    "reference_sample": annotation["sample_index"],
                    "reference_symbol": annotation["symbol"],
                    "time_error_ms": (detection - annotation["sample_index"]) * 1000.0 / _FS,
                }
            )

    true_positives = len(matches)
    false_positives = len(detections) - true_positives
    false_negatives = len(reference) - true_positives
    matched_detections = {match["detection_sample"] for match in matches}
    unmatched_detections = [sample for sample in detections if sample not in matched_detections]
    matched_reference_samples = {match["reference_sample"] for match in matches}
    unmatched_reference = [
        beat for beat in reference if beat["sample_index"] not in matched_reference_samples
    ]
    precision = true_positives / len(detections) if detections else 0.0
    recall = true_positives / len(reference) if reference else 0.0
    f1 = 2.0 * precision * recall / (precision + recall) if precision + recall else 0.0
    quantized = [round(value / (2.0 * _ADC_RANGE_MV) * (1 << _ADC_BITS) + (1 << (_ADC_BITS - 1))) for value in signal]
    saturation_count = sum(code in (0, (1 << _ADC_BITS) - 1) for code in quantized)

    return {
        "result": {
            "record": "100",
            "lead": "MLII",
            "sample_rate_hz": _FS,
            "analog_front_end": {
                "high_pass_cutoff_hz": _HP_CUTOFF_HZ,
                "low_pass_cutoff_hz": _LP_CUTOFF_HZ,
                "high_pass_model": "y[n] = a * (y[n-1] + x[n] - x[n-1]), a = exp(-2*pi*fc/fs)",
                "low_pass_model": "y[n] = a * y[n-1] + (1-a) * x[n], a = exp(-2*pi*fc/fs)",
                "warmup_samples": start - warmup_start,
            },
            "adc": {
                "resolution_bits": _ADC_BITS,
                "input_range_mV": [-_ADC_RANGE_MV, _ADC_RANGE_MV],
                "quantization_step_mV": 2.0 * _ADC_RANGE_MV / (1 << _ADC_BITS),
                "saturation_sample_count": saturation_count,
            },
            "detector": {
                "algorithm": "positive threshold local maximum with refractory replacement",
                "threshold_mV": _THRESHOLD_MV,
                "refractory_period_ms": _REFRACTORY_SAMPLES * 1000.0 / _FS,
            },
            "window": {"start_sample": start, "sample_count": count},
            "detections": [
                {"sample_index": sample, "time_s": sample / _FS}
                for sample in detections
            ],
            "reference_beat_count": len(reference),
            "reference_symbol_counts": {
                symbol: sum(beat["symbol"] == symbol for beat in reference)
                for symbol in sorted({beat["symbol"] for beat in reference})
            },
            "true_positives": true_positives,
            "false_positives": false_positives,
            "false_negatives": false_negatives,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "mean_absolute_event_time_error_ms": (
                sum(abs(item["time_error_ms"]) for item in matches) / len(matches) if matches else None
            ),
            "event_matches": matches,
            "unmatched_detection_samples": unmatched_detections,
            "unmatched_reference_beats": unmatched_reference,
            "interpretation": "offline_signal_chain_test_only_non_clinical",
        }
    }
