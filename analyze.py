"""Ridgecrest analysis, GEE upload inputs, figures and statistics."""
from pathlib import Path
import csv
import json
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.font_manager import FontProperties
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter
import numpy as np
from PIL import Image
from pyproj import Transformer
import rasterio as rio
from rasterio.transform import from_origin, from_bounds
from rasterio.warp import reproject, transform_bounds, Resampling

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "analysis"
OUT.mkdir(exist_ok=True)
WEST, SOUTH, EAST, NORTH = BOUNDS = (-117.84, 35.46, -117.32, 35.96)
REF = (-117.815, 35.47, -117.785, 35.495)
A, B = (-117.79, 35.62), (-117.40, 35.81)
UTM = "EPSG:32611"
WGS = "EPSG:4326"
PIX = 30
WAVE = 0.055465763
NODATA = -9999
XMIN, YMIN, XMAX, YMAX = transform_bounds(WGS, UTM, *BOUNDS)
XMIN, YMIN = [math.floor(v / PIX) * PIX for v in (XMIN, YMIN)]
XMAX, YMAX = [math.ceil(v / PIX) * PIX for v in (XMAX, YMAX)]
GRID = from_origin(XMIN, YMAX, PIX, PIX)
H, W = round((YMAX - YMIN) / PIX), round((XMAX - XMIN) / PIX)
Y, X = np.indices((H, W), dtype=np.float64)
X = XMIN + (X + 0.5) * PIX
Y = YMAX - (Y + 0.5) * PIX
to_utm = Transformer.from_crs(WGS, UTM, always_xy=True).transform
to_wgs = Transformer.from_crs(UTM, WGS, always_xy=True).transform
LON, LAT = to_wgs(X, Y)
ROI = (LON >= WEST) & (LON <= EAST) & (LAT >= SOUTH) & (LAT <= NORTH)
REFERENCE = (LON >= REF[0]) & (LON <= REF[2]) & (LAT >= REF[1]) & (LAT <= REF[3])
ZH = FontProperties(fname="C:/Windows/Fonts/msjh.ttc")
DIV = "RdBu_r"
CLASS_LABELS = ["僅振幅變化", "僅 LOS 位移", "兩種訊號皆達門檻"]
CLASS_COLORS = ["#ed9932", "#596ac2", "#d53555"]
EXTENT = [XMIN, XMAX, YMIN, YMAX]


def grid_read(path, resampling=Resampling.nearest, band=1):
    with rio.open(path) as src:
        source = src.read(band, masked=True).astype("float32").filled(np.nan)
        z = np.full((H, W), np.nan, dtype="float32")
        reproject(source, z, src_transform=src.transform, src_crs=src.crs, src_nodata=np.nan,
                  dst_transform=GRID, dst_crs=UTM, dst_nodata=np.nan, resampling=resampling)
    z[~ROI] = np.nan
    return z


def write_raster(path, items):
    with rio.open(path, "w", driver="GTiff", height=H, width=W, count=len(items),
                  dtype="float32", crs=UTM, transform=GRID, nodata=NODATA, tiled=True,
                  compress="deflate", predictor=3) as dst:
        for i, (label, data) in enumerate(items.items(), 1):
            dst.write(np.where(np.isfinite(data), data, NODATA).astype("float32"), i)
            dst.set_band_description(i, label)


def filtered_db(path):
    values = grid_read(path)
    values[values <= 0] = np.nan
    pad = np.pad(values, 1, constant_values=np.nan)
    neighbors = np.lib.stride_tricks.sliding_window_view(pad, (3, 3))
    filtered = np.full_like(values, np.nan)
    valid = np.isfinite(values)
    filtered[valid] = 10 * np.log10(np.nanmedian(neighbors[valid], axis=(1, 2)))
    return filtered


def stretch(x, lower, upper):
    return np.clip((x - lower) / (upper - lower), 0, 1)


def rgb(vv, vh):
    image = np.stack([stretch(vv, -24, 0), stretch(vh, -32, -7),
                      stretch(vv - vh, 0, 18), np.isfinite(vv) & np.isfinite(vh)], axis=-1)
    return np.nan_to_num(image)


def cartography(ax, title, gridlines=True):
    ax.set_title(title, fontproperties=ZH, fontsize=11, loc="left", pad=6)
    ax.set_xlim(XMIN, XMAX)
    ax.set_ylim(YMIN, YMAX)
    ax.set_aspect("equal")
    cx = (XMIN + XMAX) / 2
    cy = (YMIN + YMAX) / 2
    llx, lly = [-117.8, -117.6, -117.4], [35.5, 35.7, 35.9]
    flat_lon, flat_lat = to_wgs(cx, cy)
    tx = [to_utm(v, flat_lat)[0] for v in llx]
    ty = [to_utm(flat_lon, v)[1] for v in lly]
    ax.set_xticks(tx, [f"{abs(v):.1f}°W" for v in llx], fontsize=7)
    ax.set_yticks(ty, [f"{v:.1f}°N" for v in lly], fontsize=7)
    if gridlines:
        ax.grid(color="#c7cbd0", alpha=0.38, linewidth=0.55)
    for spine in ax.spines.values():
        spine.set_color("#bbc2ce")


