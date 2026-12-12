"""Rebuild fixed qualification material from independent events and hand-scored scripts."""

import json
from hashlib import sha256
from pathlib import Path

DEVICE = Path(__file__).resolve().parents[1]
CHAIN = DEVICE.parents[1] / "health/mit-bih-ecg-signal-chain"


def source(path, digest):
    content = (CHAIN / path).read_bytes()
    assert sha256(content).hexdigest() == digest
    return content


def annotations():
    """Read the MIT words present in this specific 100.atr (no SKIP records)."""
    data = source("resources/100.atr", "8d8a5349fb16638ebbf649f1779d12e96d91b736b2aafe59db43719ae583d471")
    offset = sample = 0
    beats = []
    while offset < len(data):
        kind, delta = divmod(int.from_bytes(data[offset:offset + 2], "little"), 1024)
        offset += 2
        if kind == 63:
            offset += delta + delta % 2
        elif kind == 61:
            continue
        elif kind == 0:
            break
        else:
            assert kind in (1, 5, 8, 28)
            sample += delta
            if kind != 28:
                beats.append(sample)
    assert len(beats) == 2273
    return beats


def measurement(start):
    cases = json.loads(source("cases.json", "6442cf59cda6a1bcb8c8a92c4ee2b5c95a1c785be5e6c5a396dd736e3851c303"))
    expected = next(case["expected"] for case in cases if case["expected"]["window"]["start_sample"] == start)
    peaks = [d["sample_index"] for d in expected["detections"]]
    reference = [i for i in annotations() if start <= i < start + 10800]
    # The three windows have no contested match within the 80 ms window.
    pairs = [(d, r) for r in reference for d in peaks if abs(d - r) * 1000 <= 360 * 80]
    assert len(pairs) == len({d for d, r in pairs}) == len({r for d, r in pairs})
    offsets = [abs(d - r) for d, r in pairs]
    return {
        "record": "100", "lead": "MLII", "sample_rate_hz": 360,
        "start_sample": start, "sample_count": 10800, "warmup_samples": 3600,
        "high_pass_hz": 0.5, "low_pass_hz": 40, "adc_bits": 16, "adc_range_mv": [-5, 5],
        "saturation_count": 0, "detection_samples": peaks,
        "reference_count": len(reference), "matched_count": len(pairs),
        "unmatched_detections": sorted(set(peaks) - {d for d, r in pairs}),
        "unmatched_references": sorted(set(reference) - {r for d, r in pairs}),
        "absolute_error_sum_samples": sum(offsets), "max_absolute_error_samples": max(offsets),
    }


def packet(seq, peaks, version=1):
    # Bit-serial CRC register, independently of the standard library implementation.
    body = bytes([version, seq, len(peaks)]) + b"".join(p.to_bytes(4, "big") for p in peaks)
    register = 65535
    for bit in "".join(f"{byte:08b}" for byte in body):
        feedback = int(bit) ^ (register >> 15)
        register = (register << 1) & 65535
        if feedback:
            register ^= 0x1021
    return body + register.to_bytes(2, "big")


