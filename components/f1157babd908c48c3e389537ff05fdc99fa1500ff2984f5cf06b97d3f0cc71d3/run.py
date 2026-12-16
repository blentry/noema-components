"""Extract explicit IfcSpace quantity areas from a local IFC model."""

import math
from pathlib import Path

import ifcopenshell
import ifcopenshell.util.unit


AREA_QUANTITIES = ("NetFloorArea", "GrossFloorArea")


def _space_area(model, space, area_scale):
    for relation in getattr(space, "IsDefinedBy", ()):
        definition = getattr(relation, "RelatingPropertyDefinition", None)
        if not definition or not definition.is_a("IfcElementQuantity"):
            continue
        if definition.Name != "Qto_SpaceBaseQuantities":
            continue
        quantities = {item.Name: item for item in definition.Quantities}
        for name in AREA_QUANTITIES:
            quantity = quantities.get(name)
            if quantity and quantity.is_a("IfcQuantityArea"):
                value = float(quantity.AreaValue)
                scale = area_scale
                if quantity.Unit:
                    scale = ifcopenshell.util.unit.calculate_unit_scale(
                        model, "AREAUNIT", unit=quantity.Unit
                    )
                return name, value * scale
    return None, None


def run(inputs, parameters):
    del parameters
    request = inputs["request"]
    model_path = Path(request["ifc_path"]).expanduser()
    if not model_path.is_absolute():
        model_path = Path(__file__).resolve().parent / model_path
    model_path = model_path.resolve()
    if not model_path.is_file():
        raise ValueError("request.ifc_path must name an existing IFC file")
    model = ifcopenshell.open(str(model_path))
    project = model.by_type("IfcProject")
    if len(project) != 1:
        raise ValueError("IFC model must contain exactly one IfcProject")
    area_scale = ifcopenshell.util.unit.calculate_unit_scale(model, "AREAUNIT")
    if not math.isfinite(area_scale) or area_scale <= 0.0:
        raise ValueError("IFC project must declare a positive area unit")

    spaces = []
    for space in model.by_type("IfcSpace"):
        quantity_name, area_m2 = _space_area(model, space, area_scale)
        storeys = sorted(
            parent.Name or ""
            for relation in getattr(space, "Decomposes", ())
            for parent in (getattr(relation, "RelatingObject", None),)
            if parent and parent.is_a("IfcBuildingStorey")
        )
        spaces.append({
            "global_id": space.GlobalId,
            "name": space.Name or "",
            "storeys": storeys,
            "area_quantity": quantity_name,
            "floor_area_m2": area_m2,
        })
    spaces.sort(key=lambda item: item["global_id"])
    if not spaces:
        raise ValueError("IFC model contains no IfcSpace entities")
    if any(item["floor_area_m2"] is None for item in spaces):
        raise ValueError("every IfcSpace must have a net or gross floor area quantity")
    total_area_m2 = sum(item["floor_area_m2"] for item in spaces)
    return {
        "result": {
            "schema": model.schema,
            "project_name": project[0].Name or "",
            "area_unit": "m2",
            "area_policy": "NetFloorArea, otherwise GrossFloorArea",
            "space_count": len(spaces),
            "floor_area_m2": total_area_m2,
            "spaces": spaces,
        }
    }
