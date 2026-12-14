"""Apply a checked exchange certificate to a closed interval or a singleton."""

from fractions import Fraction
from pathlib import Path
from runpy import run_path

audit = run_path(
    str(Path(__file__).resolve().parents[1] / "water-exchange-certificate/check.py")
)["check"]


def q(value):
    return Fraction(str(value))


def encode(value):
    return int(value) if value.denominator == 1 else str(value)


def price_question(name, domain):
    price = "urn:noema:concept:SecondDayWaterTariff"
    question = {"concept": price, "question": "What is the actual second-day unit price?"}
    # A bounded interval (including a single tie) cannot be replaced by its lower bound.
    if name == "optimal" and domain["upper"] is None:
        threshold = "urn:noema:concept:SecondDayWaterPriceThreshold"
        limit = domain["lower"]
        question.update(
            question=f"Is the actual second-day unit price at least {limit}?",
            condition={
                "relation": "urn:noema:relation:at-least",
                "scope": "urn:noema:scope:second-day-water",
                "arguments": {"price": price, "threshold": threshold},
            },
            given={threshold: limit},
            branches={
                "pass": {
                    "verdict": "pass",
                    "basis": f"The validated optimal price interval [{limit}, infinity) includes equality.",
                },
                "fail": {
                    "verdict": "fail",
                    "basis": f"Below {limit}, an admissible exchange strictly reduces the bill.",
                },
            },
        )
    return question


def run(inputs, parameters):
    prices, cert = inputs["request"], inputs["certificate"]
    facts, schedule = inputs["facts"], inputs["schedule"]
    if not audit({"request": facts, "schedule": schedule, "result": cert}, {}):
        raise ValueError(
            "Certificate is not valid for these facts, receipt and schedule"
        )
    if prices.keys() != {"lower", "upper"} or any(
        type(v) not in (int, float) for v in prices.values()
    ):
        raise ValueError("Expected a finite price interval")
    lo, hi = q(prices["lower"]), q(prices["upper"])
    if not 0 <= lo <= hi:
        raise ValueError("Expected 0 <= lower <= upper")
    domain = cert["optimal_prices"]
    all_pass = bool(
        domain
        and lo >= q(domain["lower"])
        and (domain["upper"] is None or hi <= q(domain["upper"]))
    )
    none_pass = (
        not domain
        or hi < q(domain["lower"])
        or (domain["upper"] is not None and lo > q(domain["upper"]))
    )

    def at(affine, p):
        return q(affine["intercept"]) + p * q(affine["slope"])

    low_cost, high_cost = sorted(at(cert["cost_form"], p) for p in (lo, hi))
    claim = q(schedule["cost"])
    bill = (
        "pass"
        if low_cost == high_cost == claim
        else "unknown"
        if low_cost <= claim <= high_cost
        else "fail"
    )
    actual = "pass" if all_pass else "fail" if none_pass else "unknown"
    result = {
        "cost": {"verdict": bill, "range": [encode(low_cost), encode(high_cost)]},
        "all_prices": {"verdict": "pass" if all_pass else "fail"},
        "optimal": {"verdict": actual},
        "counterexample": None,
        "tie": None,
    }
    for name in ("cost", "optimal"):
        if result[name]["verdict"] == "unknown":
            result[name]["questions"] = [price_question(name, domain)]
    if cert["feasible"]["verdict"] == "pass":
        for p in (lo, hi):
            target = at(cert["cost_form"], p)
            best = min(at(c, p) for c in cert["corners"])
            for corner in cert["corners"]:
                r = list(map(q, corner["reservoir_m3"]))
                if at(corner, p) != best or r == list(map(q, schedule["reservoir_m3"])):
                    continue
                kind = "counterexample" if best < target else "tie"
                if result[kind] is None:
                    result[kind] = {
                        "price": encode(p),
                        "reservoir_m3": corner["reservoir_m3"],
                        "purchase_m3": [
                            encode(q(d) - x)
                            for d, x in zip(facts["demand_m3"], r, strict=True)
                        ],
                        "cost": encode(best),
                    }
    return {"result": result}
