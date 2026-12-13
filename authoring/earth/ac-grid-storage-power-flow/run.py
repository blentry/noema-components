"""Run AC power-flow snapshots with a battery schedule on a pandapower grid."""

from __future__ import annotations

import math
from typing import Any

import pandapower as pp


def _number(value: Any, name: str) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(float(value))
    ):
        raise ValueError(f"{name} must be a finite number")
    return float(value)


def _profile(value: Any, count: int, name: str) -> list[float]:
    values = value if isinstance(value, list) else [value] * count
    if len(values) != count:
        raise ValueError(f"{name} must be scalar or have {count} entries")
    return [_number(item, f"{name}[{index}]") for index, item in enumerate(values)]


def _network(
    request: dict[str, Any],
) -> tuple[Any, dict[str, int], list[Any], Any, int, dict[str, int]]:
    definition = request.get("network")
    schedule = request.get("storage_schedule")
    if not isinstance(definition, dict) or not isinstance(schedule, dict):
        raise TypeError("network and storage_schedule must be objects")
    storage_p = schedule.get("battery_p_kw")
    if not isinstance(storage_p, list) or not storage_p:
        raise ValueError("storage_schedule.battery_p_kw must be a non-empty list")
    count = len(storage_p)
    storage_p = [
        _number(value, f"battery_p_kw[{i}]") for i, value in enumerate(storage_p)
    ]
    storage_q = _profile(schedule.get("battery_q_kvar", 0.0), count, "battery_q_kvar")
    network_limit = _number(definition.get("sn_mva", 1.0), "network.sn_mva")
    if network_limit <= 0:
        raise ValueError("network.sn_mva must be positive")
    buses = definition.get("buses")
    lines = definition.get("lines", [])
    loads = definition.get("loads", [])
    if (
        not isinstance(buses, list)
        or not buses
        or not isinstance(lines, list)
        or not isinstance(loads, list)
    ):
        raise ValueError("buses must be non-empty and lines/loads must be lists")
    bus_ids = [bus.get("id") for bus in buses if isinstance(bus, dict)]
    if len(bus_ids) != len(buses) or len(set(bus_ids)) != len(bus_ids):
        raise ValueError("each bus must be an object with a unique id")
    if any(not isinstance(identifier, str) or not identifier for identifier in bus_ids):
        raise ValueError("bus ids must be non-empty strings")
    slack_buses = [bus for bus in buses if bus.get("slack") is True]
    if len(slack_buses) != 1:
        raise ValueError("exactly one bus must declare slack=true")

    net = pp.create_empty_network(sn_mva=network_limit)
    index_by_id: dict[str, int] = {}
    for bus in buses:
        identifier = bus["id"]
        index_by_id[identifier] = pp.create_bus(
            net,
            vn_kv=_number(bus.get("vn_kv"), f"bus {identifier}.vn_kv"),
            name=identifier,
            min_vm_pu=_number(bus.get("min_vm_pu", 0.0), f"bus {identifier}.min_vm_pu"),
            max_vm_pu=_number(bus.get("max_vm_pu", 2.0), f"bus {identifier}.max_vm_pu"),
        )
    slack = slack_buses[0]
    pp.create_ext_grid(
        net,
        index_by_id[slack["id"]],
        vm_pu=_number(slack.get("vm_pu", 1.0), "slack.vm_pu"),
        va_degree=_number(slack.get("va_degree", 0.0), "slack.va_degree"),
    )

    line_index: dict[str, int] = {}
    for line in lines:
        if not isinstance(line, dict):
            raise TypeError("each line must be an object")
        line_id = line.get("id")
        if not isinstance(line_id, str) or not line_id or line_id in line_index:
            raise ValueError("line ids must be unique non-empty strings")
        try:
            from_bus = index_by_id[line["from_bus"]]
            to_bus = index_by_id[line["to_bus"]]
        except KeyError as error:
            raise ValueError(f"line {line_id} references an unknown bus") from error
        line_index[line_id] = pp.create_line_from_parameters(
            net,
            from_bus=from_bus,
            to_bus=to_bus,
            length_km=_number(line.get("length_km"), f"line {line_id}.length_km"),
            r_ohm_per_km=_number(
                line.get("r_ohm_per_km"), f"line {line_id}.r_ohm_per_km"
            ),
            x_ohm_per_km=_number(
                line.get("x_ohm_per_km"), f"line {line_id}.x_ohm_per_km"
            ),
            c_nf_per_km=_number(
                line.get("c_nf_per_km", 0.0), f"line {line_id}.c_nf_per_km"
            ),
            max_i_ka=_number(line.get("max_i_ka", 1.0), f"line {line_id}.max_i_ka"),
            g_us_per_km=_number(
                line.get("g_us_per_km", 0.0), f"line {line_id}.g_us_per_km"
            ),
            name=line_id,
        )
    load_indices: list[tuple[int, list[float], list[float]]] = []
    for index, load in enumerate(loads):
        if not isinstance(load, dict) or load.get("bus") not in index_by_id:
            raise ValueError(f"load {index} must reference an existing bus")
        p = _profile(load.get("p_mw"), count, f"load {index}.p_mw")
        q = _profile(load.get("q_mvar", 0.0), count, f"load {index}.q_mvar")
        load_index = pp.create_load(
            net,
            index_by_id[load["bus"]],
            p_mw=p[0],
            q_mvar=q[0],
            name=str(load.get("id", index)),
        )
        load_indices.append((load_index, p, q))
    storage_bus = request.get("storage_bus")
    if storage_bus not in index_by_id:
        raise ValueError("storage_bus must reference an existing bus")
    storage_index = pp.create_sgen(
        net, index_by_id[storage_bus], p_mw=0.0, q_mvar=0.0, name="battery"
    )
    return (
        net,
        index_by_id,
        load_indices,
        (storage_index, storage_p, storage_q),
        count,
        line_index,
    )


