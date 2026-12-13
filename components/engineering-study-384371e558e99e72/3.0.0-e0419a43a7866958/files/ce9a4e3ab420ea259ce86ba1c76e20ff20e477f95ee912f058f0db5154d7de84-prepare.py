def run(inputs, parameters):
    return {"request": {"requirements": inputs["request"]["requirements"]}}


def clarity(inputs, parameters):
    return {"waiting": bool(inputs["request"].get("clarify"))}


def clarify(inputs, parameters):
    request = dict(inputs["request"])
    pending = request.pop("clarify")
    answer = inputs["answer"]
    if not isinstance(answer, dict) or set(answer) != set(pending):
        raise ValueError("Resolve exactly the requested identifiers")
    resolved = []
    rules = dict(request["criteria"])
    remaining = set(pending)
    for row in request["requirements"]:
        key = row["id"]
        if key in remaining:
            reply = answer[key]
            if (
                row.get("acceptance")
                or not reply["acceptance"].strip()
                or not reply["basis"].strip()
            ):
                raise ValueError("Expected a new criterion with its source")
            row = dict(row, acceptance=reply["acceptance"])
            rules[key] = reply["rule"]
            remaining.remove(key)
        resolved.append(row)
    if remaining:
        raise ValueError("Unknown requirement to clarify")
    return {
        "request": dict(request, requirements=resolved, criteria=rules, decision=answer)
    }
