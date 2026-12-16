"""Bind the fixed longitudinal relations to the supplied mass properties."""

from hashlib import sha256
import json
from pathlib import Path
import runpy


RESOURCES = Path(__file__).resolve().parent / "resources"
Balance = runpy.run_path(str(RESOURCES / "balance.py"))["Balance"]


def run(inputs, parameters):
    request = inputs.get("request")
    if not isinstance(request, dict) or set(request) != {"mass_kg", "rotating_mass_kg"}:
        raise ValueError("request must specify mass_kg and rotating_mass_kg")
    mass, rotating = request["mass_kg"], request["rotating_mass_kg"]
    if type(mass) not in (int, float) or type(rotating) not in (int, float):
        raise ValueError("mass properties must be numbers in kg")

    model = json.loads((RESOURCES / "model.json").read_bytes())
    variables = model["variables"]
    variables["m"]["value"] = mass
    variables["mr"]["value"] = rotating
    variables["M"]["value"] = mass + rotating
    variables["G"]["value"] = mass * variables["g"]["value"]
    Balance(model)
    files = {
        "balance.py": (RESOURCES / "balance.py").read_bytes().decode(),
        "__main__.py": (RESOURCES / "__main__.py").read_bytes().decode(),
        "LICENSE": (RESOURCES.parent / "LICENSE").read_bytes().decode(),
        "model.json": json.dumps(model, sort_keys=True, allow_nan=False),
    }
    model["source"] = {
        "origin": "urn:noema:component:longitudinal-balance:6.0.0/delivery/balance",
        "entry": "__main__.py",
        "license": "LICENSE",
        "environment": {"python": "3.12.3", "packages": {}},
        "files": files,
        "digests": {key: "sha256:" + sha256(value.encode()).hexdigest() for key, value in files.items()},
    }
    return {"result": model}
