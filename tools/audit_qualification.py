#!/usr/bin/python3
"""Cross-check a complete fixed-case report against its library and SQLite ledger."""

import argparse
import hashlib
import json
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path


def digest(value):
    if not isinstance(value, bytes):
        value = json.dumps(value, sort_keys=True, ensure_ascii=False,
                           separators=(",", ":"), allow_nan=False).encode()
    return "sha256:" + hashlib.sha256(value).hexdigest()


def require(condition, where):
    if not condition:
        raise ValueError(f"Qualification mismatch at {where}")


def declarations(library):
    expected = {}
    raw = (library / "library.json").read_bytes()
    manifest = json.loads(raw)
    require(manifest["format"] == "noema.library/1", "library format")
    for entry in manifest["entries"]:
        path = library / entry["path"]
        data = path.read_bytes()
        require(digest(data) == entry["package_digest"], path)
        definition = json.loads(data)
        identity = entry["id"], entry["revision"]
        assets = definition.pop("assets")
        require(identity == (definition["id"], definition.pop("revision")), identity)
        require(digest({"definition": definition, "assets": assets}) == identity[1], identity)
        require(assets == entry["assets"], identity)
        for name, ref in assets.items():
            require(digest((path.parent / name).read_bytes()) == ref, name)
        cases = definition.get("cases", [])
        if not cases:
            require(definition.get("metadata", {}).get("group") == "studies", identity)
            continue
        require(identity not in expected, identity)
        expected[identity] = {case["id"]: case for case in cases}
        require(len(expected[identity]) == len(cases), identity)
    return digest(raw), expected


def verify_case(db, root, identity, case, receipt):
    run = receipt["run"]
    row = db.execute("SELECT * FROM runs WHERE id=?", (run,)).fetchone()
    require(row and row["status"] == receipt["status"] == "completed", run)
    require((json.loads(row["component"])["id"], row["revision"]) == identity, run)
    require(digest(json.loads(row["inputs"])) == digest(case["inputs"]), run + " inputs")
    detail = json.loads(row["detail"])
    require(detail["run"] == run and digest(detail["acceptance"]) == digest(receipt["acceptance"]), run)
    expected = case.get("expected_outcome", "pass")
    require(receipt["expected_outcome"] == expected and receipt["passed"] is True, run)
    if any(j.get("required", True) for j in detail["judgments"]):
        require(detail["acceptance"]["accepted"] is (expected == "pass"), run + " acceptance")

    events = db.execute(
        "SELECT kind,detail FROM events WHERE run_id=? AND kind IN "
        "('program_pinned','qualification_observed','judgment_rechecked') ORDER BY sequence", (run,)
    )
    pin = observation = review = None
    for event in events:
        value = json.loads(event["detail"])
        if event["kind"] == "program_pinned":
            require(pin is None, run + " duplicate pin")
            pin = value
        elif event["kind"] == "qualification_observed" and value["case"] == case["id"]:
            observation, review = value, None
        elif observation and not value.get("withdrawn") and not value.get("additional"):
            review = value
    require(pin and pin["fingerprint"] == row["fingerprint"], run + " program")
    frozen = (root / "objects" / pin["record"].removeprefix("sha256:")).read_bytes()
    require(digest(frozen) == pin["record"], run + " snapshot")
    program = json.loads(frozen)
    require(program["root"] == "@".join(identity), run + " root")
    require("mappings" in program and isinstance(program["mappings"], dict), run + " mappings")
    require(digest({"components": sorted(program["components"]), "bindings": program["bindings"],
                    "mappings": program["mappings"], "compiler": 1}) == row["fingerprint"], run + " fingerprint")
    require(observation and observation["revision"] == identity[1]
            and observation["basis"] == case["basis"] and observation["checker"] == digest(case["checker"])
            and observation["error"] is receipt["error"] is None
            and digest(observation["checks"]) == digest(receipt["checks"]) == digest([True]),
            run + " oracle")
    require(review and not review["changes"] and review["integrity"]["ok"] is True
            and review["integrity"] == receipt["integrity"], run + " reassessment")
    findings = Counter(digest(json.loads(record[0])) for record in db.execute(
        "SELECT value FROM findings WHERE run_id=?", (run,)))
    require(findings == Counter(map(digest, review["now"])) == Counter(map(digest, detail["judgments"])),
            run + " findings")
    return Counter(j["verdict"] for j in review["now"])


def audit(library, project):
    fingerprint, expected = declarations(Path(library))
    project = Path(project).resolve()
    report = json.loads((project / "qualification.json").read_bytes())
    require(report["format"] == "noema.library-qualification/1" and report["passed"] is True
            and report["library_digest"] == fingerprint, "report")
    require(report["revisions"] == len(report["components"]) == len(expected), "revision count")
    root = project / ".noema"
    runs, verdicts = set(), Counter()
    with closing(sqlite3.connect((root / "ledger.sqlite3").as_uri() + "?mode=ro", uri=True)) as db:
        require(db.execute("PRAGMA quick_check").fetchall() == [("ok",)], "ledger")
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        for entry in report["components"]:
            identity = entry["component"], entry["revision"]
            cases = expected.pop(identity, None)
            require(cases and entry["passed"] is True and len(cases) == entry["case_count"], identity)
            for receipt in entry["cases"]:
                case = cases.pop(receipt["case"], None)
                require(case and receipt["run"] not in runs, receipt["case"])
                runs.add(receipt["run"])
                verdicts.update(verify_case(db, root, identity, case, receipt))
            require(not cases, identity)
    require(not expected and len(runs) == report["cases"] > 0, "coverage")
    return {"passed": True, "library_digest": fingerprint, "cases": len(runs),
            "revisions": report["revisions"], "judgments": sum(verdicts.values()), "verdicts": verdicts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    parser.add_argument("project", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.library, args.project), sort_keys=True))
