"""Reference checker for the declared Pmod stimulus-board scope."""

import base64
import hashlib
import io
import json
import re
import zipfile


def check(outputs, parameters):
    reference = parameters["reference"]
    request = parameters["inputs"]["request"]
    if outputs.get("request") != request:
        return False
    if parameters.get("scope") != "KiCad PCB fabrication and DRC qualification":
        return False

    result = outputs["result"]
    if result.get("routing_status") != reference["routing_status"]:
        return False
    if result.get("drc") != reference["drc"]:
        return False
    if result.get("board") != reference["board"]:
        return False
    if result.get("board_requirements_revision") != reference["board_requirements_revision"]:
        return False
    if result.get("change_request") != reference["change_request"]:
        return False

    try:
        content = base64.b64decode(result["artifact_bundle_base64"], validate=True)
        if hashlib.sha256(content).hexdigest() != result["artifact_bundle_sha256"]:
            return False
        archive = zipfile.ZipFile(io.BytesIO(content))
        board_text = archive.read("board.kicad_pcb").decode("utf-8")
        drc = json.loads(archive.read("drc.json"))
        stats = json.loads(archive.read("stats.json"))
    except (KeyError, ValueError, TypeError, zipfile.BadZipFile, json.JSONDecodeError):
        return False

    expected_names = set(reference["artifact_names"])
    if set(archive.namelist()) != expected_names:
        return False
    connector_marker = '(footprint "PinSocket_2x06_P2.54mm_Vertical"'
    marker = board_text.find(connector_marker)
    if marker < 0:
        return False
    start = board_text.rfind("(", 0, marker + 1)
    depth = 0
    quote = False
    escape = False
    end = None
    for index in range(start, len(board_text)):
        character = board_text[index]
        if quote:
            if escape:
                escape = False
            elif character == "\\":
                escape = True
            elif character == '"':
                quote = False
        elif character == '"':
            quote = True
        elif character == "(":
            depth += 1
        elif character == ")":
            depth -= 1
            if depth == 0:
                end = index + 1
                break
    if end is None:
        return False
    connector_text = board_text[start:end]
    connector_nets = dict(
        re.findall(
            r'\(pad "(\d+)".*?\(net "([^"]+)"\)',
            connector_text,
            re.DOTALL,
        )
    )
    if connector_nets != {
        "1": "AUTO_MODE",
        "2": "MANUAL_REQUEST_1",
        "3": "AUTO_REQUEST_0",
        "4": "SAFETY_OK",
        "5": "AUTO_REQUEST_1",
        "6": "PUMP_FAULT_0",
        "7": "MANUAL_REQUEST_0",
        "8": "PUMP_FAULT_1",
        "9": "GND",
        "10": "GND",
        "11": "+3V3",
        "12": "+3V3",
    }:
        return False
    if json.loads(archive.read("requirements-v2.json")) != reference["requirements"]:
        return False
    if len(drc["violations"]) != reference["drc"]["violation_count"]:
        return False
    if len(drc["unconnected_items"]) != reference["drc"]["unconnected_count"]:
        return False
    return (
        stats["board"]["width"] == reference["board"]["width_mm"]
        and stats["board"]["height"] == reference["board"]["height_mm"]
        and stats["components"]["total"]["total"] == reference["board"]["component_count"]
        and stats["pads"]["through_hole"] == reference["board"]["through_hole_pad_count"]
        and stats["vias"]["through"] == reference["board"]["through_via_count"]
    )
