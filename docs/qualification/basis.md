# Qualification Basis

The library contains 81 entries and 154 declared cases. The domain tables describe 69 components with 138 cases. Eight [study definitions](../../authoring/studies/) declare compositions and have no separate cases. Four ordinary methods add 16 cases, described below. Qualification depends on recorded results for each exact revision and environment.

## Read a Case

1. Select the exact `id` and `revision` from a `discover` page. Use `inspect(component=ref, libraries=[...])` to read the full selected definition, typed IR and assets. Review its `scope`, typed ports, explicit `process`, `claims` and declared `cases`.
2. Inspect the case inputs, additional materials, reference, tolerances and basis. Identify which process behavior the case is intended to exercise.
3. Read the actual computation and checker code, including separately supplied modules and resource files. Check which data are visible to the subject computation and which belong only to the independent reference.
4. Pass `{id, revision}` as `arguments.component` to `operate` with `operation="qualify"`. Call `inspect` with each returned `run` ID to review events, artifacts and qualification observations.
5. Separate the scenario's scientific answer from the case result. A correct rejection, counterexample or explicitly unknown answer can be the expected outcome of a passing qualification case.

An exit code, package digest or publication record establishes only the corresponding operational or identity fact. Scientific support comes from the actual checks and references in their stated scope.

Some domain reports use fields such as `assessment.integration`, `status` or `decision`, with values including `rejected`, `review` and `waiting`. The tables below quote those domain output values. They are separate from the Noema run's `status`, claim `verdict` and `acceptance`. A case checker can correctly reproduce a domain rejection while the qualification case passes.

## Domain Obligations

| Work | Evidence to inspect |
| --- | --- |
| Force balance and drive cycles | Mass assumptions, direction, time integration, units and accessory loads. |
| Storage and grid operation | Shared feeder identity, dispatch conditions, metering point, limits, losses and settlement prices. |
| Water allocation | Conservation across the horizon, shared inventory, committed actions, feasible alternatives and price quantifiers. |
| Finite linear optimization | Model identity, candidate feasibility, objective calculation, bounds and integrality. Feasibility alone leaves optimality open. |
| Building controls | Actual policy source, weather, clock, power and occupied-period comfort integration. |
| Motion control | Plant identity, sampling interval, state mapping, load-side response and independent trajectory checks. |
| Calibration and instruments | Sensor identity, acquisition protocol, model range, observation window and separate reference data. |
| Signals and health data | Source records, acquisition metadata, filtering assumptions and signal-specific references. |
| Numerical fields | Mesh, boundary conditions, convergence, tool versions and the stated reference comparison. |
| GIS and data conversion | Coordinate system, axis order, source accuracy, units and output artifacts. |
| Digital implementation | Exact toolchain, source and configuration, implementation checks and declared deliverables. |
| Requirements and software | Traceable input requirements, generated outputs and independently evaluated acceptance criteria. |

The [source register](../research/process-component-review/sources.md) and domain source directories identify the underlying models, standards and tools. Preserve their attribution and licenses.

## Scope and Independence

Inspect each claim's relation, scope, named arguments, checks and premises. Preserve conditions on measurements and assumptions. A simulated observation remains simulated. Equal results do not establish independent calculations or independent experiments.

An independent comparison identifies its subject, reference computation, common raw inputs, separate results and scientific basis. Some oracles rederive expected values and deliberately perturb a reference to test sensitivity. Retain that calculation and its actual inputs when qualifying the component.

## Composition and Revision

A composed study declares its selected components and input connections. Its evidence must identify the actual calls and sources used. Changes to inputs, code, contracts or environment can invalidate reusable work. Changing a downstream criterion alone can preserve an unchanged pure upstream computation.

Check publication, fixed-case qualification, composed behavior, delivered-program replay and import verification as distinct results. Apply their conclusions only to the cases and environments actually recorded.

