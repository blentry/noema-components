"""Static upright hydrostatics from pinned Series 60 parent offsets."""

from __future__ import annotations

import csv
import hashlib
import math
from pathlib import Path

OFFSETS_SHA256 = "721275d83a5b8ca15796027651361c5a332092932bcebc1aeb71d122bc61b586"
RESOURCE = Path(__file__).resolve().parent / "resources" / "series60_cb060_offsets.csv"


def _read_offsets():
    raw = RESOURCE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != OFFSETS_SHA256:
        raise ValueError("Series 60 offsets fail the pinned SHA-256 check")
    lines = [line for line in raw.decode("ascii").splitlines() if line and not line.startswith("#")]
    rows = list(csv.DictReader(lines))
    waterline_names = ["wl_tan", "wl_0.075", "wl_0.25", "wl_0.50", "wl_0.75", "wl_1.00", "wl_1.25", "wl_1.50"]
    stations = []
    maximum_half_beam = None
    for row in rows:
        if row["station_todd"] == "max_half_beam":
            maximum_half_beam = [float(row[name]) for name in waterline_names]
            continue
        breadths = [float(row[name]) for name in waterline_names]
        stations.append((float(row["station_todd"]), breadths))
    if maximum_half_beam is None or len(stations) != 25:
        raise ValueError("unexpected Series 60 offset table structure")
    levels = [0.0, 0.075, 0.25, 0.50, 0.75, 1.00, 1.25, 1.50]
    return levels, maximum_half_beam, stations


