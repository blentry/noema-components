"""Independent checks for displacement closure and derived static hydrostatics."""

import hashlib
import math
from pathlib import Path

DATA_SHA256 = "721275d83a5b8ca15796027651361c5a332092932bcebc1aeb71d122bc61b586"


def check(outputs, parameters):
    try:
        request = outputs.get("request", parameters["inputs"]["request"])
        result = outputs["result"]
        if "request" in outputs and request != parameters["inputs"]["request"]:
            return False
        source = Path(__file__).resolve().parent / "resources" / "series60_cb060_offsets.csv"
        if hashlib.sha256(source.read_bytes()).hexdigest() != DATA_SHA256:
            return False
        if result["offsets_sha256"] != DATA_SHA256:
            return False

        target_mass = request["displacement_mass_kg"]
        density = request["water_density_kg_m3"]
        length = request["length_between_perpendiculars_m"]
        beam = request["moulded_beam_m"]
        draft = result["draft_m"]
        volume = result["displacement_volume_m3"]
        if not 0 < draft <= 1.5 * request["design_draft_m"]:
            return False
        if result["stations_integrated"] != 25:
            return False
        if not math.isclose(result["target_displacement_mass_kg"], target_mass, rel_tol=0.0, abs_tol=1e-9):
            return False
        if result["source_hull"] != "Series 60 parent, CB 0.60, DTMB model 4210W offsets":
            return False
        if not math.isclose(result["displacement_mass_kg"], density * volume, rel_tol=1e-11, abs_tol=1e-6):
            return False
        if not math.isclose(result["mass_balance_residual_kg"], density * volume - target_mass, rel_tol=1e-7, abs_tol=1e-5):
            return False
        if abs(result["mass_balance_residual_kg"]) > max(1e-5, target_mass * 1e-9):
            return False
        expected_cb = volume / (length * beam * draft)
        if not math.isclose(result["block_coefficient"], expected_cb, rel_tol=1e-10, abs_tol=1e-10):
            return False
        if not 0 < expected_cb < 1:
            return False
        if not math.isclose(
            result["transverse_GM_m"],
            result["center_of_buoyancy_above_baseline_m"]
            + result["transverse_metacentric_radius_m"]
            - request["KG_m"],
            rel_tol=1e-10,
            abs_tol=1e-9,
        ):
            return False
        if not math.isclose(
            result["longitudinal_GM_m"],
            result["center_of_buoyancy_above_baseline_m"]
            + result["longitudinal_metacentric_radius_m"]
            - request["KG_m"],
            rel_tol=1e-10,
            abs_tol=1e-9,
        ):
            return False
        if not math.isclose(
            result["tonnes_per_centimeter_immersion"],
            density * result["waterplane_area_m2"] / 100000.0,
            rel_tol=1e-10,
            abs_tol=1e-9,
        ):
            return False
        if not math.isclose(
            result["moment_to_change_trim_1cm_tonne_m"] * 100000.0 * length,
            density * volume * result["longitudinal_metacentric_radius_m"],
            rel_tol=1e-9,
            abs_tol=1e-5,
        ):
            return False
        positive_properties = (
            "waterplane_area_m2",
            "transverse_metacentric_radius_m",
            "longitudinal_metacentric_radius_m",
            "tonnes_per_centimeter_immersion",
            "moment_to_change_trim_1cm_tonne_m",
        )
        return all(math.isfinite(result[key]) and result[key] > 0 for key in positive_properties)
    except (KeyError, TypeError, ValueError, OSError, OverflowError, ZeroDivisionError):
        return False
