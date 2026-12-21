from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlretrieve
import shutil
import time

import rasterio as rio
from rasterio.warp import transform_bounds
from rasterio.windows import from_bounds

root = Path(__file__).parent / "hyp3"
root.mkdir(exist_ok=True)
stem = "S1AA_20190704T135158_20190716T135159_VVP012_INT80_G_ueF_3930"
base = "https://hyp3-examples.s3.amazonaws.com/InSAR_GAMMA/Ridgecrest/"
bounds = (-117.85, 35.45, -117.31, 35.97)


def download(item):
    name = stem + item
    url = f"{base}{stem}/{name}"
    dst = root / name
    if not item.endswith(".tif"):
        urlretrieve(url, dst)
        return
    for _ in range(2):
        try:
            with rio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="40",
                         GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_CODES="ALL"):
                with rio.open(url) as src:
                    window = from_bounds(*transform_bounds("EPSG:4326", src.crs, *bounds),
                                         transform=src.transform).round_offsets().round_lengths()
                    data = src.read(1, window=window)
                    profile = dict(driver="GTiff", width=data.shape[1], height=data.shape[0],
                                   count=1, dtype=data.dtype, crs=src.crs, nodata=src.nodata,
                                   transform=src.window_transform(window), compress="deflate")
                with rio.open(dst, "w", **profile) as out:
                    out.write(data, 1)
            print(name, data.shape, flush=True)
            return
        except rio.errors.RasterioError:
            time.sleep(1)
    # Use an ordinary fetch if the provider's tiled ranged read fails.
    urlretrieve(url, dst)
    print("Fetched complete", name, flush=True)


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(download, ["_corr.tif", "_unw_phase.tif", "_wrapped_phase.tif",
                                 "_water_mask.tif", ".README.md.txt"]))
