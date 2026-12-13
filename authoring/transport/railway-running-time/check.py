"""Independent structural and physical invariant checks for train-run results."""

import math

GRAVITY_MPS2 = 9.80665


def check(outputs, parameters):
    try:
        request = outputs.get("request", parameters["inputs"]["request"])
        result = outputs["result"]
        train = request["train"]
        route = request["route"]
        profile = result["speed_profile"]
        if not isinstance(profile, list) or len(profile) < 2:
            return False
        if "request" in outputs and outputs["request"] != parameters["inputs"]["request"]:
            return False

        total_distance = sum(section["length_m"] for section in route)
        if not math.isclose(result["distance_m"], total_distance, rel_tol=1e-9, abs_tol=1e-7):
            return False
        if not math.isclose(profile[0]["distance_m"], 0.0, abs_tol=1e-8):
            return False
        if not math.isclose(profile[-1]["distance_m"], total_distance, rel_tol=1e-9, abs_tol=1e-7):
            return False
        if not math.isclose(profile[0]["speed_mps"], request.get("initial_speed_mps", 0), abs_tol=1e-7):
            return False
        if not math.isclose(profile[-1]["speed_mps"], request.get("terminal_speed_mps", 0), abs_tol=1e-7):
            return False

        time_from_profile = 0.0
        traction_energy_j = 0.0
        section_times = [0.0 for _ in route]
        section_energy_j = [0.0 for _ in route]
        section_boundaries = []
        boundary = 0.0
        for section in route:
            boundary += section["length_m"]
            section_boundaries.append(boundary)
        section_index = 0
        resistance_coefficients = train["davis_resistance_N"]
        rotating_mass = train.get("rotating_mass_kg", 0)
        if isinstance(rotating_mass, bool) or rotating_mass < 0 or not math.isfinite(rotating_mass):
            return False
        inertia = train["mass_kg"] + rotating_mass
        for left, right in zip(profile, profile[1:]):
            dx = right["distance_m"] - left["distance_m"]
            v0 = left["speed_mps"]
            v1 = right["speed_mps"]
            if dx <= 0 or v0 < -1e-8 or v1 < -1e-8 or v0 + v1 <= 1e-10:
                return False
            midpoint = 0.5 * (v0 + v1)
            midpoint_distance = 0.5 * (left["distance_m"] + right["distance_m"])
            while section_index < len(route) - 1 and midpoint_distance >= section_boundaries[section_index]:
                section_index += 1
            section = route[section_index]
            if max(v0, v1) > section["speed_limit_mps"] + 1e-6:
                return False
            cell_time = 2.0 * dx / (v0 + v1)
            time_from_profile += cell_time
            section_times[section_index] += cell_time

            resistance = (
                resistance_coefficients["A"]
                + resistance_coefficients["B"] * midpoint
                + resistance_coefficients["C"] * midpoint * midpoint
            )
            acceleration = (v1 * v1 - v0 * v0) / (2.0 * dx)
            required_force = acceleration * inertia + resistance
            required_force += train["mass_kg"] * GRAVITY_MPS2 * section["grade"]
            if required_force >= 0:
                traction_limit = train["max_tractive_effort_N"]
                if midpoint > 1e-9:
                    traction_limit = min(traction_limit, train["max_tractive_power_W"] / midpoint)
                if required_force > traction_limit + 1e-4:
                    return False
                traction_energy_j += required_force * dx
                section_energy_j[section_index] += required_force * dx
            elif -required_force > train["max_brake_force_N"] + 1e-4:
                return False

        if not math.isclose(time_from_profile, result["running_time_s"], rel_tol=1e-9, abs_tol=1e-7):
            return False
        if not math.isclose(result["running_time_min"], time_from_profile / 60.0, rel_tol=1e-9, abs_tol=1e-8):
            return False
        if not math.isclose(result["peak_speed_mps"], max(point["speed_mps"] for point in profile), rel_tol=1e-9, abs_tol=1e-7):
            return False

        expected_section_results = result["section_results"]
        if len(expected_section_results) != len(route):
            return False
        for index, (section, item) in enumerate(zip(route, expected_section_results)):
            if item["id"] != section.get("id", f"section-{index + 1}"):
                return False
            if not math.isclose(item["running_time_s"], section_times[index], rel_tol=1e-9, abs_tol=1e-7):
                return False
            if not math.isclose(item["wheel_traction_energy_Wh"], section_energy_j[index] / 3600.0, rel_tol=1e-9, abs_tol=1e-7):
                return False
        section_total = sum(item["running_time_s"] for item in expected_section_results)
        energy_total = sum(item["wheel_traction_energy_Wh"] for item in expected_section_results)
        if not math.isclose(section_total, result["running_time_s"], rel_tol=1e-9, abs_tol=1e-7):
            return False
        if not math.isclose(energy_total, result["wheel_traction_energy_Wh"], rel_tol=1e-9, abs_tol=1e-7):
            return False
        if not math.isclose(traction_energy_j / 3600.0, result["wheel_traction_energy_Wh"], rel_tol=1e-9, abs_tol=1e-7):
            return False

        for field in ("running_time_s", "running_time_min", "peak_speed_mps", "wheel_traction_energy_Wh"):
            if not math.isfinite(result[field]) or result[field] < 0:
                return False
        if result["peak_speed_mps"] > max(section["speed_limit_mps"] for section in route) + 1e-6:
            return False
        if train["mass_kg"] <= 0 or result["wheel_traction_energy_Wh"] < 0:
            return False
        return True
    except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError, OverflowError):
        return False
