"""Compare an engine's JSON results against independent recalculation."""

import argparse
import json
import math
from pathlib import Path

from oracle import ABS_TOL, REL_TOL, evaluate, read_json
from results import number_like, result_for

ROOT = Path(__file__).resolve().parent


def compare(expected, actual, path="", *, exact=False, allow_extra=False):
    if isinstance(expected, dict) and isinstance(actual, dict):
        missing = expected.keys() - actual.keys()
        unexpected = set() if allow_extra else actual.keys() - expected.keys()
        if missing or unexpected:
            raise ValueError(f"{path or '/'}: missing {sorted(missing)}, extra {sorted(unexpected)}")
        for key, value in expected.items():
            compare(value, actual[key], f"{path}/{key}", exact=exact, allow_extra=allow_extra)
        return
    if isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            raise ValueError(f"{path}: wrong list length")
        for index, (want, got) in enumerate(zip(expected, actual)):
            compare(want, got, f"{path}/{index}", exact=exact, allow_extra=allow_extra)
        return
    if expected is None or type(expected) in (bool, str):
        equal = type(expected) is type(actual) and expected == actual
    elif number_like(expected) and number_like(actual):
        if exact:
            equal = expected == actual
        elif type(expected) is int:
            equal = type(actual) is int and expected == actual
        else:
            equal = math.isclose(float(actual), float(expected), abs_tol=ABS_TOL, rel_tol=REL_TOL)
    else:
        equal = False
    if not equal:
        raise ValueError(f"{path or '/'}: value or type mismatch")


def indexed(rows, keys):
    if not isinstance(rows, list):
        raise TypeError("Expected an array")
    result = {}
    for row in rows:
        if not isinstance(row, dict) or any(type(row.get(key)) is not str for key in keys):
            raise ValueError(f"Expected string identities for {keys}")
        identity = tuple(row[key] for key in keys)
        if identity in result:
            raise ValueError(f"Duplicate identity for {keys}: {identity}")
        result[identity] = row
    return result


def compare_row(expected, actual, path):
    compare(expected["trajectory"], actual["trajectory"], f"{path}/trajectory", allow_extra=True)
    expected_report = expected["report"]
    actual_report = actual["report"]
    compare(expected_report["verdict"], actual_report["verdict"], f"{path}/report/verdict")
    expected_windows = indexed(expected_report["windows"], ("id",))
    actual_windows = indexed(actual_report["windows"], ("id",))
    if expected_windows.keys() != actual_windows.keys():
        raise ValueError(f"{path}/report/windows: wrong window IDs")
    compare(expected_windows, actual_windows, f"{path}/report/windows", allow_extra=True)
    for key in ("physical_terminal_supported", "first_sampled_bound_violation"):
        if key in expected_report and key in actual_report:
            compare(expected_report[key], actual_report[key], f"{path}/report/{key}")


def audit(fixture, submitted):
    compare(fixture, {key: submitted[key] for key in ("id", "stage", "inputs")}, exact=True)
    if set(submitted) != {"id", "stage", "inputs", "result"}:
        raise ValueError("Expected only id, stage, inputs, and result")
    expected = result_for(fixture, evaluate(fixture))
    actual = submitted["result"]
    if fixture["stage"] == "A":
        compare_row(expected, actual, "/result")
    else:
        wanted = indexed(expected["rows"], ("plan", "scenario"))
        offered = indexed(actual["rows"], ("plan", "scenario"))
        if wanted.keys() != offered.keys():
            raise ValueError("/result/rows: wrong plan/scenario roster")
        for pair in wanted:
            compare_row(wanted[pair], offered[pair], f"/result/rows/{pair[0]}/{pair[1]}")

        decision = actual["decision"]
        reference = expected["decision"]
        if decision["costs"].keys() != reference["costs"].keys():
            raise ValueError("/result/decision/costs: wrong plan roster")
        for key in ("frontier", "missing_scenario_ids"):
            items = decision.get(key, []) if key == "missing_scenario_ids" else decision[key]
            if not isinstance(items, list) or any(type(item) is not str for item in items):
                raise ValueError(f"/result/decision/{key}: expected an array of IDs")
            compare(reference[key], sorted(items), f"/result/decision/{key}")
        for key in ("status", "selected", "costs"):
            compare(reference[key], decision[key], f"/result/decision/{key}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submission_dir", type=Path, help="contains <id>.json files")
    parser.add_argument("--set", choices=("public", "supplemental", "all"), default="public")
    parser.add_argument("--stage", choices=("A", "B", "C"), help="audit only this stage")
    args = parser.parse_args()
    fixtures_dir = ROOT / "fixtures"
    all_files = sorted(fixtures_dir.glob("*/*.json"))
    files = [
        path for path in all_files
        if (args.set == "all" or path.parent.name == args.set)
        and (args.stage is None or path.stem.split("-", 1)[0] == args.stage)
    ]
    if not files:
        parser.error("no fixtures found")
    expected_names = {path.name for path in files}
    allowed_names = expected_names
    if args.stage:
        # A staged audit can use a directory shared by multiple stages.
        allowed_names |= {
            path.name for path in all_files if path.stem.split("-", 1)[0] != args.stage
        }
    unexpected_names = {path.name for path in args.submission_dir.glob("*.json")} - allowed_names
    statuses = []
    for path in files:
        try:
            audit(read_json(path), read_json(args.submission_dir / path.name))
        except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
            statuses.append({"id": path.stem, "ok": False, "reason": str(exc)})
        else:
            statuses.append({"id": path.stem, "ok": True})
    ok = not unexpected_names and all(row["ok"] for row in statuses)
    print(json.dumps({"ok": ok, "files": statuses, "unexpected_files": sorted(unexpected_names)}))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
