"""Translate a make-or-buy order; neither solve nor adjudicate it here."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "finite-linear-solve"))
from linear_model import program, row, variable


def run(inputs, parameters):
    order = inputs["request"]
    if not isinstance(order, dict) or order.keys() != {
        "order_batches",
        "available_hours",
    }:
        raise ValueError("Expected an order in batches and a labour budget in hours")
    batches, hours = order["order_batches"], order["available_hours"]
    if type(batches) is not int or batches <= 0 or type(hours) is not int or hours < 0:
        raise ValueError("Expected positive whole batches and nonnegative whole hours")
    return {
        "result": program(
            {key: variable(0, batches, "batch", "integer") for key in ("make", "buy")},
            {
                "order": row({"make": 1, "buy": 1}, "=", batches, "batch"),
                "labour": row({"make": 2}, "<=", hours, "h"),
            },
            {"make": 1, "buy": 2},
            unit="credit",
        )
    }
