"""Independent Gaussian-quadrature reference for the pinned Series 60 offsets."""

import csv
import hashlib
import math
from pathlib import Path

DATA_SHA256 = "721275d83a5b8ca15796027651361c5a332092932bcebc1aeb71d122bc61b586"
DATA_FILE = Path(__file__).resolve().parent / "resources" / "series60_cb060_offsets.csv"
GAUSS_ABSCISSA = 1.0 / math.sqrt(3.0)


def _source_table():
    raw = DATA_FILE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DATA_SHA256:
        raise ValueError("Series 60 source digest mismatch")
    records = [line for line in raw.decode("ascii").splitlines() if line and not line.startswith("#")]
    reader = csv.DictReader(records)
    heights = [0.0, 0.075, 0.25, 0.50, 0.75, 1.00, 1.25, 1.50]
    field_names = ["wl_tan", "wl_0.075", "wl_0.25", "wl_0.50", "wl_0.75", "wl_1.00", "wl_1.25", "wl_1.50"]
    half_beam_scales = None
    offsets = []
    for record in reader:
        if record["station_todd"] == "max_half_beam":
            half_beam_scales = tuple(float(record[field]) for field in field_names)
        else:
            offsets.append((float(record["station_todd"]), tuple(float(record[field]) for field in field_names)))
    if half_beam_scales is None:
        raise ValueError("Series 60 source has no waterline beam scales")
    return raw, heights, half_beam_scales, offsets


def _half_breadth(ratios, limits, values, ratio, moulded_beam):
    scaled = [offset * limit * moulded_beam * 0.5 for offset, limit in zip(values, limits)]
    for index in range(1, len(ratios)):
        if ratio <= ratios[index]:
            fraction = (ratio - ratios[index - 1]) / (ratios[index] - ratios[index - 1])
            return scaled[index - 1] + fraction * (scaled[index] - scaled[index - 1])
    return scaled[-1]


def _integrate_section(ratios, limits, offsets, draft, design_draft, beam):
    heights = [0.0]
    heights.extend(
        ratio * design_draft
        for ratio in ratios[1:]
        if ratio * design_draft < draft - 1e-10
    )
    heights.append(draft)
    widths = [
        _half_breadth(ratios, limits, offsets, height / design_draft, beam)
        for height in heights
    ]
    area = 0.0
    first_moment = 0.0
    z0 = 0.0
    b0 = widths[0]
    for z1, b1 in zip(heights[1:], widths[1:]):
        half_interval = 0.5 * (z1 - z0)
        center = 0.5 * (z1 + z0)
        for abscissa in (-GAUSS_ABSCISSA, GAUSS_ABSCISSA):
            z = center + half_interval * abscissa
            b = b0 + (b1 - b0) * (z - z0) / (z1 - z0)
            area += half_interval * 2.0 * b
            first_moment += half_interval * 2.0 * z * b
        z0, b0 = z1, b1
    return area, first_moment, widths[-1]


def _gauss_integral(points, value_function):
    total = 0.0
    for left, right in zip(points, points[1:]):
        middle = 0.5 * (left[0] + right[0])
        half = 0.5 * (right[0] - left[0])
        for abscissa in (-GAUSS_ABSCISSA, GAUSS_ABSCISSA):
            fraction = 0.5 * (1.0 + abscissa)
            position = left[0] + fraction * (right[0] - left[0])
            value = value_function(left, right, fraction, position)
            total += half * value
    return total


