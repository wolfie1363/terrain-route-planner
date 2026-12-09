# Terrain route planner

Compare walking routes around a user-selected start. Enter decimal latitude and longitude, choose a 1–16 km map width, then tap the map or enter a pickup coordinate. Changing scale keeps the same geographic pickup. The 64 × 64 grid adapts to the map width.

## Run locally

Install Python 3.10+ and the GDAL command-line tools (including `gdalwarp` with HTTPS support). From this directory run:

```sh
python -m pip install numpy Pillow
python server.py
```

Open http://localhost:8000. Loading a new area requires internet access. The local server reads public elevation and land-cover data and caches the last 16 areas in memory. The map and routing controls operate in your browser. The server binds to loopback.

## Data and model

Copernicus DEM GLO-30 supplies surface elevation. ESA WorldCover 2021 v200 (CC BY 4.0) supplies mapped permanent water, class 80. The server samples land cover on an 8 × 8 subgrid per routing cell. A cell with any sampled water is blocked. Missing data is also blocked. This can miss narrow streams and can expand shorelines. The app does not model bridges, seasonal flows, land access or field conditions.

Dijkstra searches eight neighbors, excluding diagonal shortcuts across blocked corners. The weighted step cost is horizontal distance × (1 + slope weight × grade²). Distance is approximated in a local grid centered on the start. Areas must lie between 60°S and 84°N, within the source coverage and on one side of the international date line. Unavailable tiles produce a coverage error.
