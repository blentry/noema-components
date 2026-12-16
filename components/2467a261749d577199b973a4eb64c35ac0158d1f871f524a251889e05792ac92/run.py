"""Integrate measured AC injections and report the operating window."""

import math


def run(inputs, parameters):
    request = inputs["request"]
    dispatch = inputs["dispatch"]
    inverter = inputs["inverter"]
    network = inputs["network"]
    feeder = inputs["feeder"]
    cell = request["battery"]
    controller = request["controller"]
    thermal = request["thermal"]
    steps = len(feeder["clock_s"]) - 1
    period = controller["sample_period_s"]
    hours = period / 3600
    if (
        dispatch["interval_hours"] != hours
        or feeder["clock_s"] != [i * period for i in range(steps + 1)]
        or feeder["clock_s"] != inputs["dispatch_prices"]["clock_s"]
        or len(network["snapshots"]) != steps
        or len(inverter["battery_p_kw"]) != steps
        or len(request["faults"]) != steps
    ):
        raise ValueError("inconsistent clocks or horizon")

    resistance = thermal["resistance_k_per_kw"]
    tau = thermal["capacity_kwh_per_k"] * resistance
    gain = -math.expm1(-hours / tau)
    ambient = thermal["ambient_c"]
    temperatures = [thermal["initial_c"]]
    energy = [cell["initial_soc_kwh"]]
    losses = []
    control = []
    trip = "none"
    buses = feeder["network"]["buses"]
    limits = {
        "soc": True,
        "temperature": temperatures[0] < thermal["max_c"],
        "voltage": True,
        "line_loading": True,
        "controller": True,
    }
    window = []

    for tick, snapshot in enumerate(network["snapshots"]):
        if snapshot["snapshot"] != tick:
            raise ValueError("out-of-order AC snapshot")
        fault = request["faults"][tick]
        if trip == "none":
            trip = "overtemperature" if temperatures[-1] >= thermal["max_c"] else fault
        source = tick - controller["delay_steps"]
        control.append(
            {
                "source_step": source if source >= 0 and trip == "none" else None,
                "fault": fault,
                "trip": trip,
            }
        )

        # Use delivered AC power, including interlocks and curtailment.
        power = snapshot["storage_p_mw"] * 1000
        stored_kw = (
            -power * cell["charge_efficiency"]
            if power < 0
            else -power / cell["discharge_efficiency"]
        )
        energy.append(energy[-1] + stored_kw * hours)
        losses.append(-power - stored_kw)
        air = ambient[tick] if isinstance(ambient, list) else ambient
        target = air + resistance * losses[-1]
        temperatures.append(temperatures[-1] + gain * (target - temperatures[-1]))

        checks = {
            "soc": cell["minimum_soc_kwh"] - 1e-8
            <= energy[-1]
            <= cell["maximum_soc_kwh"] + 1e-8,
            "temperature": max(temperatures[-2:]) < thermal["max_c"],
            "voltage": all(
                bus.get("min_vm_pu", 0)
                <= snapshot["bus_vm_pu"][bus["id"]]
                <= bus.get("max_vm_pu", 2)
                for bus in buses
            ),
            "line_loading": all(
                value <= 100 for value in snapshot["line_loading_percent"].values()
            ),
            "controller": trip == "none",
        }
        for name, passed in checks.items():
            limits[name] = limits[name] and passed
        window.append(all(checks.values()))

    limits["terminal_soc"] = math.isclose(
        energy[-1], cell["terminal_soc_kwh"], abs_tol=1e-8, rel_tol=0
    )
    clock = [tick * period for tick in range(steps + 1)]
    status = "pass" if all(limits.values()) else "rejected"
    return {
        "result": {
            "exchange": {
                "mode": "controlled",
                "status": status,
                "storage_bus": feeder["storage_bus"],
                "network": feeder["network"],
                "clock_s": clock,
                "grid_p_mw": [row["grid_p_mw"] for row in network["snapshots"]],
            },
            "tariff": inputs["dispatch_prices"],
            "dispatch": dispatch,
            "inverter": inverter,
            "network": network,
            "clock_s": clock,
            "controller": control,
            "soc_kwh": energy,
            "loss_kw": losses,
            "temperature_c": temperatures,
            "operating_window": window,
            "limits": limits,
            "status": status,
        }
    }
