"""Replay the signal-chain events through a monitored serial link and display gate."""

from binascii import crc_hqx
from math import isclose
from struct import pack, unpack

RATE = 360
FRAMES = 30


def _overrides(request):
    if not isinstance(request, dict) or set(request) != {"start_sample", "overrides"}:
        raise ValueError("Expected start_sample and frame overrides")
    start = request["start_sample"]
    if type(start) is not int or start not in (3600, 65000, 544792):
        raise ValueError("Unsupported replay window")
    if not isinstance(request["overrides"], list):
        raise TypeError("Expected a list of overrides")
    edits = {}
    previous = -1
    for row in request["overrides"]:
        if not isinstance(row, dict) or set(row) - {"frame", "rail_mv", "link", "ack"}:
            raise ValueError("Unexpected frame override")
        seq = row.get("frame")
        if type(seq) is not int or not previous < seq < FRAMES:
            raise ValueError("Frame numbers must increase strictly from 0 through 29")
        rail = row.get("rail_mv", 3300)
        if type(rail) is not int or not 0 <= rail <= 5000:
            raise ValueError("The monitor accepts integer mV from 0 through 5000")
        if "link" in row and row["link"] not in ("drop", "duplicate", "bit_flip", "v2"):
            raise ValueError("Unknown link perturbation")
        if seq == 0 and row.get("link") == "duplicate":
            raise ValueError("Frame 0 has no predecessor")
        if "ack" in row and row["ack"] not in ("operator", "observer"):
            raise ValueError("Unknown bench role")
        edits[seq] = row
        previous = seq
    return edits


def _measurement(start, upstream):
    front = upstream["analog_front_end"]
    adc = upstream["adc"]
    detector = upstream["detector"]
    if (
        upstream["record"] != "100" or upstream["lead"] != "MLII" or upstream["sample_rate_hz"] != RATE
        or upstream["window"] != {"start_sample": start, "sample_count": FRAMES * RATE}
        or upstream["interpretation"] != "offline_signal_chain_test_only_non_clinical"
        or front["warmup_samples"] != 3600 or front["high_pass_cutoff_hz"] != 0.5
        or front["low_pass_cutoff_hz"] != 40 or adc["resolution_bits"] != 16
        or adc["input_range_mV"] != [-5, 5] or adc["quantization_step_mV"] != 10 / 65536
        or detector["threshold_mV"] != 0.35 or detector["refractory_period_ms"] != 250
    ):
        raise ValueError("Incompatible acquisition, signal chain or window")
    saturated = adc["saturation_sample_count"]
    if type(saturated) is not int or not 0 <= saturated <= RATE * FRAMES:
        raise ValueError("Invalid saturation count")

    samples = []
    for detection in upstream["detections"]:
        sample = detection["sample_index"]
        if (
            type(sample) is not int or not start <= sample < start + RATE * FRAMES
            or (samples and sample - samples[-1] < 90)
            or not isclose(detection["time_s"], sample / RATE, rel_tol=0, abs_tol=1e-12)
        ):
            raise ValueError("Invalid sample index, separation or timestamp")
        samples.append(sample)

    errors = []
    matched = []
    annotations = []
    for pair in upstream["event_matches"]:
        position = pair["reference_sample"]
        event = pair["detection_sample"]
        if type(position) is not int or type(event) is not int or not start <= position < start + RATE * FRAMES:
            raise ValueError("Invalid event pair")
        offset = event - position
        if abs(offset) * 1000 > 80 * RATE or not isclose(
            pair["time_error_ms"], offset * 1000 / RATE, abs_tol=1e-12, rel_tol=0
        ):
            raise ValueError("Event pair outside the reference window")
        annotations.append(position)
        matched.append(event)
        errors.append(abs(offset))
    extra = upstream["unmatched_detection_samples"]
    missed = [beat["sample_index"] for beat in upstream["unmatched_reference_beats"]]
    if (
        sorted(matched + extra) != samples
        or len(set(annotations + missed)) != len(annotations) + len(missed)
        or upstream["true_positives"] != len(matched)
        or upstream["false_positives"] != len(extra)
        or upstream["false_negatives"] != len(missed)
        or upstream["reference_beat_count"] != len(annotations) + len(missed)
    ):
        raise ValueError("Inconsistent upstream event accounting")
    return {
        "record": upstream["record"], "lead": upstream["lead"], "sample_rate_hz": RATE,
        "start_sample": start, "sample_count": FRAMES * RATE, "warmup_samples": front["warmup_samples"],
        "high_pass_hz": front["high_pass_cutoff_hz"], "low_pass_hz": int(front["low_pass_cutoff_hz"]),
        "adc_bits": adc["resolution_bits"], "adc_range_mv": [int(v) for v in adc["input_range_mV"]],
        "saturation_count": saturated, "detection_samples": samples,
        "reference_count": upstream["reference_beat_count"], "matched_count": len(matched),
        "unmatched_detections": extra, "unmatched_references": missed,
        "absolute_error_sum_samples": sum(errors), "max_absolute_error_samples": max(errors, default=None),
    }


