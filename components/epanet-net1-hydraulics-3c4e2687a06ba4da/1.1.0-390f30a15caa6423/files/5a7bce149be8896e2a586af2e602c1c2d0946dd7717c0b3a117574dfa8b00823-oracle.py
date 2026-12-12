"""Compare selected hydraulic checkpoints to EPANET's pinned reference output."""

import math


def check(outputs, parameters):
    try:
        reference = parameters["reference"]
        inputs = parameters["inputs"]
        scope = parameters["scope"]
        if scope != "EPANET official Net1 binary result checkpoints":
            return False
        if outputs["request"].get("duration_s", 86400) != inputs["request"].get("duration_s", 86400):
            return False
        series = {row["time_s"]: row for row in outputs["result"]["series"]}
        atol = float(parameters.get("atol", 0.0002))
        rtol = float(parameters.get("rtol", 1e-6))
        for checkpoint in reference["checkpoints"]:
            row = series.get(checkpoint["time_s"])
            if row is None:
                return False
            for node_id, expected in checkpoint.get("nodes", {}).items():
                actual = row["nodes"][node_id]
                for field, value in expected.items():
                    if not math.isclose(
                        actual[field], value, rel_tol=rtol, abs_tol=atol
                    ):
                        return False
            for link_id, expected in checkpoint.get("links", {}).items():
                actual = row["links"][link_id]
                for field, value in expected.items():
                    if not math.isclose(
                        actual[field], value, rel_tol=rtol, abs_tol=atol
                    ):
                        return False
        return True
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
