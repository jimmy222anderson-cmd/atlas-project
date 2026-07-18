# gic catalog

"""
GIC Satellite Catalog Document Generator
"""
import sys, io, os
# ensure we can import both the satellite catalog and docx
sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent))
os.chdir(str(__import__('pathlib').Path(__file__).parent.parent))

from pathlib import Path
from collections import defaultdict, Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

from docx import Document
from docx.shared import Pt, RGBColor, Cm, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

# ── load fleet ─────────────────────────────────────────────────────────────────
from hires_eo_satellites import HIRES_EO_SATELLITES, TILT_SPECS

SATS = HIRES_EO_SATELLITES   # already filtered to <=3m

# ── output paths ───────────────────────────────────────────────────────────────
OUT_DESKTOP = Path(r"C:/Users/TEMP.AI-4/Desktop") / "GIC Satellite Catalog.docx"
OUT_PROJ    = Path("Satellite_Tracker/documents") / "GIC Satellite Catalog.docx"

# ── colour map: category -> row background hex ─────────────────────────────────
CAT_BG = {
    "Optical":  "EAF4FF",   # light blue
    "SAR":      "FFF3E0",   # light amber
    "Military": "FFE8E8",   # light red
}
CAT_LABEL_COLOR = {
    "Optical":  RGBColor(0x00, 0x4F, 0xC4),
    "SAR":      RGBColor(0xC0, 0x60, 0x00),
    "Military": RGBColor(0xC0, 0x00, 0x00),
}

# ── helpers ────────────────────────────────────────────────────────────────────
def set_cell_bg(cell, hex_color):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"),   "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"),  hex_color)
    tcPr.append(shd)

def heading(doc, text, size=18, color=RGBColor(0x1A,0x1A,0x2E),
            center=True, bold=True, space_before=6):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after  = Pt(3)
    r = p.add_run(text)
    r.bold = bold
    r.font.size  = Pt(size)
    r.font.color.rgb = color
    return p

def res_band(v):
    if v <= 0.3:  return "<=0.3 m"
    if v <= 0.5:  return "<=0.5 m"
    if v <= 1.0:  return "0.5-1 m"
    if v <= 2.0:  return "1-2 m"
    return "2-3 m"

# ── summary charts ─────────────────────────────────────────────────────────────
def make_summary_charts(sats):
    """Three charts: by country (top15), by category, by resolution band."""
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.5))
    fig.patch.set_facecolor("#0D1117")

    # --- chart 1: top 15 countries ---
    ax = axes[0]
    ax.set_facecolor("#161B22")
    by_c = Counter(s.country for s in sats)
    top15 = by_c.most_common(15)
    countries = [x[0] for x in top15][::-1]
    counts    = [x[1] for x in top15][::-1]
    colors    = ["#00C8FF" if c not in ("China","Russia") else "#FF6B35" for c in countries]
    bars = ax.barh(countries, counts, color=colors, edgecolor="#0D1117", lw=0.5)
    for bar, cnt in zip(bars, counts):
        ax.text(bar.get_width()+0.4, bar.get_y()+bar.get_height()/2,
                str(cnt), va="center", color="white", fontsize=8, fontweight="bold")
    ax.set_xlabel("Satellites", color="white", fontsize=9)
    ax.set_title("Top 15 Countries", color="white", fontsize=11, fontweight="bold", pad=8)
    ax.tick_params(colors="white", labelsize=8)
    ax.spines[["top","right","bottom"]].set_visible(False)
    ax.spines["left"].set_color("#444")
    ax.grid(axis="x", color="#333", lw=0.5, ls="--")
    ax.set_xlim(0, max(counts)*1.18)

    # --- chart 2: by sensor category (pie) ---
    ax2 = axes[1]
    ax2.set_facecolor("#161B22")
    cat_counts = Counter(s.sensor_category for s in sats)
    labels = list(cat_counts.keys())
    sizes  = list(cat_counts.values())
    pie_colors = {"Optical":"#00C8FF","SAR":"#FF9800","Military":"#FF4444"}
    clrs = [pie_colors.get(l,"#AAAAAA") for l in labels]
    wedges, texts, autotexts = ax2.pie(
        sizes, labels=None, autopct="%1.0f%%",
        colors=clrs, startangle=90,
        wedgeprops={"edgecolor":"#0D1117","linewidth":1.5},
        pctdistance=0.75)
    for at in autotexts:
        at.set_color("white"); at.set_fontsize(10); at.set_fontweight("bold")
    handles = [mpatches.Patch(color=pie_colors.get(l,"#AAAAAA"),
                              label=f"{l}: {v}") for l,v in zip(labels,sizes)]
    ax2.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5,-0.12),
               facecolor="#1A1A2E", labelcolor="white", fontsize=9, ncol=1)
    ax2.set_title("By Sensor Category", color="white", fontsize=11,
                  fontweight="bold", pad=8)

    # --- chart 3: by resolution band (stacked by category) ---
    ax3 = axes[2]
    ax3.set_facecolor("#161B22")
    bands = ["<=0.3 m","<=0.5 m","0.5-1 m","1-2 m","2-3 m"]
    cats  = ["Optical","SAR","Military"]
    cat_clrs = {"Optical":"#00C8FF","SAR":"#FF9800","Military":"#FF4444"}
    x = np.arange(len(bands))
    bottoms = [0]*len(bands)
    for cat in cats:
        vals = [sum(1 for s in sats if res_band(s.resolution_m)==b and s.sensor_category==cat)
                for b in bands]
        bars3 = ax3.bar(x, vals, bottom=bottoms, color=cat_clrs[cat],
                        label=cat, edgecolor="#0D1117", lw=0.5)
        for bi, (bar, v) in enumerate(zip(bars3, vals)):
            if v > 0:
                ax3.text(bar.get_x()+bar.get_width()/2,
                         bottoms[bi]+v/2, str(v),
                         ha="center", va="center",
                         color="white", fontsize=8, fontweight="bold")
        bottoms = [b+v for b,v in zip(bottoms, vals)]
    # total on top
    for xi, tot in enumerate(bottoms):
        ax3.text(xi, tot+0.5, str(tot), ha="center", va="bottom",
                 color="white", fontsize=8, fontweight="bold")
    ax3.set_xticks(x)
    ax3.set_xticklabels(bands, color="white", fontsize=8, rotation=15)
    ax3.set_ylabel("Satellites", color="white", fontsize=9)
    ax3.set_title("By Resolution Band", color="white", fontsize=11,
                  fontweight="bold", pad=8)
    ax3.tick_params(colors="white")
    ax3.spines[["top","right"]].set_visible(False)
    ax3.spines[["left","bottom"]].set_color("#444")
    ax3.grid(axis="y", color="#333", lw=0.5, ls="--")
    ax3.legend(facecolor="#1A1A2E", labelcolor="white", fontsize=9)

    plt.tight_layout(pad=2.5)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight",
                facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    return buf

