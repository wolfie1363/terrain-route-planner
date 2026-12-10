"""Local terrain planner. Requires GDAL CLI, Pillow and NumPy."""
import json
import math
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import numpy as np
from PIL import Image
from waterways import channel_mask

ROOT = Path(__file__).resolve().parent
GRID = 128
SCALES = {1, 2, 4, 8, 16}


def tile_sources(bounds, layer):
    west, south, east, north = bounds
    step = 1 if layer == "height" else 3
    urls = []
    for y in range(math.floor(south / step) * step, math.ceil(north / step) * step, step):
        for x in range(math.floor(west / step) * step, math.ceil(east / step) * step, step):
            lat = f"{'N' if y >= 0 else 'S'}{abs(y):02}"
            lon = f"{'E' if x >= 0 else 'W'}{abs(x):03}"
            if layer == "height":
                name = f"Copernicus_DSM_COG_10_{lat}_00_{lon}_00_DEM"
                urls.append(f"https://copernicus-dem-30m.s3.amazonaws.com/{name}/{name}.tif")
            else:
                name = f"ESA_WorldCover_10m_2021_v200_{lat}{lon}_Map.tif"
                urls.append(f"https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/{name}")
    return urls


def read_layer(bounds, layer):
    height = layer == "height"
    # Sample land cover at multiple points per route cell to retain small water bodies.
    n = GRID if height else GRID * 8
    with tempfile.TemporaryDirectory() as tmp:
        output = Path(tmp) / "area.tif"
        cmd = ["gdalwarp", "-q", "--config", "GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR",
               "--config", "GDAL_HTTP_TIMEOUT", "15", "-ovr", "NONE", "-t_srs", "EPSG:4326",
               "-te", *map(str, bounds), "-ts", str(n), str(n), "-ot", "Float32" if height else "Byte",
               "-dstnodata", "-9999" if height else "0", "-r", "average" if height else "near",
               *["/vsicurl/" + u for u in tile_sources(bounds, layer)], str(output)]
        try:
            subprocess.run(cmd, check=True, capture_output=True, timeout=90)
        except (subprocess.SubprocessError, FileNotFoundError) as exc:
            source = "Elevation" if height else "Water"
            raise ValueError(f"{source} data unavailable for this area. Check coverage, connection and GDAL installation.") from exc
        with Image.open(output) as image:
            return np.array(image)


@lru_cache(maxsize=16)
def base_terrain(lat, lon, km):
    dy = km / (2 * 111.195)
    dx = dy / math.cos(math.radians(lat))
    bounds = (lon - dx, lat - dy, lon + dx, lat + dy)
    if bounds[0] < -180 or bounds[2] > 180 or bounds[1] < -60 or bounds[3] > 84:
        raise ValueError("Select an area between 60°S and 84°N that does not cross the date line.")
    with ThreadPoolExecutor(max_workers=2) as pool:
        h, cover = pool.map(lambda name: read_layer(bounds, name), ("height", "cover"))
    samples = cover.reshape(GRID, 8, GRID, 8)
    # Broad cover classes are proxies for footing. Average the sampled mix.
    factors = np.ones(256, dtype=np.float32)
    factors[[10, 20, 90, 95]] = [1.2, 1.5, 1.8, 1.8]
    land_cost = factors[samples].mean(axis=(1, 3))
    water = (samples == 80).any(axis=(1, 3))
    unknown = (samples == 0).any(axis=(1, 3)) | ~np.isfinite(h) | (h == -9999)
    mask = np.where(unknown, 2, water.astype(int))
    if np.all(unknown):
        raise ValueError("No usable elevation and water coverage in this area.")
    return dict(bounds=bounds, grid=GRID, meters=km*1000/GRID, heights=np.where(unknown, 0, h).astype(float).round(2).ravel().tolist(),
                landCost=land_cost.astype(float).round(3).ravel().tolist(), mask=mask.ravel().tolist())


@lru_cache(maxsize=16)
def combined_terrain(lat, lon, km):
    base = base_terrain(lat, lon, km)
    channels, zoom = channel_mask(base["bounds"], GRID)
    mask = np.array(base["mask"]).reshape(GRID, GRID)
    added = int(((mask == 0) & channels).sum())
    mask[(mask == 0) & channels] = 1
    return dict(base, mask=mask.ravel().tolist(), waterCoverage=(
        f"Satellite water + mapped waterways · {added} additional water cells. "
        + ("Some small streams may be generalized at this map width." if zoom < 14 else
           "Mapped channels may include seasonal streams.")))


def terrain(lat, lon, km):
    base = base_terrain(lat, lon, km)
    try:
        return combined_terrain(lat, lon, km)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Waterway layer unavailable: {exc}", flush=True)
        return dict(base, waterCoverage="Waterway layer unavailable. Only satellite water is used; rivers may be missing. Reload the area to retry.")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path in ("/", "/index.html"):
            self.reply(200, "text/html; charset=utf-8", (ROOT / "index.html").read_bytes())
        elif url.path == "/terrain":
            try:
                q = parse_qs(url.query)
                lat, lon, km = float(q["lat"][0]), float(q["lon"][0]), int(q["km"][0])
                if not (-60 < lat < 84 and -180 <= lon <= 180 and km in SCALES):
                    raise ValueError("Check coordinates and selected map width.")
                result = terrain(lat, lon, km)
                self.reply(200, "application/json", json.dumps(result).encode())
            except (KeyError, ValueError) as exc:
                self.reply(422, "application/json", json.dumps(dict(error=str(exc))).encode())
        else:
            self.send_error(404)

    def reply(self, status, mime, data):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    print(f"Open http://localhost:{args.port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
