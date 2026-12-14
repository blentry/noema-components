"""Audit the physical interpretation of the model without importing the builder."""


def check(outputs, parameters):
    try:
        order, model = outputs["request"], outputs["result"]
        n, hours = order["order_batches"], order["available_hours"]
        if (
            len(order) != 2
            or type(n) is not int
            or n < 1
            or type(hours) is not int
            or hours < 0
        ):
            return False
        variables, rows, bill = (
            model["variables"],
            model["constraints"],
            model["objective"],
        )
        if (
            len(model) != 3
            or variables.keys() != {"make", "buy"}
            or rows.keys() != {"order", "labour"}
        ):
            return False
        for v in variables.values():
            if (
                len(v) != 4
                or v["unit"] != "batch"
                or v["domain"] != "integer"
                or type(v["lower"]) is not int
                or v["lower"] != 0
                or type(v["upper"]) is not int
                or v["upper"] != n
            ):
                return False
        demand, work = rows["order"], rows["labour"]
        if (
            len(demand) != 4
            or demand["unit"] != "batch"
            or demand["sense"] != "="
            or type(demand["rhs"]) is not int
            or demand["rhs"] != n
            or len(work) != 4
            or work["unit"] != "h"
            or work["sense"] != "<="
            or type(work["rhs"]) is not int
            or work["rhs"] != hours
            or len(bill) != 3
            or bill["unit"] != "credit"
            or type(bill["offset"]) is not int
            or bill["offset"] != 0
        ):
            return False
        # Inspect each production route's deliveries, hours and costs as a column.
        terms = [expr["terms"] for expr in (demand, work, bill)]
        if any(
            not t.keys() <= variables.keys()
            or any(type(c) is not int for c in t.values())
            for t in terms
        ):
            return False
        return [t.get("make", 0) for t in terms] == [1, 2, 1] and [
            t.get("buy", 0) for t in terms
        ] == [1, 0, 2]
    except (AttributeError, KeyError, TypeError):
        return False
