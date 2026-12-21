"""Cache a small area of the two Planetary Computer Sentinel-1 RTC acquisitions."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import time
from urllib.request import urlopen

import rasterio as rio
from rasterio.transform import Affine
from rasterio.warp import transform_bounds
from rasterio.windows import from_bounds

ROOT = Path(__file__).parent
BBOX = (-117.85, 35.45, -117.31, 35.97)
QUERY = ("https://planetarycomputer.microsoft.com/api/stac/v1/search?"
         "collections=sentinel-1-rtc&bbox=-117.84,35.46,-117.32,35.96"
         "&datetime=2019-07-04T00:00:00Z/2019-07-17T00:00:00Z&limit=60")
TOKEN_API = ("https://planetarycomputer.microsoft.com/api/sas/v1/token/"
             "sentinel1euwestrtc/sentinel1-grd-rtc")


def load_json(url):
    with urlopen(url, timeout=30) as response:
        return json.load(response)


def fetch_once(task):
    when, band, url = task
    output = ROOT / f"{when}_{band}_rtc.tif"
    if output.exists():
        print(output.name, "cached", flush=True)
        return
    signed = url + "?" + TOKEN
    with rio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="4",
                 GDAL_HTTP_TIMEOUT="45", GDAL_HTTP_RETRY_CODES="ALL",
                 GDAL_HTTP_MULTIRANGE="SERIAL", CPL_VSIL_CURL_CHUNK_SIZE="32768"):
        with rio.open(signed) as src:
            win = from_bounds(*transform_bounds("EPSG:4326", src.crs, *BBOX),
                              transform=src.transform).round_offsets().round_lengths()
            # Use the public 4× overview to limit remote range reads.
            shape = round(win.height / 4), round(win.width / 4)
            values = src.read(1, window=win, out_shape=shape, masked=True)
            transform = src.window_transform(win) * Affine.scale(win.width / shape[1],
                                                                  win.height / shape[0])
            profile = dict(driver="GTiff", width=values.shape[1], height=values.shape[0],
                           dtype="float32", count=1, crs=src.crs, nodata=-9999,
                           compress="deflate", predictor=3, transform=transform)
    with rio.open(output, "w", **profile) as dst:
        dst.write(values.astype("float32").filled(-9999), 1)
    print(output.name, values.shape, values.min(), values.max(), flush=True)


def fetch(task):
    for attempt in range(3):
        try:
            return fetch_once(task)
        except rio.errors.RasterioError:
            print(task[:2], "retry", attempt + 1, flush=True)
            time.sleep(1)
    raise RuntimeError(f"Could not read RTC window {task[:2]}")


if __name__ == "__main__":
    TOKEN = load_json(TOKEN_API)["token"].lstrip("?")
    features = load_json(QUERY)["features"]
    scenes = {f["properties"]["datetime"][:10]: f for f in features
              if f["properties"]["sat:relative_orbit"] == 71}
    jobs = [(tag, band, scenes[date]["assets"][band]["href"])
            for tag, date in [("before", "2019-07-04"), ("after", "2019-07-16")]
            for band in ("vv", "vh")]
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(fetch, jobs))
