# placeholder

"""
GIC Satellite Tracker — 4-Country Priority Report (India / Israel / USA / France)
Resolution filter : <= 1.0 m
Colour coding     : row colour by COUNTRY (not cross-week presence)
Sections          : Title | Comparison chart | Summary table |
                    Abnormal activity | Week-1 table | Week-2 table | Week-3 table
"""

import csv, io, os
from collections import defaultdict
from pathlib import Path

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

# ── configuration ──────────────────────────────────────────────────────────────
TEMP = Path(r"C:/Users/TEMP.AI-4/AppData/Local/Temp")
CSV_FILES = {
    "17-24 Jan 2026":    TEMP / "quetta_2026-01-17.csv",
    "24-31 Jan 2026":    TEMP / "quetta_2026-01-24.csv",
    "31 Jan-7 Feb 2026": TEMP / "quetta_2026-01-31.csv",
}
WEEK_LABELS = list(CSV_FILES.keys())

RESOLUTION_LIMIT = 1.0   # metres — imagery/surveillance satellites only (verified against Reference Book May 2026)

# Priority countries and their colours
COUNTRY_CFG = {
    "India":  {"hex": "FF8C00", "rgb": RGBColor(0xFF, 0x8C, 0x00), "label": "India",  "bg": "FFEACC"},
    "Israel": {"hex": "ADD8E6", "rgb": RGBColor(0xAD, 0xD8, 0xE6), "label": "Israel", "bg": "D6F0FA"},
    "USA":    {"hex": "003087", "rgb": RGBColor(0x00, 0x30, 0x87), "label": "USA",    "bg": "C8D8F5"},
    "France": {"hex": "C8000A", "rgb": RGBColor(0xC8, 0x00, 0x0A), "label": "France", "bg": "FFD0D0"},
}
COUNTRY_ORDER = ["India", "Israel", "USA", "France"]

# Chart palette (lighter, chart-friendly shades)
CHART_COLORS = {
    "India":  "#FF8C00",
    "Israel": "#5BB8F5",
    "USA":    "#1A56DB",
    "France": "#E8000D",
}

OUT_DESKTOP = Path(r"C:/Users/TEMP.AI-4/Desktop") / "GIC Quetta Tracker.docx"
OUT_PROJ    = Path(__file__).parent / "documents" / "GIC Quetta Tracker.docx"


# ── helpers ────────────────────────────────────────────────────────────────────

def load_csv(path):
    """Load CSV, keep only TARGET countries at <= RESOLUTION_LIMIT."""
    rows = []
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)   # name,norad,country,sensor,resolution_m,overhead_passes,tilt_passes
        EXPECTED = len(header)

        for raw in reader:
            if len(raw) == EXPECTED:
                rec = dict(zip(header, raw))
            elif len(raw) > EXPECTED:
                # extra comma in country — merge middle fields
                name  = raw[0].strip()
                norad = raw[1].strip()
                tail  = raw[2:]
                if len(tail) >= 4:
                    tilt_v  = tail[-1].strip()
                    over_v  = tail[-2].strip()
                    res_v   = tail[-3].strip()
                    sensor  = tail[-4].strip()
                    country = ", ".join(p.strip() for p in tail[:-4])
                    rec = {"name": name, "norad": norad, "country": country,
                           "sensor": sensor, "resolution_m": res_v,
                           "overhead_passes": over_v, "tilt_passes": tilt_v}
                else:
                    continue
            else:
                continue

        # normalise country (take first token if comma-separated)
            raw_country = rec.get("country","").strip()
            country_norm = raw_country.split(",")[0].strip()

            if country_norm not in COUNTRY_CFG:
                continue

            try:
                res = float(rec["resolution_m"])
                oh  = int(float(rec["overhead_passes"]))
                tl  = int(float(rec["tilt_passes"]))
            except (ValueError, KeyError):
                continue

            if res > RESOLUTION_LIMIT:
                continue

            rows.append({
                "name":     rec["name"].strip(),
                "norad":    rec["norad"].strip(),
                "country":  country_norm,
                "sensor":   rec["sensor"].strip(),
                "res":      res,
                "overhead": oh,
                "tilt":     tl,
                "total":    oh + tl,
            })

    rows.sort(key=lambda x: (COUNTRY_ORDER.index(x["country"]), x["res"]))
    return rows


