# 2019 Ridgecrest 地震序列

使用 Sentinel-1 兩期雙極化影像與一組降軌干涉產品，比較南加州 Ridgecrest 地震序列的散射變化和相對 LOS 位移。兩期影像為 2019-07-04 與 2019-07-16，同為 Sentinel-1A、IW、降軌、相對軌道 71，垂直基線 ASF +30 m，時間基線 12 天。

## 在 Google Earth Engine 重現課程指定分析

1. 開啟 [Earth Engine Code Editor](https://code.earthengine.google.com/)，選擇已有 Earth Engine 使用權限的 Google Cloud 專案。在 Assets → New → GeoTIFF 上傳 `ridgecrest_insar_upload.tif`，設定缺值 `-9999`。金字塔採樣用 Sample，避免把包裹相位直接線性平均。波段順序為解纏相位（rad）、同調性（0–1）、包裹相位（rad）。
2. 開新 Script，貼上 `ridgecrest_gee.js`。本次使用的 Asset ID 是 `projects/ridgecrest-earthquake-homework/assets/ridgecrest_insar_upload`。若在自己的專案重現，將 `insarAsset` 改為上一步匯入後的完整 ID。程式內已列出三筆 USGS 觀測點的座標與編號。
3. 按 Run。到 Console 核對兩期場景 ID、參考區統計、最大 LOS、面積、門檻敏感度、剖面和三處驗證。Layers 可切換原始 VV／VH、假色、差值、相位、同調性、LOS 與變化分類。
4. 將 `makeExports` 設成 `true`，在 Tasks 啟動 `ridgecrest_gee_results`。從 Drive 的 `Ridgecrest_EE` 資料夾取得 11 波段 GeoTIFF。波段順序為震前 VV、VH，震後 VV、VH，VV 與 VH 的震後減震前，解纏相位、同調性、原始包裹相位、相對 LOS 和四類分類。統一使用 30 m UTM 11N 格網。
5. 將腳本、README 和必要的重現程式放到 GitHub，將專案網址填入 PDF 封面。USGS 三個樣點已內嵌在 GEE 程式。原始 SLC、整景 GeoTIFF 和匯出的 11 波段成果留在資料服務或本機。

## 資料與符號

| 資料 | 來源與用途 |
| --- | --- |
| `COPERNICUS/S1_GRD_FLOAT` | [Google Earth Engine Sentinel-1 指南](https://developers.google.com/earth-engine/guides/sentinel1)。VV/VH 線性 σ⁰，套用 3×3 中值並轉 dB。 |
| ASF HyP3 範例 3930 | [Exploring Sentinel-1 InSAR](https://storymaps.arcgis.com/stories/8be186e4125741518118d0102e6835e5)。公開 GAMMA 產品中的 `_unw_phase.tif`、`_corr.tif`、`_wrapped_phase.tif`。InSAR 原始間距 80 m。 |
| Sentinel-1 RTC | [Microsoft Planetary Computer](https://planetarycomputer.microsoft.com/dataset/sentinel-1-rtc)。提供同一 GRD 日期和軌道的 RTC γ⁰ 概覽圖塊，僅供選擇性本機比對。 |
| USGS 獨立觀測 | [Ponti et al. 地表破裂調查](https://doi.org/10.5066/P9BZ5IJ9)。現地點位 19、11274、10167，水平偏移 8、119、110 cm。 |
| 底圖 | [Esri World Hillshade](https://services.arcgisonline.com/arcgis/rest/services/Elevation/World_Hillshade/MapServer)。 |

使用負號把解纏相位換算成 LOS（正＝朝向衛星）。參考框為 117.815°W 至 117.785°W、35.470°N 至 35.495°N，同調性 ≥ 0.35 的框內 LOS 中位數定義為零。位移門檻為 15 cm，振幅為 VV 或 VH 的絕對差值 ≥ 2 dB。只在兩種資料都有有效像元的範圍內判讀落在哪個變化類別。課程版面積使用 `ee.Image.pixelArea()`。

## 從 Earth Engine 成果重現報告圖版

- Python 3.12 套件：`numpy rasterio pyproj matplotlib Pillow reportlab`。製圖字型為 Windows 微軟正黑體。
- 把 GEE 匯出的 `ridgecrest_gee_results.tif` 放在 `analyze.py` 同一層。下載 [USGS CSV 資料](https://www.sciencebase.gov/catalog/item/5ef18f7f82ced62aaae19257) 解壓到 `usgs-field/`。
- 以 EPSG:4326 向上述 Esri 地圖服務匯出 117.84°W 至 117.32°W、35.46°N 至 35.96°N 的灰階地形圖，尺寸 832×800，檔名 `hillshade.png`。
- 執行 `analyze.py` 在 `analysis/` 生成圖表、統計、驗證點 GeoJSON、剖面 CSV 與干涉 GeoTIFF。執行 `report.py` 生成 PDF。

報告主結果使用 GEE 控制台的位移、面積與現地驗證摘要，以及 GEE 匯出的格網圖層。包內 `gee_console.json` 保存主要統計，可比對重跑結果。若只想比較本機 RTC 結果，可執行 `fetch_rtc.py` 及 `fetch_hyp3_crops.py` 取得額外資料，並讓 `analyze.py` 在沒有 GEE 成果檔的情況下執行。
