"""Robust fallback for interrupted HTTP range reads of the RTC overview."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import math
import subprocess
from urllib.request import Request, urlopen
import time

import rasterio as rio
from rasterio.transform import Affine
from rasterio.warp import transform_bounds
from rasterio.windows import from_bounds
import tifffile

ROOT = Path(__file__).parent
TILES = ROOT / "tiles"
TILES.mkdir(exist_ok=True)
BBOX = (-117.85, 35.45, -117.31, 35.97)


def read_range(url, start, end, path):
    if path.exists() and path.stat().st_size == end - start:
        return path
    for _ in range(6):
        try:
            offset = path.stat().st_size if path.exists() else 0
            if offset == end - start:
                return path
            req = Request(url, headers={"Range": f"bytes={start+offset}-{end-1}"})
            with urlopen(req, timeout=40) as response:
                if response.status != 206:
                    raise OSError("Expected HTTP range response")
                with path.open("ab") as f:
                    while data := response.read(65536):
                        f.write(data)
            if path.stat().st_size == end - start:
                return path
        except OSError:
            time.sleep(1)
    raise IOError(f"Incomplete block {path.name}")


def get_scene(scene, band, label, token):
    base = f"{label}_{band}"
    output = ROOT / f"{base}_rtc.tif"
    if output.exists():
        return
    url = scene["assets"][band]["href"] + "?" + token
    header = read_range(url, 0, 524288, TILES / f"{base}_header")
    props = scene["properties"]
    transform = Affine(*props["proj:transform"][:6])
    crs = f"EPSG:{props['proj:epsg']}"
    win = from_bounds(*transform_bounds("EPSG:4326", crs, *BBOX), transform=transform)
    with tifffile.TiffFile(header) as file:
        page = file.pages[2]
        dx, dy = page.tilewidth, page.tilelength
        cols = math.ceil(page.imagewidth / dx)
        native_y, native_x = file.pages[0].shape
        scale_x, scale_y = native_x / page.imagewidth, native_y / page.imagelength
        geo_transform = transform * Affine.scale(scale_x, scale_y)
        x0 = math.floor(win.col_off / scale_x)
        y0 = math.floor(win.row_off / scale_y)
        x1 = math.ceil((win.col_off + win.width) / scale_x)
        y1 = math.ceil((win.row_off + win.height) / scale_y)
        tiles = [y * cols + x for y in range(y0//dy, (y1-1)//dy + 1)
                 for x in range(x0//dx, (x1-1)//dx + 1)]
        parts = [(page.dataoffsets[k], page.databytecounts[k], TILES / f"{base}_{k}") for k in tiles]
    print(base, len(parts), sum(n for _, n, _ in parts), flush=True)
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(lambda part: read_range(url, part[0], part[0]+part[1], part[2]), parts))
    sparse = TILES / f"{base}_partial.tif"
    sparse.touch()
    subprocess.run(["fsutil", "sparse", "setflag", str(sparse)], check=True, capture_output=True)
    with sparse.open("r+b") as out:
        out.write(header.read_bytes())
        for offset, _, path in parts:
            out.seek(offset)
            out.write(path.read_bytes())
    with rio.open(f"GTIFF_DIR:3:{sparse}") as ds:
        data = ds.read(1, window=rio.windows.Window(x0, y0, x1-x0, y1-y0))
    with rio.open(output, "w", driver="GTiff", width=x1-x0, height=y1-y0,
                  count=1, dtype="float32", crs=crs, nodata=-9999,
                  transform=geo_transform*Affine.translation(x0,y0), compress="deflate",
                  predictor=3) as dst:
        dst.write(data, 1)
    print("Saved", base, data.shape, flush=True)


if __name__ == "__main__":
    with urlopen("https://planetarycomputer.microsoft.com/api/sas/v1/token/"
                 "sentinel1euwestrtc/sentinel1-grd-rtc", timeout=15) as resp:
        token = json.load(resp)["token"].lstrip("?")
    feats = json.loads((ROOT / "pc-rtc.json").read_text())["features"]
    scenes = {f["properties"]["datetime"][:10]: f for f in feats
              if f["properties"]["sat:relative_orbit"] == 71}
    jobs = [(scenes[date], band, label, token)
            for label, date in (("before", "2019-07-04"), ("after", "2019-07-16"))
            for band in ("vv", "vh")]
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda job: get_scene(*job), jobs))
