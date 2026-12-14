"""Route and qualify the pinned KiCad Pmod input-stimulus PCB."""

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def _tool(name, parameters):
    configured = parameters.get("tools", {}).get(name)
    if configured:
        return str(configured)
    found = shutil.which(name)
    if not found:
        raise RuntimeError(f"Required tool not found on PATH: {name}")
    return found


def _execute(command, cwd, environment, require_success=True):
    completed = subprocess.run(
        command,
        cwd=cwd,
        env=environment,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    if require_success and completed.returncode != 0:
        raise RuntimeError(
            f"Command failed with exit status {completed.returncode}: {command[0]}\n"
            f"{completed.stdout[-12000:]}"
        )
    return completed


def _write_offline_router_config(home):
    config_dir = home / ".config" / "freerouting"
    config_dir.mkdir(parents=True)
    config = {
        "profile": {
            "id": "00000000-0000-4000-8000-000000000001",
            "allow_telemetry": False,
            "allow_contact": False,
        },
        "usage_and_diagnostic_data": {"disable_analytics": True},
        "logging": {"file": {"enabled": False}},
        "version": "2.6.0",
    }
    (config_dir / "freerouting.json").write_text(
        json.dumps(config), encoding="utf-8"
    )


def _run_router(build, router, python, environment):
    home = build / "router-home"
    home.mkdir()
    _write_offline_router_config(home)
    router_environment = environment.copy()
    router_environment.update(
        {
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "XDG_STATE_HOME": str(home / ".local" / "state"),
        }
    )

    board_path = build / "board.kicad_pcb"
    dsn_path = build / "pmod-input.dsn"
    ses_path = build / "pmod-input.ses"
    _execute(
        [
            python,
            str(ROOT / "build_board.py"),
            str(board_path),
            "--dsn",
            str(dsn_path),
        ],
        build,
        environment,
    )
    route = _execute(
        [
            router,
            "-de",
            str(dsn_path),
            "-do",
            str(ses_path),
            "--router.autorouter.max_passes=10",
            "--router.max_threads=2",
            "-l",
            "en",
        ],
        build,
        router_environment,
    )
    if "finished with state: COMPLETED" not in route.stdout:
        raise RuntimeError("FreeRouting did not complete its board-routing job")
    _execute(
        [
            python,
            str(ROOT / "build_board.py"),
            str(board_path),
            "--session",
            str(ses_path),
        ],
        build,
        environment,
    )
    return board_path, route.stdout


def _archive(build, board_path, kicad, environment):
    drc_path = build / "drc.json"
    stats_path = build / "stats.json"
    gerber_dir = build / "gerbers"
    gerber_dir.mkdir()

    drc = _execute(
        [
            kicad,
            "pcb",
            "drc",
            "--format",
            "json",
            "--severity-all",
            "--refill-zones",
            "--save-board",
            "--output",
            str(drc_path),
            str(board_path),
        ],
        build,
        environment,
    )
    stats = _execute(
        [
            kicad,
            "pcb",
            "export",
            "stats",
            "--format",
            "json",
            "--output",
            str(stats_path),
            str(board_path),
        ],
        build,
        environment,
    )
    _execute(
        [
            kicad,
            "pcb",
            "export",
            "gerbers",
            "--output",
            str(gerber_dir),
            "--layers",
            "F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts",
            str(board_path),
        ],
        build,
        environment,
    )
    _execute(
        [
            kicad,
            "pcb",
            "export",
            "drill",
            "--output",
            str(gerber_dir),
            "--format",
            "excellon",
            "--drill-origin",
            "absolute",
            "--excellon-units",
            "mm",
            str(board_path),
        ],
        build,
        environment,
    )

    drc_report = json.loads(drc_path.read_text(encoding="utf-8"))
    statistics = json.loads(stats_path.read_text(encoding="utf-8"))
    archive_path = build / "fabrication-package.zip"
    files = {
        "board.kicad_pcb": board_path,
        "drc.json": drc_path,
        "stats.json": stats_path,
        "requirements-v2.json": ROOT / "requirements-v2.json",
        "CR-001.md": ROOT / "CR-001.md",
    }
    files.update({path.name: path for path in gerber_dir.iterdir() if path.is_file()})

    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, path in sorted(files.items()):
            archive.write(path, name)
    archive_bytes = archive_path.read_bytes()
    manifest = {
        name: {
            "size": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        for name, path in sorted(files.items())
    }
    board_text = files["board.kicad_pcb"].read_text(encoding="utf-8")
    signal_nets = sorted(set(re.findall(r'\(net "([^"]+)"\)', board_text)))
    references = sorted(
        set(re.findall(r'\(property "Reference" "(J1|SW1|RN1)"', board_text))
    )
    return drc_report, statistics, archive_bytes, manifest, signal_nets, references


def run(inputs, parameters):
    if set(inputs) != {"request"} or not isinstance(inputs["request"], dict):
        raise ValueError("inputs must contain one object named request")
    request = inputs["request"]
    if request != {"profile": "dual-pump-pmod-8-input"}:
        raise ValueError("request.profile must be dual-pump-pmod-8-input")

    tools = {
        name: _tool(name, parameters)
        for name in ("kicad-cli", "freerouting-cli")
    }
    python = str(
        parameters.get("tools", {}).get("pcbnew-python")
        or "/usr/bin/python3"
    )
    environment = os.environ.copy()

    with tempfile.TemporaryDirectory(prefix="noema-pmod-stimulus-") as temporary:
        build = Path(temporary)
        board_path, route_log = _run_router(
            build, tools["freerouting-cli"], python, environment
        )
        drc, statistics, archive, manifest, signal_nets, references = _archive(
            build, board_path, tools["kicad-cli"], environment
        )
        route_pass = next(
            (
                line.strip()
                for line in route_log.splitlines()
                if "Auto-routing stage completed:" in line
            ),
            "",
        )
        result = {
            "routing_status": "success",
            "drc": {
                "violation_count": len(drc["violations"]),
                "unconnected_count": len(drc["unconnected_items"]),
            },
            "board": {
                "width_mm": statistics["board"]["width"],
                "height_mm": statistics["board"]["height"],
                "component_count": statistics["components"]["total"]["total"],
                "through_hole_pad_count": statistics["pads"]["through_hole"],
                "through_via_count": statistics["vias"]["through"],
                "nets": signal_nets,
                "component_references": references,
            },
            "kicad_version": statistics["metadata"]["generator"],
            "routing_summary": route_pass,
            "board_sha256": manifest["board.kicad_pcb"]["sha256"],
            "board_requirements_revision": "2",
            "change_request": "CR-001",
            "artifact_manifest": manifest,
            "artifact_bundle_sha256": hashlib.sha256(archive).hexdigest(),
            "artifact_bundle_base64": base64.b64encode(archive).decode("ascii"),
        }

    return {"result": result}