def run(inputs: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:
    del parameters
    if (
        not isinstance(inputs, dict)
        or set(inputs) != {"request"}
        or not isinstance(inputs["request"], dict)
    ):
        raise ValueError("inputs must contain only the request object")
    request = inputs["request"]
    net, bus_indices, loads, storage, count, line_indices = _network(request)
    bus_ids = list(bus_indices)
    storage_index, storage_profile_kw, storage_profile_kvar = storage
    time_results: list[dict[str, Any]] = []
    for time_index in range(count):
        for load_index, p_profile, q_profile in loads:
            net.load.at[load_index, "p_mw"] = p_profile[time_index]
            net.load.at[load_index, "q_mvar"] = q_profile[time_index]
        # pandapower sgen uses positive generation. battery_p_kw uses positive discharge.
        net.sgen.at[storage_index, "p_mw"] = storage_profile_kw[time_index] / 1000.0
        net.sgen.at[storage_index, "q_mvar"] = storage_profile_kvar[time_index] / 1000.0
        try:
            pp.runpp(
                net,
                algorithm="nr",
                calculate_voltage_angles=True,
                init="flat",
                # Resolve milliwatt-scale feeder losses before billing small loads.
                tolerance_mva=1e-10,
                enforce_q_lims=False,
                numba=False,
            )
        except Exception as error:
            raise ValueError(
                f"AC power flow failed at snapshot {time_index}: {error}"
            ) from error
        if not net.converged:
            raise ValueError(f"AC power flow did not converge at snapshot {time_index}")
        bus_vm = {
            identifier: float(net.res_bus.at[bus_indices[identifier], "vm_pu"])
            for identifier in bus_ids
        }
        line_loading = {
            identifier: float(net.res_line.at[index, "loading_percent"])
            for identifier, index in line_indices.items()
        }
        ext_p = float(net.res_ext_grid["p_mw"].sum())
        ext_q = float(net.res_ext_grid["q_mvar"].sum())
        losses = float(net.res_line["pl_mw"].sum())
        reactive_losses = float(net.res_line["ql_mvar"].sum())
        time_results.append(
            {
                "snapshot": time_index,
                "bus_vm_pu": bus_vm,
                "line_loading_percent": line_loading,
                "grid_p_mw": ext_p,
                "grid_q_mvar": ext_q,
                "storage_p_mw": storage_profile_kw[time_index] / 1000.0,
                "storage_q_mvar": storage_profile_kvar[time_index] / 1000.0,
                "line_losses_mw": losses,
                "line_reactive_losses_mvar": reactive_losses,
            }
        )
    return {"result": {"snapshots": time_results}}
