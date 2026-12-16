#!/usr/bin/python3
"""Extract and independently verify the eight fixed products from current ledgers."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import sqlite3
import struct
import subprocess
from pathlib import Path
from zipfile import ZipFile

ROMAN = """
import json,sys
sys.path.insert(0,sys.argv[1])
import field_roman as codec
assert codec.__file__.startswith(sys.argv[1]+'/')
numbers=json.load(sys.stdin)
words=list(map(codec.encode,numbers))
reverse=list(map(codec.decode,words)) if hasattr(codec,'decode') else None
print(json.dumps([words,reverse]))
"""
LAYOUT = """
import json,sys
sys.path.insert(0,sys.argv[1])
import klayout.db as db
layout=db.Layout()
layout.read(sys.argv[2])
top=layout.top_cell()
assert not any(cell.is_empty() for cell in layout.each_cell())
labels={shape.text.string for idx in layout.layer_indices()
        for shape in top.shapes(idx).each() if shape.is_text()}
box=top.bbox()
print(json.dumps([top.name,[box.width(),box.height()],layout.dbu,len(labels)]))
"""
PRODUCTS = {
    "python-offline-product": ("archive_base64", "digest"),
    "roman-wheel": ("wheel_base64", "sha256"),
    "survey-data-product": ("database_base64", "database_sha256"),
    "france-lambert93-reprojection": ("geopackage_base64", "artifact_sha256"),
    "dual-pump-pmod-stimulus": ("artifact_bundle_base64", "artifact_bundle_sha256"),
    "dual-pump-asic": ("gds_base64", "gds_sha256"),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def execute(arguments, value=None):
    result = subprocess.run(
        [
            "/usr/bin/python3",
            "-I",
            "-S",
            "-B",
            "-X",
            "faulthandler",
            *map(str, arguments),
        ],
        input=json.dumps(value).encode(),
        capture_output=True,
        timeout=60,
        check=False,
    )
    if result.returncode:
        raise AssertionError(
            {
                "arguments": list(map(str, arguments)),
                "returncode": result.returncode,
                "stderr": result.stderr.decode(errors="replace"),
            }
        )
    return json.loads(result.stdout)


def records(project, selected):
    project = Path(project).resolve()
    qualification = json.loads((project / "qualification.json").read_bytes())
    database = project / ".noema/ledger.sqlite3"
    connection = sqlite3.connect(database.as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        for component in qualification["components"]:
            if component["key"] not in selected:
                continue
            for checked in component["cases"]:
                if not checked["passed"]:
                    raise AssertionError(
                        {"component": component["key"], "case": checked}
                    )
                row = connection.execute(
                    "SELECT detail FROM runs WHERE id=?", (checked["run"],)
                ).fetchone()
                if row is None:
                    raise AssertionError("Missing original execution " + checked["run"])
                run = json.loads(row[0])
                if run["status"] != "completed":
                    raise AssertionError(run)
                snapshot = json.loads(
                    connection.execute(
                        "SELECT frame FROM frames WHERE run_id=? AND path='$program'",
                        (checked["run"],),
                    ).fetchone()[0]
                )
                frozen = snapshot["components"][snapshot["root"]]
                if (
                    frozen["id"] != component["component"]
                    or frozen["revision"] != component["revision"]
                ):
                    raise AssertionError(
                        "Qualification and executed component identities differ"
                    )
                case = next(
                    value
                    for value in frozen["definition"]["cases"]
                    if value["id"] == checked["case"]
                )
                observed = [
                    event[0]
                    for event in connection.execute(
                        "SELECT detail FROM events WHERE run_id=? AND kind='qualification_observed'",
                        (checked["run"],),
                    )
                ]
                if not any(
                    json.loads(value).get("case") == case["id"] for value in observed
                ):
                    raise AssertionError(
                        "No actual qualification observation for " + case["id"]
                    )
                yield (
                    component["key"],
                    case,
                    run["outputs"]["report"]["value"],
                    {
                        "project": str(project),
                        "run": checked["run"],
                        "case": case["id"],
                        "component": frozen["id"],
                        "revision": frozen["revision"],
                        "report_digest": digest(
                            json.dumps(
                                run["outputs"]["report"],
                                sort_keys=True,
                                separators=(",", ":"),
                                ensure_ascii=False,
                            ).encode()
                        ),
                    },
                )
    finally:
        connection.close()


def name(key, case):
    request = case["inputs"]["request"]
    if key == "python-offline-product":
        return request["filename"]
    if key == "roman-wheel":
        return f"field_roman-{request['version']}-py3-none-any.whl"
    return {
        "survey-data-product": "antarctic-survey.sqlite",
        "france-lambert93-reprojection": "france.gpkg",
        "dual-pump-pmod-stimulus": "board.zip",
        "dual-pump-asic": "controller.gds",
    }[key]


def extract(fixed, board, destination):
    destination = Path(destination).resolve()
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("Product destination must be empty")
    destination.mkdir(parents=True, exist_ok=True)
    sums, cases, sources = {}, {}, {}
    inputs = list(records(fixed, set(PRODUCTS) - {"dual-pump-pmod-stimulus"}))
    inputs.extend(records(board, {"dual-pump-pmod-stimulus"}))
    for key, case, result, source in inputs:
        field, checksum = PRODUCTS[key]
        raw = base64.b64decode(result[field], validate=True)
        expected = result[checksum].removeprefix("sha256:")
        if digest(raw) != expected:
            raise AssertionError("Executed product differs from its output digest")
        filename = name(key, case)
        if filename in sums and sums[filename] != expected:
            raise AssertionError("Two fixed cases produced conflicting files")
        (destination / filename).write_bytes(raw)
        sums[filename] = expected
        cases.setdefault(key, []).append(case)
        sources.setdefault(filename, []).append(
            {**source, "field": field, "sha256": expected}
        )
    if len(sums) != 8 or set(cases) != set(PRODUCTS):
        raise AssertionError({"files": sums, "case_groups": list(cases)})
    (destination / "sha256.json").write_text(
        json.dumps(sums, sort_keys=True, indent=2) + "\n"
    )
    return sums, cases, sources


def verify(directory, sums, cases, klayout_python):
    directory = Path(directory)
    if sums != {
        filename: digest((directory / filename).read_bytes()) for filename in sums
    }:
        raise AssertionError("Extracted product inventory changed")

    def database(filename, sizes):
        db = sqlite3.connect(
            (directory / filename).as_uri() + "?mode=ro&immutable=1", uri=True
        )
        if (
            db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
            or db.execute("PRAGMA foreign_key_check").fetchall()
        ):
            raise AssertionError("Database integrity check failed")
        for table, count in sizes.items():
            if db.execute(f'SELECT count(*) FROM "{table}"').fetchone() != (count,):
                raise AssertionError(table)
        return db

    bodies = {}
    for filename in sorted(sums):
        if filename.endswith((".pyz", ".zip", ".whl")):
            with ZipFile(directory / filename) as archive:
                if archive.testzip() is not None or len(archive.namelist()) != len(
                    set(archive.namelist())
                ):
                    raise AssertionError("Invalid or duplicate archive members")
                bodies[filename] = {
                    key: archive.read(key) for key in archive.namelist()
                }
    details = {}
    for case in cases["python-offline-product"]:
        request, expected = (
            case["inputs"]["request"],
            case["checker"]["parameters"]["reference"],
        )
        filename = request["filename"]
        files = dict(bodies[filename])
        manifest = json.loads(files.pop("manifest.json"))
        if set(files) != set(expected["members"]):
            raise AssertionError("ZIP members differ from the original oracle")
        if manifest["digests"] != {
            key: "sha256:" + digest(value) for key, value in files.items()
        }:
            raise AssertionError("ZIP file manifest is incorrect")
        observed = execute([directory / filename], request["probe"])
        if observed != expected["observed"]:
            raise AssertionError(observed)
        details[filename] = observed
    for case in cases["roman-wheel"]:
        request, expected = (
            case["inputs"]["request"],
            case["checker"]["parameters"]["reference"],
        )
        filename = name("roman-wheel", case)
        if sums[filename] != expected["sha256"]:
            raise AssertionError("Wheel differs from the original oracle bytes")
        observed = execute(["-c", ROMAN, directory / filename], request["numbers"])
        if observed != [expected["encodings"], expected["decoded"]]:
            raise AssertionError(observed)
        details[filename] = observed
    filename = "antarctic-survey.sqlite"
    for case in cases["survey-data-product"]:
        expected = case["checker"]["parameters"]["reference"]
        if sums[filename] != expected["database_sha256"]:
            raise AssertionError(
                "SQLite product differs from the original oracle bytes"
            )
        details[filename] = expected["row_counts"]
        database(filename, details[filename]).close()
    filename = "france.gpkg"
    expected = cases["france-lambert93-reprojection"][0]["checker"]["parameters"][
        "reference"
    ]
    db = database(filename, expected["layer_counts"])
    if dict(db.execute("SELECT table_name,srs_id FROM gpkg_contents")) != {
        layer: 2154 for layer in expected["layer_counts"]
    }:
        raise AssertionError("GeoPackage coordinate reference systems changed")
    points = {}
    for city, geometry in db.execute('SELECT name,geom FROM "france-cities"'):
        if geometry[:4] != b"GP\0\1":
            raise AssertionError("Unexpected GeoPackage geometry header")
        epsg, order, kind, x, y = struct.unpack("<IBIdd", geometry[4:])
        if (epsg, order, kind) != (2154, 1, 1):
            raise AssertionError("Unexpected GeoPackage geometry encoding")
        points[city] = [x, y]
    db.close()
    if points != expected["city_coordinates_m"]:
        raise AssertionError(points)
    details[filename] = points
    filename = "board.zip"
    expected = cases["dual-pump-pmod-stimulus"][0]["checker"]["parameters"]["reference"]
    files = bodies[filename]
    if sorted(files) != sorted(expected["artifact_names"]) or not all(files.values()):
        raise AssertionError("PCB archive members differ from the original oracle")
    if json.loads(files["requirements-v2.json"]) != expected["requirements"]:
        raise AssertionError("PCB requirements changed")
    drc = json.loads(files["drc.json"])
    if drc["violations"] != [] or drc["unconnected_items"] != []:
        raise AssertionError(drc)
    board = json.loads(files["stats.json"])["board"]
    if any(board[key] != expected["board"][key + "_mm"] for key in ("width", "height")):
        raise AssertionError(board)
    details[filename] = {
        "files": len(files),
        "width": board["width"],
        "height": board["height"],
        "violations": 0,
    }
    filename = "controller.gds"
    expected = cases["dual-pump-asic"][0]["checker"]["parameters"]["reference"][
        "physical"
    ]
    top, bounds, dbu, pins = execute(
        ["-c", LAYOUT, klayout_python, directory / filename]
    )
    if top != "dual_pump_controller" or pins != expected["pins"]:
        raise AssertionError((top, pins))
    if abs(dbu - 0.001) > 2 * math.ulp(0.001) or bounds != [
        value * 1000 for value in expected["die_um"]
    ]:
        raise AssertionError((bounds, dbu))
    details[filename] = {
        "top": top,
        "bounds": bounds,
        "micrometres_per_unit": dbu,
        "pins": pins,
    }
    if details.keys() != sums.keys():
        raise AssertionError("Not every product was independently checked")
    return details


def main(fixed, board, destination, klayout_python):
    sums, cases, sources = extract(fixed, board, destination)
    result = {
        "format": "noema.fixed-product-verification/1",
        "passed": True,
        "products": verify(destination, sums, cases, klayout_python),
        "sha256": sums,
        "sources": sources,
    }
    report = Path(destination).parent / (Path(destination).name + "-verification.json")
    report.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixed", type=Path)
    parser.add_argument("board", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--klayout-python", type=Path, required=True)
    args = parser.parse_args()
    main(args.fixed, args.board, args.destination, args.klayout_python)
