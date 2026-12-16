# Ship loading, hydrostatics and equilibrium draft

## Run the calculation

Call `run(inputs, parameters)` with a single `request` object in `inputs`. Supply the length between perpendiculars Lpp, molded beam B and design draft T in m, the target displacement mass in kg, seawater density in kg/m³ and KG in m. The component scales the discrete offsets of the 1963 Series 60 parent hull with CB=0.60. It reconstructs half-breadths across stations and waterlines and solves for the equilibrium draft in still water.

The output includes displacement volume and mass, block coefficient CB, center of buoyancy coordinates KB and LCB, longitudinal center of flotation LCF, waterplane area, transverse and longitudinal metacentric radii, KM and GM, tonnes per centimeter of immersion TPC, and moment to change trim by one centimeter MCT. Longitudinal positions LCB and LCF use the aft perpendicular (AP) as the origin.

The calculation uses piecewise linear interpolation across 25 original stations and up to 8 waterlines. Integration between stations follows the resulting piecewise linear surface. The target displacement mass must correspond to a draft within the offset table's range of 0 to 1.5T.

## Scope and limitations

The calculator derives hydrostatic properties from public parent-hull offsets. It represents no particular ship in service. For a specific vessel, use its hull lines, tank capacity tables and loading data to account for actual displacement, trim, heel, free surfaces, ballast tank levels, seawater density and hull deformation. This preliminary calculation assumes a symmetric hull upright in still water with zero trim and heel. It provides no finding on statutory stability or safety.

The source CSV identifies the Series 60 parent hull as DTMB 4210W with CB=0.60 and traces the offsets to Table 3 of F. H. Todd's DTMB Report 1712. The source notes describe transcription from two scans and item-by-item checks against page images. The limited decimal precision and finite number of stations and waterlines produce a small difference between the block coefficient reconstructed at the design waterline and the nominal `CB=0.60`. The cases distinguish the nominal target mass from the displacement computed from the discrete geometry. The nominal coefficient is only an approximation to the value implied by the tabulated points.

`oracle.py` rereads the pinned offsets CSV, performs an independent integration using 2-point Gauss-Legendre quadrature and solves for the target displacement by a separate bisection. `check.py` calls neither the runner nor the oracle. It checks mass closure, coefficient definitions, the GM/TPC/MCT relationships and material digests. The two cases use synthetic loading conditions scaled to this public parent hull. Neither contains measurements from a ship in service.

## Sources, licenses and integration

- F. H. Todd, *Series 60: Methodical Experiments with Models of Single-Screw Merchant Ships*, David Taylor Model Basin Report 1712, July 1963, DTIC accession AD0419990. The US government published the original report.
- `resources/series60_cb060_offsets.csv` is OpenNAOE's CC0-1.0 transcription. The file header identifies the source table, scans and transcription checks.
- The file has SHA-256 `721275d83a5b8ca15796027651361c5a332092932bcebc1aeb71d122bc61b586`. The runner and oracle check this digest before use.
- The component authors' Python code uses the MIT License. It requires only the Python 3.10+ standard library and no third-party distributions.

The current definition declares `resources/series60_cb060_offsets.csv` in its staged Python driver resources. Its content revision fixes the bytes identified above. Keep the declared resource path, license and attribution with an independently executed copy.
