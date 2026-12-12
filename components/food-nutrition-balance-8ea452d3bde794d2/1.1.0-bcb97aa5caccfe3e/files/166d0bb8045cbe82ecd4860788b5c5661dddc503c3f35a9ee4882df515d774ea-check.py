"""Mass-balance and normalization checks independent of the calculator."""

from __future__ import annotations

import math


_NUTRIENTS = (
    "energy_kcal",
    "protein_g",
    "total_fat_g",
    "carbohydrate_g",
    "fiber_g",
    "sodium_mg",
)


def check(outputs: dict, parameters: dict) -> bool:
    del parameters
    try:
        request = outputs["request"]
        result = outputs["result"]
        ingredients = request["ingredients"]
        lines = result["ingredient_lines"]
        mass = result["recipe_mass_g"]
        totals = result["nutrients_total"]
        normalized = result["nutrients_per_100g"]
    except (KeyError, TypeError):
        return False

    if len(lines) != len(ingredients) or not ingredients:
        return False
    expected_mass = sum(item["mass_g"] for item in ingredients)
    if not math.isclose(mass, expected_mass, rel_tol=1e-12, abs_tol=1e-6):
        return False
    for source, line in zip(ingredients, lines, strict=True):
        if line["food_id"] != source["food_id"] or not math.isclose(
            line["mass_g"], source["mass_g"], rel_tol=1e-12, abs_tol=1e-9
        ):
            return False
    for nutrient in _NUTRIENTS:
        total = totals[nutrient]
        per_100g = normalized[nutrient]
        if (
            not isinstance(total, (int, float))
            or isinstance(total, bool)
            or not math.isfinite(total)
            or total < 0
            or not isinstance(per_100g, (int, float))
            or isinstance(per_100g, bool)
            or not math.isfinite(per_100g)
            or per_100g < 0
            or not math.isclose(per_100g, total * 100.0 / mass, rel_tol=1e-7, abs_tol=2e-6)
        ):
            return False
    return True
