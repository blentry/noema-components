# Offline qualification record

## Criteria fixed before the run

The criteria were frozen on 2026-12-11. For all 256 Boolean input combinations in `component.json`, each Icarus Verilog output must match the reference equation exactly. A false common safety permissive must set both pump commands to zero. An individual pump fault may inhibit only its own channel. Both `check.py` and `oracle.py` must pass.

Synthesis, placement and routing on the target device, and bitstream packing must all succeed. All ten interface pins in the PCF must bind successfully. After one output bit is flipped, the independent `check.py` must reject the altered result.

## Observed results

- 256/256 input combinations matched the independent reference. Both `check.py` and `oracle.py` passed.
- `check.py` rejected the simulated output after one bit was flipped.
- Yosys produced 4 `SB_LUT4` cells. nextpnr-ice40 placed and routed the netlist successfully for the HX1K-TQ144.
- nextpnr reported usage of 6/1280 `ICESTORM_LC` cells and 10/112 `SB_IO` cells.
- The reported asynchronous combinational path delay was 4.46 ns. The design has no clock. This figure establishes neither synchronous timing closure nor end-to-end PCB delay.
- IceStorm `icepack` generated a configuration bitstream with SHA-256 `cef6ca000f50e1e3ce51cd8e0f018efa1df8bea36b33448f85b5a3cf11f423bf`.
- The RTL had SHA-256 `2ac0cc9b2fafa386470ea9c7eabfafc7ca28e8eb46ff3f5be722502ddb1b6fbe`. The PCF had SHA-256 `23bc4c4e72d2af60c77e6990ba9c14285cdc3fc8e42b3e5fe5025cbc451a85e9`.

## Run environment

- Run date 2026-12-11 in Asia/Shanghai
- Ubuntu 24.04 user space on WSL2 Linux 6.6.114.1
- Python 3.12.3
- Yosys 0.33-5build2
- Icarus Verilog and `vvp` 12.0-2build2
- nextpnr-ice40 and device database 0.6-3build5
- IceStorm tools and data 0~20230218gitd20a5e9-1
- The device database and nextpnr came from the same distribution release.

To repeat the local vector regression, add `iverilog`, `vvp`, `yosys`, `nextpnr-ice40` and `icepack` to `PATH` and run `python3 tests/qualify.py` in this directory. Use the [current qualification driver](../../../tools/qualify_library.py) with `--component dual-pump-interlock` for the exact library revision under its prepared [offline environment](../../../docs/qualification/offline.md).

## Materials, references and licenses

- The authors created `pump.v`, `pump.pcf`, `run.py`, `check.py`, `oracle.py`, `component.json` and the test scripts in this directory under the MIT license.
- The iCEstick assignments follow the Pmod and onboard LED tables in Lattice's *EB82 iCEstick Evaluation Kit User’s Guide*, version 1.1, dated 2014-08-31. The eight Pmod FPGA I/O pins are 78, 79, 80, 81, 87, 88, 90 and 91. The LED outputs use 99 and 98. The guide establishes only the pin mapping. Logic correctness is checked independently.
- Yosys, nextpnr and Project IceStorm each use the ISC license. Icarus Verilog uses GPL-2+. The tools run separately. The component distributes none of their source code or binaries.
- The qualification reference comes from the Boolean equations stated by the component authors. It carries no status as an upstream benchmark, device vendor certification, standards compliance finding or field test of a pump installation.

## Evidence still needed

The tests did not cover sensor or wiring fault diagnostics, power-up and power-down behavior, input thresholds and filtering, contactor drive, surge protection and isolation, electromagnetic compatibility, PCB placement and routing, board tests, pump hydraulics or risk classification requirements. The pin constraints target the iCEstick evaluation board. Industrial interface and failure behavior specifications are still missing. Qualification therefore covers only the FPGA logic and tool flow described here.
