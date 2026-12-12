"""Run an offline Natural Earth reproject and validate the persisted GPKG."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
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
CASE = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))[0]


def main() -> None:
    output_dir = Path(
        os.environ.get("EARTH_GIS_OUTPUT_DIR", ROOT / "outputs")
    ).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    gpkg_path = output_dir / "france-metropolitan-2154.gpkg"
    result = RUN.run({"request": CASE["request"]}, {"output_path": str(gpkg_path)})[
        "result"
    ]
    outputs = {"request": CASE["request"], "result": result}
    assert CHECK.check(outputs, {}), "persisted GeoPackage invariants failed"
    reference = {
        "inputs": {"request": CASE["request"]},
        "scope": "Natural Earth France features transformed to EPSG:2154",
        "atol": CASE["atol"],
    }
    assert ORACLE.check(outputs, reference), "independent coordinate reference failed"
    report = {
        "component": "france-lambert93-reprojection",
        "passed": True,
        "result": result,
    }
    evidence = ROOT.parent / "evidence"
    evidence.mkdir(exist_ok=True)
    (evidence / "france-lambert93-reprojection.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
