# Inputs for the mass balance

The request supplies the mass, target mass fraction of the active ingredient, mixture density and target fill volume. The component includes no external formulations, chemical properties or raw material database. The example cases use synthetic values to check arithmetic. They make no claims about commercial formulations or measured products.

The calculation runs offline using the Python standard library. No external binary assets need to be pinned. The conversion `fill_mass_g = density_g_per_ml * fill_volume_ml` uses the supplied density. All active ingredient and batch quantities are accounted for by mass.
