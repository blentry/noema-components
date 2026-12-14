"""Independent exact-reference oracle used only by fixed Noema qualification cases."""


def compare(outputs, parameters):
    actual = outputs.get("verification_matrix")
    if actual is None:
        return False
    expected = parameters["reference"]
    if actual != expected:
        return False
    rows = actual.get("rows")
    if not isinstance(rows, list) or len(rows) != actual.get("count"):
        return False
    ids = [row.get("id") for row in rows]
    if len(ids) != len(set(ids)) or any(
        not isinstance(item, str) or not item for item in ids
    ):
        return False
    return (
        actual.get("count") == len(rows)
        and actual.get("complete_count") == sum(not row.get("gaps") for row in rows)
        and actual.get("needs_clarification_count")
        == sum(bool(row.get("gaps")) for row in rows)
    )