# ── summary stats table ────────────────────────────────────────────────────────
def add_summary_stats(doc, sats):
    by_c   = Counter(s.country for s in sats)
    by_cat = Counter(s.sensor_category for s in sats)
    by_res = Counter(res_band(s.resolution_m) for s in sats)

    # top-level numbers
    stat_rows = [
        ("Total Satellites Tracked",     str(len(sats))),
        ("Optical (requires daylight)",  str(by_cat.get("Optical",0))),
        ("SAR (day / night / clouds)",   str(by_cat.get("SAR",0))),
        ("Military / Dual-Use",          str(by_cat.get("Military",0))),
        ("Resolution <= 0.3 m",          str(by_res.get("<=0.3 m",0))),
        ("Resolution <= 0.5 m",          str(by_res.get("<=0.5 m",0))),
        ("Resolution 0.5 – 1 m",         str(by_res.get("0.5-1 m",0))),
        ("Resolution 1 – 2 m",           str(by_res.get("1-2 m",0))),
        ("Resolution 2 – 3 m",           str(by_res.get("2-3 m",0))),
        ("Countries / Operators",        str(len(by_c))),
    ]

    cols   = ["Metric", "Count"]
    widths = [Cm(7), Cm(3)]
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.style = "Table Grid"
    for cell, col, w in zip(tbl.rows[0].cells, cols, widths):
        cell.width = w
        set_cell_bg(cell, "1A1A2E")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(col); r.bold=True; r.font.size=Pt(9)
        r.font.color.rgb = RGBColor(0xFF,0xFF,0xFF)

    for i, (label, val) in enumerate(stat_rows):
        tr = tbl.add_row()
        bg = "F5F5F5" if i%2 else "FFFFFF"
        for ci, (cell, v, w) in enumerate(zip(tr.cells,[label,val],widths)):
            cell.width = w
            set_cell_bg(cell, bg)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if ci==0 else WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(v); run.font.size=Pt(9)
            if ci==0: run.bold=True

    doc.add_paragraph()

    # per-country breakdown
    heading(doc, "Satellites by Country", size=11,
            color=RGBColor(0x1A,0x1A,0x2E), space_before=4)
    doc.add_paragraph()

    c_cols   = ["Country", "Total", "Optical", "SAR", "Military",
                "Best Res (m)"]
    c_widths = [Cm(4.5), Cm(1.8), Cm(2.0), Cm(1.8), Cm(2.2), Cm(2.5)]
    ctbl = doc.add_table(rows=1, cols=len(c_cols))
    ctbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    ctbl.style = "Table Grid"
    for cell, col, w in zip(ctbl.rows[0].cells, c_cols, c_widths):
        cell.width = w
        set_cell_bg(cell, "1A1A2E")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(col); r.bold=True; r.font.size=Pt(8.5)
        r.font.color.rgb = RGBColor(0xFF,0xFF,0xFF)

    for i, (country, cnt) in enumerate(sorted(by_c.items(), key=lambda x:-x[1])):
        c_sats = [s for s in sats if s.country==country]
        opt = sum(1 for s in c_sats if s.sensor_category=="Optical")
        sar = sum(1 for s in c_sats if s.sensor_category=="SAR")
        mil = sum(1 for s in c_sats if s.sensor_category=="Military")
        best = f"{min(s.resolution_m for s in c_sats):.2f}"
        bg = "EAF4FF" if i%2==0 else "F5FAFF"
        tr = ctbl.add_row()
        for ci, (cell, v, w) in enumerate(zip(tr.cells,
            [country,str(cnt),str(opt),str(sar),str(mil),best], c_widths)):
            cell.width = w
            set_cell_bg(cell, bg)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if ci==0 else WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(v); run.font.size=Pt(8.5)
            if ci==0: run.bold=True

    doc.add_page_break()

