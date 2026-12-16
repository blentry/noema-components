# Poisson equation and convergence on Gmsh triangular meshes

## Run the study

The study requires CPython 3.12.3, NumPy 2.5.5, SciPy 1.18.1 and an executable Gmsh CLI on `PATH`. The default mesh sizes are 0.1, 0.05 and 0.025 m. The solver generates each mesh in turn and solves the continuous P1 finite element equations on the triangles. The result includes nodal coordinates, triangle connectivity and solution values at each resolution for independent recalculation.

## Analytical problem, sources and licenses

The manufactured solution on the unit square is `sin(πx)sin(πy)` with zero boundary values and source term `2π²sin(πx)sin(πy)`. Probe references come directly from the analytical expression and are independent of the discretization. The official Gmsh documentation describes the mesh input format and command line. Gmsh is distributed under its GPL license. The component includes no external mesh files.

NumPy and SciPy use the BSD 3-Clause license. The tested versions are listed above and in `component.json`.
