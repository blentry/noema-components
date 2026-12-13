"""Audit the trace and the finite comparison independently."""

from math import inf


def check(outputs, parameters):
    q, r = outputs["request"], outputs["result"]
    rows = {row["id"]: row for row in r["trace"]["rows"]}
    if r["boundary"] != q["boundary"] or set(rows) != {
        row["id"] for row in q["requirements"]
    }:
        return False
    conflicts = []
    affected = set(q.get("changed", []))
    for edge in q["interfaces"]:
        for field in ("period_s", "unit", "role", "subject"):
            if (
                field not in edge["required"]
                or edge["offered"].get(field) != edge["required"][field]
            ):
                conflicts.append(edge["id"] + "/" + field)
    for _ in q["parts"]:
        affected.update(x["target"] for x in q["interfaces"] if x["source"] in affected)
    if sorted(conflicts) != r["conflicts"] or sorted(affected) != r["affected"]:
        return False
    rules = q["criteria"]
    if sorted(k for k, v in rules.items() if v["part"] in affected) != r["recheck"]:
        return False
    choices = {}
    incomplete = False
    for item in q["designs"]:
        data = item["observations"]
        gaps = {k for k in rules if rows[k]["gaps"]}
        failures = []
        for key, rule in rules.items():
            point = data.get(key, {})
            if not point.get("basis") or point.get("unit") != rule["unit"]:
                gaps.add(key)
            elif not rule.get("min", -inf) <= point["value"] <= rule.get("max", inf):
                failures.append(key)
        if r["findings"][item["id"]] != {
            "gaps": sorted(gaps),
            "outside": sorted(failures),
        }:
            return False
        incomplete |= bool(gaps)
        if not gaps and not failures and not conflicts:
            choices[item["id"]] = data
    front = set(choices)
    for name, data in choices.items():
        for other in choices.values():
            wins, losses = 0, 0
            for key, rule in rules.items():
                direction = {"min": 1, "max": -1, "none": 0}[rule["objective"]]
                advantage = (data[key]["value"] - other[key]["value"]) * direction
                wins += advantage > 0
                losses += advantage < 0
            if wins and not losses:
                front.discard(name)
    status = "rejected"
    if not conflicts:
        if incomplete or len(front) > 1:
            status = "review"
        elif front:
            status = "eligible"
    return sorted(front) == r["frontier"] and status == r["status"]
