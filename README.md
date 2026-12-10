# Terrain route planner

Compare walking routes around a user-selected start. Enter decimal latitude and longitude, choose a 1–16 km map width, then tap the map or enter a pickup coordinate. Changing scale keeps the same geographic pickup. Routing uses a fixed 7.8125 m ground spacing across all five extents. Widths of 1–16 km contain 128–2048 cells per side. Larger views take longer and use more memory. Source elevation remains approximately 30 m.

## Run locally

Install Python 3.10+ and the GDAL command-line tools (including `gdalwarp` with HTTPS support). From this directory run:

```sh
python -m pip install numpy Pillow
python server.py
```

Open http://localhost:8000. Loading a new area requires internet access. The local server reads public elevation and land-cover data and caches the two most recent areas in memory. The map and routing controls operate in your browser. The server binds to loopback.

## Data and model

Copernicus DEM GLO-30 supplies surface elevation. ESA WorldCover 2021 v200 (CC BY 4.0) supplies mapped permanent water, class 80. The server samples land cover on an 8 × 8 subgrid per routing cell. A cell with any sampled water receives a 100× planning penalty by default, or can be blocked. Both alternatives honor this setting. The reported water distance is exposure to flagged cells, not measured channel width. Missing data is also blocked. This can miss narrow streams and can expand shorelines. The app does not model bridges, seasonal flows, land access or field conditions.

Dijkstra searches eight neighbors, excluding diagonal shortcuts across blocked corners. The weighted step cost is horizontal distance × (1 + slope weight × grade²) × mean endpoint terrain factor. Distance is approximated in a local grid centered on the start. Areas must lie between 60°S and 84°N, within the source coverage and on one side of the international date line. Unavailable tiles produce a coverage error.

The background selector displays elevation or georeferenced Esri World Imagery with the same routing costs. Imagery requires internet access and does not affect route cost. At 1 km map width a routing cell is 7.8 m across. The underlying GLO-30 surface elevation still has about 30 m horizontal spacing. Sub-cell ledges, especially under canopy, may be absent in both views.

Land-cover defaults use grass as a 1× reference, tree cover 1.2×, shrubland 1.5× and wetlands/mangroves 1.8×. Other land stays at baseline. The slider blends these factors toward 1×. The mapping to WorldCover is a modeling assumption informed by [published walking research](https://doi.org/10.1371/journal.pone.0228682) and [terrain coefficients](https://www.govinfo.gov/content/pkg/GOVPUB-D104-PURL-gpo13946/pdf/GOVPUB-D104-PURL-gpo13946.pdf#page=42). These scores rank routes rather than estimating calories or minutes.

River and stream continuity comes from [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via the Shortbread water_lines and water_polygons layers. All routing cells touched by a mapped surface channel use the water policy. This can overstate the width of narrow channels. Missing terrain stays blocked. The planner caches tiles for seven days and reports satellite-only fallback when channel data is unavailable. GDAL must include the MVT driver, ogrinfo, ogr2ogr, and gdal_rasterize.

Elevation shows the blue water mask. Satellite imagery shows blue dots at the weighted route’s transitions into and out of mapped water. Weighted route segments are colored by absolute grade in both views.