def _at_draft(request, draft):
    _, levels, limits, offsets = _source_table()
    length = request["length_between_perpendiculars_m"]
    beam = request["moulded_beam_m"]
    design_draft = request["design_draft_m"]
    density = request["water_density_kg_m3"]
    stations = []
    for station_number, station_offsets in offsets:
        x_ap = (20.0 - station_number) / 20.0 * length
        area, moment_z, half_waterline = _integrate_section(
            levels, limits, station_offsets, draft, design_draft, beam
        )
        stations.append((x_ap, area, moment_z, half_waterline))
    stations.sort(key=lambda point: point[0])

    volume = _gauss_integral(
        stations,
        lambda left, right, fraction, x: left[1] + fraction * (right[1] - left[1]),
    )
    vertical_moment = _gauss_integral(
        stations,
        lambda left, right, fraction, x: left[2] + fraction * (right[2] - left[2]),
    )
    lcb_moment = _gauss_integral(
        stations,
        lambda left, right, fraction, x: x * (left[1] + fraction * (right[1] - left[1])),
    )
    waterplane_area = _gauss_integral(
        stations,
        lambda left, right, fraction, x: 2.0 * (left[3] + fraction * (right[3] - left[3])),
    )
    lcf_moment = _gauss_integral(
        stations,
        lambda left, right, fraction, x: 2.0 * x * (left[3] + fraction * (right[3] - left[3])),
    )
    lcf = lcf_moment / waterplane_area
    i_transverse = _gauss_integral(
        stations,
        lambda left, right, fraction, x: 2.0 / 3.0 * (
            left[3] + fraction * (right[3] - left[3])
        ) ** 3,
    )
    i_longitudinal = _gauss_integral(
        stations,
        lambda left, right, fraction, x: 2.0
        * (left[3] + fraction * (right[3] - left[3]))
        * (x - lcf) ** 2,
    )
    kb = vertical_moment / volume
    bmt = i_transverse / volume
    bml = i_longitudinal / volume
    return {
        "draft_m": draft,
        "displacement_volume_m3": volume,
        "displacement_mass_kg": density * volume,
        "block_coefficient": volume / (length * beam * draft),
        "waterplane_area_m2": waterplane_area,
        "longitudinal_center_of_buoyancy_from_ap_m": lcb_moment / volume,
        "longitudinal_center_of_flotation_from_ap_m": lcf,
        "center_of_buoyancy_above_baseline_m": kb,
        "transverse_metacentric_radius_m": bmt,
        "longitudinal_metacentric_radius_m": bml,
        "transverse_metacenter_above_baseline_m": kb + bmt,
        "longitudinal_metacenter_above_baseline_m": kb + bml,
        "transverse_GM_m": kb + bmt - request["KG_m"],
        "longitudinal_GM_m": kb + bml - request["KG_m"],
        "tonnes_per_centimeter_immersion": density * waterplane_area / 100000.0,
        "moment_to_change_trim_1cm_tonne_m": density * i_longitudinal / (100000.0 * length),
        "stations_integrated": len(stations),
    }


def _solve(request):
    target = request["displacement_mass_kg"]
    upper = 1.5 * request["design_draft_m"]
    low = 1e-8
    high = upper
    for _ in range(65):
        middle = 0.5 * (low + high)
        if _at_draft(request, middle)["displacement_mass_kg"] < target:
            low = middle
        else:
            high = middle
    draft = 0.5 * (low + high)
    solved = _at_draft(request, draft)
    solved["target_displacement_mass_kg"] = target
    solved["mass_balance_residual_kg"] = solved["displacement_mass_kg"] - target
    return solved


def check(outputs, parameters):
    try:
        request = parameters["inputs"]["request"]
        expected = parameters["reference"]
        result = outputs["result"]
        if "request" in outputs and outputs["request"] != request:
            return False
        calculated = _solve(request)
        atol = float(parameters.get("atol", 2e-7))
        rtol = float(parameters.get("rtol", 2e-8))
        for key, reference in calculated.items():
            if key not in expected or key not in result:
                return False
            if isinstance(reference, int):
                if expected[key] != reference or result[key] != reference:
                    return False
            else:
                tolerance = atol + rtol * abs(reference)
                if abs(float(expected[key]) - reference) > tolerance:
                    return False
                if abs(float(result[key]) - reference) > tolerance:
                    return False
        return result.get("offsets_sha256") == DATA_SHA256
    except (KeyError, TypeError, ValueError, OSError, OverflowError, ZeroDivisionError):
        return False
