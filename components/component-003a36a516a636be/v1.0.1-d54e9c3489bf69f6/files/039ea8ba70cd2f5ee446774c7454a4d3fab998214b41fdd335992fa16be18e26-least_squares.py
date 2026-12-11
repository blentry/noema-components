"""Fit a smooth one-predictor equation independently from each supplied start."""

import ast
import csv
from decimal import Decimal, DecimalException, localcontext
from io import StringIO
import json
import keyword
import math
import operator


PRECISION = 60
DERIVATIVE_STEP = Decimal("1e-18")
GRADIENT_TOLERANCE = Decimal("1e-23")
MAX_ITERATIONS = 500
CSV_FIELDS = ("start", "point", "x", "y", "prediction", "residual")


def decimal_number(value):
    if type(value) not in (int, float, Decimal):
        raise ValueError("Expected a numeric value")
    number = Decimal(str(value))
    if not number.is_finite():
        raise ValueError("Expected a finite number")
    return number


def number(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("Value cannot be represented as a finite JSON number")
    return result


def expression(source, names):
    """Build a Decimal evaluator from the supported arithmetic syntax."""
    indices = {name: index for index, name in enumerate(names)}
    binary = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
    }
    functions = {"exp": Decimal.exp, "log": Decimal.ln, "sqrt": Decimal.sqrt}

    def build(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = Decimal(ast.get_source_segment(source, node).replace("_", ""))
            return lambda x, parameters: value
        if isinstance(node, ast.Name):
            if node.id == "x":
                return lambda x, parameters: x
            if node.id in indices:
                index = indices[node.id]
                return lambda x, parameters: parameters[index]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            arg = build(node.operand)
            if isinstance(node.op, ast.USub):
                return lambda x, parameters: -arg(x, parameters)
            return arg
        if isinstance(node, ast.BinOp):
            lhs = build(node.left)
            if isinstance(node.op, ast.Pow):
                exponent = ast.literal_eval(node.right)
                if type(exponent) is not int:
                    raise ValueError("Expected a literal integer exponent")
                if exponent == 0:
                    return lambda x, parameters: Decimal(1)
                return lambda x, parameters: lhs(x, parameters) ** exponent
            if type(node.op) in binary:
                rhs = build(node.right)
                operation = binary[type(node.op)]
                return lambda x, parameters: operation(lhs(x, parameters), rhs(x, parameters))
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in functions
            and len(node.args) == 1
            and not node.keywords
        ):
            function = functions[node.func.id]
            arg = build(node.args[0])
            return lambda x, parameters: function(arg(x, parameters))
        raise ValueError("Unsupported expression syntax: " + type(node).__name__)

    source = source.strip()
    return build(ast.parse(source, mode="eval").body)


def load_problem(raw):
    problem = json.loads(raw, parse_float=Decimal)
    names = problem["parameter_names"]
    if (
        not isinstance(names, list)
        or not names
        or any(
            not isinstance(name, str)
            or not name.isascii()
            or not name.isidentifier()
            or keyword.iskeyword(name)
            or name in {"x", "exp", "log", "sqrt"}
            for name in names
        )
        or len(names) != len(set(names))
    ):
        raise ValueError("Expected unique parameter names distinct from x and function names")

    points = [(decimal_number(row["x"]), decimal_number(row["y"])) for row in problem["observations"]]
    if len(points) < len(names):
        raise ValueError("Expected at least as many points as parameters")

    starts = {}
    for entry in problem["starts"]:
        start = entry["start"]
        if type(start) is not int or start in starts:
            raise ValueError("Expected distinct integer start identifiers")
        vector = [decimal_number(value) for value in entry["parameters"]]
        if len(vector) != len(names):
            raise ValueError("Each initial vector must follow parameter_names")
        starts[start] = vector
    if not starts:
        raise ValueError("Expected at least one initial vector")

    return expression(problem["equation"], names), points, starts


def dot(left, right):
    return sum(a * b for a, b in zip(left, right, strict=True))


