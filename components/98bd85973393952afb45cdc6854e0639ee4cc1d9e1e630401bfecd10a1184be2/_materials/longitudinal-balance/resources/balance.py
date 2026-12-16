"""Evaluate one longitudinal model. Equations are identifiers, not executable text."""

import math


class Balance:
    def __init__(self, model):
        if not isinstance(model, dict) or model.get("relations") != {
            "inertia": "M = m + mr",
            "weight": "G = m*g",
            "force_balance": "F = M*a + R + G*s",
            "wheel_work": "W = F*dx",
            "positive_work": "W_pos = max(0, W)",
        }:
            raise ValueError("unsupported longitudinal relations")
        variables = model.get("variables", {})
        units = {
            "m": "kg", "mr": "kg", "M": "kg", "g": "m/s2", "G": "N", "a": "m/s2",
            "R": "N", "s": "1", "F": "N", "dx": "m", "W": "J", "W_pos": "J",
        }
        if not model.get("assumptions") or not model.get("sources"):
            raise ValueError("missing longitudinal assumptions or sources")
        for symbol, unit in units.items():
            variable = variables.get(symbol, {})
            if variable.get("unit") != unit or not variable.get("meaning"):
                raise ValueError(f"expected {symbol} in {unit}")
        for symbol in ("m", "mr", "M", "g", "G"):
            value = variables[symbol].get("value")
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0 or (not value and symbol != "mr"):
                raise ValueError(f"invalid value for {symbol}")
        self.mass_kg = variables["m"]["value"]
        self.rotating_mass_kg = variables["mr"]["value"]
        self.inertial_mass_kg = variables["M"]["value"]
        self.weight_N = variables["G"]["value"]

    def require_masses(self, mass_kg, rotating_mass_kg):
        if (self.mass_kg, self.rotating_mass_kg) != (mass_kg, rotating_mass_kg):
            raise ValueError("longitudinal model does not match the requested masses")

    def _load(self, resistance_N, projection):
        return resistance_N + self.weight_N * projection

    def wheel_force(self, acceleration_mps2, resistance_N, projection):
        return self.inertial_mass_kg * acceleration_mps2 + self._load(resistance_N, projection)

    def acceleration(self, wheel_force_N, resistance_N, projection):
        return (wheel_force_N - self._load(resistance_N, projection)) / self.inertial_mass_kg

    @staticmethod
    def wheel_work(wheel_force_N, distance_m):
        if distance_m < 0:
            raise ValueError("wheel work requires nonnegative path increments")
        signed_J = wheel_force_N * distance_m
        return signed_J, max(0.0, signed_J)
