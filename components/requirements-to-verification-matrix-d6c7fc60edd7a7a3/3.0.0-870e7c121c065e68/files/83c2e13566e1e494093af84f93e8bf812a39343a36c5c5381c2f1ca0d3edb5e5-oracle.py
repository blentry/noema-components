"""Independent structural and content-preservation oracle for qualification."""


def check(outputs: dict, parameters: dict):
    """Check the produced matrix against the original requirement material."""
    matrix = outputs.get("verification_matrix", outputs.get("result"))
    if matrix is None:
        return False
    rows = matrix["rows"]
    by_id = {row["id"]: row for row in rows}

    if len(by_id) != len(rows):
        return False
    request = outputs.get("request")
    if request is None:
        request = parameters.get("inputs", {}).get("request")
    if request is not None:
        requirements = request["requirements"]
        if len(rows) != len(requirements) or set(by_id) != {
            requirement["id"] for requirement in requirements
        }:
            return False
        for requirement in requirements:
            row = by_id[requirement["id"]]
            for key in ("statement", "acceptance", "verification_method"):
                expected = requirement.get(key)
                expected = (
                    expected.strip()
                    if isinstance(expected, str) and expected.strip()
                    else None
                )
                if row[key] != expected:
                    return False
            expected_kind = requirement.get("evidence_kind")
            valid_kinds = {
                "analysis",
                "inspection",
                "demonstration",
                "simulation",
                "test",
                "measurement",
            }
            expected_kind = expected_kind if expected_kind in valid_kinds else None
            if row["evidence_kind"] != expected_kind:
                return False
    for row in rows:
        expected_gaps = [
            field
            for field in (
                "statement",
                "acceptance",
                "verification_method",
                "evidence_kind",
            )
            if row[field] is None
        ]
        if row["gaps"] != expected_gaps:
            return False
        if row["status"] != (
            "complete" if not expected_gaps else "needs_clarification"
        ):
            return False
    return (
        matrix["count"] == len(rows)
        and matrix["complete_count"] == sum(not row["gaps"] for row in rows)
        and matrix["needs_clarification_count"]
        == sum(bool(row["gaps"]) for row in rows)
    )
