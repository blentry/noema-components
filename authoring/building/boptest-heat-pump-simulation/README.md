# BOPTEST building simulation with a hydronic heat pump

The entry point is `run(inputs, parameters)`. A sample request follows.

```json
{
  "start_time_s": 0,
  "duration_s": 60,
  "step_s": 30,
  "strategy_result": {
    "controller": "proportional-zone-temperature",
    "schedule": [
      {
        "time_s": 0,
        "controls": {
          "oveFan_activate": true,
          "oveFan_u": 1,
          "oveHeaPumY_activate": true,
          "oveHeaPumY_u": 0.85,
          "ovePum_activate": true,
          "ovePum_u": 1,
          "oveTSet_activate": true,
          "oveTSet_u": 293.15
        }
      }
    ]
  }
}
```

Pass the policy component's `result` object directly to `strategy_result`. Times are relative to the start of this simulation. FMPy interpolates control values linearly between adjacent input points. The absolute start time selects a point on the weather timeline built into the FMU.

The output series includes room temperature, compressor power, condenser and evaporator heat flow rates, COP, fan and circulation pump power, the compressor control signal and outdoor dry-bulb temperature. The component integrates between output points using the trapezoidal rule and reports cumulative energy in kWh.

The FMU comes from a pinned commit of BOPTEST v0.8.0 under the repository's modified BSD 3-Clause license. Retain the binary distribution requirements with the license text. The temporary runtime library comes from conda-forge's libgfortran-ng 7.5.0 under GPL-3.0-with-GCC-exception. `resources/SOURCES.json`, `resources/SHA256SUMS` and `resources/BOPTEST-LICENSE.md` document the archives, original reference files, licenses and SHA-256 digests.

This FMU targets Linux x86_64. If the system lacks a compatible libgfortran.so.4, the component extracts the shared library from the pinned archive into a temporary directory and removes it after execution. FMPy 0.3.22 rejects several legacy causality/variability combinations in the official model description during strict validation. The component disables that metadata check and checks the results against independent benchmark references and thermodynamic invariants.

The component runs the native FMU without a Docker service. Tests ran on Ubuntu 24.04.4 x86_64 with CPython 3.12.3, FMPy 0.3.22 and NumPy 1.26.4.
