"""Independently inspect the PCB report and packaged fabrication files."""

import base64
import hashlib
import io
import json
import re
import zipfile


EXPECTED_FILES = {
    "board.kicad_pcb",
    "board-B_Cu.gbl",
    "board-B_Mask.gbs",
    "board-B_Silkscreen.gbo",
    "board-Edge_Cuts.gm1",
    "board-F_Cu.gtl",
    "board-F_Mask.gts",
    "board-F_Silkscreen.gto",
    "board-job.gbrjob",
    "board.drl",
    "drc.json",
    "stats.json",
    "requirements-v2.json",
    "CR-001.md",
}


def _read_archive(result):
    raw = base64.b64decode(result["artifact_bundle_base64"], validate=True)
    if hashlib.sha256(raw).hexdigest() != result["artifact_bundle_sha256"]:
        raise ValueError("Fabrication bundle digest mismatch")
    archive = zipfile.ZipFile(io.BytesIO(raw))
    if set(archive.namelist()) != EXPECTED_FILES:
        raise ValueError("Fabrication bundle file list mismatch")
    return archive


def _expression_end(text, start):
    depth = 0
    quoted = False
    escaped = False
    for index in range(start, len(text)):
        character = text[index]
        if quoted:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                quoted = False
        elif character == '"':
            quoted = True
        elif character == "(":
            depth += 1
        elif character == ")":
            depth -= 1
            if depth == 0:
                return index + 1
    raise ValueError("Unterminated footprint expression in generated board")


def check(outputs, parameters):
    if set(outputs) != {"request", "result"}:
        return False
    if outputs["request"] != {"profile": "dual-pump-pmod-8-input"}:
        return False
    result = outputs["result"]
    if not isinstance(result, dict) or result.get("routing_status") != "success":
        return False

    try:
        archive = _read_archive(result)
        drc = json.loads(archive.read("drc.json"))
        stats = json.loads(archive.read("stats.json"))
    except (KeyError, ValueError, TypeError, zipfile.BadZipFile, json.JSONDecodeError):
        return False

    if result["drc"] != {
        "violation_count": len(drc["violations"]),
        "unconnected_count": len(drc["unconnected_items"]),
    }:
        return False
    if drc["violations"] or drc["unconnected_items"]:
        return False

    board = result.get("board", {})
    if board.get("width_mm") != stats["board"].get("width"):
        return False
    if board.get("height_mm") != stats["board"].get("height"):
        return False
    if board.get("component_count") != stats["components"]["total"]["total"]:
        return False
    if board.get("through_hole_pad_count") != stats["pads"]["through_hole"]:
        return False
    if board.get("through_via_count") != stats["vias"]["through"]:
        return False
    if (
        board.get("width_mm") != "60.0000 mm"
        or board.get("height_mm") != "38.0000 mm"
        or board.get("component_count") != 3
        or board.get("through_hole_pad_count") != 37
        or board.get("through_via_count") != 1
    ):
        return False

    board_text = archive.read("board.kicad_pcb").decode("utf-8")
    observed_nets = sorted(set(re.findall(r'\(net "([^"]+)"\)', board_text)))
    observed_references = sorted(
        set(re.findall(r'\(property "Reference" "(J1|SW1|RN1)"', board_text))
    )
    if board.get("nets") != observed_nets:
        return False
    if board.get("component_references") != observed_references:
        return False
    if observed_nets != [
        "+3V3",
        "AUTO_MODE",
        "AUTO_REQUEST_0",
        "AUTO_REQUEST_1",
        "GND",
        "MANUAL_REQUEST_0",
        "MANUAL_REQUEST_1",
        "PUMP_FAULT_0",
        "PUMP_FAULT_1",
        "SAFETY_OK",
    ]:
        return False
    if observed_references != ["J1", "RN1", "SW1"]:
        return False

    expected_connector_pads = {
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
    }
    connector_start = board_text.index('(footprint "PinSocket_2x06_P2.54mm_Vertical"')
    connector_start = board_text.rfind("(", 0, connector_start + 1)
    connector_end = _expression_end(board_text, connector_start)
    connector_text = board_text[connector_start:connector_end]
    connector_pads = {}
    for pad_number, pad_body in re.findall(
        r'\(pad "(\d+)".*?\(net "([^"]+)"\)',
        connector_text,
        re.DOTALL,
    ):
        connector_pads[pad_number] = pad_body
    if connector_pads != expected_connector_pads:
        return False
    requirements = json.loads(archive.read("requirements-v2.json"))
    if requirements.get("revision") != "2" or requirements.get("change_request") != "CR-001":
        return False

    manifest = result.get("artifact_manifest", {})
    if set(manifest) != EXPECTED_FILES:
        return False
    for name in EXPECTED_FILES:
        content = archive.read(name)
        details = manifest[name]
        if details.get("size") != len(content):
            return False
        if details.get("sha256") != hashlib.sha256(content).hexdigest():
            return False
        if not content:
            return False

    for name in (
        "board-F_Cu.gtl",
        "board-B_Cu.gbl",
        "board-F_Mask.gts",
        "board-B_Mask.gbs",
        "board-F_Silkscreen.gto",
        "board-B_Silkscreen.gbo",
        "board-Edge_Cuts.gm1",
    ):
        gerber = archive.read(name).decode("ascii")
        if "%MOMM*%" not in gerber or "M02*" not in gerber:
            return False
    drill = archive.read("board.drl").decode("ascii")
    if not drill.startswith("M48") or "METRIC" not in drill or "M30" not in drill:
        return False
    if result.get("board_sha256") != hashlib.sha256(
        archive.read("board.kicad_pcb")
    ).hexdigest():
        return False
    if result.get("board_requirements_revision") != "2" or result.get("change_request") != "CR-001":
        return False
    return bool(result.get("routing_summary", ""))
