"""Independent signal-chain and beat-reference audit."""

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


def _pinned_bytes(name: str) -> bytes:
    content = (_RESOURCES / name).read_bytes()
    if hashlib.sha256(content).hexdigest() != _HASHES[name]:
        raise ValueError("Reference asset digest mismatch")
    return content


def _source_samples(start: int, end: int) -> list[int]:
    header = _pinned_bytes("100.hea").decode("ascii").splitlines()
    if header[0].split() != ["100", "2", "360", "650000"]:
        raise ValueError("Unexpected signal record header")
    for lead_index, expected_lead in enumerate(("MLII", "V5")):
        signal_fields = header[lead_index + 1].split()
        if signal_fields[:5] != ["100.dat", "212", "200", "11", "1024"]:
            raise ValueError("Unexpected signal calibration metadata")
        if signal_fields[-1] != expected_lead:
            raise ValueError("Unexpected lead order")

    payload = _pinned_bytes("100.dat")
    samples = []
    for sample_number in range(start, end):
        first_byte, middle_byte, third_byte = payload[sample_number * 3 : sample_number * 3 + 3]
        ml = first_byte + (middle_byte % 16) * 256
        v5 = third_byte + (middle_byte // 16) * 256
        if ml >= 2048:
            ml -= 4096
        if v5 >= 2048:
            v5 -= 4096
        samples.append(ml)
    return samples


def _reference_samples() -> list[dict]:
    source = json.loads(_pinned_bytes("record-100-beat-annotations.json"))
    if source.get("record") != "100":
        raise ValueError("Unexpected reference annotation record")
    return source["beats"]


def _replay_front_end(input_millivolts: list[float], absolute_start: int, warmup_start: int) -> list[float]:
    sample_rate = 360.0
    high_pass_alpha = math.exp(-2.0 * math.pi * 0.5 / sample_rate)
    low_pass_alpha = math.exp(-2.0 * math.pi * 40.0 / sample_rate)
    old_input = 0.0
    old_high_pass = 0.0
    old_low_pass = 0.0
    output = []
    for local_index, physical_value in enumerate(input_millivolts):
        high_pass = high_pass_alpha * (old_high_pass + physical_value - old_input)
        old_input = physical_value
        old_high_pass = high_pass
        low_pass = low_pass_alpha * old_low_pass + (1.0 - low_pass_alpha) * high_pass
        old_low_pass = low_pass
        code = round(low_pass / 10.0 * 65536.0 + 32768.0)
        code = min(65535, max(0, code))
        if local_index >= absolute_start - warmup_start:
            output.append((code - 32768.0) * 10.0 / 65536.0)
    return output


def _events(signal: list[float], absolute_start: int) -> list[int]:
    peaks = []
    for index in range(1, len(signal) - 1):
        current = signal[index]
        if current < 0.35 or current < signal[index - 1] or current <= signal[index + 1]:
            continue
        if peaks and index - peaks[-1] < 90:
            if current > signal[peaks[-1]]:
                peaks[-1] = index
        else:
            peaks.append(index)
    return [absolute_start + peak for peak in peaks]


def _score(detections: list[int], references: list[dict], tolerance: float) -> dict:
    assigned = set()
    matches = []
    for event in detections:
        choices = [
            (abs(event - reference["sample_index"]), index, reference)
            for index, reference in enumerate(references)
            if index not in assigned and abs(event - reference["sample_index"]) <= tolerance
        ]
        if choices:
            error, index, reference = min(choices)
            assigned.add(index)
            matches.append(
                {
                    "detection_sample": event,
                    "reference_sample": reference["sample_index"],
                    "reference_symbol": reference["symbol"],
                    "time_error_ms": (event - reference["sample_index"]) * 1000.0 / 360.0,
                }
            )
    tp = len(matches)
    fp = len(detections) - tp
    fn = len(references) - tp
    precision = tp / len(detections) if detections else 0.0
    recall = tp / len(references) if references else 0.0
    f1 = 2.0 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "mean_absolute_event_time_error_ms": (
            sum(abs(match["time_error_ms"]) for match in matches) / tp if tp else None
        ),
        "event_matches": matches,
    }