def show(ax, z, title, cmap=None, limits=None, cb_label=None):
    handle = ax.imshow(z, extent=EXTENT, cmap=cmap, interpolation="nearest",
                       vmin=limits[0] if limits else None, vmax=limits[1] if limits else None)
    cartography(ax, title)
    if cb_label:
        cb = ax.figure.colorbar(handle, ax=ax, orientation="horizontal", fraction=0.055,
                                pad=0.10, aspect=24)
        cb.ax.tick_params(labelsize=7)
        cb.set_label(cb_label, fontsize=7)


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def base(ax):
    image = ROOT / "hillshade.png"
    if image.exists():
        src = np.asarray(Image.open(image).convert("L"))
        shade = np.full((H, W), np.nan, dtype="float32")
        reproject(src, shade, src_transform=from_bounds(*BOUNDS, src.shape[1], src.shape[0]),
                  src_crs=WGS, dst_transform=GRID, dst_crs=UTM, dst_nodata=np.nan,
                  resampling=Resampling.bilinear)
        ax.imshow(shade, extent=EXTENT, cmap="gray", vmin=0, vmax=255, alpha=0.55)


def finite_stats(data, mask):
    vals = data[mask & np.isfinite(data)]
    if not vals.size:
        return None
    return {k: float(v) for k, v in zip(("min", "p05", "median", "p95", "max"),
            np.percentile(vals, [0, 5, 50, 95, 100]))}


def positions():
    csv_path = next(ROOT.glob("usgs-field/**/Ridgecrest*.csv"))
    with csv_path.open(encoding="utf-8-sig", errors="replace") as stream:
        rows = list(csv.DictReader(stream))
    keys = ["intid", "latitude", "longitude", "source", "sense", "horiz_offset_pref"]
    order = {"19": "P1", "11274": "P2", "10167": "P3"}
    sites = sorted([dict({k: row[k] for k in keys}, site=order[row["intid"]])
                    for row in rows if row["intid"] in order], key=lambda row: row["site"])
    features = [{"type": "Feature", "geometry": {"type": "Point",
                 "coordinates": [float(s["longitude"]), float(s["latitude"])]},
                 "properties": s.copy()} for s in sites]
    (OUT / "field_validation.geojson").write_text(json.dumps({"type": "FeatureCollection",
        "features": features}, indent=2), encoding="utf-8")
    return sites


def percentile(values, q):
    return float(np.nanpercentile(values, q))


