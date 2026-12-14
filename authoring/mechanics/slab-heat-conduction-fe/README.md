# NAFEMS T3 transient heat conduction benchmark

The finite element model solves transient heat conduction in a uniform bar 100 mm long. Both ends follow `100 sin(πt/40 s) °C` and the initial temperature is zero. The material has thermal conductivity 35 W/(m·K), density 7200 kg/m³ and specific heat 440.5 J/(kg·K). The output gives the temperature at x=80 mm and t=32 s and its actual deviation from the published NAFEMS reference of 36.6 °C.

The default discretization uses 20 P1 bar elements and Crank–Nicolson time integration with a step of 0.25 s. Its temperature differs slightly from the continuous benchmark. The checker retains and verifies this numerical deviation. The component pins the implementation in `resources/solver.py` and copies it to a temporary directory named by digest at runtime. The environment uses CPython 3.12.3, NumPy 2.5.5 and SciPy 1.18.1.