# ── full catalog table ─────────────────────────────────────────────────────────
def add_catalog_table(doc, sats):
    heading(doc, "Complete Satellite Catalog", size=14,
            color=RGBColor(0x1A,0x1A,0x2E))
    heading(doc, f"{len(sats)} satellites  |  Optical / SAR / Military  |  Resolution <= 3 m",
            size=9, color=RGBColor(0x55,0x55,0x55), bold=False)
    doc.add_paragraph()

    # colour legend
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for cat, clr in [("Optical","0055CC"),("SAR","CC6600"),("Military","CC0000")]:
        sq = p.add_run("  \u25a0 ")
        sq.font.color.rgb = RGBColor(*bytes.fromhex(clr))
        sq.font.size = Pt(12)
        lbl = p.add_run(f"{cat}   ")
        lbl.font.size = Pt(9)
    doc.add_paragraph()

    cols   = ["#","Satellite Name","NORAD ID","Country","Operator",
              "Sensor","Category","Resolution (m)","Altitude (km)","Max Tilt (°)","Notes"]
    widths = [Cm(0.7),Cm(4.2),Cm(1.9),Cm(2.5),Cm(3.0),
              Cm(2.5),Cm(1.8),Cm(2.0),Cm(2.0),Cm(1.8),Cm(4.0)]

    tbl = doc.add_table(rows=1, cols=len(cols))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.style = "Table Grid"

    # header
    for cell, col, w in zip(tbl.rows[0].cells, cols, widths):
        cell.width = w
        set_cell_bg(cell, "1A1A2E")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(col); r.bold=True; r.font.size=Pt(7.5)
        r.font.color.rgb = RGBColor(0xFF,0xFF,0xFF)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    # sort: country alphabetical, then resolution ascending
    sorted_sats = sorted(sats, key=lambda s: (s.country, s.resolution_m, s.name))

    prev_country = None
    idx = 0
    for s in sorted_sats:
        idx += 1
        bg  = CAT_BG.get(s.sensor_category, "FFFFFF")

        # country divider row
        if s.country != prev_country:
            dr = tbl.add_row()
            for ci2, (cell2, w2) in enumerate(zip(dr.cells, widths)):
                cell2.width = w2
                set_cell_bg(cell2, "1A1A2E")
                if ci2 == 0:
                    p2 = cell2.paragraphs[0]
                    p2.alignment = WD_ALIGN_PARAGRAPH.LEFT
                    run2 = p2.add_run(
                        f"  {s.country}  —  "
                        f"{sum(1 for x in sats if x.country==s.country)} satellites"
                    )
                    run2.bold=True; run2.font.size=Pt(8)
                    run2.font.color.rgb = RGBColor(0xFF,0xCC,0x00)
                    # merge across all columns for divider
            try:
                dr.cells[0].merge(dr.cells[-1])
            except Exception:
                pass
            prev_country = s.country

        # satellite row
        tilt_spec = TILT_SPECS.get(str(s.norad_id), {})
        alt  = str(tilt_spec.get("altitude_km","—"))
        tilt = str(tilt_spec.get("max_tilt_deg","—"))

        tr = tbl.add_row()
        vals   = [str(idx), s.name, str(s.norad_id), s.country,
                  s.operator, s.sensor, s.sensor_category,
                  f"{s.resolution_m:.2f}", alt, tilt, s.notes]
        aligns = [WD_ALIGN_PARAGRAPH.CENTER]*len(vals)
        aligns[1]  = WD_ALIGN_PARAGRAPH.LEFT   # name
        aligns[4]  = WD_ALIGN_PARAGRAPH.LEFT   # operator
        aligns[5]  = WD_ALIGN_PARAGRAPH.LEFT   # sensor
        aligns[10] = WD_ALIGN_PARAGRAPH.LEFT   # notes

        for cell, val, aln, w in zip(tr.cells, vals, aligns, widths):
            cell.width = w
            set_cell_bg(cell, bg)
            p = cell.paragraphs[0]
            p.alignment = aln
            run = p.add_run(val); run.font.size=Pt(7.5)
            # colour the category cell text
            if val == s.sensor_category:
                run.font.color.rgb = CAT_LABEL_COLOR.get(s.sensor_category,
                                                          RGBColor(0,0,0))
                run.bold = True
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    doc.add_paragraph()

