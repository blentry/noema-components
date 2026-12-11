"""Write checked job-shop data to JSON and to a shop-floor table in CSV."""

import csv
import hashlib
import io
import json
from importlib.metadata import version
from pathlib import Path
from tempfile import NamedTemporaryFile

from jsonschema import Draft202012Validator
from referencing import Registry


FIELDS = ("job", "operation", "machine", "start", "end")


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def write_atomically(path, content):
    with NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as stream:
        pending = Path(stream.name)
        try:
            stream.write(content)
            stream.close()
            pending.replace(path)
        finally:
            pending.unlink(missing_ok=True)


def run(values, parameters, *, action_key=None):
    checked = values["verified"]
    schema_raw = values["solution_schema"]
    schema = json.loads(schema_raw)
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, registry=Registry()).validate(checked["solution"])
    solution = json_bytes(checked["solution"])
    if len(solution) > 256 * 1024:
        raise ValueError("solution.json exceeds 256 KiB")
    rows = checked["solution"]["operations"]
    integers = [checked["solution"]["makespan"], *(row[field] for row in rows for field in FIELDS)]
    if any(type(value) is not int or not 0 <= value < 10**18 for value in integers):
        raise ValueError("Solution values must be nonnegative integers of at most 18 decimal digits")
    table = io.StringIO(newline="")
    writer = csv.DictWriter(table, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(sorted(rows, key=lambda row: (row["machine"], row["start"], row["job"])))
    files = {"solution.json": solution, "schedule.csv": table.getvalue().encode("utf-8")}
    manifest = {
        "makespan": checked["solution"]["makespan"],
        "optimization": checked["optimization"],
        "verification": checked["verification"],
        "output_validation": {
            "jsonschema": version("jsonschema"),
            "schema_sha256": hashlib.sha256(schema_raw).hexdigest(),
            "schema_pass": True,
        },
        "noema": {"version": version("noema"), "delivery_action": action_key},
        "files": {
            name: {"sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}
            for name, content in files.items()
        },
    }
    destination = Path(values["destination"])
    if not destination.is_absolute():
        raise ValueError("Expected an absolute output directory")
    destination.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        write_atomically(destination / name, content)
    write_atomically(destination / "run.json", json_bytes(manifest))
    return {
        "delivery": {
            "directory": str(destination),
            "makespan": manifest["makespan"],
            "operation_count": len(rows),
            "files": list(files) + ["run.json"],
            "checks": manifest["verification"]["status"],
        }
    }
