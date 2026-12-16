"""Independently validate the source grammar and evaluate endpoints and witness."""

import ast
from fractions import Fraction
from hashlib import sha256


def check(values, parameters):
    request, report = values["request"], values["report"]
    try:
        if report["scope"] != request["scope"] or report["basis"] != request["basis"]:
            return False
        expected_binding = {
            "verdict": "unknown",
            "conditions": [
                "the inspected source is the exact executed Python function",
                "one direct call with no parameters, modules, remapping, guards or later value replacement",
                "the supplied input and output contracts apply to the same subject and positions",
            ],
        }
        if report["execution_binding"] != expected_binding:
            return False

        def q(value):
            if type(value) not in (str, int, float):
                raise ValueError("Not rational")
            return Fraction(str(value))

        raw = request["source"]
        if not isinstance(raw, bytes):
            raise TypeError("Unfixed source")
        (fn,) = ast.parse(raw).body
        if not isinstance(fn, ast.FunctionDef):
            raise TypeError("Not a function")
        args = fn.args
        if (
            fn.name != request["function"]
            or fn.decorator_list
            or len(args.args) != 2
            or args.defaults
            or args.kwonlyargs
            or args.posonlyargs
            or args.vararg
            or args.kwarg
            or getattr(fn, "type_params", ())
            or fn.returns
            or any(arg.annotation is not None for arg in args.args)
        ):
            raise ValueError("Outside the inspected signature")
        (ret,) = fn.body
        if not isinstance(ret, ast.Return) or not isinstance(ret.value, ast.Dict):
            raise TypeError("Not a direct return")
        (port,), (expression,) = ret.value.keys, ret.value.values
        out = request["output"]
        if (
            set(out) != {"port", "min", "max"}
            or not isinstance(port, ast.Constant)
            or port.value != out["port"]
        ):
            raise ValueError("Wrong output")
        pointer = request["pointer"]
        if not pointer.startswith("/") or not pointer[1:].isidentifier():
            raise ValueError("Unsupported pointer")

        def at(node, x):
            match node:
                case ast.Constant(value=v) if type(v) is int:
                    return v
                case ast.Subscript(
                    ast.Subscript(ast.Name(name), ast.Constant(key)),
                    ast.Constant(field),
                ):
                    if (name, key, "/" + str(field)) == (
                        args.args[0].arg,
                        request["input"],
                        pointer,
                    ):
                        return x
                case ast.UnaryOp(ast.USub(), operand):
                    return -at(operand, x)
                case ast.BinOp(left, op, right):
                    a, b = at(left, x), at(right, x)
                    if isinstance(op, ast.Add):
                        return a + b
                    if isinstance(op, ast.Sub):
                        return a - b
                    if isinstance(op, ast.Mult):
                        if at(left, 0) != at(left, 1) and at(right, 0) != at(right, 1):
                            raise ValueError("Non-affine product")
                        return a * b
            raise ValueError("Outside the affine fragment")

        low, high = q(request["min"]), q(request["max"])
        witness = request["witness"]
        incoming, outgoing = request["input_contract"], request["output_contract"]
        if (
            incoming["type"] != "integer"
            or outgoing["type"] not in {"number", "integer"}
            or not q(incoming["min"]) <= low <= high <= q(incoming["max"])
            or type(witness) is not int
            or not low <= witness <= high
            or request.get("subject") is not None
            and request.get("witness_subject") != request["subject"]
        ):
            raise ValueError("Wrong domain")
        minimum, maximum = sorted(at(expression, x) for x in (low, high))
        if (
            not max(q(out["min"]), q(outgoing["min"]))
            <= minimum
            <= maximum
            <= min(q(out["max"]), q(outgoing["max"]))
            or type(values["actual"]) is not int
            or values["actual"] != at(expression, witness)
        ):
            raise ValueError("Witness or output bound differs")
        certificate = {
            "method": "integer_affine",
            "sourceDigest": "sha256:" + sha256(raw).hexdigest(),
            "pointer": pointer,
            "inputMin": str(low),
            "inputMax": str(high),
            "coefficient": str(at(expression, 1) - at(expression, 0)),
            "intercept": str(at(expression, 0)),
            "outputMin": str(minimum),
            "outputMax": str(maximum),
        }
    except (SyntaxError, ValueError, KeyError, TypeError, ArithmeticError):
        return (
            report.get("decision", {}).get("verdict") == "unknown"
            and report.get("decision", {}).get("code") == "unverified_certificate"
            and "certificate" not in report
        )
    return (
        report.get("decision") == {"verdict": "pass", "code": "integer_affine"}
        and report.get("certificate") == certificate
    )