def res_band(r):
    if r <= 0.3: return "<=0.3 m"
    if r <= 0.5: return "<=0.5 m"
    return "0.5-1 m"


def set_cell_bg(cell, hex_color):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def heading(doc, text, size=18, color=RGBColor(0x1A,0x1A,0x2E), center=True, bold=True, space_before=6):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after  = Pt(4)
    run = p.add_run(text)
    run.bold = bold
    run.font.size = Pt(size)
    run.font.color.rgb = color
    return p


def add_legend(doc):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(8)
    for country in COUNTRY_ORDER:
        cfg = COUNTRY_CFG[country]
        sq = p.add_run("  \u25a0 ")
        sq.font.color.rgb = cfg["rgb"]
        sq.font.size = Pt(13)
        lbl = p.add_run(f"{cfg['label']}   ")
        lbl.font.size = Pt(10)


# ── comparison chart ───────────────────────────────────────────────────────────

def make_chart(weekly_data):
    """
    Two subplots:
      Left  — grouped bar: overhead vs tilt per country per week
      Right — stacked bar: satellites by resolution band per country per week
    Returns PNG bytes.
    """
    weeks = WEEK_LABELS
    n_weeks = len(weeks)
    countries = COUNTRY_ORDER

    fig, axes = plt.subplots(1, 2, figsize=(15, 6))
    fig.patch.set_facecolor("#0D1117")

    # ---- LEFT: passes per country per week ----
    ax = axes[0]
    ax.set_facecolor("#161B22")

    n_c = len(countries)
    group_w = 0.7
    bar_w = group_w / n_c
    x = np.arange(n_weeks)

    for ci, country in enumerate(countries):
        oh_vals = [sum(r["overhead"] for r in d if r["country"]==country) for d in weekly_data]
        tl_vals = [sum(r["tilt"]     for r in d if r["country"]==country) for d in weekly_data]
        color   = CHART_COLORS[country]
        offset  = (ci - n_c/2 + 0.5) * bar_w

        b1 = ax.bar(x + offset, oh_vals, bar_w*0.48, label=f"{country} Overhead",
                    color=color, alpha=0.95, edgecolor="#0D1117", lw=0.4)
        b2 = ax.bar(x + offset, tl_vals, bar_w*0.48, bottom=oh_vals,
                    label=f"{country} Tilt", color=color, alpha=0.5,
                    edgecolor="#0D1117", lw=0.4, hatch="//")

        # total label on top of each stack
        for xi, (o, t) in enumerate(zip(oh_vals, tl_vals)):
            if o + t > 0:
                ax.text(xi + offset, o + t + 2, str(o+t),
                        ha="center", va="bottom", color="white",
                        fontsize=7, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(weeks, color="white", fontsize=9)
    ax.set_ylabel("Passes (7-day window)", color="white", fontsize=10)
    ax.set_title("Passes per Country per Week\n(solid=overhead, hatched=tilt)",
                 color="white", fontsize=11, fontweight="bold", pad=10)
    ax.tick_params(colors="white")
    ax.spines[["top","right"]].set_visible(False)
    ax.spines[["left","bottom"]].set_color("#444")
    ax.grid(axis="y", color="#333", lw=0.5, ls="--")
    ax.set_ylim(0, ax.get_ylim()[1] * 1.15)

    # custom legend — one entry per country
    handles = [mpatches.Patch(color=CHART_COLORS[c], label=c) for c in countries]
    ax.legend(handles=handles, facecolor="#1A1A2E", labelcolor="white",
              fontsize=9, loc="upper right")

    # ---- RIGHT: distinct satellites by resolution band ----
    ax2 = axes[1]
    ax2.set_facecolor("#161B22")

    bands = ["<=0.3 m", "<=0.5 m", "0.5-1 m"]
    band_hatches = ["", "//", "xx"]
    band_alphas  = [1.0, 0.75, 0.5]

    # group by country, show 3 week bars side-by-side per country
    x2 = np.arange(n_c)
    bar_w2 = 0.22
    week_offsets = [-bar_w2, 0, bar_w2]
    week_colors_dim = ["#FFFFFF", "#AAAAAA", "#666666"]

    bottom_tracker = {wi: [0]*n_c for wi in range(n_weeks)}

    for wi, (wlabel, wd) in enumerate(zip(weeks, weekly_data)):
        for bi, (band, hatch, alpha) in enumerate(zip(bands, band_hatches, band_alphas)):
            counts = [sum(1 for r in wd if r["country"]==c and res_band(r["res"])==band)
                      for c in countries]
            base_alpha = max(0.35, 0.95 - wi * 0.25)   # W1=0.95, W2=0.70, W3=0.45
            eff_alpha  = min(1.0, base_alpha * alpha)
            bars = ax2.bar(x2 + week_offsets[wi], counts, bar_w2*0.9,
                           bottom=[bottom_tracker[wi][ci] for ci in range(n_c)],
                           color=[CHART_COLORS[c] for c in countries],
                           alpha=eff_alpha,
                           edgecolor="#0D1117", lw=0.4, hatch=hatch,
                           label=f"W{wi+1} {band}" if bi==0 else "")
            for ci, bar in enumerate(bars):
                if counts[ci] > 0:
                    ax2.text(bar.get_x()+bar.get_width()/2,
                             bottom_tracker[wi][ci] + counts[ci]/2,
                             str(counts[ci]), ha="center", va="center",
                             color="white", fontsize=7, fontweight="bold")
            for ci in range(n_c):
                bottom_tracker[wi][ci] += counts[ci]

    # total sats per country per week on top
    for wi, wd in enumerate(weekly_data):
        for ci, country in enumerate(countries):
            tot = sum(1 for r in wd if r["country"]==country)
            top = bottom_tracker[wi][ci]
            ax2.text(ci + week_offsets[wi], top + 0.5, str(tot),
                     ha="center", va="bottom", color="white",
                     fontsize=7, fontweight="bold")

    ax2.set_xticks(x2)
    ax2.set_xticklabels(countries, color="white", fontsize=10)
    ax2.set_ylabel("Distinct Satellites", color="white", fontsize=10)
    ax2.set_title("Satellites by Country & Resolution Band\n(3 bars per country = 3 weeks)",
                  color="white", fontsize=11, fontweight="bold", pad=10)
    ax2.tick_params(colors="white")
    ax2.spines[["top","right"]].set_visible(False)
    ax2.spines[["left","bottom"]].set_color("#444")
    ax2.grid(axis="y", color="#333", lw=0.5, ls="--")

    wk_handles = [mpatches.Patch(color=["#CCCCCC","#888888","#444444"][i],
                                 label=wl) for i,wl in enumerate(weeks)]
    ax2.legend(handles=wk_handles, facecolor="#1A1A2E", labelcolor="white",
               fontsize=8, loc="upper right", title="Weeks", title_fontsize=8)

    plt.tight_layout(pad=2.5)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight",
                facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    return buf


# ── satellite table for one week ───────────────────────────────────────────────

def add_week_table(doc, week_label, rows, presence):
    """Add the per-week satellite table.  Row colour = country colour."""

    # sub-totals per country
    by_c = defaultdict(lambda: {"sats":0,"oh":0,"tl":0})
    for r in rows:
        by_c[r["country"]]["sats"] += 1
        by_c[r["country"]]["oh"]   += r["overhead"]
        by_c[r["country"]]["tl"]   += r["tilt"]

    heading(doc, f"Week: {week_label}", size=14, color=RGBColor(0x1A,0x1A,0x2E))

    # mini per-country summary line
    parts = []
    for c in COUNTRY_ORDER:
        d = by_c[c]
        if d["sats"] > 0:
            parts.append(f"{c}: {d['sats']} sats / {d['oh']+d['tl']} passes")
    p = doc.add_paragraph("  |  ".join(parts))
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(6)
    for run in p.runs:
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(0x44,0x44,0x44)

    cols   = ["#","Satellite Name","NORAD ID","Country","Sensor",
              "Resolution (m)","Overhead","Tilt","Total Passes","Present (weeks)"]
    widths = [Cm(0.7),Cm(4.2),Cm(2.0),Cm(2.4),Cm(1.4),
              Cm(2.0),Cm(1.7),Cm(1.4),Cm(2.0),Cm(2.0)]

    tbl = doc.add_table(rows=1, cols=len(cols))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.style = "Table Grid"

    # header
    for cell, col, w in zip(tbl.rows[0].cells, cols, widths):
        cell.width = w
        set_cell_bg(cell, "1A1A2E")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(col)
        run.bold = True
        run.font.color.rgb = RGBColor(0xFF,0xFF,0xFF)
        run.font.size = Pt(7.5)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    # data rows
    for idx, r in enumerate(rows, 1):
        bg = COUNTRY_CFG[r["country"]]["bg"]
        wk_count = presence.get(r["norad"], 1)
        wk_str = ("All 3" if wk_count==3 else
                  ("2 of 3" if wk_count==2 else "1 of 3"))

        tr = tbl.add_row()
        vals = [str(idx), r["name"], r["norad"], r["country"], r["sensor"],
                f"{r['res']:.2f}", str(r["overhead"]), str(r["tilt"]),
                str(r["total"]), wk_str]
        aligns = [WD_ALIGN_PARAGRAPH.CENTER]*len(vals)
        aligns[1] = WD_ALIGN_PARAGRAPH.LEFT
        aligns[3] = WD_ALIGN_PARAGRAPH.LEFT

        for cell, val, aln, w in zip(tr.cells, vals, aligns, widths):
            cell.width = w
            set_cell_bg(cell, bg)
            p = cell.paragraphs[0]
            p.alignment = aln
            run = p.add_run(val)
            run.font.size = Pt(8)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    doc.add_paragraph()
    doc.add_page_break()


# ── anomaly detection ──────────────────────────────────────────────────────────

def detect_anomalies(weekly_data, weekly_norad_sets):
    pass_map = defaultdict(dict)   # norad -> {week_idx: total_passes}
    sat_meta  = {}                 # norad -> row dict

    for wi, d in enumerate(weekly_data):
        for r in d:
            pass_map[r["norad"]][wi] = r["total"]
            sat_meta[r["norad"]] = r

    anomalies = []
    for norad, counts in pass_map.items():
        r = sat_meta[norad]
        seen = sorted(counts.keys())
        weeks_label = ", ".join(WEEK_LABELS[i] for i in seen)

        # short human-readable week labels
        WK_SHORT = ["Week 1", "Week 2", "Week 3"]

        # NEW: absent week 1, present week 2 or 3
        if 0 not in counts and len(counts) > 0:
            first_short = WK_SHORT[min(seen)]
            anomalies.append({**r, "weeks_seen": weeks_label,
                               "flag": "New in window",
                               "detail": f"No passes recorded over Balochistan in Week 1 of this analysis. First pass within this window occurred in {first_short}. The satellite may have been active before the analysis period — this window does not cover earlier dates."})
            continue

        # CEASED: present week 1 but not week 3
        if 0 in counts and 2 not in counts:
            last_short = WK_SHORT[max(seen)]
            anomalies.append({**r, "weeks_seen": weeks_label,
                               "flag": "Absent in final week",
                               "detail": f"No passes recorded over Balochistan in Week 3 of this analysis. Last pass within this window was in {last_short}. This does not mean the satellite is inactive — it may continue operating beyond the analysis period."})
            continue

        # SURGE >= 40%
        for wi in range(len(weekly_data)-1):
            if wi in counts and wi+1 in counts and counts[wi] > 0:
                pct = (counts[wi+1] - counts[wi]) / counts[wi] * 100
                if pct >= 40:
                    prev_c, curr_c = counts[wi], counts[wi+1]
                    anomalies.append({**r, "weeks_seen": weeks_label,
                                       "flag": "Pass surge",
                                       "detail": f"Passes over Balochistan increased sharply from {prev_c} in {WK_SHORT[wi]} to {curr_c} in {WK_SHORT[wi+1]}. This is {int(pct)}% more activity than the previous week."})
                    break

        # DROP >= 40%
        for wi in range(len(weekly_data)-1):
            if wi in counts and wi+1 in counts and counts[wi] > 0:
                pct = (counts[wi] - counts[wi+1]) / counts[wi] * 100
                if pct >= 40:
                    prev_c, curr_c = counts[wi], counts[wi+1]
                    anomalies.append({**r, "weeks_seen": weeks_label,
                                       "flag": "Pass drop",
                                       "detail": f"Passes over Balochistan dropped from {prev_c} in {WK_SHORT[wi]} to {curr_c} in {WK_SHORT[wi+1]}. This is a {int(pct)}% reduction in coverage activity."})
                    break

    anomalies.sort(key=lambda x: (COUNTRY_ORDER.index(x["country"]), x["res"]))
    return anomalies


# ── anomaly table ──────────────────────────────────────────────────────────────

def add_anomaly_table(doc, anomalies):
    # flag-type background colours (document-level, not country)
    FLAG_BG = {
        "New in window":       "FFFACD",   # lemon
        "Absent in final week": "FFD0D0",  # pink
        "Pass surge":           "D0F5FF",  # sky
        "Pass drop":            "FFE8CC",  # amber
    }

    heading(doc, "Abnormal Activity — Flagged Satellites", size=14,
            color=RGBColor(0x8B,0x00,0x00))
    p = doc.add_paragraph(
        f"{len(anomalies)} satellites flagged across India / Israel / USA / France  "
        f"(resolution <= 1 m, Quetta City, 17 Jan – 7 Feb 2026)")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in p.runs:
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(0x55,0x55,0x55)
    doc.add_paragraph()

    a_cols   = ["#","Satellite","NORAD","Country","Sensor","Res (m)",
                "Weeks Present","Flag","Detail"]
    a_widths = [Cm(0.7),Cm(3.8),Cm(1.9),Cm(2.2),Cm(1.3),Cm(1.5),
                Cm(2.2),Cm(2.2),Cm(6.8)]

    atbl = doc.add_table(rows=1, cols=len(a_cols))
    atbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    atbl.style = "Table Grid"

    for cell, col, w in zip(atbl.rows[0].cells, a_cols, a_widths):
        cell.width = w
        set_cell_bg(cell, "1A1A2E")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(col)
        run.bold = True
        run.font.color.rgb = RGBColor(0xFF,0xFF,0xFF)
        run.font.size = Pt(8)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    for idx, a in enumerate(anomalies, 1):
        bg = FLAG_BG.get(a["flag"], "FFFFFF")
        tr = atbl.add_row()
        avals = [str(idx), a["name"], a["norad"], a["country"], a["sensor"],
                 f"{a['res']:.2f}", a["weeks_seen"], a["flag"], a["detail"]]
        aaligns = [WD_ALIGN_PARAGRAPH.CENTER]*len(avals)
        aaligns[1] = WD_ALIGN_PARAGRAPH.LEFT
        aaligns[3] = WD_ALIGN_PARAGRAPH.LEFT
        aaligns[8] = WD_ALIGN_PARAGRAPH.LEFT

        for cell, val, aln, w in zip(tr.cells, avals, aaligns, a_widths):
            cell.width = w
            set_cell_bg(cell, bg)
            p = cell.paragraphs[0]
            p.alignment = aln
            run = p.add_run(val)
            run.font.size = Pt(8)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    doc.add_page_break()


# ── summary statistics table ───────────────────────────────────────────────────

def add_summary_table(doc, weekly_data):
    heading(doc, "Summary Statistics by Week", size=13,
            color=RGBColor(0x1A,0x1A,0x2E))
    doc.add_paragraph()

    cols   = ["Metric"] + WEEK_LABELS
    widths = [Cm(5.2), Cm(4.0), Cm(4.0), Cm(4.0)]

    stbl = doc.add_table(rows=1, cols=4)
    stbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    stbl.style = "Table Grid"

    for cell, col, w in zip(stbl.rows[0].cells, cols, widths):
        cell.width = w
        set_cell_bg(cell, "1A1A2E")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(col)
        run.bold = True
        run.font.color.rgb = RGBColor(0xFF,0xFF,0xFF)
        run.font.size = Pt(9)

    def row_vals(label, fn, bg_left="E8EAF6", bg_right="FFFFFF"):
        tr = stbl.add_row()
        vals = [label] + [fn(d) for d in weekly_data]
        for ci, (cell, val, w) in enumerate(zip(tr.cells, vals, widths)):
            cell.width = w
            set_cell_bg(cell, bg_left if ci==0 else bg_right)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if ci==0 else WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(str(val))
            run.font.size = Pt(9)
            if ci == 0:
                run.bold = True

    row_vals("Total Distinct Satellites",
             lambda d: len(d))
    row_vals("Total Overhead Passes",
             lambda d: sum(r["overhead"] for r in d))
    row_vals("Total Tilt-Range Passes",
             lambda d: sum(r["tilt"] for r in d))
    row_vals("Total All Passes",
             lambda d: sum(r["total"] for r in d))

    # spacer row
    tr = stbl.add_row()
    for cell, w in zip(tr.cells, widths):
        cell.width = w
        set_cell_bg(cell, "D0D0D0")
        p = cell.paragraphs[0]
        run = p.add_run("By Country")
        run.bold = True
        run.font.size = Pt(8.5)
        run.font.color.rgb = RGBColor(0x1A,0x1A,0x2E)

    for country in COUNTRY_ORDER:
        bg_c = COUNTRY_CFG[country]["bg"]
        row_vals(f"  {country} — Satellites",
                 lambda d, c=country: sum(1 for r in d if r["country"]==c),
                 bg_left=bg_c, bg_right=bg_c)
        row_vals(f"  {country} — Overhead",
                 lambda d, c=country: sum(r["overhead"] for r in d if r["country"]==c),
                 bg_left=bg_c, bg_right=bg_c)
        row_vals(f"  {country} — Tilt",
                 lambda d, c=country: sum(r["tilt"] for r in d if r["country"]==c),
                 bg_left=bg_c, bg_right=bg_c)
        row_vals(f"  {country} — Total Passes",
                 lambda d, c=country: sum(r["total"] for r in d if r["country"]==c),
                 bg_left=bg_c, bg_right=bg_c)

    doc.add_paragraph()
    doc.add_page_break()


# ── main ───────────────────────────────────────────────────────────────────────

def main():
    print("[1/7] Loading and filtering CSV data ...")
    weekly_data = []
    for label in WEEK_LABELS:
        rows = load_csv(CSV_FILES[label])
        weekly_data.append(rows)
        by_c = defaultdict(int)
        for r in rows:
            by_c[r["country"]] += 1
        summary = " | ".join(f"{c}:{by_c[c]}" for c in COUNTRY_ORDER if by_c[c])
        print(f"      {label}: {len(rows)} satellites  [{summary}]")

    weekly_norad_sets = [{r["norad"] for r in d} for d in weekly_data]
    all_norads = set().union(*weekly_norad_sets)
    presence   = {n: sum(1 for s in weekly_norad_sets if n in s) for n in all_norads}

    print(f"      Unique satellites across period: {len(all_norads)}")

    print("[2/7] Detecting anomalies ...")
    anomalies = detect_anomalies(weekly_data, weekly_norad_sets)
    print(f"      {len(anomalies)} entries flagged")

    print("[3/7] Generating comparison chart ...")
    chart_buf = make_chart(weekly_data)

    print("[4/7] Building Word document ...")
    doc = Document()

    for section in doc.sections:
        section.top_margin    = Cm(1.5)
        section.bottom_margin = Cm(1.5)
        section.left_margin   = Cm(1.5)
        section.right_margin  = Cm(1.5)

    # ── TITLE PAGE ──────────────────────────────────────────────────────────────
    doc.add_paragraph()
    heading(doc, "GIC SATELLITE TRACKER", size=24, color=RGBColor(0x1A,0x1A,0x2E))
    heading(doc, "Geospatial Intelligence Centre  |  Satellite Observation Platform",
            size=13, color=RGBColor(0x16,0x21,0x3E))
    heading(doc, "Quetta City Coverage Report  |  17 January - 7 February 2026",
            size=11, color=RGBColor(0x44,0x44,0x44))
    doc.add_paragraph()

    heading(doc, "Priority Countries: India  |  Israel  |  USA  |  France",
            size=12, color=RGBColor(0x8B,0x00,0x00), bold=True)
    heading(doc, "Resolution Filter: <= 1.0 m  |  Source: Space-Track Historical TLE Archive  |  Verified: Reference Book May 2026",
            size=10, color=RGBColor(0x55,0x55,0x55), bold=False)
    doc.add_paragraph()

    # statistics banner
    total_sats   = len(all_norads)
    total_passes = sum(sum(r["total"] for r in d) for d in weekly_data)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(10)
    run = p.add_run(
        f"Analysis: 3 weeks  |  {total_sats} unique satellites  |  "
        f"{total_passes:,} total passes across period"
    )
    run.font.size = Pt(10)
    run.font.color.rgb = RGBColor(0x33,0x33,0x33)

    # legend
    heading(doc, "Colour Legend (by Country)", size=11,
            color=RGBColor(0x1A,0x1A,0x2E))
    add_legend(doc)
    doc.add_paragraph()

    # anomaly legend
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for label, hex_c in [("New in window","CCBB00"),("Absent in final week","C83030"),
                          ("Pass surge","0099BB"),("Pass drop","CC6600")]:
        sq = p.add_run("  \u25a0 ")
        sq.font.color.rgb = RGBColor(*bytes.fromhex(hex_c))
        sq.font.size = Pt(12)
        lbl = p.add_run(f"{label}   ")
        lbl.font.size = Pt(9)

    doc.add_page_break()

    # ── COMPARISON CHART ────────────────────────────────────────────────────────
    print("[5/7] Inserting chart ...")
    heading(doc, "Weekly Comparison — Passes & Satellite Distribution", size=14,
            color=RGBColor(0x1A,0x1A,0x2E))
    doc.add_paragraph()
    doc.add_picture(chart_buf, width=Inches(7.4))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph()

    # ── SUMMARY TABLE ───────────────────────────────────────────────────────────
    add_summary_table(doc, weekly_data)

    # ── ABNORMAL ACTIVITY ───────────────────────────────────────────────────────
    add_anomaly_table(doc, anomalies)

    # ── PER-WEEK TABLES ─────────────────────────────────────────────────────────
    for wi, (label, rows) in enumerate(zip(WEEK_LABELS, weekly_data)):
        print(f"[6/7] Week table {wi+1}/3: {label}  ({len(rows)} sats) ...")
        add_week_table(doc, label, rows, presence)

    # ── FOOTER ──────────────────────────────────────────────────────────────────
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(
        "CONTROLLED  //  NOT FOR PUBLIC RELEASE  //  GIC INTERNAL USE ONLY\n"
        "Data: Space-Track.org historical archive (period-accurate TLEs). "
        "Passes via SGP4 propagation over Quetta City AOI (30.18N, 66.99E, ~40km box). "
        "Satellite list verified against Reference Book May 2026 — imagery & military surveillance satellites only (<=1.0 m). "
        "Agriculture, land-monitoring and non-surveillance satellites excluded."
    )
    run.font.size = Pt(7)
    run.font.color.rgb = RGBColor(0x88,0x88,0x88)

    # ── SAVE ────────────────────────────────────────────────────────────────────
    print("[7/7] Saving document ...")
    OUT_PROJ.parent.mkdir(parents=True, exist_ok=True)
    for dest in [OUT_DESKTOP, OUT_PROJ]:
        try:
            doc.save(dest)
            print(f"      Saved -> {dest}")
        except PermissionError:
            # file is open in Word — save with a timestamp suffix on desktop
            from datetime import datetime
            alt = dest.parent / f"GIC Satellite Tracker_{datetime.now().strftime('%H%M%S')}.docx"
            doc.save(alt)
            print(f"      (file locked) Saved -> {alt}")

    # verification
    d2 = Document(str(OUT_PROJ))
    print(f"\n  Tables in document: {len(d2.tables)}")
    for i, t in enumerate(d2.tables):
        print(f"    Table {i+1}: {len(t.rows)} rows x {len(t.columns)} cols")
    print("\nDone.")


if __name__ == "__main__":
    main()
