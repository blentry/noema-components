"""Minimize makespan for a fixed-machine, non-preemptive job shop."""

import hashlib
import json
from importlib.metadata import version
import platform

from ortools.sat.python import cp_model


def read_jobs(raw):
    problem = json.loads(raw)
    jobs = problem["jobs"]
    machines = problem["machine_count"]
    if type(machines) is not int or machines < 1 or not jobs:
        raise ValueError("Expected nonempty jobs and a positive machine count")
    if len(jobs) != problem["job_count"]:
        raise ValueError("Job count differs from the declared count")
    routes = []
    for job_id, job in enumerate(jobs):
        if job["job"] != job_id or not job["operations"]:
            raise ValueError("Expected nonempty routes with consecutive job IDs")
        route = []
        for index, op in enumerate(job["operations"]):
            machine, duration = op["machine"], op["duration"]
            if op["operation"] != index or type(machine) is not int or not 0 <= machine < machines:
                raise ValueError(f"Invalid operation or machine at {job_id}/{index}")
            if type(duration) is not int or duration <= 0:
                raise ValueError(f"Invalid duration at {job_id}/{index}")
            route.append((machine, duration))
        routes.append(route)
    return routes, machines


def run(values, parameters):
    raw = values["problem_json"]
    jobs, machine_count = read_jobs(raw)
    totals = [sum(duration for _, duration in route) for route in jobs]
    horizon = sum(totals)
    model = cp_model.CpModel()
    by_machine = [[] for _ in range(machine_count)]
    loads = [0] * machine_count
    heads = [horizon] * machine_count
    tails = [horizon] * machine_count
    tasks, last_ends = [], []
    for job, route in enumerate(jobs):
        head = 0
        previous_end = None
        for operation, (machine, duration) in enumerate(route):
            tail = totals[job] - head - duration
            label = f"j{job}_o{operation}"
            start = model.new_int_var(head, horizon - tail - duration, f"s_{label}")
            end = model.new_int_var(head + duration, horizon - tail, f"e_{label}")
            interval = model.new_interval_var(start, duration, end, label)
            if previous_end is not None:
                model.add(start >= previous_end)
            previous_end = end
            by_machine[machine].append(interval)
            loads[machine] += duration
            heads[machine] = min(heads[machine], head)
            tails[machine] = min(tails[machine], tail)
            tasks.append((job, operation, machine, start, end))
            head += duration
        last_ends.append(previous_end)
    lower_bound = max(totals)
    for machine, intervals in enumerate(by_machine):
        if intervals:
            model.add_no_overlap(intervals)
            lower_bound = max(lower_bound, heads[machine] + loads[machine] + tails[machine])
    makespan = model.new_int_var(lower_bound, horizon, "makespan")
    model.add_max_equality(makespan, last_ends)
    model.minimize(makespan)

    solver = cp_model.CpSolver()
    workers = parameters.get("workers", 8)
    seed = parameters.get("random_seed", 1)
    time_limit = parameters.get("time_limit_seconds", 48)
    solver.parameters.num_workers = workers
    solver.parameters.random_seed = seed
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.use_strong_propagation_in_disjunctive = True
    status = solver.solve(model)
    has_solution = status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    schedule = None
    if has_solution:
        schedule = {
            "makespan": solver.value(makespan),
            "operations": [
                {
                    "job": job,
                    "operation": operation,
                    "machine": machine,
                    "start": solver.value(start),
                    "end": solver.value(end),
                }
                for job, operation, machine, start, end in tasks
            ],
        }
    return {
        "candidate": {
            "schedule": schedule,
            "routes": jobs,
            "machine_count": machine_count,
            "run": {
                "python": platform.python_version(),
                "ortools": version("ortools"),
                "engine": "OR-Tools CP-SAT",
                "problem_sha256": hashlib.sha256(raw).hexdigest(),
                "parameters": {
                    "num_workers": workers,
                    "random_seed": seed,
                    "max_time_in_seconds": time_limit,
                    "use_strong_propagation_in_disjunctive": True,
                },
                "status": solver.status_name(status),
                "objective": schedule["makespan"] if has_solution else None,
                "best_objective_bound": int(solver.best_objective_bound) if has_solution else None,
                "model_horizon": horizon,
                "model_initial_lower_bound": lower_bound,
                "branches": solver.num_branches,
                "conflicts": solver.num_conflicts,
                "wall_time_seconds": solver.wall_time,
                "deterministic_time": solver.response_proto.deterministic_time,
            },
        }
    }
