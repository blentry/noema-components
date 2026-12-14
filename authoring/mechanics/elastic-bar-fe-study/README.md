# Finite element verification of a one-dimensional elastic bar

This small-deformation, linear elastic model solves for a bar under a uniformly distributed axial load. The case uses E=200 GPa, a cross-sectional area of 0.01 m², a length of 2 m and a line load of 1000 N/m. The closed-form solution gives an end extension of 1 μm and a fixed-end reaction of 2000 N. The component checks the finite element values point by point and shows the error of the P1 approximation against the quadratic analytical displacement inside the bar.

This standalone structural qualification case uses an analytical reference. Its scope excludes the three-dimensional NAFEMS LE10 thick curved plate benchmark. The runtime uses Python 3.12.3, NumPy 2.5.5 and SciPy 1.18.1. The dependencies use the BSD 3-Clause license.
