"""Check the serialized data against the equation, observations and initial vectors."""

import csv
from decimal import Decimal, localcontext
from io import StringIO
import json

from .least_squares import CSV_FIELDS, PRECISION, decimal_number, load_problem, number


def check(inputs, parameters):
    with localcontext() as context:
        context.prec = PRECISION
        model, observations, starts = load_problem(inputs["problem"])
        fits = json.loads(inputs["solution"])["fits"]
        runs = json.loads(inputs["diagnostics"])["runs"]
        table = csv.DictReader(StringIO(inputs["predictions"].decode("utf-8")))
        if table.fieldnames != list(CSV_FIELDS):
            return False
        if [fit["start"] for fit in fits] != list(starts) or [run["start"] for run in runs] != list(starts):
            return False

        for fit, run, initial in zip(fits, runs, starts.values(), strict=True):
            copied = [decimal_number(value) for value in fit["initial_parameters"]]
            if copied != [Decimal(str(number(value))) for value in initial]:
                return False
            coefficients = [decimal_number(value) for value in fit["parameters"]]
            if len(coefficients) != len(initial):
                return False

            rss, initial_rss = Decimal(0), Decimal(0)
            for point, (x, y) in enumerate(observations, 1):
                prediction = model(x, coefficients)
                error = y - prediction
                row = next(table, None)
                if row is None or None in row:
                    return False
                if (int(row["start"]), int(row["point"])) != (fit["start"], point):
                    return False
                if (Decimal(row["x"]), Decimal(row["y"])) != (x, y):
                    return False
                if (float(row["prediction"]), float(row["residual"])) != (number(prediction), number(error)):
                    return False
                rss += error * error
                initial_error = y - model(x, initial)
                initial_rss += initial_error * initial_error

            if fit["rss"] != number(rss) or run["initial_rss"] != number(initial_rss):
                return False
            if run["stopping_reason"] != "scaled_gradient":
                return False

        return next(table, None) is None
