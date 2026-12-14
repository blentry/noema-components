"""Mass-weighted recipe nutrient totals for pinned USDA SR Legacy records."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path


_FOODS_PATH = Path(__file__).resolve().parent / "resources" / "foods.json"
_FOODS_SHA256 = "b05e0e1a5a97206a4b24c23e9b3e22e62f4088cdd498cdb59f8148ad0c428fe5"
_NUTRIENTS = (
    "energy_kcal",
    "protein_g",
    "total_fat_g",
    "carbohydrate_g",
    "fiber_g",
    "sodium_mg",
)


def _load_foods() -> dict[str, dict]:
    raw = _FOODS_PATH.read_bytes()
    if hashlib.sha256(raw).hexdigest() != _FOODS_SHA256:
        raise ValueError("Pinned USDA food composition material digest mismatch")
    dataset = json.loads(raw)
    if dataset.get("dataset") != "USDA FoodData Central SR Legacy":
        raise ValueError("Unexpected food composition dataset")
    return {food["fdc_id"]: food for food in dataset["foods"]}


def _round_values(values: dict[str, float]) -> dict[str, float]:
    return {name: round(value, 6) for name, value in values.items()}


def run(inputs: dict, parameters: dict) -> dict:
    del parameters
    request = inputs["request"]
    if not isinstance(request, dict) or set(request) != {"ingredients"}:
        raise ValueError("request must contain an ingredients list only")
    ingredients = request["ingredients"]
    if not isinstance(ingredients, list) or not ingredients:
        raise ValueError("At least one recipe ingredient is required")

    foods = _load_foods()
    total_mass_g = 0.0
    totals = {name: 0.0 for name in _NUTRIENTS}
    ingredient_lines = []
    for ingredient in ingredients:
        if not isinstance(ingredient, dict) or set(ingredient) != {"food_id", "mass_g"}:
            raise ValueError("Each ingredient must contain food_id and mass_g")
        food_id = ingredient["food_id"]
        mass_g = ingredient["mass_g"]
        if not isinstance(food_id, str) or food_id not in foods:
            raise ValueError(f"Food ID is not present in the pinned dataset: {food_id!r}")
        if (
            isinstance(mass_g, bool)
            or not isinstance(mass_g, (int, float))
            or not math.isfinite(mass_g)
            or mass_g <= 0
        ):
            raise ValueError("Ingredient mass_g must be a finite positive number")

        food = foods[food_id]
        total_mass_g += mass_g
        for nutrient in _NUTRIENTS:
            totals[nutrient] += food["per_100g"][nutrient] * mass_g / 100.0
        ingredient_lines.append(
            {
                "food_id": food_id,
                "description": food["description"],
                "mass_g": float(mass_g),
            }
        )

    per_100g = {name: value * 100.0 / total_mass_g for name, value in totals.items()}
    return {
        "result": {
            "dataset": "USDA FoodData Central SR Legacy 2018-04",
            "basis": "Nutrient values per 100 g food; linear mass-weighted sum",
            "ingredient_lines": ingredient_lines,
            "recipe_mass_g": round(total_mass_g, 6),
            "nutrients_total": _round_values(totals),
            "nutrients_per_100g": _round_values(per_100g),
            "units": {
                "energy_kcal": "kcal",
                "protein_g": "g",
                "total_fat_g": "g",
                "carbohydrate_g": "g",
                "fiber_g": "g",
                "sodium_mg": "mg",
            },
        }
    }
