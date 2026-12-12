"""Independent fixed-window event, wire and alarm-interval audit."""

import json

# Per window: independently calculated WFDB/SciPy detector locations and MIT-BIH
# 100.atr beat annotations, in absolute samples. tests/reference.py verifies both.
WINDOWS = {
    3600: (
        [
            3863, 4171, 4467, 4765, 5061, 5347, 5634, 5919, 6215,
            6528, 6824, 7107, 7393, 7670, 7954, 8247, 8540, 8838,
            9142, 9433, 9711, 9999, 10283, 10592, 10895, 11192, 11481,
            11782, 12067, 12351, 12646, 12950, 13267, 13563, 13843, 14132,
        ],
        [
            3862, 4170, 4466, 4764, 5060, 5346, 5633, 5918, 6214,
            6527, 6823, 7106, 7391, 7670, 7953, 8245, 8539, 8837,
            9141, 9431, 9710, 9998, 10282, 10591, 10894, 11191, 11480,
            11781, 12066, 12350, 12645, 12949, 13266, 13562, 13842, 14131,
        ],
    ),
    65000: (
        [
            65175, 65465, 65751, 66032, 66308, 66605, 66793, 67131, 67435,
            67729, 68008, 68303, 68595, 68887, 69191, 69505, 69797, 70074,
            70358, 70643, 70942, 71241, 71541, 71847, 72139, 72418, 72704,
            72999, 73302, 73613, 73913, 74196, 74484, 74768, 74987, 75333,
            75633,
        ],
        [
            65174, 65464, 65750, 66030, 66307, 66604, 66792, 67130, 67434,
            67728, 68007, 68302, 68594, 68886, 69191, 69503, 69796, 70073,
            70357, 70643, 70941, 71240, 71539, 71845, 72138, 72417, 72703,
            72998, 73301, 73611, 73911, 74196, 74483, 74767, 74986, 75332,
            75632,
        ],
    ),
    544792: (
        [
            544896, 545183, 545456, 545742, 546023, 546307, 546600, 546880, 547201,
            547483, 547759, 548033, 548336, 548634, 548927, 549219, 549503, 549785,
            550071, 550349, 550642, 550953, 551255, 551533, 551816, 552097, 552386,
            552681, 552976, 553284, 553590, 553877, 554155, 554440, 554724, 555028,
            555325,
        ],
        [
            544895, 545182, 545455, 545741, 546022, 546306, 546599, 546792, 547199,
            547482, 547758, 548032, 548334, 548632, 548926, 549217, 549502, 549784,
            550070, 550348, 550639, 550952, 551253, 551532, 551815, 552096, 552385,
            552680, 552974, 553282, 553588, 553876, 554154, 554439, 554723, 555026,
            555323,
        ],
    ),
}

LINK_FAULT = {"drop": "missing", "duplicate": "sequence", "v2": "version", "bit_flip": "crc"}


def _measure(start):
    peaks, marks = WINDOWS[start]
    remaining = set(marks)
    errors = []
    extra = []
    for peak in peaks:
        closest = min(remaining, key=lambda m: abs(peak - m))
        distance = abs(peak - closest)
        if distance > 28:  # floor(0.080 s * 360 samples/s)
            extra.append(peak)
        else:
            remaining.remove(closest)
            errors.append(distance)
    return {
        "record": "100", "lead": "MLII", "sample_rate_hz": 360, "start_sample": start,
        "sample_count": 10800, "warmup_samples": 3600, "high_pass_hz": 0.5, "low_pass_hz": 40,
        "adc_bits": 16, "adc_range_mv": [-5, 5], "saturation_count": 0,
        "detection_samples": peaks, "reference_count": len(marks), "matched_count": len(errors),
        "unmatched_detections": extra, "unmatched_references": sorted(remaining),
        "absolute_error_sum_samples": sum(errors), "max_absolute_error_samples": max(errors),
    }