# ── main ───────────────────────────────────────────────────────────────────────
def main():
    print(f"[1/5] Fleet loaded: {len(SATS)} satellites")

    print("[2/5] Generating summary charts ...")
    chart_buf = make_summary_charts(SATS)

    print("[3/5] Building Word document ...")
    doc = Document()
    for section in doc.sections:
        section.top_margin    = Cm(1.5)
        section.bottom_margin = Cm(1.5)
        section.left_margin   = Cm(1.2)
        section.right_margin  = Cm(1.2)

    # ── TITLE ──────────────────────────────────────────────────────────────────
    doc.add_paragraph()
    heading(doc, "GIC SATELLITE CATALOG", size=26, color=RGBColor(0x1A,0x1A,0x2E))
    heading(doc, "Geospatial Intelligence Centre  |  Satellite Observation Platform",
            size=12, color=RGBColor(0x33,0x33,0x33))
    heading(doc, "All Tracked Imagery & Surveillance Satellites  |  Resolution <= 3 m",
            size=10, color=RGBColor(0x55,0x55,0x55), bold=False)
    doc.add_paragraph()

    # total badge
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(10)
    r = p.add_run(
        f"{len(SATS)} Satellites  |  "
        f"{sum(1 for s in SATS if s.sensor_category=='Optical')} Optical  |  "
        f"{sum(1 for s in SATS if s.sensor_category=='SAR')} SAR  |  "
        f"{sum(1 for s in SATS if s.sensor_category=='Military')} Military  |  "
        f"{len(set(s.country for s in SATS))} Countries"
    )
    r.bold = True; r.font.size = Pt(11)
    r.font.color.rgb = RGBColor(0x1A,0x1A,0x2E)

    # ── CHARTS ─────────────────────────────────────────────────────────────────
    doc.add_paragraph()
    doc.add_picture(chart_buf, width=Inches(7.4))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph()

    # ── SUMMARY STATS ──────────────────────────────────────────────────────────
    heading(doc, "Summary Statistics", size=12, color=RGBColor(0x1A,0x1A,0x2E))
    doc.add_paragraph()
    add_summary_stats(doc, SATS)

    # ── FULL CATALOG TABLE ─────────────────────────────────────────────────────
    print("[4/5] Adding full catalog table ...")
    add_catalog_table(doc, SATS)

    # ── FOOTER ─────────────────────────────────────────────────────────────────
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(
        "CONTROLLED  //  NOT FOR PUBLIC RELEASE  //  GIC INTERNAL USE ONLY\n"
        "Satellite catalog sourced from ATLAS tracking system and Reference Book May 2026. "
        "NORAD IDs verified against Space-Track.org. Resolutions from published specifications. "
        "Military satellite resolutions may be estimates — true values are classified."
    )
    r.font.size = Pt(7)
    r.font.color.rgb = RGBColor(0x88,0x88,0x88)

    # ── SAVE ───────────────────────────────────────────────────────────────────
    print("[5/5] Saving ...")
    OUT_PROJ.parent.mkdir(parents=True, exist_ok=True)
    for dest in [OUT_DESKTOP, OUT_PROJ]:
        try:
            doc.save(dest)
            print(f"      Saved -> {dest}")
        except PermissionError:
            from datetime import datetime
            alt = dest.parent / f"GIC Satellite Catalog_{datetime.now().strftime('%H%M%S')}.docx"
            doc.save(alt)
            print(f"      (locked) Saved -> {alt}")

    # verify
    d2 = Document(str(OUT_PROJ))
    print(f"\n  Tables: {len(d2.tables)}")
    for i, t in enumerate(d2.tables):
        print(f"    Table {i+1}: {len(t.rows)} rows x {len(t.columns)} cols")
    print("\nDone.")

if __name__ == "__main__":
    main()
