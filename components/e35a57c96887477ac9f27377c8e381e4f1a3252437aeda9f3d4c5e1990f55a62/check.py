"""Recheck the scope and seek a countermodel using the same HermiT distribution."""

from reasoning import evaluate


def check(inputs, parameters):
    proposed = inputs["result"]
    observed = evaluate(inputs["request"], parameters, check=True)
    if proposed != observed:
        return {
            "verdict": "fail",
            "basis": "The pinned scope or countermodel check disagrees.",
        }
    return True
