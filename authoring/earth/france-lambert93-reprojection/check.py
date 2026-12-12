"""Verify projected GeoPackage identity, CRS, persisted bounds, and content."""

from __future__ import annotations

import base64
import tempfile
import hashlib
import math
from pathlib import Path
from typing import Any

import fiona


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def check(outputs: dict[str, Any], parameters: dict[str, Any]) -> bool:
    try:
        request, result = outputs["request"], outputs["result"]
        if (
            request.get("target_crs") != "EPSG:2154"
            or result["target_crs"] != "EPSG:2154"
        ):
            return False
        if (
            request.get("source_crs") != "EPSG:4326"
            or result["source_crs"] != "EPSG:4326"
            or result["always_xy"] is not True
        ):
            return False
        if "geopackage_base64" in result:
            with tempfile.TemporaryDirectory() as directory:
                file = Path(directory) / "projected.gpkg"
                copy = dict(result, artifact_path=str(file))
                file.write_bytes(base64.b64decode(copy.pop("geopackage_base64"), validate=True))
                return check(dict(outputs, result=copy), parameters)
        artifact = Path(result["artifact_path"])
        if not artifact.is_file() or _sha256(artifact) != result["artifact_sha256"]:
            return False
        expected_layers = {"france-metropolitan": 1, "france-cities": 3}
        if {
            row["layer"]: row["feature_count"] for row in result["layers"]
        } != expected_layers:
            return False
        for layer in result["layers"]:
            with fiona.open(artifact, layer=layer["layer"]) as source:
                if (
                    len(source) != layer["feature_count"]
                    or source.crs.to_epsg() != 2154
                ):
                    return False
                bounds = [float(value) for value in source.bounds]
                if any(
                    not math.isclose(actual, expected, abs_tol=1e-6, rel_tol=1e-10)
                    for actual, expected in zip(bounds, layer["bounds_m"])
                ):
                    return False
                if layer["layer"] == "france-cities":
                    persisted = {
                        feature["properties"]["name"]: feature["geometry"]
                        for feature in source
                    }
                    listed = {feature["name"]: feature for feature in layer["features"]}
                    if set(persisted) != {"Paris", "Lille", "Lyon"}:
                        return False
                    for name, geometry in persisted.items():
                        point = geometry.coordinates
                        summary = listed[name]
                        if not math.isclose(
                            point[0], summary["x_m"], abs_tol=1e-7
                        ) or not math.isclose(point[1], summary["y_m"], abs_tol=1e-7):
                            return False
        return True
    except (KeyError, TypeError, ValueError, OSError, OverflowError):
        return False
