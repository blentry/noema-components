"""Check observed HTTP behavior against the two pinned installable wheel revisions."""
WHEELS = {
    "1.0.0": "68e285d9668bb2914c5b062cdcebfde52d88d5fec0f2034bcd1f7d64f403c0fb",
    "2.0.0": "00b3030dc23d8042bc0731daabf80f9eed9ce0cebd8b6ac2afb0de25c0ef9589",
}


def check(outputs, parameters):
    try:
        request = outputs.get("request", parameters["inputs"]["request"])
        result = outputs["result"]
        if "request" in outputs and request != parameters["inputs"]["request"]:
            return False
        expected = parameters.get("reference", {})
        for key, value in expected.items():
            if result.get(key) != value:
                return False
        return (
            request == {"roman": "MCMXCIV", "number": 1994}
            and result["wheel_sha256"] == WHEELS
            and result["installed_in_temporary_directory"] is True
            and result["initial_health_status"] == result["upgrade_health_status"] == result["restore_health_status"] == 200
            and result["initial_encode_status"] == result["upgrade_encode_status"] == result["restore_encode_status"] == 200
            and result["v1_decode_status"] == result["restored_decode_status"] == 404
            and result["upgrade_decode_status"] == 200
            and result["service_bind_host"] == "127.0.0.1"
            and isinstance(result["service_port"], int)
            and 1 <= result["service_port"] <= 65535
            and result["initial_encode"] == {"version": "1.0.0", "number": 1994, "roman": "MCMXCIV"}
            and result["upgrade_encode"] == {"version": "2.0.0", "number": 1994, "roman": "MCMXCIV"}
            and result["upgrade_decode"] == {"version": "2.0.0", "roman": "MCMXCIV", "number": 1994}
            and result["restore_encode"] == {"version": "1.0.0", "number": 1994, "roman": "MCMXCIV"}
        )
    except (KeyError, TypeError, ValueError):
        return False
