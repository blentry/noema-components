# Upstream source pin

The finite-element model and Gmsh geometry are copied from Evalf's Nutils
v9.1 release, commit d06c7c767d9e7ec4157ba4ecb69bfbfd5e7f1903.

| File | SHA-256 |
| --- | --- |
| turek.py | e9980fa7f323167b3105db425c26956c008720454ff939636bb5e6aa83fff39a |
| turek.geo | 87794b14b69f6b3ba948f994d89fbae677d8b61d548b2afd28c754d6a1d522c1 |
| NUTILS-LICENSE.txt | 843e2e2410134e275cee28e78229313c11570c14b6f00921e898a1953647fab7 |

Nutils is distributed under the MIT License. These source files are the
complete model and mesh recipe needed by this component. At runtime Gmsh
generates the mesh in a temporary working directory. No mesh or solver output
is written into the component library. The Python packages and executable
versions tested are listed in component.json and the component README.
