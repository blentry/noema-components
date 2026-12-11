"""Independently recompute an operating point from trusted numeric MATPOWER data."""

import argparse
import cmath
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re

if __package__:
    from .ac_opf_lower_bound import lower_bound
else:
    from ac_opf_lower_bound import lower_bound


@dataclass
class Case:
    base: Fraction
    bus: list
    gen: list
    branch: list
    cost: list


def parse_case(raw):
    source = re.sub(r"%[^\n]*", "", raw.decode("ascii"))
    if not re.search(r"\bmpc\.version\s*=\s*'2'\s*;", source):
        raise ValueError("Expected MATPOWER case version 2")
    base = Fraction(re.search(r"\bmpc\.baseMVA\s*=\s*([^;]+);", source)[1].strip())
    if base <= 0:
        raise ValueError("baseMVA must be positive")

    def table(name, min_columns):
        match = re.search(rf"\bmpc\.{name}\s*=\s*\[([^\]]*)\]\s*;", source)
        if not match:
            raise ValueError(f"Missing numeric {name} table")
        rows = [[Fraction(value) for value in row.split()] for row in re.split(r";|\n", match[1]) if row.strip()]
        if any(len(row) < min_columns for row in rows):
            raise ValueError(f"Too few columns in {name}")
        return rows

    bus, gen, branch, costs = (table(name, cols) for name, cols in (
        ("bus", 13), ("gen", 10), ("branch", 13), ("gencost", 5),
    ))
    ids = {row[0] for row in bus}
    if not bus or not gen or len(ids) != len(bus) or any(i.denominator != 1 for i in ids):
        raise ValueError("Expected distinct integer bus IDs and at least one generator")
    if any(row[1] not in (1, 2, 3) for row in bus) or not any(row[1] == 3 for row in bus):
        raise ValueError("Expected an in-service grid with a reference bus")
    if any(row[0] not in ids for row in gen) or any(not set(row[:2]) <= ids for row in branch):
        raise ValueError("A generator or branch refers to an unknown bus")
    if len(costs) != len(gen):
        raise ValueError("Expected one active-power cost row per generator")
    cost = []
    for row in costs:
        n = int(row[3])
        if row[0] != 2 or n != row[3] or n not in (1, 2, 3) or len(row) < n + 4:
            raise ValueError("Expected a constant, linear or quadratic polynomial cost")
        cost.append([Fraction(0)] * (3 - n) + row[4:n + 4])
    return Case(base, bus, gen, branch, cost)


def indexed(rows, field, expected):
    mapping = {row[field]: row for row in rows}
    if set(mapping) != expected or len(mapping) != len(rows):
        raise ValueError(f"Missing, duplicate or unknown {field}")
    return mapping


