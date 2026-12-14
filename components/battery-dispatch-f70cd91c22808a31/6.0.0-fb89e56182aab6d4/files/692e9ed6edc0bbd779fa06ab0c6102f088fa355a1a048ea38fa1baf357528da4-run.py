"""Linear-program battery scheduling for a single grid connection point."""

from __future__ import annotations

import math
from typing import Any

from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix


def _finite_number(value: Any, name: str, *, minimum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a finite number")
    number = float(value)
    if not math.isfinite(number) or (minimum is not None and number < minimum):
        raise ValueError(f"{name} is outside its valid range")
    return number


def _series(request: dict[str, Any], name: str, length: int) -> list[float]:
    values = request.get(name)
    if not isinstance(values, list) or len(values) != length:
        raise ValueError(f"{name} must be a list with {length} entries")
    return [
        _finite_number(value, f"{name}[{index}]") for index, value in enumerate(values)
    ]


def _validate(
    request: Any,
) -> tuple[dict[str, Any], dict[str, float], dict[str, list[float]], float]:
    if not isinstance(request, dict):
        raise TypeError("request must be an object")
    battery = request.get("battery")
    if not isinstance(battery, dict):
        raise TypeError("battery must be an object")
    duration = _finite_number(
        request.get("interval_hours"), "interval_hours", minimum=1e-12
    )
    fields = (
        "capacity_kwh",
        "initial_soc_kwh",
        "minimum_soc_kwh",
        "maximum_soc_kwh",
        "terminal_soc_kwh",
        "charge_limit_kw",
        "discharge_limit_kw",
        "charge_efficiency",
        "discharge_efficiency",
    )
    values = {
        field: _finite_number(battery.get(field), f"battery.{field}", minimum=0)
        for field in fields
    }
    if values["capacity_kwh"] <= 0:
        raise ValueError("battery.capacity_kwh must be positive")
    if not (
        0 < values["charge_efficiency"] <= 1 and 0 < values["discharge_efficiency"] <= 1
    ):
        raise ValueError("battery efficiencies must be in (0, 1]")
    if not (
        values["minimum_soc_kwh"]
        <= values["initial_soc_kwh"]
        <= values["maximum_soc_kwh"]
        <= values["capacity_kwh"]
    ):
        raise ValueError("initial and SOC limits must lie within battery capacity")
    if not (
        values["minimum_soc_kwh"]
        <= values["terminal_soc_kwh"]
        <= values["maximum_soc_kwh"]
    ):
        raise ValueError("terminal SOC must lie within SOC limits")
    if values["charge_limit_kw"] <= 0 or values["discharge_limit_kw"] <= 0:
        raise ValueError("charge and discharge limits must be positive")

    load = request.get("load_kw")
    if not isinstance(load, list) or not load:
        raise ValueError("load_kw must be a non-empty list")
    horizon = len(load)
    series = {
        "load_kw": _series(request, "load_kw", horizon),
        "generation_kw": _series(request, "generation_kw", horizon),
        "buy_price_per_kwh": _series(request, "buy_price_per_kwh", horizon),
        "sell_price_per_kwh": _series(request, "sell_price_per_kwh", horizon),
    }
    if any(value < 0 for value in series["load_kw"] + series["generation_kw"]):
        raise ValueError("load and generation must be non-negative")
    for index, (buy, sell) in enumerate(
        zip(series["buy_price_per_kwh"], series["sell_price_per_kwh"])
    ):
        if buy < sell:
            raise ValueError(f"prices at interval {index} must satisfy buy >= sell")
    return battery, values, series, duration


def run(inputs: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:
    """Minimize grid purchase cost less export revenue over an hourly horizon."""
    del parameters
    if not isinstance(inputs, dict) or set(inputs) != {"request"}:
        raise ValueError("inputs must contain only the request object")
    request = inputs["request"]
    battery, limits, series, duration = _validate(request)
    del battery
    count = len(series["load_kw"])

    # Variable blocks are charge, discharge, SOC, import, export, and charge mode.
    charge_start = 0
    discharge_start = count
    soc_start = 2 * count
    import_start = 3 * count + 1
    export_start = 4 * count + 1
    mode_start = 5 * count + 1
    variable_count = 6 * count + 1
    objective = [0.0] * variable_count
    for index in range(count):
        objective[import_start + index] = series["buy_price_per_kwh"][index] * duration
        objective[export_start + index] = (
            -series["sell_price_per_kwh"][index] * duration
        )

    equality_rows: list[int] = []
    equality_columns: list[int] = []
    equality_data: list[float] = []
    equality_values: list[float] = []
    inequality_rows: list[int] = []
    inequality_columns: list[int] = []
    inequality_data: list[float] = []
    inequality_limits: list[float] = []
    for index in range(count):
        power_row = 2 * index
        equality_rows.extend([power_row] * 4)
        equality_columns.extend(
            [
                charge_start + index,
                discharge_start + index,
                import_start + index,
                export_start + index,
            ]
        )
        equality_data.extend([1.0, -1.0, -1.0, 1.0])
        equality_values.append(
            series["generation_kw"][index] - series["load_kw"][index]
        )

        state_row = power_row + 1
        equality_rows.extend([state_row] * 4)
        equality_columns.extend(
            [
                soc_start + index,
                soc_start + index + 1,
                charge_start + index,
                discharge_start + index,
            ]
        )
        equality_data.extend(
            [
                -1.0,
                1.0,
                -limits["charge_efficiency"] * duration,
                duration / limits["discharge_efficiency"],
            ]
        )
        equality_values.append(0.0)

        charge_mode_row = 2 * index
        inequality_rows.extend([charge_mode_row, charge_mode_row])
        inequality_columns.extend([charge_start + index, mode_start + index])
        inequality_data.extend([1.0, -limits["charge_limit_kw"]])
        inequality_limits.append(0.0)

        discharge_mode_row = charge_mode_row + 1
        inequality_rows.extend([discharge_mode_row, discharge_mode_row])
        inequality_columns.extend([discharge_start + index, mode_start + index])
        inequality_data.extend([1.0, limits["discharge_limit_kw"]])
        inequality_limits.append(limits["discharge_limit_kw"])

    equality_matrix = coo_matrix(
        (equality_data, (equality_rows, equality_columns)),
        shape=(2 * count, variable_count),
    ).tocsr()
    inequality_matrix = coo_matrix(
        (inequality_data, (inequality_rows, inequality_columns)),
        shape=(2 * count, variable_count),
    ).tocsr()
    lower_bounds = [0.0] * variable_count
    upper_bounds: list[float] = [math.inf] * variable_count
    for index in range(count):
        upper_bounds[charge_start + index] = limits["charge_limit_kw"]
        upper_bounds[discharge_start + index] = limits["discharge_limit_kw"]
        lower_bounds[soc_start + index] = limits["minimum_soc_kwh"]
        upper_bounds[soc_start + index] = limits["maximum_soc_kwh"]
        upper_bounds[mode_start + index] = 1.0
    lower_bounds[soc_start + count] = limits["terminal_soc_kwh"]
    upper_bounds[soc_start + count] = limits["terminal_soc_kwh"]
    # Initial state is fixed independently of the optimizer.
    lower_bounds[soc_start] = limits["initial_soc_kwh"]
    upper_bounds[soc_start] = limits["initial_soc_kwh"]
    integrality = [0] * variable_count
    for index in range(count):
        integrality[mode_start + index] = 1

    solution = milp(
        c=objective,
        integrality=integrality,
        bounds=Bounds(lower_bounds, upper_bounds),
        constraints=[
            LinearConstraint(equality_matrix, equality_values, equality_values),
            LinearConstraint(inequality_matrix, -math.inf, inequality_limits),
        ],
        options={"presolve": True},
    )
    if not solution.success:
        raise ValueError(f"battery schedule is infeasible: {solution.message}")

    vector = solution.x
    charge = [float(vector[charge_start + index]) for index in range(count)]
    discharge = [float(vector[discharge_start + index]) for index in range(count)]
    soc = [float(vector[soc_start + index]) for index in range(count + 1)]
    grid_import = [float(vector[import_start + index]) for index in range(count)]
    grid_export = [float(vector[export_start + index]) for index in range(count)]
    net_battery = [discharge[index] - charge[index] for index in range(count)]
    net_grid = [grid_import[index] - grid_export[index] for index in range(count)]
    cost = sum(
        (
            grid_import[index] * series["buy_price_per_kwh"][index]
            - grid_export[index] * series["sell_price_per_kwh"][index]
        )
        * duration
        for index in range(count)
    )
    result = {
        "interval_hours": duration,
        "charge_kw": charge,
        "discharge_kw": discharge,
        "battery_p_kw": net_battery,
        "soc_kwh": soc,
        "grid_import_kw": grid_import,
        "grid_export_kw": grid_export,
        "grid_p_kw": net_grid,
        "net_cost": float(cost),
    }
    return {"result": result}
