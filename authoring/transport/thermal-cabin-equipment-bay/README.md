# Single-node heat balance for an aircraft cabin or spacecraft equipment bay

## Inputs and execution

Call `run(inputs, parameters)` with `{"request": {...}}`. Select `civil_aircraft_cabin` or `spacecraft_equipment_bay`. Supply the heat capacity in J/K, the initial absolute temperature in K and one or more time steps.

Each step can specify internal heat generation in W, absorbed solar power in W, thermal conductance to the surroundings in W/K, ambient boundary temperature in K, supply air mass flow in kg/s, supply air temperature in K, emissivity, radiating area in m² and effective radiative environment temperature in K. Air specific heat is configurable and defaults to 1005 J/(kg·K).

The implicit midpoint method determines the unknown temperature. At each step the component uses bisection to find the root of the monotone heat balance equation. It reports the integral of each heat flow in J per step, the node temperature history and the energy balance residual.

NASA spacecraft thermal control material provides the basis for including conduction, radiation, internal heat loads and environmental boundaries. The aircraft case represents sensible heat from ventilation using mass flow and supply air temperature. FAA 14 CFR 25.831 also addresses ventilation rates, air quality, failure conditions and occupant comfort. This component calculates only heat transfer and node temperature. It cannot establish airworthiness or compliance with passenger comfort requirements.

## Verification scope

`component.json` covers a cabin heating and cooling sequence driven by ventilation and a spacecraft equipment bay losing heat by radiation. The case values come from independent solutions of the lumped heat balance. They include no measured cabin temperatures or thermal vacuum test data. `oracle.py` recomputes the references with an independent Newton root solver. `check.py` uses the inputs and outputs directly to verify heat balance at each step, temperature continuity and cumulative time without calling the runtime implementation.

The single-node model assumes that heat loads and boundary conditions remain constant within each step, the node temperature is uniform and radiation follows gray-body exchange with the surroundings. It excludes multiple structural nodes, thermal contact resistance networks, fluid flow fields, phase changes, controller dynamics and spatial view-factor networks. Replace the example inputs with actual geometry, material properties, airflow and heat loads before use.

## Sources, licenses and environment

- The *Thermal Control* material from NASA's Small Spacecraft Systems Virtual Institute provides background on spacecraft thermal control. The component uses no copied NASA code or downloaded data assets.
- NIST CODATA 2022 lists the Stefan–Boltzmann constant as `5.670374419…×10⁻⁸ W/(m²·K⁴)`. The component uses the precision shown.
- The US Government Publishing Office's 2026 *Code of Federal Regulations*, 14 CFR §25.831, provides background on ventilation requirements for civil transport aircraft cabins. This reference defines the scope of the example. The component performs no regulatory compliance checks.
- The authors' code uses the MIT License and runs with the Python 3.10+ standard library. It needs no external binaries, `resources/` assets or third-party Python distributions.
