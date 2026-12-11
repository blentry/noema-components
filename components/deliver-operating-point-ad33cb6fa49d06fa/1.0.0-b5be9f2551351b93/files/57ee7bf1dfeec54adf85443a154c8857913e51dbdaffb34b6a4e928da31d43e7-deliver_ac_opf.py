"""Validate and write a checked AC operating point and its audit trail."""

import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import tempfile

from jsonschema import Draft202012Validator
from referencing import Registry


def encoded(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write_atomic(directory, name, raw):
    fd, draft = tempfile.mkstemp(prefix=f".{name}-", dir=directory)
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(raw)
            file.flush()
            os.fsync(file.fileno())
        os.replace(draft, directory / name)
    finally:
        Path(draft).unlink(missing_ok=True)


def run(values, _parameters, *, action_key):
    verified = values["verified_point"]
    if verified["verification"]["passed"] is not True:
        raise ValueError("AC balance and limit checks must pass before delivery")
    schema_raw = values["solution_schema"]
    schema = json.loads(schema_raw)
    Draft202012Validator.check_schema(schema)
    # An empty local registry resolves in-document references and blocks external retrieval.
    Draft202012Validator(schema, registry=Registry()).validate(verified["solution"])
    config = values["delivery_settings"]
    destination = Path(config["directory"])
    if not destination.is_absolute():
        raise ValueError("Expected an absolute local output directory")
    destination.mkdir(parents=True, exist_ok=True)
    solution = encoded(verified["solution"])
    verification = encoded(verified["verification"])
    files = {"solution.json": digest(solution), "verification.json": digest(verification)}
    record = {
        "noema": {
            **config["provenance"], "version": version("noema"), "delivery_action": action_key,
        },
        "solver": verified["solver_run"],
        "serializer": {"jsonschema": version("jsonschema"), "schema_sha256": digest(schema_raw)},
        "artifacts_sha256": files,
    }
    run_record = encoded(record)
    write_atomic(destination, "verification.json", verification)
    write_atomic(destination, "run.json", run_record)
    write_atomic(destination, "solution.json", solution)
    return {"delivery": {
        "directory": str(destination), "solution": "solution.json", "verification": "verification.json",
        "run_record": "run.json", "sha256": {**files, "run.json": digest(run_record)},
        "objective_per_hour": verified["solution"]["objective"],
        "max_normalized_violation": verified["verification"]["max_normalized_violation"],
    }}
