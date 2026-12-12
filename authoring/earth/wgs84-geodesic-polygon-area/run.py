"""WGS84 geodesic perimeter and area for a simple lon/lat polygon ring."""

from __future__ import annotations

import math
from typing import Any

from geographiclib.geodesic import Geodesic


def run(inputs: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:
    del parameters
    if (
        not isinstance(inputs, dict)
        or set(inputs) != {"request"}
        or not isinstance(inputs["request"], dict)
    ):
        raise ValueError("inputs must contain only the request object")
    vertices = inputs["request"].get("vertices")
    if not isinstance(vertices, list):
        raise TypeError("vertices must be a list of {lat_deg, lon_deg} objects")
    points: list[tuple[float, float]] = []
    for index, vertex in enumerate(vertices):
        if not isinstance(vertex, dict):
            raise TypeError(f"vertices[{index}] must be an object")
        lat, lon = vertex.get("lat_deg"), vertex.get("lon_deg")
        if any(
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(float(value))
            for value in (lat, lon)
        ):
            raise ValueError(f"vertices[{index}] coordinates must be finite numbers")
        lat, lon = float(lat), float(lon)
        if not -90 <= lat <= 90 or not -180 <= lon <= 180:
            raise ValueError(
                f"vertices[{index}] lies outside latitude/longitude bounds"
            )
        points.append((lat, lon))
    if len(points) >= 2 and points[0] == points[-1]:
        points.pop()
    if len(points) < 3 or len(set(points)) < 3:
        raise ValueError("a polygon requires at least three distinct vertices")
    if any(
        points[index] == points[(index + 1) % len(points)]
        for index in range(len(points))
    ):
        raise ValueError("consecutive polygon vertices must differ")

    polygon = Geodesic.WGS84.Polygon()
    for latitude, longitude in points:
        polygon.AddPoint(latitude, longitude)
    _, perimeter_m, signed_area_m2 = polygon.Compute(False, True)
    return {
        "result": {
            "area_m2": abs(float(signed_area_m2)),
            "perimeter_m": float(perimeter_m),
            "vertex_count": len(points),
            "ellipsoid": "WGS84",
        }
    }
