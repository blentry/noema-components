"""Offline reader for the pinned MIT-BIH record 100, WFDB format 212."""

from __future__ import annotations

import math
import hashlib
from pathlib import Path


_RESOURCE_DIR = Path(__file__).resolve().parent / "resources"
_EXPECTED_HEADER = {
    "record": "100",
    "channels": 2,
    "sampling_hz": 360,
    "sample_count": 650000,
    "leads": ("MLII", "V5"),
    "format": "212",
    "gain": 200.0,
    "adc_zero": 1024,
    "resolution_bits": 11,
}
_RESOURCE_SHA256 = {
    "100.dat": "b2ea3c250e56e48f4b7b90697832b8ecd1afa1e0bb31f2dcfea4ed6e1075a639",
    "100.hea": "60ebc904c7bf3e04d142638d3fd5c903e8dc9f10f1ea3264e07926aa089ee75e",
}


def _read_pinned_file(name: str) -> bytes:
    content = (_RESOURCE_DIR / name).read_bytes()
    if hashlib.sha256(content).hexdigest() != _RESOURCE_SHA256[name]:
        raise ValueError(f"Pinned resource digest mismatch: {name}")
    return content


def _read_header() -> tuple[int, tuple[str, str], float, int, int]:
    lines = _read_pinned_file("100.hea").decode("ascii").splitlines()
    if len(lines) < 3 or any(line and not line.startswith("#") for line in lines[3:]):
        raise ValueError("Pinned record header must contain one record line, two signal lines, and optional comments")
    lines = lines[:3]

    record_fields = lines[0].split()
    if len(record_fields) != 4:
        raise ValueError("Unsupported WFDB record header")
    record, channel_count, sampling_hz, sample_count = record_fields
    if (
        record != _EXPECTED_HEADER["record"]
        or int(channel_count) != _EXPECTED_HEADER["channels"]
        or float(sampling_hz) != _EXPECTED_HEADER["sampling_hz"]
        or int(sample_count) != _EXPECTED_HEADER["sample_count"]
    ):
        raise ValueError("Record header differs from the pinned record specification")

    leads = []
    for line in lines[1:]:
        fields = line.split()
        if len(fields) != 9:
            raise ValueError("Unsupported WFDB signal header")
        if fields[0] != "100.dat" or fields[1] != _EXPECTED_HEADER["format"]:
            raise ValueError("Unsupported WFDB signal file or format")
        if float(fields[2]) != _EXPECTED_HEADER["gain"]:
            raise ValueError("Unexpected ADC gain")
        if int(fields[3]) != _EXPECTED_HEADER["resolution_bits"]:
            raise ValueError("Unexpected ADC resolution")
        if int(fields[4]) != _EXPECTED_HEADER["adc_zero"]:
            raise ValueError("Unexpected ADC zero")
        leads.append(fields[8])

    if tuple(leads) != _EXPECTED_HEADER["leads"]:
        raise ValueError("Unexpected signal lead order")

    return (
        int(sample_count),
        (leads[0], leads[1]),
        _EXPECTED_HEADER["gain"],
        _EXPECTED_HEADER["adc_zero"],
        _EXPECTED_HEADER["sampling_hz"],
    )


def _signed_12_bit(value: int) -> int:
    return value - 4096 if value & 0x800 else value


def run(inputs: dict, parameters: dict) -> dict:
    """Return a time-stamped, physical-unit slice of record 100."""
    del parameters
    request = inputs["request"]
    if not isinstance(request, dict) or set(request) != {"record", "start_sample", "sample_count"}:
        raise ValueError("request must contain record, start_sample, and sample_count only")
    if request["record"] != "100":
        raise ValueError("Only pinned MIT-BIH record 100 is available")

    start_sample = request["start_sample"]
    sample_count = request["sample_count"]
    if isinstance(start_sample, bool) or not isinstance(start_sample, int) or start_sample < 0:
        raise ValueError("start_sample must be a non-negative integer")
    if isinstance(sample_count, bool) or not isinstance(sample_count, int) or not 1 <= sample_count <= 14400:
        raise ValueError("sample_count must be an integer from 1 through 14400")

    record_samples, leads, gain, adc_zero, sampling_hz = _read_header()
    if start_sample + sample_count > record_samples:
        raise ValueError("Requested segment extends beyond the record")

    signal_bytes = _read_pinned_file("100.dat")
    expected_size = record_samples * 3
    if len(signal_bytes) != expected_size:
        raise ValueError("Pinned signal file has an unexpected length")

    decoded = []
    for sample_index in range(start_sample, start_sample + sample_count):
        offset = sample_index * 3
        first, packed, second = signal_bytes[offset : offset + 3]
        adc_values = (
            _signed_12_bit(first | ((packed & 0x0F) << 8)),
            _signed_12_bit(second | ((packed & 0xF0) << 4)),
        )
        leads_mv = {
            lead: (adc - adc_zero) / gain
            for lead, adc in zip(leads, adc_values, strict=True)
        }
        decoded.append(
            {
                "sample_index": sample_index,
                "time_s": round(sample_index / sampling_hz, 9),
                "leads_mV": leads_mv,
            }
        )

    return {
        "result": {
            "record": "100",
            "sampling_hz": sampling_hz,
            "signal_units": "mV",
            "leads": list(leads),
            "samples": decoded,
        }
    }
