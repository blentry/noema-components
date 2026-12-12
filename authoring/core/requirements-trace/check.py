"""Noema workflow check entry point for this component's declared claim."""

from oracle import check as check_matrix


def check(outputs: dict, parameters: dict):
    request = outputs.get("request")
    result = outputs.get("verification_matrix")
    if not isinstance(request, dict) or not isinstance(result, dict):
        return False
    return check_matrix(
        {"verification_matrix": result, "request": request},
        {"inputs": {"request": request}},
    )