def finite(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Operating point values must be finite numbers")
    return float(value)


def evaluate(case, solution, tolerance):
    tolerance = finite(tolerance)
    if tolerance <= 0:
        raise ValueError("A positive normalized tolerance is required")
    bus = indexed(solution["bus"], "id", {int(row[0]) for row in case.bus})
    gen = indexed(solution["gen"], "row", set(range(1, len(case.gen) + 1)))
    base = float(case.base)
    vm = {key: finite(row["vm_pu"]) for key, row in bus.items()}
    va = {key: finite(row["va_deg"]) for key, row in bus.items()}
    voltage = {key: cmath.rect(vm[key], math.radians(va[key])) for key in bus}
    incident = dict.fromkeys(bus, 0j)
    injected = dict.fromkeys(bus, 0j)
    maxima, buses, branches, generators, costs, loading = {}, [], [], [], [], []

    def check(name, violation, scale, location):
        record = maxima.setdefault(name, {"count": 0, "max_normalized": -1.0})
        record["count"] += 1
        value = max(0.0, violation) / scale
        if value > record["max_normalized"]:
            record.update(max_normalized=value, worst_location=location)

    def bounds(name, actual, low, high, location):
        check(name + "_min", float(low) - actual, max(1.0, abs(float(low))), location)
        check(name + "_max", actual - float(high), max(1.0, abs(float(high))), location)

    for k, (row, coeffs) in enumerate(zip(case.gen, case.cost, strict=True), start=1):
        key = int(row[0])
        pg, qg = finite(gen[k]["pg_mw"]), finite(gen[k]["qg_mvar"])
        online = row[7] > 0
        entry = {"row": k, "bus": key, "online": online, "pg_mw": pg, "qg_mvar": qg}
        if online:
            qmax, qmin, pmax, pmin = map(float, (row[3], row[4], row[8], row[9]))
            bounds("generator_p", pg, pmin, pmax, k)
            bounds("generator_q", qg, qmin, qmax, k)
            injected[key] += complex(pg, qg)
            a, b, c = map(float, coeffs)
            cost = (a * pg + b) * pg + c
            costs.append(cost)
            entry.update(pg_limits_mw=[pmin, pmax], qg_limits_mvar=[qmin, qmax], cost_per_hour=cost)
        else:
            check("offline_generator_p", abs(pg), 1.0, k)
            check("offline_generator_q", abs(qg), 1.0, k)
        generators.append(entry)

    for k, row in enumerate(case.branch, start=1):
        f, t = map(int, row[:2])
        r, x, b, rate, _, _, tap, shift, online, amin, amax = map(float, row[2:13])
        entry = {"row": k, "from_bus": f, "to_bus": t, "online": bool(online)}
        if online:
            ratio = cmath.rect(tap or 1.0, math.radians(shift))
            vf, vt = voltage[f], voltage[t]
            vf_internal = vf / ratio
            current = (vf_internal - vt) / complex(r, x)
            charging = complex(0, b / 2)
            sf = base * vf * ((current + charging * vf_internal) / ratio.conjugate()).conjugate()
            st = base * vt * (-current + charging * vt).conjugate()
            incident[f] += sf
            incident[t] += st
            angle = va[f] - va[t]
            bounds("branch_angle", angle, amin, amax, k)
            if rate > 0:
                for end, power in (("from", sf), ("to", st)):
                    check("branch_mva_" + end, abs(power) - rate, rate, k)
                    loading.append((abs(power) / rate, k, end))
            entry.update(
                delta_deg=angle, angle_limits_deg=[amin, amax], rate_a_mva=rate,
                from_mw=sf.real, from_mvar=sf.imag, from_mva=abs(sf),
                to_mw=st.real, to_mvar=st.imag, to_mva=abs(st),
            )
        branches.append(entry)

    for row in case.bus:
        key = int(row[0])
        demand = complex(float(row[2]), float(row[3]))
        shunt = complex(float(row[4]), -float(row[5])) * vm[key] ** 2
        residual = injected[key] - demand - incident[key] - shunt
        bounds("voltage", vm[key], row[12], row[11], key)
        if row[1] == 3:
            check("reference_angle", abs(va[key] - float(row[8])), 1.0, key)
        check("p_balance", abs(residual.real), base, key)
        check("q_balance", abs(residual.imag), base, key)
        buses.append({
            "id": key, "vm_pu": vm[key], "va_deg": va[key],
            "vm_limits_pu": [float(row[12]), float(row[11])],
            "demand_mw": demand.real, "demand_mvar": demand.imag,
            "shunt_mw": shunt.real, "shunt_mvar": shunt.imag,
            "p_residual_mw": residual.real, "q_residual_mvar": residual.imag,
        })

    objective = math.fsum(costs)
    check("objective", abs(finite(solution["objective"]) - objective), max(1.0, abs(objective)), "total")
    maximum = max(row["max_normalized"] for row in maxima.values())
    report = {
        "passed": maximum <= tolerance, "normalized_tolerance": tolerance,
        "max_normalized_violation": maximum, "checks": maxima,
        "objective_per_hour": objective, "base_mva": base,
        "generation_mw": math.fsum(row["pg_mw"] for row in generators),
        "demand_mw": math.fsum(row["demand_mw"] for row in buses),
        "bus": buses, "gen": generators, "branch": branches,
    }
    if loading:
        fraction, row, end = max(loading)
        report["highest_thermal_loading"] = {"fraction_of_rating": fraction, "row": row, "end": end}
    return report


def run(values, _parameters):
    raw = values["case_file"]
    case = parse_case(raw)
    solver = values["solver_result"]
    policy = values["acceptance"]
    digest = hashlib.sha256(raw).hexdigest()
    if solver["input_sha256"] != digest:
        raise ValueError("Solver and verifier received different MATPOWER bytes")
    valid, attempts = [], []
    for attempt in solver["attempts"]:
        summary = {k: v for k, v in attempt.items() if k not in {"bus", "gen", "bus_multipliers"}}
        if attempt["success"]:
            point = {
                "case": policy["case_id"], "objective": attempt["objective"],
                "bus": [{"id": int(key), "vm_pu": vm, "va_deg": va} for key, vm, va in attempt["bus"]],
                "gen": [{"row": k, "pg_mw": p, "qg_mvar": q} for k, (p, q) in enumerate(attempt["gen"], 1)],
            }
            report = evaluate(case, point, policy["normalized_tolerance"])
            summary.update(audit_passed=report["passed"], checked_cost_per_hour=report["objective_per_hour"],
                           max_normalized_violation=report["max_normalized_violation"])
            if report["passed"]:
                valid.append((report["objective_per_hour"], attempt["start_mode"], point, report, attempt))
        attempts.append(summary)
    if not valid:
        raise ValueError(f"No independently feasible candidate: {attempts}")
    _, mode, point, report, selected = min(valid, key=lambda row: row[:2])
    point["objective"] = report["objective_per_hour"]
    report = evaluate(case, point, policy["normalized_tolerance"])
    seeds = [
        [str(p), str(q), str(max(0.0, u) / (2 * vm)), str(max(0.0, l) / (2 * vm))]
        for (_, vm, _), (p, q, u, l) in zip(selected["bus"], selected["bus_multipliers"], strict=True)
    ]
    bound = lower_bound(case, seeds)
    if bound["status"] == "verified":
        bound["operating_cost_minus_bound_per_hour"] = str(
            Decimal(str(point["objective"])) - Decimal(bound["lower_bound_per_hour"])
        )
    report.update(input_sha256=digest, cost_lower_bound=bound)
    run_record = {k: v for k, v in solver.items() if k != "attempts"}
    run_record.update(attempts=attempts, selected_start_mode=mode)
    return {"verified_point": {"solution": point, "verification": report, "solver_run": run_record}}


def check(values, _parameters):
    verified = values["verified_point"]
    report = verified["verification"]
    case = parse_case(values["case_file"])
    recomputed = evaluate(
        case, verified["solution"], values["acceptance"]["normalized_tolerance"]
    )
    if not recomputed["passed"] or not all(report[name] == value for name, value in recomputed.items()):
        return False
    saved = report["cost_lower_bound"]
    if saved["status"] == "verified":
        proof = lower_bound(case, saved["multipliers_in_input_bus_order"])
        return all(saved[name] == value for name, value in proof.items())
    return saved["status"] == "unavailable"


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("case_file", type=Path)
    cmd.add_argument("solution", type=Path)
    cmd.add_argument("--tolerance", type=float, required=True)
    cmd.add_argument("--certificate", type=Path)
    args = cmd.parse_args()
    case = parse_case(args.case_file.read_bytes())
    point = json.loads(args.solution.read_bytes())
    report = evaluate(case, point, args.tolerance)
    if args.certificate:
        saved = json.loads(args.certificate.read_bytes())["cost_lower_bound"]
        proof = lower_bound(case, saved["multipliers_in_input_bus_order"])
        for key, value in proof.items():
            if saved[key] != value:
                raise ValueError(f"Cost certificate differs for {key}")
        report["cost_lower_bound"] = proof
    print(json.dumps(report, indent=2, allow_nan=False))
    raise SystemExit(0 if report["passed"] else 1)