[Runtime setup](offline.md) · [Core evidence contract](https://github.com/blentry/noema/blob/main/docs/architecture/evidence-and-assessment.md)

## Ordinary Methods

These methods and their vocabulary materials are authored as ordinary library components. Select their exact revisions and inspect their declared inputs, sources, conditions and checks.

| Component | Cases | Scope and limits |
| --- | --- | --- |
| [integer-affine](../../authoring/methods/integer-affine/component.json) | `closed-image-and-witness`, `wrong-actual`, `image-outside-claim` | Exact rational bounds and an integer witness for one supported affine Python source. Deployment identity remains a separate premise. |
| [finite-population](../../authoring/methods/finite-population/component.json) | `impossible-null-tail`, `insufficient-sample`, `inclusive-alpha-boundary` | Exact finite-population upper-tail inference under the declared sampling design. The calculation preserves its sampling premises. |
| [measurement-guard-band](../../authoring/methods/measurement-guard-band/component.json) | `inclusive-boundary`, `uncertainty-overlap`, `whole-interval-outside` | Exact uncertainty bounds for matching subject, units and coordinates. Calibration, acquisition and independence need their own applicable support. |
| [owl2dl-inference](../../authoring/semantics/owl2dl-inference/component.json) | `class-membership-through-import`, `existential-subsumption`, `open-world`, `consistent-terms`, `disjoint-memberships`, `missing-version-import`, `unsupported-property-punning` | One explicit root ontology and supplied import closure. Check the OWL 2 DL profile and retain open-world unknowns and unsupported-input limits. |

## Interpret numerical comparisons

The tables give absolute and relative tolerances as `a/r`. The absolute tolerance uses the field's unit. The relative tolerance is dimensionless. Unless specified otherwise, comparisons use Python's `math.isclose`. The absolute difference must be at most `max(a, r × max(abs(actual), abs(reference)))`. The four applications in the [transport table](#09-transport) use the additive bound `a + r × abs(independent reference)`. Each comparator defines the quantities to which it applies. An exact match means the listed discrete values, fields, digests or structures compare equal under the code. Byte-for-byte identity of the entire output requires a separate check.

**All tolerances below are project criteria.** Some public sources provide values, measurements, device ranges or formulas. Others supply only inputs and tools. The error bands chosen here carry no claim of approval by a publisher, industry body or regulator. Runtime checks have separate limits on residuals, timing and physical quantities. Reference tolerances cannot replace those limits.

In the tables, *default* means the comparator supplies an omitted value. *Fixed in code* means the comparator sets the value directly.

The evidence supports three kinds of checks.

- Published references allow direct comparisons of selected quantities, such as the T3 point temperature, the rounded PGLib objective or the binary results in the EPANET repository. The precision of the published values limits the conclusions.
- Analytical derivations, hand calculations or another implementation can check an algorithm. Shared assumptions, source data or underlying libraries can introduce common errors.
- A separate run of the same engine can check reproducibility. Field accuracy, compliance and performance under other conditions still require independent observations, the applicable acceptance criteria and additional cases.

## 01 General engineering systems

| Component and cases | Inputs, deliverables and criteria | Sources and limits |
|---|---|---|
| [requirements-trace](../../authoring/core/requirements-trace/) (2 cases)<br>`complete-two-requirements`<br>`incomplete-requirement-is-preserved-as-gap` | Build a verification matrix with one row per requirement. Row IDs must be unique. Preserve the original text and flag missing acceptance criteria, methods or evidence types. Match the entire table and the counts of complete rows and rows awaiting clarification exactly. | The NASA Systems Engineering Handbook and OMG SysML 2.0 provide the traceability context. The project supplies both reference tables. |
| [engineering-study](../../authoring/core/engineering-study/) (4 cases)<br>`dominance`<br>`trade-off`<br>`temperature-role`<br>`unfinished-brief` | Use the preceding component to build the matrix for a temperature-controlled chamber. Check allocation, interface direction, units, roles, clocks and objects. Filter by inclusive intervals. A design dominates another if it is at least as good on every metric and better on at least one. The expected outcomes are A, a choice between A and B, rejection for a temperature role conflict and review because P is missing. Match status, frontier, conflicts, findings, affected objects and review items exactly. | NASA handbook sections 6.2, 6.3 and 6.8. The project uses hand calculations for power and latency. A sensor change affects the controller and logger. |

Assessing designs outside the finite candidate set and making the final choice require external judgment. The process can request clarification through a typed `ask` step. Check recovery from a handoff separately.

### Bounded linear optimization and proof

| Component and cases | Inputs, deliverables and criteria | Sources and limits |
|---|---|---|
| [finite-linear-solve](../../authoring/earth/finite-linear-solve/) (2 cases)<br>`signed-shadow`<br>`integer-and-relaxation` | The continuous case gives `z = 10/3`, cost `4/3` and row multiplier `-2/3`. The integer case gives `k = 4`, cost `4` and row multiplier `1/4` for the continuous relaxation. Match the analytical references exactly. | The solver reconstructs rationals with denominators at most one million from the SciPy HiGHS floating-point solution. Coefficients must respect the units of the model rows and variables. Failure to deliver a candidate leaves feasibility open. |
| [finite-linear-proof](../../authoring/earth/finite-linear-proof/) (3 cases)<br>`integer-ceiling-closes-gap`<br>`feasible-without-bound`<br>`strict-counterexample` | Check feasibility, cost, the relaxation lower bound, integrality of the objective and optimality separately. A lower bound of `13/4` implies `4` when the objective must be integral. A feasible point of cost `4` alone leaves optimality `unknown`. A feasible counterexample of cost `2` gives `fail` for the original point's optimality. | Derive the lower bound from a weighted sum of linear constraints and variable bounds. Independent rational arithmetic checks the hand calculations exactly without calling a solver. A cheaper witness may itself be suboptimal. |

Both components use the same modeling syntax. The model requires finite lower and upper bounds, linear constraints and an affine minimization objective in a common cost unit. Integer variables alone do not guarantee an integer cost. A relaxation bound alone does not supply a feasible solution. Bind the actual model and candidate to the selected verification component. Inspect each scoped claim separately.

[factory-batch-model](../../authoring/earth/factory-batch-model/) has two cases, `three-hours` and `four-hours`. A synthetic order requires two whole batches. Each in-house batch takes two hours and costs 1. Each outsourced batch costs 2 and consumes no factory hours. Check the integer domains, bounds, labor hours, order equality and costs column by column. Three hours allow at most one in-house batch. Four hours allow two.

These two cases qualify the model construction. The separate factory study runs the solver and proof component. With three hours, the relaxation bound of `5/2` and proof of integer cost give a bound of 3. With four hours, a feasible solution attains the bound of 2. Outsourcing delays, production scheduling over multiple periods and real factory operations remain outside scope.

## 02 Mechatronics and cyber-physical systems

| Component and cases | Model and checks | References and tolerances |
|---|---|---|
| [ctms-dc-motor-speed-loop](../../authoring/mechanics/ctms-dc-motor-speed-loop/) (2 cases)<br>`ctms-canonical-unit-step`<br>`ctms-double-setpoint-linearity` | Integrate the motor and PID states. Compare unit and double-amplitude steps with an independently derived closed-loop transfer function. Check the peak, peak time, rise time, overshoot, 2% settling time, final speed and error. | University of Michigan CTMS Motor Speed modeling and PID tutorials, with sampled calculations by the project. `2e-6/2e-6`. |
| [sampled-motor-delay-fault](../../authoring/mechanics/sampled-motor-delay-fault/) (3 cases)<br>`sampled-no-delay-nominal`<br>`one-sample-command-delay`<br>`actuator-stuck-zero-after-sample-three` | Sample a first-order model every 10 ms. Use an exponential recurrence to check the speed array, command queue and fault sample. Compare no delay, a one-sample delay and an actuator stuck at zero from sample index 3. | CTMS provides the modeling context. The project supplies the first-order recurrence reference. `1e-12/1e-10`. |

The two models have separate checks. Evidence is still needed for parameter identification on hardware, load variation tests and real-time scheduling. The [industrial device integration](#industrial-device) also covers motor and liquid-level feedback.

## 03 Electronic products and PCBs

[dual-pump-pmod-stimulus](../../authoring/electronics/dual-pump-pmod-stimulus/) has one case, `dual-pump-pmod-fabrication-board`. Check the 12-pin mapping on J2 against Table 3 of the iCEstick manual, the PCF and the project's `requirements-v2.json`. KiCad and FreeRouting 2.6.0 generate the board and fabrication package. Require an exact match for the 60 × 38 mm outline, 3 through-hole components, 37 through-hole pads, 1 through via, zero violations and zero unconnected items. Unpack the archive and check the nets, Gerber and drill files, reports, requirements, change records and digests. Assembly, electrical measurements, signal integrity and environmental tests on a physical board remain unverified.

## 04 Digital chips and physical implementation

[dual-pump-asic](../../authoring/electronics/dual-pump-asic/) has one case, `sky130hd-20ns-trip-rearm-and-physical-closure`. The references are OpenROAD, the ORFS SKY130hd platform and its standard cell documentation. The project specifies a 20 ns clock. At 27 time points each, the RTL and post-route logic simulations must match the hand-calculated times, enables and commands for both pumps exactly. Check clearing and re-enabling, the 64 × 64 µm dimensions, pins, GDS bytes and digest. Require zero routing, antenna and selected KLayout rule violations, a matching LVS result, and finite, nonnegative setup and hold slack. Coverage is limited to the fixed platform and rule set. Multiple process corners, full foundry signoff and post-silicon validation remain outside scope.

## 05 Industrial control equipment

[dual-pump-interlock](../../authoring/electronics/dual-pump-interlock/) has one case, `all-256-combinational-input-states`. The iCEstick manual, Yosys, nextpnr and IceStorm document the platform and tools. Icarus exhaustively tests all 256 combinations of the eight input bits. For each manual or automatic request, check the exact commands after applying the permissive signal and masking faults for each pump. Also check iCE40 synthesis, placement and routing, the bitstream and its digest. The [industrial device integration](#industrial-device) tests latching and reset. Evidence is still needed for measured PLC scan times, integration on the board and field safety ratings. The ASIC has a separate clocked design.

### Motion control for three devices

These cases check discrete-time design and closed-loop calculations for the specified linear models, sampling, disturbances and limits. Design uses only the supplied nominal model. The deployed controller updates its state from the reference and drive-side measurements. Scoring uses load-side position. The fixed cases and closed-loop studies have separate scopes. Physical performance requires measurements.

| Component and cases | Reference calculation |
|---|---|
| [motion-linear](../../authoring/motion/motion-linear/)<br>`linear-position` | Newton's second law gives accelerations of 1/2, 4/9 and 4/7 m/s² for the three masses under 1 N. |
| [motion-rotary](../../authoring/motion/motion-rotary/)<br>`rotary-position` | Under 1 N⋅m, the three load inertias give initial angular accelerations of 20, 1000/57 and 1000/43 rad/s². |
| [motion-transmission](../../authoring/motion/motion-transmission/)<br>`two-inertia-position` | At unit twist the shaft transmits 8 N⋅m, with opposite torques at its ends. Divide the load disturbance torque by each load inertia to obtain angular acceleration. |
| [held-linear-transition](../../authoring/motion/held-linear-transition/)<br>`thermal-lag`, `acceleration-and-drift` | With a two-second hold the scalar temperature decays by `exp(-1)` and gains `(1-exp(-1))/2` K per W. For a quarter-second hold with constant drift and acceleration, position increments by `0.25*(velocity+drift)+0.03125*acceleration` and velocity by `0.25*acceleration`. Both analytic cases use absolute tolerance `1e-12`. |
| [motion-design](../../authoring/motion/motion-design/)<br>`scalar-integrator`, `damped-position` | The positive root of the scalar Riccati equation gives feedback and estimator gains of `(sqrt(5)-1)/2`. Check the damped model against `exp(-0.01)` and the integral for a constant force. |
| [motion-verify](../../authoring/motion/motion-verify/)<br>`one-tick-step`, `negative-pulse-recovery` | Test the inclusive limits with a single step exactly at the threshold and a 0.1 m excursion in the final window of a negative step. In the second case, recovery at 0.3 s is too late. |

The [transition](../../authoring/motion/held-linear-transition/USAGE.md) assumes constant coefficients and one held value per named channel over the sample interval. Its independent checker integrates state and input basis vectors using DOP853. Compare each coefficient against the matrix exponential with `2e-11` absolute and `2e-9` relative tolerance. Check the period, channel names, units and conditions separately. The caller remains responsible for the physical model and consistent dimensions.

The fixed `motion-verify` cases use matrix control laws. For a [controller program](../../authoring/motion/motion-verify/USAGE.md), compare drive command and load position at every sample under identical models, sampling and disturbances. Include the rigid-controller counterexamples for the flexible transmission.

## 06 Structures, fluids, heat transfer and multiphysics

| Field, component and case | References and quantities checked | Project criteria |
|---|---|---|
| Structures [elastic-bar-fe-study](../../authoring/mechanics/elastic-bar-fe-study/) (1 case)<br>`uniformly-loaded-steel-bar` | Section 4.1 of *Solid Mechanics* and one-dimensional equilibrium under a uniform load. Reassemble stiffness and load, then check the fixed end and residual. | End displacement of 1 µm and reaction magnitude of 2000 N, `1e-12/1e-8`. |
| Fluids [poiseuille-channel-fe](../../authoring/mechanics/poiseuille-channel-fe/) (1 case)<br>`laminar-plane-channel-32-element-reference` | NASA's parallel-plate flow equations. Check no slip, the weak form and integration. The centerline velocity is 1.25 m/s. The continuum flow per unit span is about 0.0083333333333 m²/s. | For 32 linear elements, multiply the continuum solution by `1−1/32²`. Compare against 0.0083251953125 m²/s using `1e-12/1e-10`. |
| Heat transfer [slab-heat-conduction-fe](../../authoring/mechanics/slab-heat-conduction-fe/) (1 case)<br>`nafems-t3-x80mm-t32s` | NAFEMS T3 as reported by MOOSE. Use 20 elements and a 0.25 s time step. Check boundary conditions, energy and interpolation. | Published temperature of 36.6 °C at 80 mm and 32 s, `0/0.01`. |
| Fields and meshes [poisson-mesh-study](../../authoring/mechanics/poisson-mesh-study/) (1 case)<br>`unit-square-manufactured-poisson-three-level-study` | Gmsh and SciPy provide the tools. Use the manufactured solution `sin(πx)sin(πy)` on a unit square. Reassemble the equations at three mesh resolutions and check the zero boundary, residual and field error. | The fixed comparison uses only probes on the finest mesh, `0.001/0`. |
| Fluid–structure interaction [turek-horn-fsi1](../../authoring/mechanics/turek-horn-fsi1/) (1 case)<br>`turek-hron-fsi1-published-steady-reference` | Turek and Hron (2006), DOI `10.1007/3-540-34596-5_15`, as transcribed in the Nutils 9.1 example. Nominal mesh size of 4 mm. | Beam tip displacements of 0.0227 and 0.8209 mm, drag and lift of 14.295 and 0.7638 N/m, `1e-6/0.03`. |

The parallel-plate [nodal check](../../authoring/mechanics/poiseuille-channel-fe/check.py) applies `max(abs(velocity − analytical value)) ≤ 1e-10 m/s` to deviations of either sign. A single mesh or a single temperature measurement cannot establish spatial or temporal orders of convergence. FSI1 covers only two-dimensional steady flow. Transients, material variability and physical tests remain outside scope.

## 07 Power grids, storage and energy equipment

| Component and cases | Interfaces and quantities compared | Sources and project criteria |
|---|---|---|
| [battery-dispatch](../../authoring/earth/battery-dispatch/) (4 cases)<br>`idle-terminal-preserved`<br>`two-period-efficiency-arbitrage`<br>`renewable-surplus-charging`<br>`negative-wholesale-price` | Cover idle operation, arbitrage with efficiency losses, surplus generation and negative prices. Check power balance, charging, discharging, state of charge at each step and at the end, imports, exports and cost. | PyPSA storage equations, SciPy MILP and small examples calculated by hand. Default `1e-8/1e-8`. |
| [inverter-capability-limit](../../authoring/earth/inverter-capability-limit/) (4 cases)<br>`active-priority-circle`<br>`reactive-priority-circle`<br>`charge-direction-and-active-priority`<br>`reactive-command-cannot-exceed-nameplate` | Check active or reactive power priority, the sign of charging power and the nameplate limit. Output must lie on or inside the capability circle. The limiting status must agree with the geometric solution. | EPRI OpenDSS PVSystem provides background. The project defines the capability circle. Default `1e-8/1e-8`. |
| [ac-grid-storage-power-flow](../../authoring/earth/ac-grid-storage-power-flow/) (1 case)<br>`dispatch-profile-on-two-bus-feeder` | Apply a fixed dispatch of −2 and +1.62 kW to a two-bus network. Check convergence of each snapshot, power balance including line losses, voltage and slack-bus power. | pandapower AC, `storage` and `sgen` interfaces and independent complex power equations. `2e-8/2e-5`. |
| [storage-disabled-baseline](../../authoring/earth/storage-disabled-baseline/) (2 cases)<br>`disabled-half-hour`<br>`disabled-reverse-flow` | Keep the feeder, load and clock unchanged. Set active and reactive storage power to zero. Record grid exchange including line losses and cover reverse power flow. | Recompute meter power from the high-voltage root of the two-bus complex power equations. Use `2e-10/1e-10` for MW and match the clock exactly. |
| [storage-economic-comparison](../../authoring/earth/storage-economic-comparison/) (2 cases)<br>`delayed-half-hour-meter`<br>`hourly-export-credit` | Bill active operation and the disabled baseline at the same settlement tariff. Convert metered MW to kWh for each interval and price imports and exports separately. Savings equal baseline cost minus operating cost. | Check each interval against an independent two-bus solution and hand-calculated charges. Savings are about −64.0014 after delay and limiting, and about 153.6092 with separate import and export rates. Fixed in code at `1e-10/1e-10`. Excludes capital and lifetime costs. |
| [storage-cost-ceiling](../../authoring/earth/storage-cost-ceiling/) (2 cases)<br>`exact-ceiling-with-export`<br>`over-ceiling-despite-saving` | Recheck the bill and compare the unrounded charge with an inclusive ceiling. A net charge of 3.5 equals the budget and passes. A charge of 6 saves 3 against the baseline but exceeds the budget by 1 and fails. | Hand calculations of interval energy and import and export charges. Match cost, budget, headroom and verdict exactly. The only question is whether the electricity bill exceeds the budget. |
| [pglib-ac-operating-point](../../authoring/earth/pglib-ac-operating-point/) (2 cases)<br>`pglib-case5-ac-opf`<br>`pglib-case5-ac-power-flow` | Solve with PYPOWER. Check bus injections, losses and applicable limits. Compare cost for optimal power flow and voltages, angles and slack generator output for fixed power flow. | The rounded objective in `BASELINE.md` for PGLib v23.07 `case5_pjm` is 17552 USD/h, `0.2/0`. Compare the fixed power flow with pandapower using `2e-5/0`. |

The fixed networks and small examples support only the corresponding snapshots and objective values. They leave unbalanced networks, transient behavior, protection coordination and global optimality for general optimization problems unverified. The [storage integration](#storage-and-grid-equipment) also checks control and thermal limits.

## 08 Buildings and infrastructure

| Component and cases | Sources, model and deliverables | Project criteria |
|---|---|---|
| [ifc-space-inventory](../../authoring/building/ifc-space-inventory/) (1 case)<br>`two-space-area-inventory` | Reread the IFC4 fixture with IfcOpenShell. Check space identifiers, units, positive areas and the number of spaces. | The code fixes `1e-8/1e-10` for the individual areas of 48 and 144 m². Use `1e-8/1e-9` for the 192 m² total. |
| [heat-pump-control-policy](../../authoring/building/heat-pump-control-policy/) (3 cases)<br>`occupied-proportional-modulation`<br>`full-capacity-clamp`<br>`setback-deadband` | BOPTEST input interface. The project specifies 20 °C during occupancy, a setback to 17 °C, a deadband of 0.3 °C and a gain of 0.5/°C. | Hand-calculated sequences for the setpoint, compressor, fan and pump controls. Fixed in code at `1e-9/1e-9`. |
| [heat-pump-threshold-policy](../../authoring/building/heat-pump-threshold-policy/) (1 case)<br>`binary-occupied-and-setback-equality` | Use 20 °C during occupancy and 17 °C at setback. Switch to full power only below the target. Switch off at equality. | A switching table prepared by hand. Match switch states and setpoints in kelvin exactly at four time points. |
| [boptest-heat-pump-simulation](../../authoring/building/boptest-heat-pump-simulation/) (1 case)<br>`official-initialize-baseline-0-to-1800-seconds` | Selected points in BOPTEST v0.8.0 `results_initialize_initial.csv`. Check heat balance, COP and energy integration. | Temperatures, compressor power, condenser and evaporator heat flows and COP from 0 to 1800 s, `0.001/1e-6`. |
| [energyplus-5zone-annual](../../authoring/building/energyplus-5zone-annual/) (1 case)<br>`official-five-zone-annual-run` | EnergyPlus 26.2.0 `5ZoneAirCooled.idf` and Chicago O'Hare TMY3 weather. Check continuity across 8760 hours and the annual integrals. | The official distribution supplies the model. A separate local run provides annual electricity, heating and cooling totals and selected hourly values, `1e-5/1e-6`. |
| [bestest-600-910-energyplus](../../authoring/building/bestest-600-910-energyplus/) (1 case)<br>`same-tucson-weather-bestest-600-910` | Fixed BESTEST-GSR IDFs with the same Tucson weather. Run cases 600 and 910 locally in EnergyPlus 8.8. Also read the published GSR summary and the OpenStudio 3.11 historical tables. | Match versions, weather digest and upstream and historical summaries exactly. Local annual heating and cooling totals, temperature ranges and selected hourly values use the default `1e-8/1e-8`. Case 900 appears only in the references. |
| [epanet-net1-hydraulics](../../authoring/building/epanet-net1-hydraulics/) (1 case)<br>`official-epanet-net1-daily-hydraulics` | EPANET `Net1.inp` and upstream `tests/data/net1.out`. Check nodal continuity, pressure head and Hazen–Williams losses. | Head, pressure and pipe flows at 0, 43200 and 86400 s, `0.0002/1e-6`. |

Gaps include a complete conversion from BIM topology to thermal zones, calibration against field meters, pipe network operations and maintenance, and code acceptance checklists. The annual model, pipe network and [one-day closed loop](#building-energy-system) have separate evidence.

## 09 Transport

[longitudinal-balance](../../authoring/transport/longitudinal-balance/) has two cases. In `rotational-inertia-uphill`, the analytical solution gives an inertial mass of 1100 kg, a force at the wheel rim of 1248.0665 N and positive work of 12480.665 J. In `braking-without-rotational-inertia`, a braking force of −380000 N contributes zero positive work. The qualification comparator independently evaluates the coefficients of the generated model using `math.isclose` with `1e-8/1e-12`.

The road and rail workflows each extract mass properties and call the model generator. The road workflow calculates force from acceleration. The rail workflow calculates acceleration from force. Both accumulate positive work at the wheel rim over the successive segments. The model alone establishes neither battery energy use nor performance on a real vehicle.

| Field, component and cases | Calculation and sources | Project criteria using the additive bound |
|---|---|---|
| Road vehicles [car-cycle-energy](../../authoring/transport/car-cycle-energy/) (2 cases)<br>`epa-udds-compact-ev-flat-road`<br>`epa-udds-uphill-heavy-vehicle` | EPA UDDS vehicle speeds at 1 Hz and NREL longitudinal modeling references. A light vehicle on level ground and a heavy vehicle on a grade follow the same cycle. Independently reread the speeds in mph, convert them and integrate. | Check the cycle digest, distance, propulsion and recovered energy, auxiliary consumption, peaks and ability to follow the cycle. `1e-5/1e-8`. |
| Rail [railway-running-time](../../authoring/transport/railway-running-time/) (3 cases)<br>`flat-triangular-speed-profile`<br>`speed-capped-flat-run-with-cruise`<br>`constant-resistance-and-cruise` | US Department of Transportation ROSA P records 10808 and 79072 provide background. Analytical solutions for constant acceleration, cruising and braking on one section cover a triangular speed profile, a speed cap and constant resistance. | Distance, running time, peak speed and traction energy at the wheel rim. `1e-5/1e-7`. |
| Civil aviation and spaceflight [thermal-cabin-equipment-bay](../../authoring/transport/thermal-cabin-equipment-bay/) (1 case each)<br>`aircraft-cabin-heating-and-ventilation`<br>`spacecraft-equipment-bay-radiation-and-load-cycle` | Separate inputs to a single-node thermal capacity model. The cabin uses heating and ventilation. The equipment bay uses radiation and a load cycle. References include NASA small spacecraft thermal control material and the NIST radiation constant. Independently solve the implicit midpoint equation by root finding. | Temperature history, final temperature, time and energy residuals, `1e-6/1e-9`. The cabin run lasts 1500 s and the equipment bay run 900 s. |
| Ships [ship-loading-hydrostatics](../../authoring/transport/ship-loading-hydrostatics/) (2 cases)<br>`series60-parent-054-design-load`<br>`series60-parent-060-design-load` | Table 3 of Todd's DTMB Report 1712 and OpenNAOE supply offsets for the same Series 60 parent hull. Check two loading conditions and independently iterate on draft. | Check displacement, draft, waterplane properties, initial stability and mass balance, among other quantities. `2e-6/2e-8`. |

Check the [ship component](../../authoring/transport/ship-loading-hydrostatics/component.json) against the [qualification comparator](../../authoring/transport/ship-loading-hydrostatics/oracle.py), which uses two-point Gaussian quadrature on each interval.

Published drive cycles, hull lines and constants constrain the inputs. The deliverables are model-derived quantities. Evidence is still needed for vehicle energy use in service, train signaling and braking, cabin airworthiness, on-orbit thermal tests and inclining tests on actual ships.

## 10 Health care, pharmaceuticals, food and consumer chemicals

| Field, component and cases | Data and sources | Project criteria |
|---|---|---|
| Health data exchange [fhir-r4-sampleddata-reader](../../authoring/health/fhir-r4-sampleddata-reader/) (3 cases)<br>`official-fhir-r4-example-initial-window`<br>`official-fhir-r4-example-tail-window`<br>`constructed-interlaced-and-special-markers` | Initial and final windows from the HL7 FHIR R4 Observation example and a constructed interleaved case. Decode using the dimensions, offsets and `origin + raw × factor`. Preserve the E/L/U markers. | Use `1e-12/1e-12` for the first two cases and `1e-12/0` for the constructed case. |
| Medical sampling [mit-bih-ecg-playback](../../authoring/health/mit-bih-ecg-playback/) (3 cases)<br>`initial-baseline`<br>`varying-waveform`<br>`record-tail` | PhysioNet MIT-BIH 1.0.0 files `100.hea` and `100.dat` in WFDB format. Convert at 360 Hz with a zero level of 1024 and gain of 200. | Compare sample indices, leads, time axis, ADC values and waveforms. `1e-9/0`. |
| Medical signals [mit-bih-ecg-signal-chain](../../authoring/health/mit-bih-ecg-signal-chain/) (3 cases)<br>`normal-rhythm-30s`<br>`supraventricular-ectopy-30s`<br>`ventricular-ectopy-30s` | Call playback and select MLII. After 3600 warm-up samples, score 10800 samples. Use a 0.5/40 Hz front end, 16-bit quantization over ±5 mV and a 0.35 mV peak detector. Match beats against `100.atr`. | The project uses an 80 ms matching window. Compare events, matches, errors and statistics with `1e-12/1e-12`. The expected counts of extra and missed detections are 0/0, 0/0 and 1/1, respectively. |
| Pharmaceuticals [dissolution-f2](../../authoring/health/dissolution-f2/) (2 cases)<br>`published-dip1`<br>`identical-profile-reference` | Measured `dip1` data from `disprofas` 0.2.1, with six tablets in each of two groups. Independently recalculate the similarity factor from the means at each time point. Use identical profiles as a control. | Compare f2 values of about 42.11196719 and 100, along with the means and mean squared differences, using `1e-10/1e-12` and `1e-12/0`, respectively. |
| Food [food-nutrition-balance](../../authoring/health/food-nutrition-balance/) (2 cases)<br>`sr-legacy-five-ingredient-batch`<br>`doubled-batch-scaling` | USDA FoodData Central SR Legacy 2018-04. Weight nutrient values per 100 g by the masses of the five ingredients. | Check total mass, nutrient totals and values per 100 g. Doubling the batch must preserve the normalized values. `1e-6/1e-12`. |
| Consumer chemicals [aqueous-mix-fill](../../authoring/health/aqueous-mix-fill/) (2 cases)<br>`aqueous-batch-theoretical-fill`<br>`exact-three-fill-boundary` | NIST SI volume and conversion references. The project assumes homogeneous mixing with no losses. The cases cover a hand-calculated mass balance and an exact three-bottle fill. | Compare total quantity, active ingredient mass, quantity per bottle, number of full bottles and remainder. `1e-10/1e-12`. |

The FHIR examples and ECG sampling have separate checks. The [medical device integration](#medical-device-software-and-hardware) does not call FHIR. The evidence covers only the fixed signal windows, descriptive f2 calculations, recipe accounting and theoretical filling. Clinical performance, bioequivalence, food processing losses, chemical stability, process windows and batch release each require separate evidence.

## 11 Environment, agriculture, resources and geographic information

| Field, component and cases | Inputs, references and quantities checked | Project criteria |
|---|---|---|
| Environmental monitoring [paqmon-sensor-calibration](../../authoring/health/paqmon-sensor-calibration/) (2 cases)<br>`pa25-m1-block-b1`<br>`pa10-n48-block-b2` | PAQMON Bor 2025, Zenodo `10.5281/zenodo.23077840`. Use 309 pairs from B1 for M1 PM2.5 and 522 pairs from B2 for N48 PM10. | Compare regression coefficients, covariance, residuals, R², prediction standard errors and related statistics with independent NumPy calculations. `1e-8/1e-10`. |
| Environmental holdout [paqmon-holdout-calibration](../../authoring/health/paqmon-holdout-calibration/) (2 cases)<br>`pm25-m1-independent-b2`<br>`pm10-n48-independent-b2` | Use the same source CSV. Both cases fit on B1 and hold out the later B2 block. Recheck that the windows do not overlap. Use Newey–West covariance. | Check the fit, individual predictions and intervals, bias, MAE, RMSE, maximum error and coverage. `1e-8/1e-10`. |
| Agriculture [fao56-reference-eto](../../authoring/earth/fao56-reference-eto/) (3 cases)<br>`fao56-example-18-uccle-daily`<br>`zero-radiation-polar-night`<br>`negative-daily-net-eto-retained` | The rounded 3.9 mm/day result and intermediate meteorological quantities from FAO-56, Chapter 4, Example 18, plus algebraic cases for polar night and a negative net value. Check vapor pressure, net radiation and the daily equation. | In order, `0.06/0.002`, default `0.01/1e-4` and `1e-9/1e-4` with the default relative tolerance. Retain the negative value of about −0.0571528 mm/day. |
| Water resources [reservoir-water-balance](../../authoring/earth/reservoir-water-balance/) (2 cases)<br>`capacity-overflow-with-rain-and-evaporation`<br>`one-hour-continuity` | HEC-HMS reservoir continuity equation. Convert flow rates and daily precipitation and evaporation to interval volumes. Check capacity, minimum storage and overflow. | Hand calculations for six-hour overflow and one-hour continuity. Default `1e-7/1e-10`. |
| Resource allocation [water-allocation-plan](../../authoring/earth/water-allocation-plan/) (2 cases)<br>`lexicographic-priority-then-cost`<br>`unreachable-high-priority-demand` | SciPy linear programming and OR-Tools minimum cost flow references. Satisfy demand in priority order before comparing costs. The second case has an unreachable high-priority demand. | Hand calculations of supply at each priority level, allocation on each edge and total cost. Default `1e-7/1e-9`. |
| Subsurface heat transport [stallman-heat-column](../../authoring/earth/stallman-heat-column/) (1 case)<br>`surface-boundary-and-downward-advection` | Stallman (1965), DOI `10.1029/JZ070i012p02821`, with USGS `ex-gwt-stallman` parameters. | Evaluate the closed form directly. Check the periodic surface boundary, downward advection and temperature at depth. `1e-8/1e-8` with the default relative tolerance. |
| Numerical heat column [modflow-heat-column](../../authoring/earth/modflow-heat-column/) (1 case)<br>`usgs-ex-gwt-stallman-600-periods` | USGS MODFLOW 6.6.1. Read a separate run with FloPy 3.10.0. Check the structure of 72000 records. Compare 8 layers in each of 600 periods and the 120-layer profile at 284349600 s. | The reproducibility tolerance of `1e-8/0` °C reflects the solver convergence scale and boundary precision. Report differences from the analytical solution separately. There is no acceptance threshold for analytical error. |
| GIS projection [france-lambert93-reprojection](../../authoring/earth/france-lambert93-reprojection/) (1 case)<br>`natural-earth-metropolitan-france-to-lambert93` | Natural Earth v5.1.2, EPSG:2154 and an OGR/Fiona reference transformation. Check the GeoPackage, XY order, metropolitan France extent and Lille, Lyon and Paris. | One polygon feature and three points. City coordinates use `0.05/0` m. The code fixes the same tolerance for the bounds. |
| GIS geodesy [wgs84-geodesic-polygon-area](../../authoring/earth/wgs84-geodesic-polygon-area/) (2 cases)<br>`one-degree-equatorial-square`<br>`published-antarctic-polygon` | Independently compute the WGS84 equatorial square with pyproj/PROJ. Use the published GeographicLib example for the Antarctic polygon. Compare area, perimeter, vertex count and ellipsoid. | Default `1e-5/1e-10` for the first and `0.1/1e-9` for the second. The absolute term uses m² for area and m for perimeter. |

The [FAO checker](../../authoring/earth/fao56-reference-eto/check.py) requires nonnegative actual vapor pressure and recomputes signed ETo. The third case explicitly requires a negative result. Water balance, allocation, agriculture and spatial transformations have independent inputs. Evidence is still needed for coupled watershed calculations, crop measurements and extrapolation across sites. Agreement on a projection cannot improve the positional accuracy of the source data.

### Two-day water allocation

The synthetic scenario requires 10 m³ on each of two days. The reservoir initially holds 10 m³ of usable water. Withdrawals cost 1 per cubic meter and sufficient water is available for purchase. The purchase price is 3 per cubic meter on day one and `p` on day two. There are no further inflows, losses or transfers between reservoirs. A receipt for water already purchased is a fixed fact. The script makes no purchases.

| Component and cases | Inputs, deliverables and criteria | Sources and limits |
|---|---|---|
| [water-horizon-model](../../authoring/earth/water-horizon-model/) (2 cases)<br>`shared-reservoir-two-days`<br>`first-day-already-purchased` | Reuse priority allocation and reservoir continuity to check the shared inventory across both days. Buy 10 m³ on day one and withdraw 10 m³ on day two for a cost of 40. A day-one purchase receipt fixes both purchase bounds at 10. | Compare with the plan and constraints calculated by hand. Use `1e-9/1e-9` for storage `[10,10,0]` and match the plan and day-one purchase bounds exactly. |
| [water-exchange-certificate](../../authoring/earth/water-exchange-certificate/) (2 cases)<br>`exchange-threshold`<br>`receipt-removes-substitution` | Using reservoir water on day one costs `10 + 10p`. Using it on day two costs 40. The latter plan is optimal for `p ≥ 3` initially and for `p ≥ 1` once the first-day purchase has taken place. | Compare the affine costs at feasible vertices using rational arithmetic. Independently check savings per cubic meter. The condition applies only to the specified plan. |
| [water-price-proof](../../authoring/earth/water-price-proof/) (3 cases)<br>`entirely-above-threshold`<br>`quantifier-split`<br>`equal-marginal-price` | Optimality holds throughout `[4,7]`. On `[2,5]`, a counterexample costing 30 at `p = 2` gives `fail` for the universal claim. Optimality at the actual price remains `unknown`. The tie at `p = 3` rules out uniqueness while preserving optimality. | Recheck the upstream certificate, interval endpoints and breakpoints. Match the hand-derived conclusions exactly. The model assumes no price distribution and makes no price forecast. |

## 12 Software, AI, data and digital services

| Field, component and cases | Sources and deliverables | Exact criteria |
|---|---|---|
| Execution [python-process-runner](../../authoring/core/python-process-runner/) (1 case)<br>`isolated-standard-library-call` | Python `subprocess` and `importlib.metadata`. A pinned entry point multiplies integers in a temporary directory. | The value is 42. The entry point digest, interpreter and dependency versions match the request. |
| Standalone program [python-offline-product](../../authoring/core/python-offline-product/) (2 cases)<br>`standalone-arithmetic`<br>`nested-embedded-coefficient` | A fixed build request and named source tree produce a `.pyz` with a license, manifest and entry point. | Check archive members, contents and digests. Independent runs return 22 and −28. These cases cover standard library packaging and execution. The longitudinal model has separate physical checks. |
| Software build [roman-wheel](../../authoring/digital/roman-wheel/) (2 cases)<br>`encode-v1`<br>`roundtrip-v2` | Python wheel specification and Exercism Roman numeral corpus. Check archive members and `RECORD`. After installation, test encoding in v1 and round trips in v2. | Versions, encoding, decoding, a count of 27 canonical examples and the expected wheel digest. |
| Digital service [roman-local-service](../../authoring/digital/roman-local-service/) (1 case)<br>`local-version-upgrade-and-restore` | Call the preceding component twice to produce `previous` and `candidate`. Verify the bytes, install offline and probe HTTP over loopback. | Versions 1→2→1. Health and encoding return 200 throughout. Decoding returns 404→200→404. `MCMXCIV` corresponds to 1994. |
| Data [survey-data-product](../../authoring/digital/survey-data-product/) (2 cases)<br>`inventory-and-missingness`<br>`radiation-joined-by-site` | Four CSV files from Software Carpentry's `sql-novice-survey`. Check SQLite integrity, foreign keys and SQL reports. Independently calculate the statistics directly from the CSV files. | Source and database digests, table counts, two rows missing a person, one row missing a date and radiation summary statistics by site. |
| AI [digit-centroid-model](../../authoring/digital/digit-centroid-model/) (1 case)<br>`uci-optdigits-heldout-reference` | Fixed training and test partitions of UCI Optdigits. Recompute all classifications using class means and squared distances. | 3823 training records, 1797 test records and 1606 correct predictions. Check predictions, confusion matrix, accuracy, centroids and model bytes. |

Rollback coverage extends only to switching local versions. Production loads, service continuity, transferring stored data between versions, model drift and generalization to other populations still require evidence.

## Five cross-domain integrations

Each integration declares its component calls and their input bindings. Check the integration result and each component’s own fixed cases separately.

### Industrial device

[industrial-device](../../authoring/integration/industrial-device/) has four cases. Prepare all 256 input combinations and run one RTL simulation of `dual-pump-interlock`. At each time step, look up the command for the simulated state, then update the two motors, fixed-displacement pumps, thermal capacity, tank and telemetry. Read the liquid level and temperature at the start of the step. At the end, calculate the volume delivered from the flow in L/s, the effects of coasting and the temperature rise. Permissive, level and watchdog faults latch globally. Overheating latches separately for each pump. Clearing the fault requires a subsequent reset. The workflow makes no calls to the PCB, ASIC or standalone motor cases.

The references are the MathWorks DC motor and fixed-displacement pump models and Modelica thermal components. The project rechecks trajectories with a matrix exponential. Hand-calculated commands and RK4 integration with 1024 substeps per time step provide a separate fixed reference for the full result, with tolerances of `1e-9/1e-9`. Overflow or unmet demand at any step leads to rejection. Missing telemetry alone leaves the result unknown. Actual pump head, drive electronics and real-time field performance still require evidence.

| Case | Expected `assessment.integration` |
|---|---|
| `hysteresis-coast-restart` | `pass`. The command sequence 3, 3, 0, 0, 3 covers coasting and restart. |
| `interlock-sensor-watchdog-recovery` | `unknown`. The tank check passes and telemetry has a gap. |
| `thermal-isolation-hot-reset` | `pass`. Check thermal isolation for each pump and reset logic while hot. |
| `capacity-breach-and-unserved-draw` | `rejected`. The tank overflows or cannot meet demand. |

### Storage and grid equipment

[storage-inverter-grid](../../authoring/earth/storage-inverter-grid/) has four cases. It calls `battery-dispatch` and `inverter-capability-limit`, applies delay, fault and available energy constraints, then calls `ac-grid-storage-power-flow`. Positive P and Q indicate injection into the bus. Clock time in seconds must equal the dispatch duration in hours multiplied by 3600, within an absolute error of `1e-9` s. Recompute state of charge from actual power and the single-node temperature from losses. Check the terminal state, controls, thermal limits, voltage and line loading.

The models draw on PyPSA and pandapower. The project also verifies the results with the capability circle, heat balance and high-voltage solution of the two-bus equations. A passing result requires temperatures strictly below the limit at both ends of each interval, bus voltages within the specified inclusive range, line loading at most 100% and no controller trips. The state of charge bounds and terminal target allow an absolute deviation of `1e-8` kWh. Separately, compare all trajectory values using `1e-8/5e-6` and match statuses exactly. Coverage is limited to a balanced series feeder, equally spaced snapshots and protection evaluated at the start of each step. Transients and field protection coordination remain unverified.

| Case | Expected `status` |
|---|---|
| `two-interval-dispatch-inverter-network` | `pass`. State of charge follows 0→1.8→0 kWh over two one-hour intervals. |
| `half-hour-delay-capability-energy-guard` | `pass`. With a half-hour delay and limiting, state of charge follows 0→0→0.6→0 kWh. |
| `sensor-loss-latches` | `rejected`. The lockout persists after measurements resume and the terminal target is missed. |
| `sampled-overtemperature-trip` | `rejected`. Temperature exceeds the limit and the controller trips at the next step. |

### Building energy system

[boptest-building-energy-closed-loop](../../authoring/building/boptest-building-energy-closed-loop/) has two cases, `same-day-ifc-baseline-feedback-clock-fault` and `same-day-threshold-feedback-clock-fault`. The workflow calls `ifc-space-inventory` to obtain 192 m². It uses this area only for normalization. The extra `policy` input selects proportional or threshold control. After checking the code digest, the selected policy exchanges feedback at each step with the FMU from `boptest-heat-pump-simulation` in the same FMI simulation.

Each case uses the Brussels weather supplied with BOPTEST v0.8.0 and three independently initialized runs of 86400 s each, with a 900 s time step. During occupancy from 08:00 to 18:00, the discomfort integral accumulates K⋅h outside the 20–26 °C band.

The project uses a separate local run as the reference for electricity consumption, consumption per unit area, the occupied discomfort integral and rejected reading counts. The comparison tolerances are `1e-6/1e-7`. For the baseline, feedback and clock fault runs, the proportional policy uses about 75.519, 31.355 and 35.780 kWh, respectively. The threshold policy uses about 75.519, 38.016 and 38.922 kWh. Both policies reject 0, 0 and 56 readings in those runs. The clock shifts by −900 s starting at 10:00. If a reading is more than 300 s out of date, the controller holds the last valid reading.

The two policies have separate evidence. A one-day difference in energy use cannot establish annual savings. Field occupancy data, the thermal connections between spaces and weather calibration remain unverified.

### Medical device software and hardware

[medical-device](../../authoring/integration/medical-device/) has five cases. `mit-bih-ecg-signal-chain` calls `mit-bih-ecg-playback` for samples. The integration receives the detection results and simulates the power supply, frames, alarms and recovery for `ecg-link/1`. The references are MIT-BIH record 100, WFDB, TI SLLSE11H §7.3 and SBAS473F Table 7-1. The device documentation specifies a supply range of 3.0–3.6 V and 2 mV per code at the selected setting.

The project requires the whole quantization interval to lie within the supply limits. The full window must have no saturation, extra detections or missed detections, and all 30 frames must arrive. Out-of-order or missing frames, a version mismatch, a CRC error or a power fault latch the alarm. Recovery requires two consecutive valid frames and operator confirmation on the current frame.

Both endpoints 1 mV above and below the supply code center must meet the limits. Only codes 1501 through 1799 qualify. Codes 1500 and 1800 lie on uncertain boundaries. Compare the complete normalized JSON for exact equality against a hand-defined state table, a bitwise CRC calculation and an independent event reference. Recovery preserves the record of earlier lost frames.

Consult the [protocol](../../authoring/integration/medical-device/PROTOCOL.md) and [component definition](../../authoring/integration/medical-device/component.json) for the precise scope. Physical transceiver and power supply tests, a wider clinical sample and risk validation remain outstanding.

| Case | Expected `assessment.integration` and reason |
|---|---|
| `clean-link` | `pass`. All 36 events match and 30 frames arrive. |
| `power-and-link-restore` | `rejected`. Recovery succeeds but an earlier delivery gap remains. |
| `measurement-mismatch` | `rejected`. Frame delivery passes and event comparison fails. |
| `operator-confirmation-pending` | `rejected`. The recovery check is `waiting`. |
| `terminal-corruption` | `rejected`. The final frame has power and CRC faults. Recovery fails. |

### Scientific instrument

[scientific-instrument](../../authoring/integration/scientific-instrument/) has four cases. The instrument takes a protocol in `request`, a model in `model` and measurements in `observations`. Each fixed case supplies material for each port. A composition can project the model and observations from the `paqmon-holdout-calibration` report or reuse an earlier model with a different time window. The instrument checks sensor identity, units, relation, scope and provenance before using the model coefficients and uncertainties.

The project simulates a sampling pump that starts and stops every minute, an hourly mass integrator and a 3.3 V ADC. It decodes each code at the midpoint of its interval. Fit on B1 of PAQMON Bor 2025 and take three consecutive hours from B2, retaining timestamps and the CSV digest. The references are Zenodo `10.5281/zenodo.23077840`, CTMS and Analog Devices MT-001. The independent derivation uses 50-digit Decimal arithmetic, HAC covariance with a lag of 24, angular impulse and quantization intervals.

Combine the standard uncertainties from the fit, residuals, volume, gain and quantization. Check coverage of each point with a band extending `1.96 × combined standard uncertainty` on either side of the estimate. All three points must be valid and covered to pass. Compare all floating-point results using `1e-11/1e-11` and match integers, statuses and missing values exactly. The multiplier defines an approximate prediction band for this project. It gives no joint coverage probability for the three points. Tests on a physical pump and ADC, evidence of representative sampling and a chain of metrological traceability are still needed.

| Case | Expected `decision` |
|---|---|
| `m1-duty-cycle` | `pass`. All three valid points are covered. |
| `n48-reference-miss` | `rejected`. Only two of the three valid points are covered. |
| `m1-range` | `unknown`. The instrument withholds the point outside the training range. Both other points are covered. |
| `m1-pump-adc-recovery` | `rejected`. After a pump or ADC fault and recovery, only one valid point remains. |
