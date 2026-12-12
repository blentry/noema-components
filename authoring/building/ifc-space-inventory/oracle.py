"""Compare IFC space areas with the fixture's independently authored reference."""

import math


def check(outputs, parameters):
    try:
        reference = parameters["reference"]
        inputs = parameters["inputs"]
        if parameters["scope"] != "IFC4 explicit space floor area quantities in square metres":
            return False
        if inputs["request"]["ifc_path"] != outputs["request"]["ifc_path"]:
            return False
        result = outputs["result"]
        if result["schema"] != reference["schema"]:
            return False
        if result["space_count"] != len(reference["spaces"]):
            return False
        expected = {item["name"]: item["floor_area_m2"] for item in reference["spaces"]}
        actual = {item["name"]: item["floor_area_m2"] for item in result["spaces"]}
        if actual.keys() != expected.keys():
            return False
        if not math.isclose(result["floor_area_m2"], reference["floor_area_m2"], abs_tol=1e-8):
            return False
        return all(math.isclose(actual[name], area, rel_tol=1e-10, abs_tol=1e-8) for name, area in expected.items())
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
