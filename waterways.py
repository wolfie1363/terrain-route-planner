"""Rasterize mapped surface waterways intersecting the currently displayed area."""
import gzip
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
import time
from urllib.request import Request, urlopen

import numpy as np
from PIL import Image

TILE_URL = "https://vector.openstreetmap.org/shortbread_v1/{z}/{x}/{y}.mvt"
CACHE = Path.home() / ".cache" / "terrain-route-planner" / "shortbread_v1"


def visible_tiles(bounds):
    west, south, east, north = bounds
    def row(lat, n):
        return int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) * n / 2)
    # Request only the current view, keeping large-area loads bounded.
    for zoom in range(14, -1, -1):
        n = 2**zoom
        cols = range(int((west+180)*n/360), min(n-1, int((east+180)*n/360))+1)
        rows = range(row(north, n), row(south, n)+1)
        if len(cols)*len(rows) <= 16:
            return [(zoom, x, y) for x in cols for y in rows]


def get_tile(z, x, y):
    path = CACHE / str(z) / str(x) / f"{y}.mvt"
    if path.exists() and time.time()-path.stat().st_mtime < 7*86400:
        return path
    req = Request(TILE_URL.format(z=z,x=x,y=y), headers={
        "User-Agent": "TerrainRoutePlanner/1.0 (+https://github.com/wolfie1363/terrain-route-planner)"})
    with urlopen(req, timeout=12) as response:
        data = response.read()
    if data.startswith(b'\x1f\x8b'):
        data = gzip.decompress(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
        tmp = f.name
    os.replace(tmp, path)
    return path


def run(*args):
    return subprocess.run(args, check=True, capture_output=True, timeout=30).stdout


def channel_mask(bounds, grid):
    features = []
    tiles = visible_tiles(bounds)
    for z,x,y in tiles:
        path = get_tile(z,x,y)
        if not path.stat().st_size:
            continue
        opts = ["-oo", f"X={x}", "-oo", f"Y={y}", "-oo", f"Z={z}"]
        layers = run("ogrinfo", "-ro", *opts, str(path)).decode()
        for layer in ("water_lines", "water_polygons"):
            if f": {layer} (" not in layers:
                continue
            geo = run("ogr2ogr", "-f", "GeoJSON", "-t_srs", "EPSG:4326", *opts,
                      "/vsistdout/", str(path), layer)
            for f in json.loads(geo)["features"]:
                if not f["properties"].get("tunnel") and f["geometry"]:
                    features.append({"type":"Feature","properties":{},"geometry":f["geometry"]})
    if not features:
        return np.zeros((grid,grid), dtype=bool), tiles[0][0]
    with tempfile.TemporaryDirectory() as tmp:
        src, out = Path(tmp)/"water.geojson", Path(tmp)/"channels.tif"
        src.write_text(json.dumps({"type":"FeatureCollection","features":features}),encoding="utf-8")
        run("gdal_rasterize","-q","-at","-burn","1","-init","0","-ot","Byte","-te",
            *map(str,bounds),"-ts",str(grid),str(grid),str(src),str(out))
        with Image.open(out) as im:
            return np.array(im).astype(bool), tiles[0][0]
