"""Check geodesic polygon input and result attributes."""

from __future__ import annotations

import math
from typing import Any


def check(outputs: dict[str, Any], parameters: dict[str, Any]) -> bool:
    try:
        vertices = outputs["request"]["vertices"]
        result = outputs["result"]
        parsed = [
            (float(point["lat_deg"]), float(point["lon_deg"])) for point in vertices
        ]
        if len(parsed) >= 2 and parsed[0] == parsed[-1]:
            parsed.pop()
        if len(parsed) < 3 or len(set(parsed)) < 3:
            return False
        if any(not (-90 <= lat <= 90 and -180 <= lon <= 180) for lat, lon in parsed):
            return False
        area = float(result["area_m2"])
        perimeter = float(result["perimeter_m"])
        if not (
            math.isfinite(area)
            and math.isfinite(perimeter)
            and area > 0
            and perimeter > 0
        ):
            return False
        if result["ellipsoid"] != "WGS84" or result["vertex_count"] != len(parsed):
            return False
        return area < 4 * math.pi * 6378137.0**2
    except (KeyError, TypeError, ValueError, IndexError, OverflowError):
        return False
