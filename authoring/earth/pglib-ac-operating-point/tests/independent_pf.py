"""Cross-check PYPOWER case5 PF output with pandapower Newton-Raphson."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandapower as pp

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EARTH = ROOT.parent
CASE_PATH = ROOT / "resources/pglib_opf_case5_pjm.m"
CASE_SHA256 = "cadf7501a15c2d508820493cef6acc85757274197e74c40bcec4fc4ecf619e6f"


def _matrix(source: str, name: str) -> list[list[float]]:
    match = re.search(rf"mpc\.{name}\s*=\s*\[(.*?)\];", source, re.DOTALL)
    if match is None:
        raise ValueError(f"case file does not define {name}")
    return [
        [float(value) for value in row.split()]
        for line in match.group(1).splitlines()
        if (row := line.split("%")[0].strip().rstrip(";"))
    ]


def _independent_pf() -> dict:
    payload = CASE_PATH.read_bytes()
    if hashlib.sha256(payload).hexdigest() != CASE_SHA256:
        raise RuntimeError("PGLib fixture digest mismatch")
    source = payload.decode("utf-8")
    base = float(re.search(r"mpc\.baseMVA\s*=\s*([0-9.eE+-]+)", source).group(1))
    buses = np.asarray(_matrix(source, "bus"), dtype=float)
    generators = np.asarray(_matrix(source, "gen"), dtype=float)
    branches = np.asarray(_matrix(source, "branch"), dtype=float)
    net = pp.create_empty_network(sn_mva=base, f_hz=60.0)
    indices = {
        int(row[0]): pp.create_bus(
            net,
            vn_kv=float(row[9]),
            name=str(int(row[0])),
            min_vm_pu=float(row[12]),
            max_vm_pu=float(row[11]),
        )
        for row in buses
    }
    for row in buses:
        pp.create_load(
            net,
            indices[int(row[0])],
            p_mw=float(row[2]),
            q_mvar=float(row[3]),
        )
    slack_bus = int(next(row[0] for row in buses if int(row[1]) == 3))
    for row in generators:
        bus = int(row[0])
        if bus == slack_bus:
            pp.create_sgen(net, indices[bus], p_mw=float(row[1]), q_mvar=float(row[2]))
        else:
            pp.create_gen(
                net,
                indices[bus],
                p_mw=float(row[1]),
                vm_pu=float(row[5]),
                min_q_mvar=float(row[4]),
                max_q_mvar=float(row[3]),
            )
    slack_record = next(row for row in buses if int(row[1]) == 3)
    pp.create_ext_grid(
        net,
        indices[slack_bus],
        vm_pu=float(slack_record[7]),
        va_degree=float(slack_record[8]),
    )
    for row in branches:
        pp.create_impedance(
            net,
            indices[int(row[0])],
            indices[int(row[1])],
            rft_pu=float(row[2]),
            xft_pu=float(row[3]),
            rtf_pu=float(row[2]),
            xtf_pu=float(row[3]),
            sn_mva=base,
            bf_pu=float(row[4]) / 2,
            bt_pu=float(row[4]) / 2,
        )
    pp.runpp(
        net,
        algorithm="nr",
        calculate_voltage_angles=True,
        init="flat",
        enforce_q_lims=False,
        numba=False,
    )
    return {
        "bus_vm_pu": {
            str(int(row[0])): float(net.res_bus.at[indices[int(row[0])], "vm_pu"])
            for row in buses
        },
        "bus_va_degree": {
            str(int(row[0])): float(net.res_bus.at[indices[int(row[0])], "va_degree"])
            for row in buses
        },
        "slack_generation": {
            "bus": slack_bus,
            "p_mw": float(net.res_ext_grid["p_mw"].sum() + net.res_sgen["p_mw"].sum()),
            "q_mvar": float(
                net.res_ext_grid["q_mvar"].sum() + net.res_sgen["q_mvar"].sum()
            ),
        },
    }


def main() -> None:
    qualification = json.loads(
        (EARTH / "evidence/pglib-case5-qualification.json").read_text(encoding="utf-8")
    )
    pf_record = next(
        case
        for case in qualification["cases"]
        if case["case"] == "pglib-case5-ac-power-flow"
    )
    pypower = pf_record["result"]
    independent = _independent_pf()
    tolerances = {"atol": 2e-5, "rtol": 1e-6}
    for field in ("bus_vm_pu", "bus_va_degree", "slack_generation"):
        expected = independent[field]
        actual = pypower[field]
        if isinstance(expected, dict) and field != "slack_generation":
            pairs = [(actual[bus], value) for bus, value in expected.items()]
        else:
            pairs = [
                (actual[key], value) for key, value in expected.items() if key != "bus"
            ]
            if field == "slack_generation" and actual["bus"] != expected["bus"]:
                raise AssertionError("independent PF slack bus mismatch")
        for value, reference in pairs:
            if abs(value - reference) > tolerances["atol"] + tolerances["rtol"] * abs(
                reference
            ):
                raise AssertionError(
                    f"PYPOWER vs pandapower mismatch for {field}: {value} vs {reference}"
                )
    report = {
        "case": "PGLib-OPF v23.07 case5_pjm",
        "pypower_solver": "PYPOWER 5.1.19 Newton-Raphson",
        "independent_solver": f"pandapower {pp.__version__} Newton-Raphson",
        "independent_reference": independent,
        "comparison_tolerance": tolerances,
        "passed": True,
    }
    destination = EARTH / "evidence/pglib-case5-independent-pf.json"
    destination.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
