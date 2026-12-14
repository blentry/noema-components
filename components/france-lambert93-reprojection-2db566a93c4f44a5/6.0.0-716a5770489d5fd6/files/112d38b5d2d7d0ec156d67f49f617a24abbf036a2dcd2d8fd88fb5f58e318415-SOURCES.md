# Source features and pinning

Natural Earth vector release tag `v5.1.2`, git commit `f1890d9f152c896d250a77557a5751a93d494776`. The source collections are public domain.

- `ne_10m_admin_0_countries.geojson`, original SHA-256 `239eec57ac17f100a11e2536cffc56752c318b50ae765b0918ff7aab4ce8f255`. `france-metropolitan.geojson` selects all 10 France multipart components whose centroids fall in longitude -6..10 and latitude 41..52, retaining metropolitan France and Corsica while excluding French Guiana and other overseas regions. Its SHA-256 is `d9ca36411483bdf9bf4d6f2ca850a28e3da8a94690b2e4e4c18f83377990077a`.
- `ne_10m_populated_places_simple.geojson`, original SHA-256 `fd3fa867a320cbd5c5b6bb5bc550afeec2939fb2cef688e508007282a55ac42f`. `france-cities.geojson` contains exactly the France records named Paris, Lille, and Lyon, retaining their Natural Earth feature ids. Its SHA-256 is `8492261c03cc0f7bf9f0c344e9bca363c6ee176005ff61e0f49cd6caac7997a9`.
- Output target: RGF93 v1 / Lambert-93, EPSG:2154. Reprojection uses longitude-latitude axis order via `always_xy=True`.

Both small filtered GeoJSON fixtures are bundled in `resources/`; the original full source collections were used for extraction and need not be fetched to replay the component. The actual GeoPackage qualification product is `outputs/france-metropolitan-2154.gpkg`.
