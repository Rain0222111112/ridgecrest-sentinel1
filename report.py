from pathlib import Path
import json
from xml.sax.saxutils import escape, quoteattr

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "analysis"
OUT = ROOT.parent / "outputs" / "Ridgecrest_地震遙測期末報告.pdf"
REG = "JhengHei"
BOLD = "JhengHeiBold"
pdfmetrics.registerFont(TTFont(REG, "C:/Windows/Fonts/msjh.ttc", subfontIndex=0))
pdfmetrics.registerFont(TTFont(BOLD, "C:/Windows/Fonts/msjhbd.ttc", subfontIndex=0))
pdfmetrics.registerFontFamily(REG, normal=REG, bold=BOLD, italic=REG, boldItalic=BOLD)
INK = colors.HexColor("#16283c")
BLUE = colors.HexColor("#1d4e79")
MUTED = colors.HexColor("#435a70")
PALE = colors.HexColor("#edf4fa")
LINE = colors.HexColor("#d1dce8")
WHITE = colors.white
W = 495

styles = {}
for name, size, leading, color, font, space in (
    ("title", 31, 39, INK, BOLD, 13), ("subtitle", 15, 22, BLUE, REG, 19),
    ("h1", 22, 30, INK, BOLD, 13), ("h2", 13, 18, BLUE, BOLD, 6),
    ("body", 10.4, 16.8, INK, REG, 8), ("caption", 9.0, 14.0, MUTED, REG, 8),
    ("tiny", 8.6, 13.4, INK, REG, 2), ("table", 8.8, 13.3, INK, REG, 0),
    ("tablehead", 8.8, 13.3, WHITE, BOLD, 0), ("kicker", 9.0, 14.0, BLUE, BOLD, 12),
):
    styles[name] = ParagraphStyle(name, fontName=font, fontSize=size, leading=leading,
        alignment=TA_LEFT, textColor=color, wordWrap="CJK", spaceAfter=space, allowWidows=0)

story = []


def p(value, style="body"):
    story.append(Paragraph(value, styles[style]))


def section(n, title):
    p(n, "kicker")
    p(title, "h1")


def tab(rows, widths):
    values = [[Paragraph(str(cell), styles["tablehead" if i == 0 else "table"])
               for cell in row] for i, row in enumerate(rows)]
    t = Table(values, colWidths=widths, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BLUE), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [PALE, WHITE]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7), ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6), ("LINEBELOW", (0, -1), (-1, -1), 0.5, LINE),
    ]))
    story.extend([t, Spacer(1, 9)])


def figure(name, max_h):
    img = Image(str(DATA / f"{name}.png"))
    scale = min(W / img.imageWidth, max_h / img.imageHeight)
    img.drawWidth = img.imageWidth * scale
    img.drawHeight = img.imageHeight * scale
    story.append(img)
    story.append(Spacer(1, 6))


def new():
    story.append(PageBreak())


def cited(title, url):
    p(f'<link href="{url}" color="#1d4e79">{title}</link>', "tiny")


