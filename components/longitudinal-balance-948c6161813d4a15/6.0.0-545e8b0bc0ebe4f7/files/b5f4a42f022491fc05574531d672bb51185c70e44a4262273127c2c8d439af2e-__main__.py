"""Solve one forward increment using this application's fixed mass model."""

from hashlib import sha256
import json
import math
import sys
from zipfile import ZipFile

import balance


def main():
    request = json.load(sys.stdin)
    fields = {"resistance_N", "projection", "distance_m"}
    if not isinstance(request, dict) or set(request) not in (
        fields | {"acceleration_mps2"}, fields | {"wheel_force_N"}
    ):
        raise ValueError("Supply one acceleration or wheel force and one fixed-mass increment")
    if any(type(v) not in (float, int) or not math.isfinite(v) for v in request.values()):
        raise ValueError("Expected finite numbers in SI units")
    if abs(request["projection"]) > 1:
        raise ValueError("Expected signed gravity projection in [-1,1]")
    with ZipFile(sys.argv[0]) as package:
        model = package.read("model.json")
    solver = balance.Balance(json.loads(model))
    load = request["resistance_N"], request["projection"]
    if "acceleration_mps2" in request:
        acceleration = request["acceleration_mps2"]
        force = solver.wheel_force(acceleration, *load)
        method = "wheel_force"
    else:
        force = request["wheel_force_N"]
        acceleration = solver.acceleration(force, *load)
        method = "acceleration"
    signed, positive = solver.wheel_work(force, request["distance_m"])
    code = balance.__loader__.get_data(balance.__file__)
    json.dump({
        "wheel_force_N": force, "acceleration_mps2": acceleration,
        "work_J": signed, "positive_work_J": positive,
        "used": {"balance.py": "sha256:" + sha256(code).hexdigest(),
                 "model.json": "sha256:" + sha256(model).hexdigest(),
                 "methods": [method, "wheel_work"]},
    }, sys.stdout, allow_nan=False)


if __name__ == "__main__":
    main()
