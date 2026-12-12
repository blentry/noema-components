"""Independent contract oracle for the local version transition and API results."""


def check(outputs, parameters):
    try:
        request = parameters["inputs"]["request"]
        reference = parameters["reference"]
        result = outputs["result"]
        if "request" in outputs and outputs["request"] != request:
            return False
        numeral = "MCMXCIV"
        value = 1994
        sequence = ("initial", "upgraded", "restored")
        versions = ("1.0.0", "2.0.0", "1.0.0")
        if request != {"roman": numeral, "number": value}:
            return False
        for key, expected in reference.items():
            if result.get(key) != expected:
                return False
        for key, version in zip(sequence, versions):
            if result[f"{key}_version"] != version:
                return False
        return (
            result["initial_health_status"] == 200
            and result["initial_encode_status"] == 200
            and result["v1_decode_status"] == 404
            and result["upgrade_health_status"] == 200
            and result["upgrade_encode_status"] == 200
            and result["upgrade_decode_status"] == 200
            and result["restore_health_status"] == 200
            and result["restore_encode_status"] == 200
            and result["restored_decode_status"] == 404
            and result["upgrade_decode"].get("number") == value
        )
    except (KeyError, TypeError):
        return False
