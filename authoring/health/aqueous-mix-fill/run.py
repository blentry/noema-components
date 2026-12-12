"""Mass balance and theoretical fill count for an aqueous formulation."""

from __future__ import annotations

import math


def _positive_finite(value, name: str) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value <= 0
    ):
        raise ValueError(f"{name} must be a finite positive number")
    return float(value)


def run(inputs: dict, parameters: dict) -> dict:
    del parameters
    request = inputs["request"]
    if not isinstance(request, dict) or set(request) != {
        "active_name", "water_mass_g", "ingredients", "density_g_per_ml", "fill_volume_ml"
    }:
        raise ValueError("request must provide active, water, ingredients, density, and fill volume")

    active_name = request["active_name"]
    if not isinstance(active_name, str) or not active_name.strip():
        raise ValueError("active_name must be a non-empty string")
    water_mass = _positive_finite(request["water_mass_g"], "water_mass_g")
    density = _positive_finite(request["density_g_per_ml"], "density_g_per_ml")
    fill_volume = _positive_finite(request["fill_volume_ml"], "fill_volume_ml")
    ingredients = request["ingredients"]
    if not isinstance(ingredients, list) or not ingredients:
        raise ValueError("At least one non-water ingredient is required")

    batch_mass = water_mass
    active_mass = 0.0
    ledger = []
    for ingredient in ingredients:
        if not isinstance(ingredient, dict) or set(ingredient) != {
            "material_id", "mass_g", "active_mass_fraction"
        }:
            raise ValueError("Each ingredient must have material_id, mass_g, and active_mass_fraction")
        material_id = ingredient["material_id"]
        mass = _positive_finite(ingredient["mass_g"], "ingredient mass_g")
        fraction = ingredient["active_mass_fraction"]
        if (
            isinstance(fraction, bool)
            or not isinstance(fraction, (int, float))
            or not math.isfinite(fraction)
            or not 0 <= fraction <= 1
        ):
            raise ValueError("active_mass_fraction must be between 0 and 1")
        if not isinstance(material_id, str) or not material_id.strip():
            raise ValueError("material_id must be a non-empty string")

        ingredient_active_mass = mass * fraction
        batch_mass += mass
        active_mass += ingredient_active_mass
        if not math.isfinite(batch_mass) or not math.isfinite(active_mass):
            raise ValueError("Ingredient totals exceed the supported finite numeric range")
        ledger.append(
            {
                "material_id": material_id,
                "mass_g": mass,
                "active_mass_fraction": float(fraction),
                "active_mass_g": ingredient_active_mass,
            }
        )

    fill_mass = density * fill_volume
    if not math.isfinite(fill_mass) or fill_mass <= 0:
        raise ValueError("Density and fill volume produce an unsupported fill mass")
    unit_ratio = batch_mass / fill_mass
    if not math.isfinite(unit_ratio):
        raise ValueError("Batch-to-fill ratio exceeds the supported finite numeric range")
    full_units = math.floor(unit_ratio)
    residual_mass = batch_mass - full_units * fill_mass
    active_fraction = active_mass / batch_mass
    active_per_fill = active_fraction * fill_mass
    residual_volume = residual_mass / density

    return {
        "result": {
            "active_name": active_name,
            "basis": "mass fraction; uniform mixture; no process loss",
            "density_g_per_ml": density,
            "ingredient_ledger": ledger,
            "water_mass_g": water_mass,
            "batch_mass_g": batch_mass,
            "active_mass_g": active_mass,
            "active_mass_fraction": active_fraction,
            "active_mass_percent": active_fraction * 100.0,
            "fill_volume_ml": fill_volume,
            "fill_mass_g": fill_mass,
            "theoretical_full_units": full_units,
            "active_mass_per_full_unit_g": active_per_fill,
            "active_mass_per_full_unit_mg": active_per_fill * 1000.0,
            "residual_mass_g": residual_mass,
            "residual_volume_ml": residual_volume,
            "units": {
                "mass": "g",
                "density": "g/mL",
                "volume": "mL",
                "active_mass_per_full_unit_mg": "mg",
            },
        }
    }
