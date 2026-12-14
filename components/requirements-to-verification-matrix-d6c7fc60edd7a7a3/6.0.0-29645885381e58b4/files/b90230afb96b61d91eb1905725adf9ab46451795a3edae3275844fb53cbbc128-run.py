"""Build a traceable verification matrix without interpreting domain adequacy."""

from __future__ import annotations

FIELDS = (
    "statement",
    "acceptance",
    "verification_method",
    "evidence_kind",
)
EVIDENCE_KINDS = {
    "analysis",
    "inspection",
    "demonstration",
    "simulation",
    "test",
    "measurement",
}


def run(inputs: dict, parameters: dict) -> dict:
    """Return a matrix and explicit gaps for the supplied requirements."""
    request = inputs.get("request")
    if not isinstance(request, dict) or set(request) != {"requirements"}:
        raise ValueError("request must contain only a requirements array")
    requirements = request["requirements"]
    if not isinstance(requirements, list):
        raise ValueError("requirements must be an array")

    rows = []
    seen = set()
    for position, requirement in enumerate(requirements):
        if not isinstance(requirement, dict):
            raise ValueError(f"requirement at index {position} must be an object")
        identifier = requirement.get("id")
        if not isinstance(identifier, str) or not identifier.strip():
            raise ValueError(f"requirement at index {position} needs a nonempty id")
        if identifier in seen:
            raise ValueError(f"duplicate requirement id {identifier!r}")
        seen.add(identifier)

        row = {"id": identifier}
        gaps = []
        for field in FIELDS:
            value = requirement.get(field)
            if isinstance(value, str) and value.strip():
                row[field] = value.strip()
            else:
                row[field] = None
                gaps.append(field)

        if row["evidence_kind"] not in EVIDENCE_KINDS:
            if "evidence_kind" not in gaps:
                gaps.append("evidence_kind")
            row["evidence_kind"] = None
        row["gaps"] = gaps
        row["status"] = "complete" if not gaps else "needs_clarification"
        rows.append(row)

    return {
        "verification_matrix": {
            "schema": "noema.requirement-verification-matrix/1",
            "count": len(rows),
            "complete_count": sum(row["status"] == "complete" for row in rows),
            "needs_clarification_count": sum(
                row["status"] == "needs_clarification" for row in rows
            ),
            "rows": rows,
        }
    }
