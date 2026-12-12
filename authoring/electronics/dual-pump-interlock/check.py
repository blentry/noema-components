"""Independent checks for truth-table behavior and implementation evidence."""

import base64
import hashlib
import math
from pathlib import Path


def _expected_command(vector):
    if set(vector) != {
        "auto_mode",
        "auto_request",
        "manual_request",
        "safety_ok",
        "pump_fault",
    }:
        raise ValueError("Input vector schema mismatch")
    if type(vector["auto_mode"]) is not bool or type(vector["safety_ok"]) is not bool:
        raise ValueError("Mode and safety inputs must be Boolean")
    for name in ("auto_request", "manual_request", "pump_fault"):
        if type(vector[name]) is not int or vector[name] not in range(4):
            raise ValueError("Packed pump inputs must be two-bit integers")
    selected = vector["auto_request"] if vector["auto_mode"] else vector["manual_request"]
    safety_mask = 3 if vector["safety_ok"] else 0
    healthy_pumps = ~vector["pump_fault"] & 3
    return selected & safety_mask & healthy_pumps


def check(outputs, parameters):
    if set(outputs) != {"request", "result"}:
        return False
    request = outputs["request"]
    result = outputs["result"]
    if not isinstance(request, dict) or not isinstance(result, dict):
        return False

    vectors = request.get("vectors")
    observations = result.get("observations")
    if not isinstance(vectors, list) or not isinstance(observations, list):
        return False
    if len(vectors) != len(observations) or not vectors:
        return False

    for vector, observation in zip(vectors, observations):
        try:
            expected = _expected_command(vector)
        except (KeyError, TypeError, ValueError):
            return False
        if observation != {"pump_command": expected}:
            return False

    implementation = result.get("implementation")
    if not isinstance(implementation, dict):
        return False
    if implementation.get("device") != "iCE40HX1K-TQ144":
        return False
    if implementation.get("physical_route_status") != "success":
        return False
    if implementation.get("simulator_vector_count") != len(vectors):
        return False
    if not implementation.get("netlist_cell_counts"):
        return False
    if not implementation.get("utilization"):
        return False
    delay = implementation.get("max_async_path_delay_ns")
    if not isinstance(delay, (int, float)) or not math.isfinite(delay) or delay <= 0:
        return False

    logic_cells = implementation["utilization"].get("ICESTORM_LC", {})
    io_cells = implementation["utilization"].get("SB_IO", {})
    if logic_cells.get("used", 0) > logic_cells.get("available", 0):
        return False
    if io_cells.get("used", 0) != 10:
        return False
    if implementation.get("rtl_sha256") != hashlib.sha256(
        Path(__file__).with_name("pump.v").read_bytes()
    ).hexdigest():
        return False

    try:
        bitstream = base64.b64decode(implementation["bitstream_base64"], validate=True)
    except (KeyError, ValueError, TypeError):
        return False
    digest = hashlib.sha256(bitstream).hexdigest()
    return (
        len(bitstream) > 0
        and implementation.get("bitstream_sha256") == digest
        and implementation.get("pin_constraints_sha256")
        == hashlib.sha256(Path(__file__).with_name("pump.pcf").read_bytes()).hexdigest()
    )
