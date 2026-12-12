"""Close declared interfaces and requirements and compute a finite Pareto set."""

import math


def number(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Expected a finite measurement or bound")
    return value


def run(inputs, parameters):
    request, matrix = inputs["request"], inputs["matrix"]
    nodes = set(request["parts"])
    if (
        not nodes
        or len(nodes) != len(request["parts"])
        or not request["boundary"].strip()
    ):
        raise ValueError("Specify a boundary and unique system parts")
    rules = request["criteria"]
    identifiers = {row["id"] for row in matrix["rows"]}
    if not identifiers or set(rules) != identifiers:
        raise ValueError("Each requirement needs one allocation")
    for rule in rules.values():
        if (
            rule["part"] not in nodes
            or not rule["unit"]
            or rule["objective"] not in ("min", "max", "none")
            or not {"min", "max"}.intersection(rule)
        ):
            raise ValueError("Invalid allocation, unit, objective or empty range")
        for key in ("min", "max"):
            if key in rule:
                number(rule[key])
        if rule.get("min", -math.inf) > rule.get("max", math.inf):
            raise ValueError("Reversed requirement interval")
    impacted = set(request.get("changed", []))
    if impacted - nodes:
        raise ValueError("Unknown change target")
    conflicts = []
    downstream = {node: set() for node in nodes}
    for edge in request["interfaces"]:
        source, target = edge["source"], edge["target"]
        if source not in nodes or target not in nodes:
            raise ValueError("Unknown system interface")
        downstream[source].add(target)
        for field in ("unit", "subject", "period_s", "role"):
            if (
                field not in edge["offered"]
                or field not in edge["required"]
                or edge["offered"][field] != edge["required"][field]
            ):
                conflicts.append(edge["id"] + "/" + field)
    pending = list(impacted)
    while pending:
        reached = downstream[pending.pop()] - impacted
        pending.extend(reached)
        impacted.update(reached)
    missing = {row["id"] for row in matrix["rows"] if row["gaps"]}
    scores, findings = {}, {}
    for design in request["designs"]:
        name = design["id"]
        if not name or name in findings:
            raise ValueError("Expected unique candidate identifiers")
        gaps, failed, score = set(missing), [], []
        for key, rule in sorted(rules.items()):
            sample = design["observations"].get(key)
            if (
                not sample
                or not sample.get("basis")
                or sample.get("unit") != rule["unit"]
            ):
                gaps.add(key)
                continue
            value = number(sample["value"])
            if value < rule.get("min", -math.inf) or value > rule.get("max", math.inf):
                failed.append(key)
            if rule["objective"] != "none":
                score.append(value if rule["objective"] == "min" else -value)
        findings[name] = {"gaps": sorted(gaps), "outside": failed}
        if not failed and not gaps and not conflicts:
            scores[name] = score
    if not findings:
        raise ValueError("No candidates")

    def dominates(left, right):
        return left != right and all(a <= b for a, b in zip(left, right, strict=True))

    frontier = sorted(
        k
        for k, v in scores.items()
        if not any(dominates(w, v) for w in scores.values())
    )
    status = (
        "review"
        if any(f["gaps"] for f in findings.values()) or len(frontier) > 1
        else "eligible"
        if frontier
        else "rejected"
    )
    if conflicts:
        status = "rejected"
    return {
        "result": {
            "status": status,
            "boundary": request["boundary"],
            "trace": matrix,
            "conflicts": sorted(conflicts),
            "findings": findings,
            "frontier": frontier,
            "affected": sorted(impacted),
            "recheck": sorted(k for k, v in rules.items() if v["part"] in impacted),
        }
    }