def _wire(frame, groups, link):
    if link == "drop":
        return None
    source = frame - 1 if link == "duplicate" else frame
    samples = groups[source]
    header = bytes((2 if link == "v2" else 1, source, len(samples)))
    body = header + b"".join(sample.to_bytes(4, "big") for sample in samples)

    # Divide the augmented polynomial over GF(2), including the initial register.
    dividend = (int.from_bytes(body, "big") << 16) ^ (0xffff << (8 * len(body)))
    while dividend.bit_length() > 16:
        dividend ^= 0x11021 << (dividend.bit_length() - 17)
    word = (int.from_bytes(body, "big") << 16) | dividend
    if link == "bit_flip":
        word ^= 1 << 16
    return word.to_bytes(len(body) + 2, "big").hex()


def _faults(code, link):
    causes = []
    if code == 2047:
        causes.append("rail_clipped")
    elif code < 1500:
        causes.append("undervoltage")
    elif code > 1800:
        causes.append("overvoltage")
    elif code in (1500, 1800):
        causes.append("rail_uncertain")
    if link:
        causes.append(LINK_FAULT[link])
    return causes


def _script(request):
    if set(request) != {"start_sample", "overrides"} or type(request["start_sample"]) is not int:
        raise ValueError("Invalid window request")
    edits = request["overrides"]
    if not isinstance(edits, list):
        raise TypeError("Invalid overrides")
    index = [edit["frame"] for edit in edits]
    if index != sorted(set(index)):
        raise ValueError("Repeated or unordered frame")
    rows = [{} for _ in range(30)]
    for edit in edits:
        number = edit["frame"]
        if type(number) is not int or number not in range(30) or set(edit) - {"frame", "rail_mv", "link", "ack"}:
            raise ValueError("Invalid frame")
        if "rail_mv" in edit and (type(edit["rail_mv"]) is not int or edit["rail_mv"] not in range(5001)):
            raise ValueError("Invalid rail")
        if "ack" in edit and edit["ack"] not in ("operator", "observer"):
            raise ValueError("Invalid role")
        if "link" in edit and (edit["link"] not in LINK_FAULT or (number == 0 and edit["link"] == "duplicate")):
            raise ValueError("Invalid link")
        rows[number] = edit
    return rows


def _audit(request):
    script = _script(request)
    start = request["start_sample"]
    measure = _measure(start)
    groups = [[] for _ in script]
    for sample in measure["detection_samples"]:
        groups[(sample - start) // 360].append(sample)
    voltages = [row.get("rail_mv", 3300) for row in script]
    codes = [min(2047, mv // 2 + mv % 2) for mv in voltages]
    causes = [_faults(code, row.get("link")) for row, code in zip(script, codes)]
    alarms = [i for i, faults in enumerate(causes) if faults]

    # Split at every new fault. Only the first eligible confirmation ends a hold.
    states = ["ready"] * len(script)
    accepted = set()
    for first, end in zip(alarms, alarms[1:] + [len(script)]):
        states[first] = "alarm"
        if first + 1 < end:
            states[first + 1] = "recovering"
        for n in range(first + 2, end):
            if script[n].get("ack") == "operator":
                accepted.add(n)
                break
            states[n] = "await_ack"

    frames = [{
        "frame": n, "adc_code": codes[n], "packet_hex": _wire(n, groups, row.get("link")),
        "faults": causes[n], "state": states[n], "ack_by": row.get("ack"), "ack_accepted": n in accepted,
        "forwarded_samples": groups[n] if states[n] == "ready" else [],
    } for n, row in enumerate(script)]
    recovery = "not_exercised"
    if alarms:
        recovery = {"alarm": "rejected", "recovering": "unknown", "await_ack": "waiting", "ready": "pass"}[states[-1]]
    agreement = measure["matched_count"] == measure["reference_count"] == len(measure["detection_samples"])
    return {
        "software": "ecg-link/1", "measurement": measure, "frames": frames,
        "assessment": {
            "event_agreement": "pass" if agreement else "rejected",
            "delivery": "rejected" if alarms else "pass",
            "recovery": recovery,
            "integration": "pass" if agreement and not alarms else "rejected",
        },
    }


def check(outputs, parameters):
    try:
        if set(outputs) != {"request", "result"}:
            return False
        expected = _audit(outputs["request"])
        return json.dumps(outputs["result"], allow_nan=False, sort_keys=True) == json.dumps(expected, sort_keys=True)
    except (AttributeError, IndexError, KeyError, TypeError, ValueError, OverflowError):
        return False
