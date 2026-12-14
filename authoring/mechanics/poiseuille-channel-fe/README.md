# Finite element and analytical checks of plane Poiseuille flow

The P1 finite element model solves for fully developed Newtonian flow between parallel plates. It reports the velocity profile, equation residuals, discrete centerline velocity and flow rate, analytical references and relative deviations.

The case uses a half-gap of 5 mm, a viscosity of 0.001 Pa·s and a pressure gradient of 100 Pa/m. The analytical centerline velocity is 1.25 m/s and the flow rate per unit span is 0.0083333333 m²/s. The model covers only the fully developed cross section. It excludes inlet and outlet effects and turbulence.

The runtime uses Python 3.12.3, NumPy 2.5.5 and SciPy 1.18.1. The numerical dependencies use the BSD 3-Clause license.
