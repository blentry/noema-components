"""Run PYPOWER AC OPF and AC PF on the pinned PGLib case5_pjm fixture."""

from __future__ import annotations

import hashlib
import math
import re
from pathlib import Path
from typing import Any

import numpy as np
from pypower.api import ppoption, runopf, runpf

HERE = Path(__file__).resolve().parent
CASE_PATH = HERE / "resources" / "pglib_opf_case5_pjm.m"
CASE_SHA256 = "cadf7501a15c2d508820493cef6acc85757274197e74c40bcec4fc4ecf619e6f"


def _matrix(source: str, name: str) -> list[list[float]]:
    match = re.search(rf"mpc\.{name}\s*=\s*\[(.*?)\];", source, re.DOTALL)
    if match is None:
        raise ValueError(f"PGLib fixture lacks matrix {name}")
    rows = []
    for line in match.group(1).splitlines():
        row = line.split("%")[0].strip().rstrip(";")
        if row:
            rows.append([float(value) for value in row.split()])
    return rows


def _load_case() -> dict[str, Any]:
    payload = CASE_PATH.read_bytes()
    if hashlib.sha256(payload).hexdigest() != CASE_SHA256:
        raise RuntimeError("PGLib case fixture SHA-256 mismatch")
    source = payload.decode("utf-8")
    base_match = re.search(r"mpc\.baseMVA\s*=\s*([0-9.eE+-]+)\s*;", source)
    if base_match is None:
        raise ValueError("PGLib fixture lacks baseMVA")
    return {
        "version": "2",
        "baseMVA": float(base_match.group(1)),
        "bus": np.asarray(_matrix(source, "bus"), dtype=float),
        "gen": np.asarray(_matrix(source, "gen"), dtype=float),
        "branch": np.asarray(_matrix(source, "branch"), dtype=float),
        "gencost": np.asarray(_matrix(source, "gencost"), dtype=float),
    }


def _results(solved: dict[str, Any]) -> dict[str, Any]:
    bus = solved["bus"]
    generators = solved["gen"]
    branches = solved["branch"]
    generated_p = {str(int(row[0])): 0.0 for row in bus}
    generated_q = {str(int(row[0])): 0.0 for row in bus}
    for generator in generators:
        bus_id = str(int(generator[0]))
        generated_p[bus_id] += float(generator[1])
        generated_q[bus_id] += float(generator[2])
    return {
        "objective": float(solved.get("f", 0.0)),
        "bus_vm_pu": {str(int(row[0])): float(row[7]) for row in bus},
        "bus_va_degree": {str(int(row[0])): float(row[8]) for row in bus},
        "bus_p_generation_mw": generated_p,
        "bus_q_generation_mvar": generated_q,
        "generator": [
            {
                "bus": int(row[0]),
                "p_mw": float(row[1]),
                "q_mvar": float(row[2]),
                "p_min_mw": float(row[9]),
                "p_max_mw": float(row[8]),
                "q_min_mvar": float(row[4]),
                "q_max_mvar": float(row[3]),
            }
            for row in generators
        ],
        "branch": [
            {
                "from_bus": int(row[0]),
                "to_bus": int(row[1]),
                "p_from_mw": float(row[13]),
                "q_from_mvar": float(row[14]),
                "p_to_mw": float(row[15]),
                "q_to_mvar": float(row[16]),
                "rate_a_mva": float(row[5]),
            }
            for row in branches
        ],
    }


def run(inputs: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(inputs, dict) or set(inputs) != {"request"}:
        raise ValueError("inputs must contain only request")
    request = inputs["request"]
    mode = request.get("mode", "opf")
    if mode not in ("opf", "pf"):
        raise ValueError("mode must be 'opf' or 'pf'")
    case = _load_case()
    options = ppoption(VERBOSE=0, OUT_ALL=0, PF_ALG=1, OPF_ALG=560)
    if mode == "opf":
        solved = runopf(case, options)
    else:
        setpoints = request.get("generator_p_mw")
        if not isinstance(setpoints, list) or len(setpoints) != len(case["gen"]):
            raise ValueError("pf mode requires one generator_p_mw value per generator")
        for row, setpoint in zip(case["gen"], setpoints):
            if (
                isinstance(setpoint, bool)
                or not isinstance(setpoint, (int, float))
                or not math.isfinite(float(setpoint))
            ):
                raise ValueError("generator setpoints must be finite numbers")
            if not row[9] <= float(setpoint) <= row[8]:
                raise ValueError("generator P setpoint exceeds its PGLib bounds")
            row[1] = float(setpoint)
        solved, _ = runpf(case, options)
    if not solved.get("success", False):
        raise ValueError(f"PGLib AC {mode.upper()} failed to converge")
    slack_bus = int(next(row[0] for row in case["bus"] if int(row[1]) == 3))
    slack_units = [row for row in solved["gen"] if int(row[0]) == slack_bus]
    return {
        "result": {
            "case": "pglib_opf_case5_pjm",
            "mode": mode,
            "success": True,
            "base_mva": float(solved["baseMVA"]),
            "slack_generation": {
                "bus": slack_bus,
                "p_mw": float(sum(row[1] for row in slack_units)),
                "q_mvar": float(sum(row[2] for row in slack_units)),
            },
            **_results(solved),
        }
    }