def fixture(name, start, overrides, codes, alarms, recovering, waiting, accepted, outcome, basis):
    """All non-nominal ADC codes, alarm causes, states and decisions are scripted."""
    measures = measurement(start)
    samples = measures["detection_samples"]
    groups = [[p for p in samples if (p - start) // 360 == n] for n in range(30)]
    packets = [packet(n, group) for n, group in enumerate(groups)]
    script = {s["frame"]: s for s in overrides}
    frames = []
    for n, frame in enumerate(packets):
        change = script.get(n, {})
        link = change.get("link")
        if link == "drop":
            frame = None
        elif link == "duplicate":
            frame = packets[n - 1]
        elif link == "v2":
            frame = packet(n, groups[n], 2)
        elif link == "bit_flip":
            frame = frame[:-3] + bytes([frame[-3] ^ 1]) + frame[-2:]
        state = "ready"
        if n in alarms:
            state = "alarm"
        elif n in recovering:
            state = "recovering"
        elif n in waiting:
            state = "await_ack"
        frames.append({
            "frame": n, "adc_code": codes.get(n, 1650), "packet_hex": frame.hex() if frame else None,
            "faults": alarms.get(n, []), "state": state,
            "ack_by": change.get("ack"), "ack_accepted": n in accepted,
            "forwarded_samples": groups[n] if state == "ready" else [],
        })
    assessment = dict(zip(("event_agreement", "delivery", "recovery", "integration"), outcome, strict=True))
    return {
        "id": name, "request": {"start_sample": start, "overrides": overrides},
        "expected": {"software": "ecg-link/1", "measurement": measures, "frames": frames, "assessment": assessment},
        "basis": basis + " 参考来自 MIT-BIH 100.atr、上游独立 WFDB/SciPy 检测位置和 tests/reference.py 中手定的状态表与逐位 CRC。",
    }


def cases():
    return [
        fixture("clean-link", 3600, [], {}, {}, [], [], [],
                ("pass", "pass", "not_exercised", "pass"),
                "36 个事件逐一配对，30 帧完整交付。"),
        fixture("power-and-link-restore", 65000, [
            {"frame": 0, "rail_mv": 3002},
            {"frame": 1, "rail_mv": 3598},
            {"frame": 2, "rail_mv": 2998, "link": "drop"},
            {"frame": 3, "ack": "operator"},
            {"frame": 4, "ack": "observer"},
            {"frame": 5, "ack": "operator"},
            {"frame": 6, "link": "bit_flip"},
            {"frame": 7, "link": "duplicate"},
            {"frame": 9, "link": "v2", "ack": "operator"},
            {"frame": 11, "ack": "operator"},
            {"frame": 12, "rail_mv": 3600},
            {"frame": 13, "rail_mv": 3001},
            {"frame": 14, "ack": "operator"},
            {"frame": 18, "rail_mv": 4095},
            {"frame": 19, "rail_mv": 3602},
            {"frame": 21, "ack": "operator"},
        ], {0: 1501, 1: 1799, 2: 1499, 12: 1800, 13: 1501, 18: 2047, 19: 1801},
        {2: ["undervoltage", "missing"], 6: ["crc"], 7: ["sequence"], 9: ["version"],
         12: ["rail_uncertain"], 18: ["rail_clipped"], 19: ["overvoltage"]},
        [3, 8, 10, 13, 20], [4], [5, 11, 14, 21], ("pass", "rejected", "pass", "rejected"),
        "37 个检测事件。第 2–4、6–10、12–13、18–20 帧停报，5、11、14、21 帧确认恢复，缺口保留。"),
        fixture("measurement-mismatch", 544792, [], {}, {}, [], [], [],
                ("rejected", "pass", "not_exercised", "rejected"),
                "样点 546880 和标注 546792 相差 88 点，超出 80 ms。多检和漏检各一，接口交付完整。"),
        fixture("operator-confirmation-pending", 3600, [
            {"frame": 26, "rail_mv": 3000},
            {"frame": 27, "ack": "operator"},
            {"frame": 28, "ack": "observer"},
        ], {26: 1500}, {26: ["rail_uncertain"]}, [27], [28, 29], [],
        ("pass", "rejected", "waiting", "rejected"),
        "第 26 帧的供电量化区间跨过下界，提前确认和观察员确认都无效，末帧等待操作员。"),
        fixture("terminal-corruption", 65000, [
            {"frame": 29, "rail_mv": 3601, "link": "bit_flip", "ack": "operator"},
        ], {29: 1801}, {29: ["overvoltage", "crc"]}, [], [], [],
        ("pass", "rejected", "rejected", "rejected"),
        "末帧过压和 CRC 错误并存，操作员确认无效。"),
    ]


if __name__ == "__main__":
    print(json.dumps(cases(), ensure_ascii=False, indent=2))
