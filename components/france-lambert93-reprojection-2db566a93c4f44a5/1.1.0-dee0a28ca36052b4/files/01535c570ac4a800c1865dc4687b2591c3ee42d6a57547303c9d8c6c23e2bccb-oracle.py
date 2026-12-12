"""Compare projected features to fixed independent OGR/PROJ references."""

from __future__ import annotations

import math
from typing import Any

CITY_REFERENCE = {
    "Lille": [705530.1529800666, 7061669.000764892],
    "Lyon": [842054.496027893, 6520793.698070494],
    "Paris": [652528.4921326896, 6862200.680474379],
}


def check(outputs: dict[str, Any], parameters: dict[str, Any]) -> bool:
    try:
        if (
            parameters.get("scope")
            != "Natural Earth France features transformed to EPSG:2154"
        ):
            return False
        if outputs["request"] != parameters["inputs"]["request"]:
            return False
        result = outputs["result"]
        tolerance = float(parameters.get("atol", 0.02))
        if result["target_crs"] != "EPSG:2154" or result["always_xy"] is not True:
            return False
        layers = {layer["layer"]: layer for layer in result["layers"]}
        if (
            layers["france-metropolitan"]["feature_count"] != 1
            or layers["france-cities"]["feature_count"] != 3
        ):
            return False
        cities = {
            feature["name"]: feature for feature in layers["france-cities"]["features"]
        }
        reference = parameters["reference"]
        if reference and (reference["target_crs"] != result["target_crs"]
                          or reference["always_xy"] is not True
                          or reference["layer_counts"] != {k: v["feature_count"] for k, v in layers.items()}
                          or reference["city_coordinates_m"] != CITY_REFERENCE):
            return False
        for name, (expected_x, expected_y) in CITY_REFERENCE.items():
            if not math.isclose(
                cities[name]["x_m"], expected_x, abs_tol=tolerance, rel_tol=0.0
            ):
                return False
            if not math.isclose(
                cities[name]["y_m"], expected_y, abs_tol=tolerance, rel_tol=0.0
            ):
                return False
        expected_bounds = [
            99767.8373245009,
            6049794.795004766,
            1242614.2783013175,
            7110327.122134584,
        ]
        if reference and reference["france_bounds_m"] != expected_bounds:
            return False
        return all(
            math.isclose(actual, expected, abs_tol=0.05, rel_tol=0.0)
            for actual, expected in zip(
                layers["france-metropolitan"]["bounds_m"], expected_bounds
            )
        )
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