def run():
    gee_result = ROOT / "ridgecrest_gee_results.tif"
    use_gee = gee_result.exists()
    if use_gee:
        (before_vv, before_vh, after_vv, after_vh, dv, dh,
         phase, coherence, wrapped, los, cls) = [grid_read(gee_result, band=i) for i in range(1, 12)]
    else:
        gfiles = [ROOT / f"{tag}_{pol}_rtc.tif" for tag in ("before", "after") for pol in ("vv", "vh")]
        before_vv, before_vh, after_vv, after_vh = [filtered_db(path) for path in gfiles]
        dv, dh = after_vv - before_vv, after_vh - before_vh
        ifg_dir = ROOT / "hyp3"
        unwrapped = next((p for p in ifg_dir.glob("*unw_phase.tif")
                          if "20190704" in str(p) and "20190716" in str(p)), None)
        if unwrapped is None:
            raise FileNotFoundError("Put the July 4–16 ASF HyP3 sample TIFFs in hyp3/")
        phase = grid_read(unwrapped)
        coherence = grid_read(next(unwrapped.parent.glob("*corr.tif")))
        wrapped = grid_read(next(unwrapped.parent.glob("*wrapped_phase.tif")))
    change = np.maximum(np.abs(dv), np.abs(dh))
    source = "ASF HyP3 GAMMA"
    phase[(coherence <= 0) | (phase == 0)] = np.nan
    wrapped[~np.isfinite(coherence) | (coherence <= 0)] = np.nan
    coherence[(coherence <= 0) | (coherence > 1)] = np.nan
    factor = -100 * WAVE / (4 * math.pi)
    raw_los = phase * factor
    reliable = coherence >= 0.35
    if use_gee:
        ref = float(np.nanmedian(raw_los - los))
        if not set(np.unique(cls[np.isfinite(cls)])).issubset({0, 1, 2, 3}):
            raise ValueError("Unexpected class values in the Earth Engine export")
    else:
        ref = float(np.nanmedian(np.where(reliable & REFERENCE, raw_los, np.nan)))
        los = np.where(reliable, raw_los - ref, np.nan)
        comparable = np.isfinite(change) & np.isfinite(los)
        cls = np.where(comparable, (change >= 2).astype(int) + (np.abs(los) >= 15).astype(int) * 2, np.nan)
    areas = [float(np.sum(cls == i) * PIX * PIX / 1e6) for i in range(4)]
    stats = {"insar_source": source, "gee": use_gee, "reference_cm": ref, "valid_km2": sum(areas),
             "roi_km2": float(np.sum(ROI) * PIX * PIX / 1e6), "areas_km2": areas,
             "maximum_abs_cm": float(np.nanmax(np.abs(los))), "minimum_cm": float(np.nanmin(los)),
             "maximum_cm": float(np.nanmax(los)), "p99_abs_cm": percentile(np.abs(los), 99),
             "ref_amp95_db": percentile(change[REFERENCE], 95),
             "ref_los95_cm": percentile(np.abs(los[REFERENCE]), 95),
             "threshold_areas": [[g, t, float(np.sum((coherence >= g) &
                  (np.abs(raw_los - ref) >= t)) * PIX * PIX / 1e6)]
                  for g in (0.30, 0.35, 0.45) for t in (10, 15, 25)]}
    if use_gee:
        console_path = ROOT / "gee_console.json"
        if console_path.exists():
            console = json.loads(console_path.read_text(encoding="utf-8"))
            if abs(stats["maximum_abs_cm"] - console["maximum_abs_cm"]) > 0.1:
                raise ValueError("The downloaded LOS raster differs from the Earth Engine console")
            if max(abs(raster - server) for raster, server in zip(areas, console["areas_km2"])) > 2:
                raise ValueError("The downloaded classification differs from the Earth Engine console")
            stats.update(console)
        stats["valid_km2"] = sum(stats["areas_km2"])
        stats["three_db_overlap_km2"] = float(np.sum((cls >= 2) & (change >= 3)) * PIX * PIX / 1e6)
    if not use_gee:
        write_raster(OUT / "ridgecrest_insar_upload.tif",
                     {"phase_raw": phase, "coherence": coherence, "wrapped": wrapped})

    sites = positions()
    for s in sites:
        px, py = to_utm(float(s["longitude"]), float(s["latitude"]))
        mask = ((X - px)**2 + (Y - py)**2) <= 150**2
        s.update({name: finite_stats(arr, mask) for name, arr in
                  (("dVV", dv), ("dVH", dh), ("coherence", coherence), ("los", los))})
        s["los_pixels"] = int(np.sum(mask & np.isfinite(los)))
        medians = stats.get("field_medians", {}).get(s["site"], {})
        for key, median in medians.items():
            if median is not None:
                s[key]["median"] = median
    stats["sites"] = sites

    start, end = np.array(to_utm(*A)), np.array(to_utm(*B))
    length = float(np.linalg.norm(end - start))
    distance = np.arange(0, length, 30)
    pts = start + (end - start) * (distance / length)[:, None]
    col = ((pts[:, 0] - XMIN) / PIX).astype(int)
    row = ((YMAX - pts[:, 1]) / PIX).astype(int)
    trace, trace_phase = los[row, col], phase[row, col]
    trace_wrapped = wrapped[row, col]
    candidates = []
    edges = np.flatnonzero(np.diff(np.r_[False, np.isfinite(trace), False]))
    for lo, hi in edges.reshape(-1, 2):
        if hi - lo < 20:
            continue
        cycle = np.floor((trace_phase[lo:hi] + np.pi) / (2 * np.pi))
        imin, imax = int(np.argmin(trace[lo:hi])) + lo, int(np.argmax(trace[lo:hi])) + lo
        f_count = int(abs(cycle[imax - lo] - cycle[imin - lo]))
        candidates.append((f_count, min(imin, imax), max(imin, imax)))
    if candidates:
        f_count, fi, fj = max(candidates)
        stats["fringe"] = {"count": f_count, "approx_cm": f_count * WAVE * 50,
            "exact_cm": float(abs(trace[fi] - trace[fj])), "start_km": distance[fi] / 1000,
            "end_km": distance[fj] / 1000, "signed_cm": float(trace[fj] - trace[fi])}
    with (OUT / "profile.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["distance_km", "los_cm", "coherence", "wrapped_rad"])
        writer.writerows(zip(distance / 1000, trace, coherence[row, col], trace_wrapped))

    fig, axes = plt.subplots(2, 3, figsize=(10, 7.5), layout="constrained")
    for i, (vv, vh, label) in enumerate(((before_vv, before_vh, "震前 07/04"), (after_vv, after_vh, "震後 07/16"))):
        show(axes[i, 0], vv, f"{label}｜VV", "gray", (-24, 0), "dB")
        show(axes[i, 1], vh, f"{label}｜VH", "gray", (-32, -7), "dB")
        show(axes[i, 2], rgb(vv, vh), f"{label}｜假色")
    save(fig, "backscatter")

    fig, axes = plt.subplots(2, 2, figsize=(8, 8), layout="constrained")
    show(axes[0, 0], dv, "A　VV 後向散射差值", DIV, (-5, 5), "dB")
    show(axes[0, 1], dh, "B　VH 後向散射差值", DIV, (-5, 5), "dB")
    show(axes[1, 0], wrapped, "C　包裹干涉相位", "twilight", (-np.pi, np.pi), "rad")
    show(axes[1, 1], coherence, "D　干涉同調性", "magma", (0, 1), "0–1")
    save(fig, "compare")

    fig, axes = plt.subplots(1, 2, figsize=(10, 5.1), layout="constrained")
    ax = axes[0]
    base(ax)
    ax.imshow(np.where(cls > 0, cls, np.nan), extent=EXTENT, origin="upper",
              interpolation="nearest", cmap=ListedColormap(CLASS_COLORS), vmin=0.5, vmax=3.5, alpha=0.76)
    cartography(ax, "A　雷達共同分析區的變化分類")
    ax.legend(handles=[Patch(color=col, label=label) for col, label in zip(CLASS_COLORS, CLASS_LABELS)],
              loc="upper right", prop=FontProperties(fname=ZH.get_file(), size=8))
    x, y = to_utm(-117.67, 35.51)
    ax.plot([x, x+5000], [y, y], color="#172630", lw=2.4)
    ax.text(x+2500, y+650, "5 km", ha="center", fontsize=8, color="#172630")
    ax.annotate("N", xy=(0.085, 0.93), xytext=(0.085, 0.82), xycoords="axes fraction",
                ha="center", arrowprops={"arrowstyle": "->", "color": "#172630"}, fontsize=9)
    ax.plot(pts[:, 0], pts[:, 1], color="white", linewidth=1.8)
    ax.plot(pts[:, 0], pts[:, 1], color="#16252e", linewidth=0.8, linestyle="--")
    for i, xy in enumerate([start, end]):
        ax.annotate("AB"[i], xy, xytext=(4, 4), textcoords="offset points", fontsize=8,
                    bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.78})
    for s in sites:
        px, py = to_utm(float(s["longitude"]), float(s["latitude"]))
        ax.scatter(px, py, s=23, facecolors="#35fee1", edgecolors="#183444", linewidths=0.8, zorder=10)
        ax.annotate(s["site"], (px, py), xytext=(5, 5), textcoords="offset points", fontsize=8,
                    bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.78})
    for name, coord in [("Ridgecrest", (-117.67,35.59)), ("Trona", (-117.39,35.763))]:
        ax.annotate(name, to_utm(*coord), fontsize=7,
                    bbox={"facecolor":"white", "edgecolor":"none", "alpha":0.7})
    show(axes[1], los, "B　相對 LOS 位移", DIV, (-70, 70), "cm")
    axes[1].plot(pts[:, 0], pts[:, 1], color="#20222b", lw=0.9, linestyle="--")
    save(fig, "damage")

    fig, (ap, ah) = plt.subplots(1, 2, figsize=(10, 3.3), layout="constrained")
    ap.plot(distance/1000, trace, color="#234780", linewidth=1)
    ap.axhline(0, linewidth=0.6, color="#84909e")
    ap.set(xlabel="A – B (km)", ylabel="LOS (cm)")
    ap.set_title("A　跨破裂帶地表位移剖面", fontproperties=ZH, loc="left", fontsize=11)
    if candidates:
        ap.axvspan(distance[fi]/1000, distance[fj]/1000, alpha=0.13, color="#e09e35")
    bins = np.arange(0, 8.01, 0.10)
    for arr, label, colr in ((change[ROI], "AOI", "#4a62a4"),
                             (change[REFERENCE], "Reference area", "#d67837")):
        ah.hist(arr[np.isfinite(arr)], bins=bins, density=True, histtype="step", linewidth=1.3,
                label=label, color=colr)
    ah.axvline(2, color="#ac2d49", linestyle="--", linewidth=1, label="2 dB")
    ah.set(xlabel="max(|ΔVV|, |ΔVH|), dB", ylabel="Density")
    ah.set_title("B　振幅門檻檢查", fontproperties=ZH, loc="left", fontsize=11)
    ah.legend(fontsize=7)
    for ax in (ap, ah):
        ax.grid(color="#e5e8eb", linewidth=0.6)
    save(fig, "profile")
    (OUT / "stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(stats, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    run()
