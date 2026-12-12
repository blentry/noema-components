"""Exercise the persisted GeoPackage and compare against independent OGR."""

from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

import fiona
from fiona.transform import transform_geom
from pyproj import Transformer
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("reproject_run", ROOT / "run.py")
RUN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUN)
CHECK_SPEC = importlib.util.spec_from_file_location(
    "reproject_check", ROOT / "check.py"
)
CHECK = importlib.util.module_from_spec(CHECK_SPEC)
CHECK_SPEC.loader.exec_module(CHECK)
ORACLE_SPEC = importlib.util.spec_from_file_location(
    "reproject_oracle", ROOT / "oracle.py"
)
ORACLE = importlib.util.module_from_spec(ORACLE_SPEC)
ORACLE_SPEC.loader.exec_module(ORACLE)
REQUEST = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))[0]["request"]


class ReprojectionTests(unittest.TestCase):
    def test_writes_reopened_projected_geopackage(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "france.gpkg")
            outputs = {
                "request": REQUEST,
                **RUN.run({"request": REQUEST}, {"output_path": path}),
            }
            self.assertTrue(CHECK.check(outputs, {}))
            reference = {
                "reference": {},
                "inputs": {"request": REQUEST},
                "scope": "Natural Earth France features transformed to EPSG:2154",
            }
            self.assertTrue(ORACLE.check(outputs, reference))

    def test_projected_geometry_matches_independent_gdal_ogr_transform(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "france.gpkg"
            RUN.run({"request": REQUEST}, {"output_path": str(path)})
            with fiona.open(ROOT / "resources/france-metropolitan.geojson") as source:
                original = next(iter(source))["geometry"]
            independent = shape(transform_geom("EPSG:4326", "EPSG:2154", original))
            with fiona.open(path, layer="france-metropolitan") as output:
                persisted = shape(next(iter(output))["geometry"])
            self.assertLess(independent.hausdorff_distance(persisted), 0.02)

    def test_longitude_latitude_axis_order_is_explicit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "france.gpkg")
            outputs = RUN.run({"request": REQUEST}, {"output_path": path})
            points = {
                feature["name"]: feature
                for feature in outputs["result"]["layers"][1]["features"]
            }
            source = {
                "Lille": (3.078062, 50.651915),
                "Lyon": (4.828085, 45.771954),
                "Paris": (2.352992, 48.858092),
            }
            transform = Transformer.from_crs("EPSG:4326", "EPSG:2154", always_xy=True)
            for name, (longitude, latitude) in source.items():
                x, y = transform.transform(longitude, latitude)
                self.assertAlmostEqual(points[name]["x_m"], x, places=6)
                self.assertAlmostEqual(points[name]["y_m"], y, places=6)


if __name__ == "__main__":
    unittest.main()
