"""Check the process-runner output contract and locked runtime report."""

import math


def check(outputs: dict, parameters: dict) -> bool:
    try:
        result = outputs["result"]
        environment = result["environment"]
        if "request" not in outputs:
            return (
                isinstance(result["result"], dict)
                and isinstance(environment["packages"], dict)
                and len(environment["entry_sha256"])
                == len(environment["executable_sha256"])
                == 64
            )
        request = outputs["request"]
        if (
            "entry_source_digest" in request
            and request["entry_source_digest"]
            != "sha256:" + environment["entry_sha256"]
        ):
            return False
        declared = request["expected_packages"]
        expected_result = request.get("expected_result")
        if expected_result is not None and result["result"] != expected_result:
            return False
        if environment["python"] != request["expected_python_version"]:
            return False
        if environment["packages"] != declared:
            return False
        if not isinstance(result["result"], dict):
            return False
        return all(
            math.isfinite(float(value))
            for value in result["result"].values()
            if isinstance(value, (int, float))
        )
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
