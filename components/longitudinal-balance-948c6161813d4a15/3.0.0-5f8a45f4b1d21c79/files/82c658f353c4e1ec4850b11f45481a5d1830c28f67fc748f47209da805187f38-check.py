"""Independently check the physical meaning and binding of the reported model."""

from hashlib import sha256
import json
import math
from pathlib import Path


def check(outputs, parameters):
    try:
        request = parameters["inputs"]["request"]
        if outputs.get("request", request) != request:
            return False
        model = outputs["result"]
        source = model["source"]
        files = source["files"]
        if (source["origin"] != "urn:noema:component:longitudinal-balance:3.0.0/delivery/balance"
                or source["entry"] != "__main__.py" or source["license"] != "LICENSE"
                or source["environment"] != {"python": "3.12.3", "packages": {}}
                or set(files) != {"__main__.py", "balance.py", "model.json", "LICENSE"}
                or source["digests"] != {k: "sha256:" + sha256(v.encode()).hexdigest() for k, v in files.items()}):
            return False
        root = Path(__file__).resolve().parent
        for key in ("__main__.py", "balance.py", "LICENSE"):
            path = root / key if key == "LICENSE" else root / "resources" / key
            if files[key].encode() != path.read_bytes():
                return False
        if json.loads(files["model.json"]) != {k: v for k, v in model.items() if k != "source"}:
            return False
        for field in ("assumptions", "sources"):
            items = model[field]
            if not isinstance(items, list) or not items or not all(isinstance(s, str) and s.strip() for s in items):
                return False
        if model["relations"] != {
            "inertia": "M = m + mr",
            "weight": "G = m*g",
            "force_balance": "F = M*a + R + G*s",
            "wheel_work": "W = F*dx",
            "positive_work": "W_pos = max(0, W)",
        }:
            return False
        symbols = model["variables"]
        units = {name: item["unit"] for name, item in symbols.items() if item["meaning"].strip()}
        if units != {
            "m": "kg", "mr": "kg", "g": "m/s2", "M": "kg", "G": "N", "a": "m/s2",
            "R": "N", "s": "1", "F": "N", "dx": "m", "W": "J", "W_pos": "J",
        }:
            return False
        values = {name: item["value"] for name, item in symbols.items() if "value" in item}
        mass, rotating = request["mass_kg"], request["rotating_mass_kg"]
        if not all(type(x) in (float, int) and math.isfinite(x) for x in (*values.values(), mass, rotating)):
            return False
        return mass > 0 and rotating >= 0 and values == {
            "m": mass, "mr": rotating, "g": 9.80665, "G": mass * 9.80665, "M": mass + rotating,
        }
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        return False