def _number(value, name, *, minimum=None, strict=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be numeric")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    if minimum is not None and (value <= minimum if strict else value < minimum):
        raise ValueError(f"{name} is outside the supported range")
    return value


def _profile(levels, maxima, station_rows, beam_m, draft_m, design_draft_m):
    waterline_ratios = [level * design_draft_m for level in levels]
    vertical_levels = [0.0]
    vertical_levels.extend(
        z for z in waterline_ratios[1:] if z < draft_m - 1e-12
    )
    vertical_levels.append(draft_m)
    points = []

    for todd_station, relative_breadths in station_rows:
        position_from_ap = (20.0 - todd_station) / 20.0
        x = position_from_ap
        breadth_by_wl = [value * limit * beam_m / 2.0 for value, limit in zip(relative_breadths, maxima)]
        sampled = []
        for z in vertical_levels:
            ratio = z / design_draft_m
            if ratio <= levels[0]:
                half_breadth = breadth_by_wl[0]
            elif ratio >= levels[-1]:
                half_breadth = breadth_by_wl[-1]
            else:
                right = next(i for i in range(1, len(levels)) if ratio <= levels[i])
                fraction = (ratio - levels[right - 1]) / (levels[right] - levels[right - 1])
                half_breadth = breadth_by_wl[right - 1] + fraction * (
                    breadth_by_wl[right] - breadth_by_wl[right - 1]
                )
            sampled.append(half_breadth)

        section_area = 0.0
        vertical_moment = 0.0
        previous_z = 0.0
        previous_b = sampled[0]
        for z, half_breadth in zip(vertical_levels, sampled):
            dz = z - previous_z
            section_area += (previous_b + half_breadth) * dz
            vertical_moment += dz / 3.0 * (
                previous_b * (2.0 * previous_z + z)
                + half_breadth * (previous_z + 2.0 * z)
            )
            previous_z = z
            previous_b = half_breadth
        points.append({
            "x_fraction_from_ap": x,
            "section_area_m2": section_area,
            "vertical_moment_m3": vertical_moment,
            "waterline_beam_m": 2.0 * sampled[-1],
            "half_breadth_at_waterline_m": sampled[-1],
        })
    points.sort(key=lambda point: point["x_fraction_from_ap"])
    return points


def _trapz(values, coordinates):
    return math.fsum(
        0.5 * (values[index] + values[index + 1]) * (coordinates[index + 1] - coordinates[index])
        for index in range(len(values) - 1)
    )


def _simpson_piecewise_linear(values, coordinates, multiplier=None, transform=None):
    """Integrate each interval with Simpson's rule and linearly interpolated values."""
    total = 0.0
    for index in range(len(values) - 1):
        x0 = coordinates[index]
        x1 = coordinates[index + 1]
        y0 = values[index]
        y1 = values[index + 1]
        midpoint_x = 0.5 * (x0 + x1)
        midpoint_y = 0.5 * (y0 + y1)
        f0 = transform(y0) if transform else y0
        fm = transform(midpoint_y) if transform else midpoint_y
        f1 = transform(y1) if transform else y1
        if multiplier is not None:
            f0 *= multiplier(x0)
            fm *= multiplier(midpoint_x)
            f1 *= multiplier(x1)
        total += (x1 - x0) * (f0 + 4.0 * fm + f1) / 6.0
    return total


def _hydrostatics(request, draft_m):
    levels, maxima, station_rows = _read_offsets()
    length = request["length_between_perpendiculars_m"]
    beam = request["moulded_beam_m"]
    design_draft = request["design_draft_m"]
    density = request["water_density_kg_m3"]
    points = _profile(levels, maxima, station_rows, beam, draft_m, design_draft)
    x = [point["x_fraction_from_ap"] * length for point in points]
    section_areas = [point["section_area_m2"] for point in points]
    vertical_moments = [point["vertical_moment_m3"] for point in points]
    waterline_beams = [point["waterline_beam_m"] for point in points]

    volume = _trapz(section_areas, x)
    lcb_ap = _simpson_piecewise_linear(section_areas, x, lambda position: position) / volume
    kb = _trapz(vertical_moments, x) / volume
    waterplane_area = _trapz(waterline_beams, x)
    lcf_ap = _simpson_piecewise_linear(waterline_beams, x, lambda position: position) / waterplane_area
    transverse_waterplane_moment = _simpson_piecewise_linear(
        [point["half_breadth_at_waterline_m"] for point in points],
        x,
        transform=lambda half_breadth: 2.0 * half_breadth**3 / 3.0,
    )
    longitudinal_waterplane_moment = _simpson_piecewise_linear(
        waterline_beams, x, lambda position: (position - lcf_ap) ** 2
    )
    bmt = transverse_waterplane_moment / volume
    bml = longitudinal_waterplane_moment / volume
    displacement_mass = density * volume
    return {
        "draft_m": draft_m,
        "displacement_volume_m3": volume,
        "displacement_mass_kg": displacement_mass,
        "block_coefficient": volume / (length * beam * draft_m),
        "waterplane_area_m2": waterplane_area,
        "longitudinal_center_of_buoyancy_from_ap_m": lcb_ap,
        "longitudinal_center_of_flotation_from_ap_m": lcf_ap,
        "center_of_buoyancy_above_baseline_m": kb,
        "transverse_metacentric_radius_m": bmt,
        "longitudinal_metacentric_radius_m": bml,
        "transverse_metacenter_above_baseline_m": kb + bmt,
        "longitudinal_metacenter_above_baseline_m": kb + bml,
        "transverse_GM_m": kb + bmt - request["KG_m"],
        "longitudinal_GM_m": kb + bml - request["KG_m"],
        "tonnes_per_centimeter_immersion": density * waterplane_area / 100000.0,
        "moment_to_change_trim_1cm_tonne_m": density * longitudinal_waterplane_moment / (100000.0 * length),
        "stations_integrated": len(points),
    }


def run(inputs, parameters):
    if not isinstance(inputs, dict) or set(inputs) != {"request"}:
        raise ValueError("inputs must contain exactly one object named request")
    request = inputs["request"]
    if not isinstance(request, dict):
        raise ValueError("inputs.request must be an object")
    checked = {
        "length_between_perpendiculars_m": _number(request.get("length_between_perpendiculars_m"), "length_between_perpendiculars_m", minimum=0, strict=True),
        "moulded_beam_m": _number(request.get("moulded_beam_m"), "moulded_beam_m", minimum=0, strict=True),
        "design_draft_m": _number(request.get("design_draft_m"), "design_draft_m", minimum=0, strict=True),
        "displacement_mass_kg": _number(request.get("displacement_mass_kg"), "displacement_mass_kg", minimum=0, strict=True),
        "water_density_kg_m3": _number(request.get("water_density_kg_m3"), "water_density_kg_m3", minimum=0, strict=True),
        "KG_m": _number(request.get("KG_m"), "KG_m", minimum=0),
    }
    levels, _, _ = _read_offsets()
    maximum_draft = levels[-1] * checked["design_draft_m"]
    minimum_mass = _hydrostatics(checked, 1e-8)["displacement_mass_kg"]
    maximum_mass = _hydrostatics(checked, maximum_draft)["displacement_mass_kg"]
    target_mass = checked["displacement_mass_kg"]
    if not minimum_mass < target_mass <= maximum_mass:
        raise ValueError(
            f"target displacement must be within the Series 60 offset range ({minimum_mass:.6g}, {maximum_mass:.6g}] kg"
        )

    low = 1e-8
    high = maximum_draft
    for _ in range(70):
        draft = 0.5 * (low + high)
        mass = _hydrostatics(checked, draft)["displacement_mass_kg"]
        if mass < target_mass:
            low = draft
        else:
            high = draft
    result = _hydrostatics(checked, 0.5 * (low + high))
    result.update({
        "target_displacement_mass_kg": target_mass,
        "mass_balance_residual_kg": result["displacement_mass_kg"] - target_mass,
        "source_hull": "Series 60 parent, CB 0.60, DTMB model 4210W offsets",
        "offsets_sha256": OFFSETS_SHA256,
        "method": "piecewise-linear offsets, trapezoidal station integration, bisection displacement balance",
    })
    return {"result": result}
