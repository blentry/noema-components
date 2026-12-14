"""Compare both digital simulations with the hand-derived cycle and trip table."""

import base64
import hashlib
import math


def check(outputs, parameters):
    try:
        request = parameters["inputs"]["request"]
        if (
            request != {"profile": "sky130hd-dual-pump-20ns"}
            or outputs["request"] != request
        ):
            return False
        if not isinstance(parameters["scope"], str) or not parameters["scope"].strip():
            return False
        result = outputs["result"]
        reference = parameters["reference"]
        expected = reference["trace"]
        if (
            len(expected) != 27
            or result["rtl_trace"] != expected
            or result["gate_trace"] != expected
        ):
            return False
        stats = result["stats"]
        fields = (
            "die_um",
            "pins",
            "route_violations",
            "antenna_violations",
            "klayout_violations",
            "lvs_match",
        )
        if {key: stats[key] for key in fields} != reference["physical"]:
            return False
        for field in ("setup_slack_ns", "hold_slack_ns"):
            slack = stats[field]
            if type(slack) not in (float, int) or not math.isfinite(slack) or slack < 0:
                return False
        stream = base64.b64decode(result["gds_base64"], validate=True)
        return (
            result["top"] == "dual_pump_controller"
            and result["platform"] == "sky130hd"
            and len(stream) == result["gds_bytes"]
            and hashlib.sha256(stream).hexdigest() == result["gds_sha256"]
            and b"dual_pump_controller" in stream
            and b"sky130_fd_sc_hd__dfrtp_1" in stream
        )
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
