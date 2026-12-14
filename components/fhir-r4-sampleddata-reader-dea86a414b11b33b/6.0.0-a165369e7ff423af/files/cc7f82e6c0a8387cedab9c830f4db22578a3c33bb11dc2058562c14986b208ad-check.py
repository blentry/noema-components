"""Independent FHIR SampledData layout, timing, and value checks."""

from __future__ import annotations

import math
import re


_QUALIFIERS = {"E": "error", "L": "below_detection_limit", "U": "above_detection_limit"}
_DECIMAL_PATTERN = re.compile(r"^[+-]?\d+(?:\.\d+)?$")


def check(outputs: dict, parameters: dict) -> bool:
    del parameters
    try:
        request = outputs["request"]
        result = outputs["result"]
        observation = request["observation"]
        start = request["start_sample"]
        count = request["sample_count"]
        if result["fhir_release"] != "R4" or result["interpretation"] != "data_transport_decode_only":
            return False
        if result["observation_id"] != observation.get("id") or result["status"] != observation["status"]:
            return False
        if result["observation_code"] != observation["code"]:
            return False
        if result["effective_date_time"] != observation.get("effectiveDateTime"):
            return False
        if result["slice_start_sample"] != start or result["slice_sample_count"] != count:
            return False
        if len(result["components"]) != len(observation["component"]):
            return False

        for source, decoded in zip(observation["component"], result["components"], strict=True):
            sampled = source["valueSampledData"]
            origin = sampled["origin"]["value"]
            factor = sampled.get("factor", 1)
            period = sampled["period"]
            dimensions = sampled["dimensions"]
            tokens = sampled["data"].split(" ")
            if any(not token for token in tokens) or any(
                character.isspace() and character != " " for character in sampled["data"]
            ):
                return False
            source_count = len(tokens) // dimensions
            if len(tokens) % dimensions or start + count > source_count:
                return False
            if "L" in tokens and "lowerLimit" not in sampled:
                return False
            if "U" in tokens and "upperLimit" not in sampled:
                return False
            if decoded["code"] != source["code"] or decoded["origin"] != sampled["origin"]:
                return False
            if decoded["factor"] != sampled.get("factor") or decoded["effective_factor"] != factor:
                return False
            if decoded["period_ms"] != period or decoded["dimensions"] != dimensions:
                return False
            if decoded["source_sample_count"] != source_count or len(decoded["samples"]) != count:
                return False
            for offset, sample in enumerate(decoded["samples"]):
                sample_index = start + offset
                if sample["sample_index"] != sample_index:
                    return False
                if not math.isclose(sample["offset_ms"], sample_index * period, rel_tol=0.0, abs_tol=1e-12):
                    return False
                expected_tokens = tokens[sample_index * dimensions : (sample_index + 1) * dimensions]
                if len(sample["values"]) != dimensions:
                    return False
                for raw, value in zip(expected_tokens, sample["values"], strict=True):
                    if value["raw"] != raw:
                        return False
                    if raw in _QUALIFIERS:
                        if value["value"] is not None or value["qualifier"] != _QUALIFIERS[raw]:
                            return False
                    else:
                        if not _DECIMAL_PATTERN.fullmatch(raw):
                            return False
                        expected = origin + float(raw) * factor
                        actual = value["value"]
                        if (
                            value["qualifier"] is not None
                            or not isinstance(actual, (int, float))
                            or isinstance(actual, bool)
                            or not math.isfinite(actual)
                            or not math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-12)
                        ):
                            return False
        return True
    except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError):
        return False
