"""Reproject fixed real Natural Earth vector fixtures into a GeoPackage."""

from __future__ import annotations

import base64
import tempfile
import hashlib
import json
from pathlib import Path
from typing import Any

import fiona
from pyproj import CRS, Transformer
from shapely.geometry import mapping, shape
from shapely.ops import transform as transform_geometry

HERE = Path(__file__).resolve().parent
FIXTURES = {
    "france-metropolitan": (
        "resources/france-metropolitan.geojson",
        "d9ca36411483bdf9bf4d6f2ca850a28e3da8a94690b2e4e4c18f83377990077a",
    ),
    "france-cities": (
        "resources/france-cities.geojson",
        "8492261c03cc0f7bf9f0c344e9bca363c6ee176005ff61e0f49cd6caac7997a9",
    ),
}


def _digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run(inputs: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(inputs, dict) or set(inputs) != {"request"}:
        raise ValueError("inputs must contain only request")
    request = inputs["request"]
    if request != {
        "source_crs": "EPSG:4326",
        "target_crs": "EPSG:2154",
        "fixture": "france-metropolitan-and-cities",
    }:
        raise ValueError(
            "request must select the pinned France fixture and declared CRSs"
        )
    output_path = parameters.get("output_path")
    if output_path is None:
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "projection.gpkg"
            data = run(inputs, {"output_path": str(file)})
            data["result"].pop("artifact_path")
            data["result"]["geopackage_base64"] = base64.b64encode(file.read_bytes()).decode("ascii")
            return data
    if not isinstance(output_path, str) or not output_path:
        raise ValueError(
            "parameters.output_path must be an explicit GeoPackage file path"
        )
    destination = Path(output_path).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    source_crs = CRS.from_epsg(4326)
    target_crs = CRS.from_epsg(2154)
    transformer = Transformer.from_crs(source_crs, target_crs, always_xy=True)
    layers = []
    for layer, (relative_path, expected_digest) in FIXTURES.items():
        source_path = HERE / relative_path
        if _digest(source_path) != expected_digest:
            raise RuntimeError(
                f"pinned source fixture failed SHA-256 verification: {layer}"
            )
        source = json.loads(source_path.read_text(encoding="utf-8"))
        projected_features = []
        for feature in source["features"]:
            projected = transform_geometry(
                transformer.transform, shape(feature["geometry"])
            )
            if not projected.is_valid or projected.is_empty:
                raise ValueError(f"reprojection produced invalid geometry in {layer}")
            projected_features.append((feature["properties"], projected))
        schema = {
            "geometry": projected_features[0][1].geom_type,
            "properties": {
                key: "str" if isinstance(value, str) else "int"
                for key, value in projected_features[0][0].items()
            },
        }
        with fiona.open(
            destination,
            mode="w",
            driver="GPKG",
            layer=layer,
            crs=target_crs,
            schema=schema,
            append_subdataset=bool(layers),
        ) as output:
            for properties, geometry in projected_features:
                output.write({"geometry": mapping(geometry), "properties": properties})
        bounds = [float(value) for value in projected_features[0][1].bounds]
        feature_summaries = []
        for properties, geometry in projected_features:
            bounds = [
                min(bounds[0], geometry.bounds[0]),
                min(bounds[1], geometry.bounds[1]),
                max(bounds[2], geometry.bounds[2]),
                max(bounds[3], geometry.bounds[3]),
            ]
            summary = {
                "name": properties["name"],
                "bounds_m": [float(v) for v in geometry.bounds],
            }
            if geometry.geom_type in ("Polygon", "MultiPolygon"):
                summary["area_m2"] = float(geometry.area)
            else:
                summary["x_m"], summary["y_m"] = float(geometry.x), float(geometry.y)
            feature_summaries.append(summary)
        layers.append(
            {
                "layer": layer,
                "feature_count": len(projected_features),
                "bounds_m": bounds,
                "features": feature_summaries,
            }
        )
    return {
        "result": {
            "artifact_path": str(destination),
            "artifact_sha256": _digest(destination),
            "source_crs": source_crs.to_string(),
            "target_crs": target_crs.to_string(),
            "always_xy": True,
            "layers": layers,
        }
    }
