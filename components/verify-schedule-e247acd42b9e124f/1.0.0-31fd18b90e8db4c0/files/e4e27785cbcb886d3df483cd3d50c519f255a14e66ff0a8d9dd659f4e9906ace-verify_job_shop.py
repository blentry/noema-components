"""Check a job-shop schedule against a second input and the solver receipt."""

from collections import defaultdict
import hashlib


FIELDS = ("job", "operation", "machine", "start", "end")


def read_routes(raw):
    lines = [line.split() for line in raw.decode("utf-8").splitlines() if line.strip()]
    if not lines or len(lines[0]) != 2:
        raise ValueError("Expected a job-count and machine-count header")
    count, machines = map(int, lines[0])
    if count < 1 or machines < 1 or len(lines) != count + 1:
        raise ValueError("Invalid numeric job-shop dimensions")
    jobs = []
    for line in lines[1:]:
        pairs = [int(field) for field in line]
        if not pairs or len(pairs) % 2:
            raise ValueError("Each job needs one or more machine-duration pairs")
        route = list(zip(pairs[::2], pairs[1::2], strict=True))
        if any(not 0 <= machine < machines or duration <= 0 for machine, duration in route):
            raise ValueError("Invalid machine or duration in numeric input")
        jobs.append(route)
    return jobs, machines


def verify(values):
    candidate = values["candidate"]
    raw = values["instance_text"]
    routes, machine_count = read_routes(raw)
    model_routes = [[tuple(pair) for pair in route] for route in candidate["routes"]]
    if model_routes != routes or candidate["machine_count"] != machine_count:
        raise ValueError("The numeric input and the solver input describe different jobs")
    expected = {
        (job, operation): pair
        for job, route in enumerate(routes)
        for operation, pair in enumerate(route)
    }
    schedule = candidate["schedule"]
    run = candidate["run"]
    if not isinstance(schedule, dict) or set(schedule) != {"makespan", "operations"}:
        raise ValueError(f"No schedule to check (solver status {run['status']})")
    operations = schedule["operations"]
    seen = {}
    by_machine = defaultdict(list)
    for row in operations:
        if set(row) != set(FIELDS) or any(type(row[key]) is not int or row[key] < 0 for key in FIELDS):
            raise ValueError(f"Invalid row: {row!r}")
        key = row["job"], row["operation"]
        if key in seen or key not in expected:
            raise ValueError(f"Duplicate or unknown operation {key}")
        machine, duration = expected[key]
        start, end = row["start"], row["end"]
        if row["machine"] != machine or end - start != duration:
            raise ValueError(f"Wrong machine or duration for {key}")
        seen[key] = start, end
        by_machine[machine].append((start, end))
    if seen.keys() != expected.keys():
        raise ValueError("Schedule does not cover every operation exactly once")
    job_edges = 0
    for job, route in enumerate(routes):
        for index in range(1, len(route)):
            if seen[job, index - 1][1] > seen[job, index][0]:
                raise ValueError(f"Job {job} has overlapping or out-of-order operations")
            job_edges += 1
    machine_edges = 0
    for machine, slots in by_machine.items():
        ordered = sorted(slots)
        for (_, end), (start, _) in zip(ordered, ordered[1:]):
            if end > start:
                raise ValueError(f"Machine {machine} is booked twice")
            machine_edges += 1
    makespan = max(end for _, end in seen.values())
    if type(schedule["makespan"]) is not int or schedule["makespan"] != makespan:
        raise ValueError("Makespan differs from the last operation's finish time")
    if run["status"] != "OPTIMAL" or run["objective"] != makespan or run["best_objective_bound"] != makespan:
        raise ValueError("The solver receipt does not establish this makespan as optimal")
    return {
        "status": "pass",
        "instance_sha256": hashlib.sha256(raw).hexdigest(),
        "job_count": len(routes),
        "machine_count": machine_count,
        "operation_count": len(seen),
        "job_precedences_checked": job_edges,
        "machine_neighbors_checked": machine_edges,
        "makespan_recomputed": makespan,
        "optimality_basis": "CP-SAT OPTIMAL with matching objective and lower bound",
    }


def check(values, parameters):
    try:
        verify(values)
    except ValueError:
        return False
    return True


def run(values, parameters):
    return {
        "verified": {
            "solution": values["candidate"]["schedule"],
            "optimization": values["candidate"]["run"],
            "verification": verify(values),
        }
    }
