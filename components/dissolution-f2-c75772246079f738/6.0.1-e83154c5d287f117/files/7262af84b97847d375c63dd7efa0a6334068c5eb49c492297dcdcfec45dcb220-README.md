# Data source and licensing

`dip1.json` is a structured extract of `data/dip1.RData` in the CRAN package `disprofas` 0.2.1. The package attributes the data to Table 1 of Tsong et al. (1996). It contains dissolution percentages for six reference and six test tablets measured from 5 to 120 minutes. The upstream package uses GPL version 2 or later. The GPL 2.0 text accompanies the extract. `manifest.json` records the source, the checksums of the archive, RData file and extract, and the extraction environment.

Pin `dip1.json` to its SHA-256 digest in the manifest and retain the license and attribution. The cases embed the public data as request values, so they run offline without opening the extract. The component code has its own MIT license.

The calculation compares the two mean curves at common time points using `f2 = 50 log10(100 / sqrt(1 + mean((R_t - T_t)^2)))`. The ordinary conditions listed in the EMA guidance include at least 12 individual values per formulation at each time point. Each `dip1` batch has only six tablets. This fixture checks the calculation alone. It does not establish regulatory applicability, evaluate the other guidance conditions or decide equivalence or release.
