"""Independent CSV-based reference for normalized Antarctic survey products."""
import base64
import csv
import hashlib
import json
import math
from pathlib import Path

RES = Path(__file__).resolve().parent / "resources"
HASHES = {
    "person.csv": "7dbcaa538cadc97184606584550bf0937d8755f55835f3a445af003c7257d488",
    "site.csv": "f6a36635e49c4a1415427849887c465358841d1b6e4aba5aa2a358231516e46a",
    "survey.csv": "9a22b1b5265176b570d18f99763ba54c5b91aaa2354c6d95ff09e74bfb395b17",
    "visited.csv": "d29fa519099c31a912d765e16577164a9dcad5556e23ad62738139aa26d823b0",
}
DATABASE_SHA256 = "52764c2db95c0de5ba1e4ffcf12ae1db5f430c88cf2644854ae76f759939472b"


def _rows(name):
    raw = (RES / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != HASHES[name]:
        raise ValueError("pinned Carpentries source file changed")
    return list(csv.reader(raw.decode("utf-8").splitlines()))


def _expected_report(name):
    survey = _rows("survey.csv")
    visited = {row[0]: row[1] for row in _rows("visited.csv")}
    if name == "inventory":
        result = {}
        for quantity in sorted({row[2] for row in survey}):
            measurements = [float(row[3]) for row in survey if row[2] == quantity]
            result[quantity] = {"quant": quantity, "count": len(measurements),
                                "mean": math.fsum(measurements) / len(measurements),
                                "minimum": min(measurements), "maximum": max(measurements)}
        return {"table_rows": {"Person": len(_rows("person.csv")), "Site": len(_rows("site.csv")),
                               "Visited": len(visited), "Survey": len(survey)},
                "survey_missing_person_rows": sum(row[1] == "" for row in survey),
                "visit_missing_date_rows": sum(row[2] == "" for row in _rows("visited.csv")),
                "quantities": list(result.values())}
    if name == "radiation_by_site":
        sites = {}
        for row in survey:
            if row[2] == "rad":
                sites.setdefault(visited[row[0]], []).append(float(row[3]))
        return {"rows": [dict(site=site, count=len(values), mean=math.fsum(values)/len(values),
                              minimum=min(values), maximum=max(values))
                         for site, values in sorted(sites.items())]}
    raise ValueError("unknown report")


def check(outputs, parameters):
    try:
        request = parameters["inputs"]["request"]
        reference = parameters["reference"]
        result = outputs["result"]
        if "request" in outputs and outputs["request"] != request:
            return False
        computed = _expected_report(request["report"])
        raw = base64.b64decode(result["database_base64"], validate=True)
        digest = hashlib.sha256(raw).hexdigest()
        if digest != DATABASE_SHA256 or (RES / "antarctic-survey.sqlite").read_bytes() != raw:
            return False
        row_counts = {"Person": len(_rows("person.csv")), "Site": len(_rows("site.csv")),
                      "Visited": len(_rows("visited.csv")), "Survey": len(_rows("survey.csv"))}
        return (reference["report"] == computed == result["report"]
                and reference["database_sha256"] == digest == result["database_sha256"]
                and reference["row_counts"] == row_counts
                and result["source_sha256"] == HASHES)
    except (KeyError, ValueError, TypeError, OSError):
        return False
