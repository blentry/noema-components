"""Derive the two roman-wheel build requests from the original HTTP probe."""


def _build_request(inputs, version):
    probe = inputs.get("request")
    if probe != {"roman": "MCMXCIV", "number": 1994} or type(probe["number"]) is not int:
        raise ValueError("request must contain the fixed public-service probe")
    return {"request": {"version": version, "numbers": [probe["number"]]}}


def previous(inputs, p):
    return _build_request(inputs, "1.0.0")


def candidate(inputs, p):
    return _build_request(inputs, "2.0.0")
