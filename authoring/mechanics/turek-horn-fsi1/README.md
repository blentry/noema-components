# Turek–Hron FSI1 fluid–structure interaction benchmark

## Run the benchmark

The component launches the upstream finite element model in a separate Python process. It must be able to import Nutils 9.1 and its dependencies and find Gmsh 4.12.1 on `PATH`. The default request uses a 4 mm mesh with a far-field coarsening factor of 10. Solver and Gmsh output goes only to a temporary directory whose name includes the SHA-256 digests of the inputs and materials.

The result includes drag and lift per unit span in N/m, x and y displacements of the elastic beam tip in mm, fluid and solid triangle counts, request parameters and material digests.

## Method, data and licenses

`resources/` contains full copies of the model and Gmsh geometry files. `resources/UPSTREAM.md` records the Nutils v9.1 Git commit, per-file SHA-256 digests and sources. The upstream program and geometry use the MIT License. The full text is in `resources/NUTILS-LICENSE.txt`. Gmsh is distributed under its own license. The component bundles no mesh. Gmsh generates it at runtime from the pinned geometry script.

The test environment used CPython 3.12.3, Nutils 9.1, NumPy 2.5.5, SciPy 1.18.1, the Gmsh-related Python dependency meshio 5.3.5, Matplotlib 3.10.8 and Gmsh CLI 4.12.1. `component.json` lists the direct Python dependencies. Nutils also requires appdirs 1.4.4, nutils-poly 1.0.1, stringly 1.0b3 and treelog 1.0 at runtime.

The steady FSI1 reference quantities come from the Turek–Hron literature. The study checks numerical reproduction of the published benchmark. Its results do not qualify physical equipment or cover the dynamic FSI2/FSI3 cases.
