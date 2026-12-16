"""Exact image of a narrowly inspected integer affine Python function."""

import ast
from fractions import Fraction
from hashlib import sha256


def require(test, message):
    if not test:
        raise ValueError(message)


def number(value):
    require(type(value) in (int, float, str), "Expected a finite rational number")
    return Fraction(str(value))


def coefficients(node, name, port, field):
    if isinstance(node, ast.Constant):
        require(type(node.value) is int, "Only integer constants are supported")
        return 0, node.value
    if (
        isinstance(node, ast.Subscript)
        and isinstance(node.value, ast.Subscript)
        and isinstance(node.value.value, ast.Name)
        and node.value.value.id == name
        and isinstance(node.value.slice, ast.Constant)
        and node.value.slice.value == port
        and isinstance(node.slice, ast.Constant)
        and node.slice.value == field
    ):
        return 1, 0
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        a, b = coefficients(node.operand, name, port, field)
        return -a, -b
    require(isinstance(node, ast.BinOp), "Outside the affine fragment")
    a, b = coefficients(node.left, name, port, field)
    c, d = coefficients(node.right, name, port, field)
    if isinstance(node.op, ast.Add):
        return a + c, b + d
    if isinstance(node.op, ast.Sub):
        return a - c, b - d
    require(isinstance(node.op, ast.Mult) and a * c == 0, "Non-affine expression")
    return a * d + b * c, b * d


def run(values, parameters):
    request = values["request"]
    report = {
        "scope": request["scope"],
        "basis": request["basis"],
        "execution_binding": {
            "verdict": "unknown",
            "conditions": [
                "the inspected source is the exact executed Python function",
                "one direct call with no parameters, modules, remapping, guards or later value replacement",
                "the supplied input and output contracts apply to the same subject and positions",
            ],
        },
    }
    try:
        pointer = request["pointer"]
        require(
            pointer.startswith("/") and pointer[1:].isidentifier(),
            "Expected one named field",
        )
        low, high = number(request["min"]), number(request["max"])
        require(low <= high, "Reversed interval")
        witness = request["witness"]
        require(
            type(witness) is int and low <= witness <= high,
            "Witness outside integer domain",
        )
        interface = request["input_contract"]
        require(interface["type"] == "integer", "Input field must enforce integers")
        require(
            number(interface["min"]) <= low <= high <= number(interface["max"]),
            "Domain exceeds the input contract",
        )
        require(
            request.get("subject") is None
            or request.get("witness_subject") == request["subject"],
            "Witness subject differs",
        )
        raw = request["source"]
        require(isinstance(raw, bytes), "Source must be pinned bytes")
        tree = ast.parse(raw)
        require(
            len(tree.body) == 1 and isinstance(tree.body[0], ast.FunctionDef),
            "Expected one pure function",
        )
        fn = tree.body[0]
        args = fn.args
        require(
            fn.name == request["function"]
            and not fn.decorator_list
            and len(args.args) == 2
            and not args.defaults
            and not args.kwonlyargs
            and not args.posonlyargs
            and not args.vararg
            and not args.kwarg
            and not getattr(fn, "type_params", ())
            and fn.returns is None
            and all(arg.annotation is None for arg in args.args)
            and len(fn.body) == 1
            and isinstance(fn.body[0], ast.Return),
            "Unsupported function structure",
        )
        returned, output = fn.body[0].value, request["output"]
        require(
            set(output) == {"port", "min", "max"}
            and isinstance(returned, ast.Dict)
            and len(returned.keys) == 1
            and isinstance(returned.keys[0], ast.Constant)
            and returned.keys[0].value == output["port"],
            "Expected the sole declared output",
        )
        a, b = coefficients(
            returned.values[0], args.args[0].arg, request["input"], pointer[1:]
        )
        left, right = sorted((a * low + b, a * high + b))
        contract = request["output_contract"]
        require(
            contract["type"] in {"integer", "number"}, "Scalar output contract required"
        )
        minimum = max(number(output["min"]), number(contract["min"]))
        maximum = min(number(output["max"]), number(contract["max"]))
        require(
            minimum <= left <= right <= maximum,
            "Affine image exceeds the output bounds",
        )
        require(
            type(values["actual"]) is int and values["actual"] == a * witness + b,
            "Actual output disagrees with the witness",
        )
        report.update(
            decision={"verdict": "pass", "code": "integer_affine"},
            certificate={
                "method": "integer_affine",
                "sourceDigest": "sha256:" + sha256(raw).hexdigest(),
                "pointer": pointer,
                "inputMin": str(low),
                "inputMax": str(high),
                "coefficient": str(a),
                "intercept": str(b),
                "outputMin": str(left),
                "outputMax": str(right),
            },
        )
    except (SyntaxError, ValueError, KeyError, TypeError, ArithmeticError) as exc:
        report["decision"] = {
            "verdict": "unknown",
            "code": "unverified_certificate",
            "detail": str(exc),
        }
    return {"result": report}
