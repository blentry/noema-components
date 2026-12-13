"""Re-read IFC quantities and independently verify the inventory result."""

import math
from pathlib import Path

import ifcopenshell
import ifcopenshell.util.unit


def _area(model, space, project_scale):
    quantity_sets = (
        relation.RelatingPropertyDefinition
        for relation in getattr(space, "IsDefinedBy", ())
        if getattr(relation, "RelatingPropertyDefinition", None)
        and relation.RelatingPropertyDefinition.is_a("IfcElementQuantity")
        and relation.RelatingPropertyDefinition.Name == "Qto_SpaceBaseQuantities"
    )
    quantities = {
        quantity.Name: quantity
        for quantity_set in quantity_sets
        for quantity in quantity_set.Quantities
    }
    selected = next(
        (quantities[name] for name in ("NetFloorArea", "GrossFloorArea")
         if name in quantities and quantities[name].is_a("IfcQuantityArea")),
        None,
    )
    if selected is None:
        return None
    scale = project_scale
    if selected.Unit:
        scale = ifcopenshell.util.unit.calculate_unit_scale(
            model, "AREAUNIT", unit=selected.Unit
        )
    return selected.Name, float(selected.AreaValue) * scale


def check(outputs, parameters):
    del parameters
    try:
        request = outputs["request"]
        model_path = Path(request["ifc_path"]).expanduser()
        if not model_path.is_absolute():
            model_path = Path(__file__).resolve().parent / model_path
        model_path = model_path.resolve()
        model = ifcopenshell.open(str(model_path))
        projects = model.by_type("IfcProject")
        source_spaces = model.by_type("IfcSpace")
        result = outputs["result"]
        if len(projects) != 1 or not source_spaces:
            return False
        if result["schema"] != model.schema or result["project_name"] != (projects[0].Name or ""):
            return False
        if result["space_count"] != len(source_spaces) or len(result["spaces"]) != len(source_spaces):
            return False
        ids = [space.GlobalId for space in source_spaces]
        if len(ids) != len(set(ids)) or [row["global_id"] for row in result["spaces"]] != sorted(ids):
            return False

        project_scale = ifcopenshell.util.unit.calculate_unit_scale(model, "AREAUNIT")
        expected = {}
        for space in source_spaces:
            area_data = _area(model, space, project_scale)
            if area_data is None:
                return False
            quantity_name, area = area_data
            storeys = sorted(
                parent.Name or ""
                for relation in getattr(space, "Decomposes", ())
                for parent in (getattr(relation, "RelatingObject", None),)
                if parent and parent.is_a("IfcBuildingStorey")
            )
            if not math.isfinite(area) or area <= 0.0:
                return False
            expected[space.GlobalId] = {
                "name": space.Name or "",
                "area_quantity": quantity_name,
                "floor_area_m2": area,
                "storeys": storeys,
            }

        if result["area_unit"] != "m2":
            return False
        expected_total = sum(item["floor_area_m2"] for item in expected.values())
        if not math.isclose(result["floor_area_m2"], expected_total, rel_tol=1e-10, abs_tol=1e-8):
            return False
        for row in result["spaces"]:
            source = expected[row["global_id"]]
            if row["name"] != source["name"] or row["storeys"] != source["storeys"]:
                return False
            if row["area_quantity"] != source["area_quantity"]:
                return False
            if not math.isclose(
                row["floor_area_m2"], source["floor_area_m2"],
                rel_tol=1e-10, abs_tol=1e-8,
            ):
                return False
        return True
    except (KeyError, TypeError, ValueError, OverflowError, ZeroDivisionError):
        return False