def check(outputs: dict, parameters: dict) -> bool:
    del parameters
    try:
        request = outputs["request"]
        result = outputs["result"]
        start = request["start_sample"]
        count = request["sample_count"]
        tolerance_ms = request["match_tolerance_ms"]
        end = start + count
        if (
            not isinstance(start, int)
            or isinstance(start, bool)
            or start < 0
            or not isinstance(count, int)
            or isinstance(count, bool)
            or not 2 <= count <= 10800
            or isinstance(tolerance_ms, bool)
            or not isinstance(tolerance_ms, (int, float))
            or not math.isfinite(tolerance_ms)
            or not 0 < tolerance_ms <= 500
            or end > 650000
        ):
            return False
        if result["record"] != "100" or result["lead"] != "MLII" or result["sample_rate_hz"] != 360:
            return False
        if result["interpretation"] != "offline_signal_chain_test_only_non_clinical":
            return False
        warmup_start = max(0, start - 3600)
        raw = _source_samples(warmup_start, end)
        acquired = request["acquired_segment"]
        if not isinstance(acquired, dict):
            return False
        acquired_samples = acquired["samples"]
        if (
            acquired.get("record") != "100"
            or acquired.get("sampling_hz") != 360
            or acquired.get("signal_units") != "mV"
            or acquired.get("leads") != ["MLII", "V5"]
            or len(acquired_samples) != len(raw)
        ):
            return False
        physical_values = []
        for offset, (source_adc, sample) in enumerate(zip(raw, acquired_samples, strict=True)):
            if sample["sample_index"] != warmup_start + offset:
                return False
            expected_mv = (source_adc - 1024) / 200.0
            if not math.isclose(sample["leads_mV"]["MLII"], expected_mv, rel_tol=0.0, abs_tol=1e-12):
                return False
            physical_values.append(expected_mv)
        signal = _replay_front_end(physical_values, start, warmup_start)
        detections = _events(signal, start)
        references = [
            beat for beat in _reference_samples()
            if start <= beat["sample_index"] < end
        ]
        audited_score = _score(detections, references, request["match_tolerance_ms"] * 360.0 / 1000.0)

        detection_rows = result["detections"]
        if [row["sample_index"] for row in detection_rows] != detections:
            return False
        if any(not math.isclose(row["time_s"], row["sample_index"] / 360.0, rel_tol=0.0, abs_tol=1e-12) for row in detection_rows):
            return False
        if result["window"] != {"start_sample": start, "sample_count": count}:
            return False
        if result["reference_beat_count"] != len(references):
            return False
        symbols = sorted({beat["symbol"] for beat in references})
        if result["reference_symbol_counts"] != {
            symbol: sum(beat["symbol"] == symbol for beat in references)
            for symbol in symbols
        }:
            return False
        for key, expected in audited_score.items():
            actual = result[key]
            if key == "event_matches":
                if actual != expected:
                    return False
            elif expected is None:
                if actual is not None:
                    return False
            elif not isinstance(actual, (int, float)) or isinstance(actual, bool) or not math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-12):
                return False
        matched_detection_samples = {item["detection_sample"] for item in audited_score["event_matches"]}
        if result["unmatched_detection_samples"] != [
            sample for sample in detections if sample not in matched_detection_samples
        ]:
            return False
        matched_reference_samples = {item["reference_sample"] for item in audited_score["event_matches"]}
        unmatched_reference = [
            beat for beat in references if beat["sample_index"] not in matched_reference_samples
        ]
        if result["unmatched_reference_beats"] != unmatched_reference:
            return False

        front_end = result["analog_front_end"]
        if front_end["high_pass_cutoff_hz"] != 0.5 or front_end["low_pass_cutoff_hz"] != 40.0:
            return False
        if front_end["warmup_samples"] != start - warmup_start:
            return False
        adc = result["adc"]
        codes = [round(value / 10.0 * 65536.0 + 32768.0) for value in signal]
        saturated = sum(code <= 0 or code >= 65535 for code in codes)
        if adc["resolution_bits"] != 16 or adc["input_range_mV"] != [-5.0, 5.0]:
            return False
        if adc["saturation_sample_count"] != saturated:
            return False
        return result["detector"]["threshold_mV"] == 0.35 and result["detector"]["refractory_period_ms"] == 250.0
    except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError):
        return False