def _monitor(millivolts):
    code = min(2047, (millivolts + 1) // 2)
    if code == 2047:
        return code, ["rail_clipped"]
    low, high = 2 * code - 1, 2 * code + 1
    if high < 3000:
        return code, ["undervoltage"]
    if low > 3600:
        return code, ["overvoltage"]
    if low < 3000 or high > 3600:
        return code, ["rail_uncertain"]
    return code, []


def _transmit(seq, events, link):
    if link == "drop":
        return None
    version = 2 if link == "v2" else 1
    if link == "duplicate":
        seq -= 1
    samples = events[seq]
    body = bytearray(pack(f">BBB{len(samples)}I", version, seq, len(samples), *samples))
    trailer = pack(">H", crc_hqx(body, 0xffff))
    if link == "bit_flip":
        body[-1] ^= 1
    return body + trailer


def _receive(packet, seq):
    if packet is None:
        return [], ["missing"]
    if crc_hqx(packet, 0xffff):
        return [], ["crc"]
    version, received, count = packet[:3]
    if version != 1:
        return [], ["version"]
    if received != seq:
        return [], ["sequence"]
    return list(unpack(f">{count}I", packet[3:-2])), []


def _display(state, faults, role):
    if faults:
        return "alarm", False
    if state == "ready":
        return "ready", False
    if state == "alarm":
        return "recovering", False
    if role == "operator":
        return "ready", True
    return "await_ack", False


def run(inputs, parameters):
    request = inputs["request"]
    edits = _overrides(request)
    start = request["start_sample"]
    measurement = _measurement(start, inputs["upstream"])
    events = [[] for _ in range(FRAMES)]
    for sample in measurement["detection_samples"]:
        events[(sample - start) // RATE].append(sample)

    frames = []
    state = "ready"
    for seq in range(FRAMES):
        row = edits.get(seq, {})
        code, supply_faults = _monitor(row.get("rail_mv", 3300))
        packet = _transmit(seq, events, row.get("link"))
        received, link_faults = _receive(packet, seq)
        faults = supply_faults + link_faults
        state, accepted = _display(state, faults, row.get("ack"))
        frames.append({
            "frame": seq, "adc_code": code, "packet_hex": packet.hex() if packet else None,
            "faults": faults, "state": state, "ack_by": row.get("ack"), "ack_accepted": accepted,
            "forwarded_samples": received if state == "ready" else [],
        })

    complete = all(frame["state"] == "ready" for frame in frames)
    agreement = not any(measurement[k] for k in ("saturation_count", "unmatched_detections", "unmatched_references"))
    recovery = {"ready": "pass", "alarm": "rejected", "recovering": "unknown", "await_ack": "waiting"}
    assessment = {
        "event_agreement": "pass" if agreement else "rejected",
        "delivery": "pass" if complete else "rejected",
        "recovery": "not_exercised" if complete else recovery[state],
        "integration": "pass" if complete and agreement else "rejected",
    }
    return {"result": {
        "software": "ecg-link/1", "measurement": measurement, "frames": frames, "assessment": assessment,
    }}
