"""Decode FHIR R4 Observation.component SampledData windows."""

from __future__ import annotations

import math
import re


_SPECIAL_VALUES = {
    "E": "error",
    "L": "below_detection_limit",
    "U": "above_detection_limit",
}
_DECIMAL_PATTERN = re.compile(r"^[+-]?\d+(?:\.\d+)?$")


def _finite_number(value, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return float(value)


def _decode_token(token: str, origin: float, factor: float) -> dict:
    if token in _SPECIAL_VALUES:
        return {"raw": token, "value": None, "qualifier": _SPECIAL_VALUES[token]}
    if not _DECIMAL_PATTERN.fullmatch(token):
        raise ValueError(f"Unsupported SampledData token: {token!r}")
    raw_value = float(token)
    decoded = origin + raw_value * factor
    if not math.isfinite(decoded):
        raise ValueError("Decoded SampledData value exceeds the finite numeric range")
    return {"raw": token, "value": decoded, "qualifier": None}


def _decode_component(component: dict, start_sample: int, sample_count: int) -> dict:
    code = component.get("code")
    sampled = component.get("valueSampledData")
    if not isinstance(code, dict) or not isinstance(sampled, dict):
        raise ValueError("Each Observation component must contain code and valueSampledData")

    origin = sampled.get("origin")
    if not isinstance(origin, dict) or "value" not in origin:
        raise ValueError("SampledData.origin.value is required")
    origin_value = _finite_number(origin["value"], "origin.value")
    period_ms = _finite_number(sampled.get("period"), "period")
    if period_ms <= 0:
        raise ValueError("SampledData.period must be positive")
    dimensions = sampled.get("dimensions")
    if isinstance(dimensions, bool) or not isinstance(dimensions, int) or dimensions <= 0:
        raise ValueError("SampledData.dimensions must be a positive integer")
    factor = _finite_number(sampled.get("factor", 1), "factor")
    data = sampled.get("data")
    if not isinstance(data, str) or not data.strip():
        raise ValueError("SampledData.data must contain encoded samples")

    tokens = data.split(" ")
    if any(not token for token in tokens) or any(character.isspace() and character != " " for character in data):
        raise ValueError("SampledData.data values must be separated by single spaces")
    if len(tokens) % dimensions != 0:
        raise ValueError("Interlaced SampledData token count must be divisible by dimensions")
    if "L" in tokens and "lowerLimit" not in sampled:
        raise ValueError("SampledData lowerLimit is required when an L marker is present")
    if "U" in tokens and "upperLimit" not in sampled:
        raise ValueError("SampledData upperLimit is required when a U marker is present")
    source_sample_count = len(tokens) // dimensions
    if start_sample + sample_count > source_sample_count:
        raise ValueError("Requested sample window extends beyond a component")

    samples = []
    for sample_index in range(start_sample, start_sample + sample_count):
        first = sample_index * dimensions
        values = [
            _decode_token(tokens[token_index], origin_value, factor)
            for token_index in range(first, first + dimensions)
        ]
        samples.append(
            {
                "sample_index": sample_index,
                "offset_ms": sample_index * period_ms,
                "values": values,
            }
        )

    output = {
        "code": code,
        "origin": origin,
        "factor": sampled.get("factor"),
        "effective_factor": factor,
        "period_ms": period_ms,
        "dimensions": dimensions,
        "source_sample_count": source_sample_count,
        "samples": samples,
    }
    for field in ("lowerLimit", "upperLimit"):
        if field in sampled:
            output[field] = sampled[field]
    return output


def run(inputs: dict, parameters: dict) -> dict:
    del parameters
    request = inputs["request"]
    if not isinstance(request, dict) or set(request) != {
        "observation", "start_sample", "sample_count"
    }:
        raise ValueError("request must contain observation, start_sample, and sample_count only")

    observation = request["observation"]
    if not isinstance(observation, dict) or observation.get("resourceType") != "Observation":
        raise ValueError("observation must be a FHIR R4 Observation resource")
    if not isinstance(observation.get("status"), str) or not isinstance(observation.get("code"), dict):
        raise ValueError("Observation.status and Observation.code are required")
    components = observation.get("component")
    if not isinstance(components, list) or not components:
        raise ValueError("Observation.component must contain sampled data components")

    start_sample = request["start_sample"]
    sample_count = request["sample_count"]
    if isinstance(start_sample, bool) or not isinstance(start_sample, int) or start_sample < 0:
        raise ValueError("start_sample must be a non-negative integer")
    if isinstance(sample_count, bool) or not isinstance(sample_count, int) or sample_count <= 0:
        raise ValueError("sample_count must be a positive integer")

    decoded_components = [
        _decode_component(component, start_sample, sample_count)
        for component in components
    ]
    result = {
        "fhir_release": "R4",
        "observation_id": observation.get("id"),
        "status": observation["status"],
        "observation_code": observation["code"],
        "effective_date_time": observation.get("effectiveDateTime"),
        "slice_start_sample": start_sample,
        "slice_sample_count": sample_count,
        "components": decoded_components,
        "interpretation": "data_transport_decode_only",
    }
    return {"result": result}
