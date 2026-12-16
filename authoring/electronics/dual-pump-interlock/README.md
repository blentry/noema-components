# Fault interlock for low-voltage commands to two pumps

This component implements combinational logic for two pumps. It selects automatic or manual requests and applies a common safety permissive and individual pump fault signals. See `component.json` for the input fields. `auto_request`, `manual_request` and `pump_fault` are 2-bit integers. Bit 0 corresponds to pump 1 and bit 1 to pump 2. Both request bits may be set at once.

Call `run.run(inputs, parameters)` with `inputs={"request":{"vectors":[...]}}`. The output has the form `{"result":{...}}`. Each run simulates all requested vectors with Icarus Verilog, synthesizes the design with Yosys, places and routes it for the iCE40HX1K-TQ144 and packs the bitstream with IceStorm. Use `parameters.tools` to override the executable paths for `yosys`, `iverilog`, `vvp`, `nextpnr-ice40` and `icepack`.

`check.check(outputs, parameters)` and `oracle.check(outputs, parameters)` independently recompute the command equations without calling `run.py`. The offline qualification data covers all 256 input combinations. Use the [qualification commands](../../README.md#qualify-a-fixed-component) with `--component dual-pump-interlock` for the selected revision. The local vector regression `python3 tests/qualify.py` accepts tools on `PATH` or explicit `NOEMA_YOSYS`, `NOEMA_IVERILOG`, `NOEMA_VVP`, `NOEMA_NEXTPNR_ICE40` and `NOEMA_ICEPACK` executable paths.

## Equations and scope

The selected request is `r = auto_mode ? auto_request : manual_request`. The bitwise output is `pump_command = r AND {2{safety_ok}} AND NOT pump_fault`. When the safety input is false, both commands are false. A pump fault inhibits only the affected pump. The logic allows both pumps to run at once.

This demonstration operates at 3.3 V logic levels. It includes no sensors, diagnostic coverage, state machine, drivers, electrical isolation or motor loads. Hardware levels during open-circuit conditions and power-up are unspecified. The bitstream cannot drive pump contactors directly. The iCEstick Pmod inputs and onboard LED outputs serve only to demonstrate the logic on an FPGA board.

## Sources and licenses

The component authors wrote the RTL, PCF, checkers and test cases under the MIT license in `LICENSE`. The iCEstick pin assignments follow the connector and LED tables in the Lattice iCEstick User Guide. Each tool runs under its upstream license. The design uses no copied KiCad examples, other external design files or external runtime assets. See `qualification.md` for the exact tool versions and run record.
