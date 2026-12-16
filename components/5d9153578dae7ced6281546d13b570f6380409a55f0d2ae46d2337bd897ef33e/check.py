"""Check the classification and witnesses by evaluating independent endpoint bills."""

from fractions import Fraction


def q(value):
    return Fraction(str(value))


def checked_question(item, limit=None):
    if item["verdict"] != "unknown":
        return "questions" not in item
    (request,) = item["questions"]
    price = "urn:noema:concept:SecondDayWaterTariff"
    if request["concept"] != price:
        return False
    if limit is None:
        return request == {"concept": price, "question": "What is the actual second-day unit price?"}
    threshold = "urn:noema:concept:SecondDayWaterPriceThreshold"
    bound = int(limit) if limit.denominator == 1 else str(limit)
    return (
        request.keys() == {"concept", "question", "condition", "given", "branches"}
        and request["question"] == f"Is the actual second-day unit price at least {bound}?"
        and request["condition"] == {
            "relation": "urn:noema:relation:at-least",
            "scope": "urn:noema:scope:second-day-water",
            "arguments": {"price": price, "threshold": threshold},
        }
        and request["given"] == {threshold: bound}
        and type(request["given"][threshold]) is type(bound)
        and request["branches"] == {
            "pass": {
                "verdict": "pass",
                "basis": f"The validated optimal price interval [{bound}, infinity) includes equality.",
            },
            "fail": {
                "verdict": "fail",
                "basis": f"Below {bound}, an admissible exchange strictly reduces the bill.",
            },
        }
    )


def check(outputs, parameters):
    try:
        cert, plan, f = (outputs[k] for k in ("certificate", "schedule", "facts"))
        r, price = outputs["result"], outputs["request"]
        if cert["facts"] != f or cert["schedule"] != plan:
            return False
        lo, hi = q(price["lower"]), q(price["upper"])
        if not 0 <= lo <= hi:
            return False
        d1, d2 = map(q, f["demand_m3"])
        a, c, s = (
            q(f["first_unit_cost"]),
            q(f["reservoir_unit_cost"]),
            q(f["initial_storage_m3"]),
        )
        past = f["executed_first_day"]
        h = q(past["reservoir_m3"]) if past else 0

        def bill(item, p):
            u, v = map(q, item["purchase_m3"])
            return u * a + v * p + c * sum(map(q, item["reservoir_m3"]))

        def minimum(p):
            saving = max(0, p - c) if past else max(0, p - c, a - c)
            return a * d1 + p * d2 - h * (a - c) - (s - h) * saving

        costs = sorted(bill(plan, p) for p in (lo, hi))
        if list(map(q, r["cost"]["range"])) != costs:
            return False
        stated = q(plan["cost"])
        cost = (
            "fail"
            if stated < costs[0] or stated > costs[1]
            else "pass"
            if costs[0] == costs[1]
            else "unknown"
        )
        feasible = cert["feasible"]["verdict"] == "pass"
        endpoints = feasible and all(bill(plan, p) == minimum(p) for p in (lo, hi))
        # The lower envelope changes slope at the best available non-second-day saving.
        kink = c if past else max(a, c)
        possible = feasible and any(
            lo <= p <= hi and bill(plan, p) == minimum(p) for p in (lo, hi, kink)
        )
        optimal = "pass" if endpoints else "unknown" if possible else "fail"
        if r["all_prices"]["verdict"] != ("pass" if endpoints else "fail"):
            return False
        # All freely assignable water must displace day-two purchases. Its
        # marginal saving p-c must beat 0 and any still available day-one saving.
        x1, x2 = map(q, plan["reservoir_m3"])
        limit = kink if x1 == h and x2 == s - h and x2 > 0 else None
        if r["cost"]["verdict"] != cost or not checked_question(r["cost"]):
            return False
        if r["optimal"]["verdict"] != optimal or not checked_question(r["optimal"], limit):
            return False
        if "questions" in r["all_prices"]:
            return False
        if bool(r["counterexample"]) != (feasible and not endpoints):
            return False
        for key in ("counterexample", "tie"):
            w = r[key]
            if w is None:
                continue
            p = q(w["price"])
            x, y = map(q, w["reservoir_m3"])
            u, v = map(q, w["purchase_m3"])
            if (
                not lo <= p <= hi
                or min(x, y, u, v) < 0
                or x + y > s
                or (x + u, y + v) != (d1, d2)
                or (past and x != h)
            ):
                return False
            if [x, y] == list(map(q, plan["reservoir_m3"])) or not q(w["cost"]) == bill(
                w, p
            ) == minimum(p):
                return False
            if (key == "tie") != (bill(w, p) == bill(plan, p)):
                return False
        return True
    except (AttributeError, ArithmeticError, KeyError, TypeError, ValueError):
        return False