def footer(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(LINE)
    canvas.line(50, 42, 545, 42)
    canvas.setFillColor(MUTED)
    canvas.setFont(REG, 8.5)
    canvas.drawString(50, 27, "衛星遙測應用與實務  /  2019 RIDGECREST")
    canvas.drawRightString(545, 27, f"{doc.page:02d}")
    canvas.restoreState()


def main():
    s = json.loads((DATA / "stats.json").read_text(encoding="utf-8"))
    a = s["areas_km2"]
    fringe = s.get("fringe")
    gee = s.get("gee", False)
    cover_path = ROOT / "cover.json"
    cover = json.loads(cover_path.read_text(encoding="utf-8")) if cover_path.exists() else {}
    student = escape(cover.get("name") or "___________________")
    student_no = escape(cover.get("number") or "___________________")
    repository = cover.get("repository")

    p("衛星遙測應用與實務　｜　期末專題", "kicker")
    story.append(Spacer(1, 38))
    p("2019 Ridgecrest 地震序列<br/>地表形變與災損判讀", "title")
    p("Sentinel-1 雙極化後向散射與降軌 InSAR", "subtitle")
    p(f"姓名 {student}　　學號 {student_no}", "body")
    if repository:
        p(f'GitHub 專案網址　<link href={quoteattr(repository)} color="#1d4e79">{escape(repository)}</link>', "body")
    else:
        p("GitHub 專案網址　_________________________________________", "body")
    story.append(Spacer(1, 22))
    p("摘要", "h2")
    p("本研究利用 2019 年 7 月 4 日與 7 月 16 日 Sentinel-1A 影像，分析南加州 Ridgecrest "
      "地震序列前後的雷達後向散射、干涉相位與同調性。兩景同為 IW 模式、相對軌道 71、降軌，"
      "跨越 Mw 6.4 與 Mw 7.1 兩場地震。地圖以 30 m 格網並置，將振幅顯著變化與可信的視線方向位移疊合。")
    p(f"以西南側區域的同調性合格像元中位數為位移基準，研究區有效像元的相對 LOS 最大絕對值為 "
      f"<b>{s['maximum_abs_cm']:.1f} cm</b>，絕對值第 99 百分位為 {s['p99_abs_cm']:.1f} cm。"
      f"共同分析範圍內，<b>{a[3]:.2f} km²</b> 同時達到振幅與位移門檻。以三筆 USGS 現地觀測檢查主要破裂帶附近的雷達訊號。")
    tab([["觀測期間（UTC）", "雷達幾何", "分析格網"],
         ["2019/07/04 至 2019/07/16", "Sentinel-1A・降軌 71", "UTM 11N・30 m"]], [173, 164, 158])
    if gee:
        p("後向散射、干涉圖層對齊、相對位移、面積統計與三處現地比對均在 Google Earth Engine 執行。"
          "本文的圖版使用 GEE 匯出圖層製作。", "caption")
    else:
        p("本稿後向散射圖使用相同 GRD 場景的公開 RTC γ⁰，在本機完成製圖與統計。"
          "附 GEE σ⁰ 程式及干涉上傳資料。課程繳交版需以本人 GEE 專案重跑並更新圖表、數值及 GitHub 封面網址。", "caption")

    new()
    section("01　事件與選材", "事件、研究區與影像配對")
    p("美國地質調查所記錄 Mw 6.4 地震發生於 2019/07/04 17:33:49 UTC，Mw 7.1 "
      "主震發生於 2019/07/06 03:19:53 UTC（當地時間 7 月 5 日 20:19）。"
      "事件位於南加州東加州剪切帶，主要破裂穿越 Mojave 沙漠一帶。研究區為 117.84°W 至 117.32°W、"
      "35.46°N 至 35.96°N，涵蓋 Ridgecrest、Trona 周邊及兩場地震的主要破裂附近。"
      "地表包括乾燥沖積地、裸岩、稀疏灌叢、道路和聚落。")
    tab([["角色", "UTC 開始時間", "Sentinel-1A 產品 ID（按原始欄位拆行）"],
         ["震前 GRD", "07/04 13:51:59", "S1A_IW_GRDH_1SDV_<br/>20190704T135159_20190704T135224_027968_032877_CC74"],
         ["震後 GRD", "07/16 13:52:00", "S1A_IW_GRDH_1SDV_<br/>20190716T135200_20190716T135225_028143_032DC3_112F"],
         ["震前 SLC", "07/04 13:51:58", "S1A_IW_SLC__1SDV_<br/>20190704T135158_20190704T135225_027968_032877_1C4D"],
         ["震後 SLC", "07/16 13:51:59", "S1A_IW_SLC__1SDV_<br/>20190716T135159_20190716T135226_028143_032DC3_512B"]],
        [71, 93, 331])
    p("兩期均為 VV+VH，干涉採用 VV 複數影像。時間基線 12 天，ASF Baseline Search 以震前 SLC 為參考時給出垂直基線 +30 m，"
      "HyP3 3930 的參數記錄為 +30.44 m。"
      "同一降軌日期對的文獻估計為 -30.45 m，兩者採用不同的符號約定。相同重複軌道與短時間間隔可降低幾何與時間去相關。"
      "結果合併了兩場地震與觀測期間可能的早期震後變化。", "body")
    p("預期訊號與散射機制", "h2")
    p("平坦裸地的表面散射以 VV 為主，破裂、崩落或粗糙度改變可使 VV 局部上升或下降。"
      "VH 對灌叢等體散射及方向複雜的目標較敏感；道路、土壤濕度和城市邊界也可能改變振幅。"
      "建物牆面與地面的雙反射可提高同極化強度，方向改變或倒塌可削弱反射。"
      "主斷層周邊預期有密集干涉條紋與同調性下降，外圍保持同調的緩變區可量測 LOS 位移。")

    new()
    section("02　雙極化處理", "震前與震後的 VV、VH 及假色圖")
    figure("backscatter", 467)
    p("圖 1　兩期同一範圍與同一色階。R = VV，G = VH，B = 10 log₁₀(VV/VH)。藍色通道的線性比值可由 VV dB 減去 VH dB 得到，"
      "VH/VV 的 dB 是其相反值。" + ("振幅由 GEE 的 COPERNICUS/S1_GRD_FLOAT σ⁰ 計算。"
      if gee else "圖中振幅來源為 Planetary Computer RTC γ⁰。"), "caption")
    p("GEE 的 COPERNICUS/S1_GRD_FLOAT 以線性功率提供已套用軌道、熱雜訊處理、邊界雜訊處理、輻射校正與幾何地形校正的資料。"
      "程式依日期、平台、模式、極化、解析度、軌道方向與相對軌道篩選，疊合各期影像到同一 30 m UTM 像元，"
      "在線性值做 3×3 中值濾波再用 10 log₁₀ 轉成 dB，最後裁切並求震後減震前。")
    if not gee:
        p("本機參考圖由 RTC γ⁰ 的約 40 m 概覽層移到共同格網後運算。RTC 另含輻射地形正規化，"
          "陡坡數值與 GEE σ⁰ 可能有差異。")

    new()
    section("03　干涉處理與圖層並置", "相位、同調性與雙極化差值")
    figure("compare", 465)
    p(f"圖 2　A、B 為{' GEE σ⁰' if gee else ' RTC'} 後向散射差值（震後減震前）。C、D 為 {s['insar_source']} 的干涉觀測。"
      "C 使用原始包裹相位，顯示範圍為 −π 至 π。D 色階為 0 至 1。各圖採用相同範圍。", "caption")
    p("流程由 VV SLC 共註冊開始，形成複數干涉圖並處理 TOPS burst 拼接，利用 DEM 移除地形相位，"
      "經多視、相位濾波、解纏與地理編碼輸出解纏相位及同調性。"
      "本研究取 ASF 公開成品 3930，其 80 m 像元以最近鄰對齊 30 m 格網，供共同判讀；原始干涉解析度仍約 160 m。"
      "三個波段依序為解纏相位、同調性及包裹相位。"
      "單一條紋對應波長的一半（約 2.77 cm）。LOS = −λ × 解纏相位 ÷ 4π，正值朝向衛星。"
      "從各像元扣除西南側參考區的中位數，使結果為相對位移。")

    new()
    section("04　形變判讀與量化", "變化分類圖與跨斷層剖面")
    figure("damage", 280)
    p("圖 3　左圖結合同調性合格的 LOS 與後向散射變化，青色點為 USGS 觀測位置。"
      "A–B 為位移剖面，背景為 Esri World Hillshade。右圖顯示相對 LOS。", "caption")
    figure("profile", 177)
    p("圖 4　位移剖面與振幅差值分布。剖面缺值反映同調性或解纏資料覆蓋限制。", "caption")
    p(f"共同有效範圍為 {s['valid_km2']:.2f} km²。採用同調性 ≥ 0.35、|LOS| ≥ 15 cm，"
      f"以及 max(|ΔVV|, |ΔVH|) ≥ 2 dB。僅振幅達門檻 {a[1]:.2f} km²，"
      f"僅 LOS 達門檻 {a[2]:.2f} km²，兩種訊號同時達門檻 {a[3]:.2f} km²。"
      f"參考區的振幅差值指標第 95 百分位為 {s['ref_amp95_db']:.2f} dB，"
      f"|LOS| 第 95 百分位為 {s['ref_los95_cm']:.2f} cm。2 dB 作為初步篩選，"
      "配合直方圖與兩種訊號的一致性判讀。面積為雷達指標覆蓋範圍，建物損壞須另外調查。")
    if gee:
        p(f"2 dB 低於西南參考區的第 95 百分位，背景也有零星振幅變化。將振幅門檻提高至 3 dB，"
          f"維持同調性與 LOS 門檻，依匯出格網估算的疊合面積約為 {s['three_db_overlap_km2']:.2f} km²。", "caption")
    if fringe:
        p(f"A–B 剖面 {fringe['start_km']:.2f} 至 {fringe['end_km']:.2f} km 的一段連續有效像元跨過 "
          f"{fringe['count']} 個 2π 相位級次，對應約 {fringe['approx_cm']:.1f} cm。"
          f"含兩端不足一圈的相位，LOS 變化為 {fringe['signed_cm']:+.1f} cm。", "caption")

    new()
    section("05　驗證與討論", "野外觀測、方法優勢與限制")
    rows = [["點位與 USGS 編號", "野外水平量測", "150 m 內雷達中位數"]]
    for item in s["sites"]:
        median = lambda name: f"{item[name]['median']:.2f}" if item[name] else "缺值"
        rows.append([
            f"{item['site']} ／ {item['intid']}<br/>{float(item['latitude']):.4f}°N　{abs(float(item['longitude'])):.4f}°W",
            f"Mw {item['source']} 破裂<br/>{'左移' if 'Left' in item['sense'] else '右移成分'} {float(item['horiz_offset_pref']):g} cm",
            f"ΔVV {median('dVV')} dB，ΔVH {median('dVH')} dB<br/>同調性 {median('coherence')}，LOS {median('los')} cm",
        ])
    tab(rows, [151, 131, 213])
    p("USGS 現地量測記錄了道路標線、溝道邊緣等地物在破裂兩側的偏移。雷達採 150 m 緩衝區摘要，"
      "用來檢查破裂走廊附近的振幅、同調性與 LOS 表現。緩衝區可能跨越斷層，正負 LOS 可互相抵消。"
      "現地水平偏移與衛星投影量的方向及空間尺度不同，適合位置與現象交叉檢查。")
    p("P1、P2 多數像元同調性偏低，仍可在部分周邊像元看見約 43 至 45 cm 的遠離衛星位移。"
      "P3 的地面右移達 110 cm，150 m 內同調性全低於 0.35，該處呈現破裂附近失相干的特徵。"
      "三點的 VV、VH 差值中位數都低於 2 dB，顯示僅靠振幅門檻可能漏掉已知的狹窄破裂。")
    p("資料互補性與誤差", "h2")
    p("後向散射對表面粗糙度、植被與建物結構敏感，適合找局部表面改變。干涉相位可量測大範圍的連續形變，"
      "在原本散射幾何相近的裸地也能顯示多圈條紋。靠近破裂處散射體變動、像元內相位梯度或配準誤差可造成低同調，"
      "即使有表面破壞也可能無法量得可靠位移。強烈振幅變化但同調或位移訊號弱的區域，需比對地形、濕度或人工擾動。")
    p("SAR 可在夜間及有雲時取得資料，InSAR 對 LOS 具有公分級敏感度。GEE 適合在雲端批次處理 GRD、"
      "套用面積計算與整合驗證資料。SNAP 或 HyP3 可存取複數 SLC 與進行 TOPS 干涉處理。"
      "單一降軌只量到位移在 LOS 的投影，地形疊掩與陰影、對流層延遲、去相關、解纏錯圈、參考區變動均可影響結果。"
      "本稿未施作獨立的大氣校正，也未重建三維位移。只有一組跨震干涉對，無法用震前同調性作差。")
    selected = [z for z in s["threshold_areas"] if z[0] == 0.35]
    p("門檻敏感度", "h2")
    p(("依匯出格網估算，" if gee else "") + "固定同調性 0.35 時，" + "；".join(f"門檻 {t} cm 得 {area:.2f} km²" for _, t, area in selected)
      + "。面積會隨門檻變動，報告保留最大值與第 99 百分位，方便識別極端像元的影響。")

    new()
    section("06　重現與參考資料", "結論與可重現流程")
    p("兩期雷達資料顯示 Ridgecrest 破裂帶附近同時有區域性地表位移與局部散射改變。"
      "相位提供方向及幅度的投影資訊，雙極化振幅補足地表結構變動的線索。"
      "兩種訊號重疊處可優先交叉驗證，低同調區應與野外記錄一同解讀。")
    p("GEE 流程與交付檔案", "h2")
    p("在 Earth Engine Code Editor 貼入 ridgecrest_gee.js。程式內含 P1 至 P3 的 USGS 座標，"
      "以 ee.Image.pixelArea() 在對齊的 UTM 格網加總分類面積。Tasks 可匯出處理結果。"
      "如使用其他專案，將三波段 GeoTIFF 上傳為 Image Asset，再更換程式內的 insarAsset。"
      "README 列出資料來源與圖版重現步驟。")
    if gee:
        p("本研究資產 ID<br/>projects/ridgecrest-earthquake-homework/assets/ridgecrest_insar_upload", "tiny")
    p("關鍵程式", "h2")
    p("power.focalMedian({radius: 1, kernelType: 'square', units: 'pixels'})<br/>"
      "filtered.log10().multiply(10)<br/>"
      "after.subtract(before)<br/>"
      "phase.multiply(-100 * 0.055465763 / (4 * Math.PI))<br/>"
      "ee.Image.pixelArea().divide(1e6)", "tiny")
    p("參考資料", "h2")
    for title, url in [
        ("USGS Earthquake Response App. Mw 7.1 Ridgecrest Earthquake Sequence.",
         "https://escweb.wr.usgs.gov/response/?as-mag=2&amp;eqid=ci38457511"),
        ("Ponti et al. (2020). USGS fault rupture and ground deformation field dataset.",
         "https://doi.org/10.5066/P9BZ5IJ9"),
        ("ASF DAAC. Exploring Sentinel-1 InSAR, Ridgecrest sample product 3930.",
         "https://storymaps.arcgis.com/stories/8be186e4125741518118d0102e6835e5"),
        ("ASF DAAC. Sentinel-1 InSAR Product Guide.",
         "https://hyp3-docs.asf.alaska.edu/guides/insar_product_guide/"),
        ("Feng et al. (2020). Ridgecrest sequence rupture and Sentinel-1 pair parameters. GJI 221.",
         "https://academic.oup.com/gji/article/221/3/1651/5766228"),
        ("Google for Developers. Sentinel-1 processing in Google Earth Engine.",
         "https://developers.google.com/earth-engine/guides/sentinel1"),
        ("Microsoft Planetary Computer. Sentinel-1 Radiometrically Terrain Corrected data.",
         "https://planetarycomputer.microsoft.com/dataset/sentinel-1-rtc"),
        ("Esri. World Hillshade map service.",
         "https://services.arcgisonline.com/arcgis/rest/services/Elevation/World_Hillshade/MapServer"),
    ]:
        cited(title, url)
    OUT.parent.mkdir(exist_ok=True)
    SimpleDocTemplate(str(OUT), pagesize=A4, topMargin=47, bottomMargin=55,
        leftMargin=50, rightMargin=50, title="2019 Ridgecrest 地震地表形變與災損判讀",
        author="Satellite Remote Sensing Applications and Practices").build(story, onFirstPage=footer, onLaterPages=footer)


if __name__ == "__main__":
    main()
