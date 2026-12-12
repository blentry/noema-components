"""Compile, simulate, place, route, and pack the dual-pump interlock."""

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
RTL = ROOT / "pump.v"
PCF = ROOT / "pump.pcf"
DEVICE = "iCE40HX1K-TQ144"


def _tool(name, parameters):
    configured = parameters.get("tools", {}).get(name)
    if configured:
        return str(configured)
    found = shutil.which(name)
    if not found:
        raise RuntimeError(f"Required tool not found on PATH: {name}")
    return found


def _run(command, cwd, environment):
    completed = subprocess.run(
        command,
        cwd=cwd,
        env=environment,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"Command failed with exit status {completed.returncode}: {command[0]}\n"
            f"{completed.stdout[-12000:]}"
        )
    return completed.stdout


def _validate_vectors(vectors):
    if not isinstance(vectors, list) or not vectors:
        raise ValueError("request.vectors must be a non-empty array")
    required = {
        "auto_mode",
        "auto_request",
        "manual_request",
        "safety_ok",
        "pump_fault",
    }
    for index, vector in enumerate(vectors):
        if not isinstance(vector, dict) or set(vector) != required:
            raise ValueError(f"Vector {index} must contain exactly {sorted(required)}")
        for name in ("auto_mode", "safety_ok"):
            if type(vector[name]) is not bool:
                raise ValueError(f"Vector {index}.{name} must be Boolean")
        for name in ("auto_request", "manual_request", "pump_fault"):
            value = vector[name]
            if type(value) is not int or value not in range(4):
                raise ValueError(f"Vector {index}.{name} must be an integer from 0 to 3")


def _testbench(vectors):
    lines = [
        "module tb;",
        "reg auto_mode;",
        "reg [1:0] auto_request;",
        "reg [1:0] manual_request;",
        "reg safety_ok;",
        "reg [1:0] pump_fault;",
        "wire [1:0] pump_command;",
        "integer i;",
        "dual_pump_interlock dut (auto_mode, auto_request, manual_request, safety_ok, pump_fault, pump_command);",
        "initial begin",
    ]
    for index, vector in enumerate(vectors):
        lines.extend(
            [
                f"  auto_mode = 1'b{int(vector['auto_mode'])};",
                f"  auto_request = 2'd{vector['auto_request']};",
                f"  manual_request = 2'd{vector['manual_request']};",
                f"  safety_ok = 1'b{int(vector['safety_ok'])};",
                f"  pump_fault = 2'd{vector['pump_fault']};",
                "  #1;",
                f'  $display("OBS:{index}:%0d", pump_command);',
            ]
        )
    lines.extend(["  $finish;", "end", "endmodule", ""])
    return "\n".join(lines)


def run(inputs, parameters):
    if set(inputs) != {"request"} or not isinstance(inputs["request"], dict):
        raise ValueError("inputs must contain one object named request")
    vectors = inputs["request"].get("vectors")
    _validate_vectors(vectors)

    tools = {
        name: _tool(name, parameters)
        for name in ("yosys", "iverilog", "vvp", "nextpnr-ice40", "icepack")
    }
    environment = os.environ.copy()
    if parameters.get("iverilog_vpi_path"):
        environment["IVERILOG_VPI_MODULE_PATH"] = str(parameters["iverilog_vpi_path"])

    with tempfile.TemporaryDirectory(prefix="noema-dual-pump-") as temporary:
        build = Path(temporary)
        shutil.copyfile(RTL, build / "pump.v")
        shutil.copyfile(PCF, build / "pump.pcf")
        (build / "tb.v").write_text(_testbench(vectors), encoding="utf-8")

        compile_command = [tools["iverilog"]]
        if parameters.get("iverilog_base"):
            compile_command.extend(["-B", str(parameters["iverilog_base"])])
        compile_command.extend(
            [
                "-g2012",
                "-s",
                "tb",
                "-o",
                str(build / "simulation"),
                str(build / "pump.v"),
                str(build / "tb.v"),
            ]
        )
        _run(
            compile_command,
            build,
            environment,
        )
        simulation_log = _run([tools["vvp"], str(build / "simulation")], build, environment)
        simulated = {}
        for match in re.finditer(r"^OBS:(\d+):(\d+)$", simulation_log, re.MULTILINE):
            simulated[int(match.group(1))] = int(match.group(2))
        if sorted(simulated) != list(range(len(vectors))):
            raise RuntimeError("Icarus Verilog did not return exactly one observation per vector")
        observations = [{"pump_command": simulated[index]} for index in range(len(vectors))]

        _run(
            [
                tools["yosys"],
                "-Q",
                "-p",
                "read_verilog pump.v; synth_ice40 -top dual_pump_interlock -json netlist.json",
            ],
            build,
            environment,
        )
        netlist = json.loads((build / "netlist.json").read_text(encoding="utf-8"))
        cells = netlist["modules"]["dual_pump_interlock"]["cells"].values()
        cell_counts = {}
        for cell in cells:
            cell_type = cell["type"]
            cell_counts[cell_type] = cell_counts.get(cell_type, 0) + 1

        route_log = _run(
            [
                tools["nextpnr-ice40"],
                "--hx1k",
                "--package",
                "tq144",
                "--json",
                str(build / "netlist.json"),
                "--pcf",
                str(build / "pump.pcf"),
                "--asc",
                str(build / "pump.asc"),
                "--report",
                str(build / "route-report.json"),
                "--seed",
                "1",
            ],
            build,
            environment,
        )
        route_report = json.loads((build / "route-report.json").read_text(encoding="utf-8"))
        delay_match = re.search(r"Max delay <async> -> <async>: ([0-9.]+) ns", route_log)
        if not delay_match:
            raise RuntimeError("nextpnr did not report the asynchronous path delay")

        _run([tools["icepack"], str(build / "pump.asc"), str(build / "pump.bin")], build, environment)
        bitstream = (build / "pump.bin").read_bytes()
        pin_constraints = PCF.read_bytes()

        result = {
            "observations": observations,
            "implementation": {
                "device": DEVICE,
                "physical_route_status": "success",
                "simulator_vector_count": len(vectors),
                "rtl_sha256": hashlib.sha256(RTL.read_bytes()).hexdigest(),
                "pin_constraints_sha256": hashlib.sha256(pin_constraints).hexdigest(),
                "netlist_cell_counts": cell_counts,
                "utilization": route_report["utilization"],
                "critical_path_count": len(route_report.get("critical_paths", [])),
                "max_async_path_delay_ns": float(delay_match.group(1)),
                "bitstream_sha256": hashlib.sha256(bitstream).hexdigest(),
                "bitstream_base64": base64.b64encode(bitstream).decode("ascii"),
            },
        }

    return {"result": result}
