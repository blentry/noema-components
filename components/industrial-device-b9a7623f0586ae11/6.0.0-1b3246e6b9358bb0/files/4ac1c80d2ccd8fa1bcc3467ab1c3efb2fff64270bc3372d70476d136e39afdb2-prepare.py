"""Supply the whole RTL truth table once, before feedback determines the scan path."""

from itertools import product


def run(inputs, parameters):
    if not isinstance(inputs.get("request"), dict) or not inputs["request"].get("scans"):
        raise ValueError("A device request with sampling intervals is required")
    fields = ("auto_mode", "auto_request", "manual_request", "safety_ok", "pump_fault")
    flags = (False, True)
    masks = range(4)
    rows = product(flags, masks, masks, flags, masks)
    return {"request": {"vectors": [dict(zip(fields, row)) for row in rows]}}
