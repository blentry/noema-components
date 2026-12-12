"""Independent mass conservation and fill arithmetic checks."""

from __future__ import annotations

import math


def _close(left, right) -> bool:
    return (
        isinstance(left, (int, float))
        and not isinstance(left, bool)
        and math.isfinite(left)
        and math.isclose(left, right, rel_tol=1e-11, abs_tol=1e-9)
    )


def check(outputs: dict, parameters: dict) -> bool:
    del parameters
    try:
        request = outputs["request"]
        result = outputs["result"]
        water = request["water_mass_g"]
        ingredients = request["ingredients"]
        density = request["density_g_per_ml"]
        fill_volume = request["fill_volume_ml"]
        ledger = result["ingredient_ledger"]
        if len(ledger) != len(ingredients) or not ingredients:
            return False
        if not isinstance(result["active_name"], str) or result["active_name"] != request["active_name"]:
            return False
        if (
            not isinstance(water, (int, float))
            or isinstance(water, bool)
            or not math.isfinite(water)
            or water <= 0
            or not isinstance(density, (int, float))
            or isinstance(density, bool)
            or not math.isfinite(density)
            or density <= 0
            or not isinstance(fill_volume, (int, float))
            or isinstance(fill_volume, bool)
            or not math.isfinite(fill_volume)
            or fill_volume <= 0
        ):
            return False
        for item in ingredients:
            if (
                not isinstance(item["mass_g"], (int, float))
                or isinstance(item["mass_g"], bool)
                or not math.isfinite(item["mass_g"])
                or item["mass_g"] <= 0
                or not isinstance(item["active_mass_fraction"], (int, float))
                or isinstance(item["active_mass_fraction"], bool)
                or not math.isfinite(item["active_mass_fraction"])
                or not 0 <= item["active_mass_fraction"] <= 1
            ):
                return False
        if not _close(result["water_mass_g"], water):
            return False

        batch_mass = water + sum(item["mass_g"] for item in ingredients)
        active_mass = sum(item["mass_g"] * item["active_mass_fraction"] for item in ingredients)
        if not _close(result["batch_mass_g"], batch_mass):
            return False
        if not _close(result["active_mass_g"], active_mass):
            return False
        if not _close(result["active_mass_fraction"], active_mass / batch_mass):
            return False
        if not _close(result["active_mass_percent"], active_mass / batch_mass * 100.0):
            return False

        fill_mass = density * fill_volume
        full_units = math.floor(batch_mass / fill_mass)
        residual = batch_mass - full_units * fill_mass
        active_per_fill = active_mass / batch_mass * fill_mass
        if not _close(result["fill_mass_g"], fill_mass):
            return False
        if result["theoretical_full_units"] != full_units:
            return False
        if not _close(result["active_mass_per_full_unit_g"], active_per_fill):
            return False
        if not _close(result["active_mass_per_full_unit_mg"], active_per_fill * 1000.0):
            return False
        if not _close(result["residual_mass_g"], residual):
            return False
        if not _close(result["residual_volume_ml"], residual / density):
            return False
        if not _close(full_units * fill_mass + residual, batch_mass):
            return False
        if not 0 <= residual < fill_mass:
            return False

        for source, calculated in zip(ingredients, ledger, strict=True):
            if calculated["material_id"] != source["material_id"]:
                return False
            if not _close(calculated["mass_g"], source["mass_g"]):
                return False
            if not _close(calculated["active_mass_fraction"], source["active_mass_fraction"]):
                return False
            if not _close(
                calculated["active_mass_g"], source["mass_g"] * source["active_mass_fraction"]
            ):
                return False
        return True
    except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError):
        return False