def solve_linear(matrix, rhs):
    """Solve the damped normal equations with partial pivoting."""
    rows = [list(row) + [value] for row, value in zip(matrix, rhs, strict=True)]
    size = len(rows)
    for column in range(size):
        pivot = max(range(column, size), key=lambda row: abs(rows[row][column]))
        rows[column], rows[pivot] = rows[pivot], rows[column]
        basis = rows[column]
        for row in rows[column + 1:]:
            factor = row[column] / basis[column]
            for index in range(column + 1, size + 1):
                row[index] -= factor * basis[index]
    result = [Decimal(0)] * size
    for index in reversed(range(size)):
        row = rows[index]
        result[index] = (row[-1] - dot(row[index + 1:-1], result[index + 1:])) / row[index]
    return result


def fit(model, points, initial):
    def residuals(vector):
        values = [model(x, vector) - y for x, y in points]
        if not all(value.is_finite() for value in values):
            raise ValueError("Equation produced nonfinite residuals")
        return values

    vector = initial.copy()
    residual = residuals(vector)
    cost = dot(residual, residual)
    initial_cost = cost
    damping = Decimal("0.01")
    accepted_steps = 0

    for iteration in range(MAX_ITERATIONS):
        columns = []
        norms = []
        for index, value in enumerate(vector):
            step = DERIVATIVE_STEP * max(1, abs(value))
            left, right = vector.copy(), vector.copy()
            left[index], right[index] = value - step, value + step
            column = [(b - a) / (2 * step) for a, b in zip(residuals(left), residuals(right), strict=True)]
            norm = dot(column, column).sqrt() or Decimal(1)
            columns.append([element / norm for element in column])
            norms.append(norm)

        gradient = [dot(column, residual) for column in columns]
        stationarity = max(map(abs, gradient)) / max(1, cost.sqrt())
        if stationarity <= GRADIENT_TOLERANCE:
            return vector, {
                "iterations": iteration,
                "accepted_steps": accepted_steps,
                "initial_rss": number(initial_cost),
                "scaled_gradient": number(stationarity),
                "stopping_reason": "scaled_gradient",
            }

        normal = [[dot(left, right) for right in columns] for left in columns]
        while damping <= Decimal("1e24"):
            system = [row.copy() for row in normal]
            for index, row in enumerate(system):
                row[index] += damping
            scaled_step = solve_linear(system, [-value for value in gradient])
            trial = [
                value + step / norm
                for value, step, norm in zip(vector, scaled_step, norms, strict=True)
            ]
            try:
                new_residual = residuals(trial)
                new_cost = dot(new_residual, new_residual)
            except (DecimalException, ValueError):
                damping *= 10
                continue
            if new_cost < cost:
                vector, residual, cost = trial, new_residual, new_cost
                damping /= 3
                accepted_steps += 1
                break
            damping *= 10
        else:
            raise ValueError("No decreasing step reached the stationarity tolerance")

    raise ValueError("Fit reached its iteration limit")


def json_bytes(value):
    return (json.dumps(value, indent=2, allow_nan=False) + "\n").encode("utf-8")


def run(inputs, parameters):
    with localcontext() as context:
        context.prec = PRECISION
        model, points, starts = load_problem(inputs["problem"])
        supplied = {item["start"]: item["parameters"] for item in json.loads(inputs["problem"])["starts"]}
        fits, diagnostics = [], []
        table = StringIO(newline="")
        writer = csv.writer(table, lineterminator="\n")
        writer.writerow(CSV_FIELDS)

        for start, initial in starts.items():
            try:
                optimum, details = fit(model, points, initial)
            except (DecimalException, ValueError) as exc:
                raise ValueError(f"Fit from start {start} failed: {exc}") from exc
            coefficients = [number(value) for value in optimum]
            submitted = [decimal_number(value) for value in coefficients]
            predictions = [model(x, submitted) for x, _ in points]
            errors = [y - prediction for (_, y), prediction in zip(points, predictions, strict=True)]

            fits.append({
                "start": start,
                "initial_parameters": supplied[start],
                "parameters": coefficients,
                "rss": number(dot(errors, errors)),
            })
            diagnostics.append({"start": start, **details})
            for point, ((x, y), prediction, error) in enumerate(
                zip(points, predictions, errors, strict=True), 1
            ):
                writer.writerow((start, point, str(x), str(y), number(prediction), number(error)))

    return {
        "solution": json_bytes({"fits": fits}),
        "predictions": table.getvalue().encode("utf-8"),
        "diagnostics": json_bytes({"runs": diagnostics}),
    }
