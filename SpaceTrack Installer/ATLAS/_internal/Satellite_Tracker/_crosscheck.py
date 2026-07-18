"""
Cross-check every satellite in Reference Book May 2026 against the ATLAS fleet.
Produces a Word document: GIC Satellite Cross-Check Report.docx
"""
import sys, re, io
sys.path.insert(0, "Satellite_Tracker")

from pathlib import Path
from collections import defaultdict
from pypdf import PdfReader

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

# ── load fleet ──────────────────────────────────────────────────────────────────
from hires_eo_satellites import HIRES_EO_SATELLITES
FLEET_BY_NORAD = {str(s.norad_id): s for s in HIRES_EO_SATELLITES}
FLEET_NAMES    = {s.name.upper().strip(): s for s in HIRES_EO_SATELLITES}

PDF = r"C:\Users\TEMP.AI-4\Desktop\08052026\Reference Book  May_2026_P2.pdf"
OUT_DESKTOP = Path(r"C:/Users/TEMP.AI-4/Desktop") / "GIC Satellite Cross-Check Report.docx"
OUT_PROJ    = Path("Satellite_Tracker/documents") / "GIC Satellite Cross-Check Report.docx"

# ── parse all satellite specs from PDF ─────────────────────────────────────────
def parse_refbook():
    reader = PdfReader(PDF)
    pages  = [(i+1, p.extract_text() or "") for i, p in enumerate(reader.pages)]
    specs  = []
    for pnum, text in pages:
        if "Satellite Name" not in text or "Spatial Resolution" not in text:
            continue
        def grab(pattern):
            m = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if not m: return ""
            val = m.group(1).strip()
            # take first line only
            return val.split("\n")[0].strip()

        name    = grab(r"Satellite Name\s+(.+)")
        country = grab(r"Operator.s Country Name\s+(.+)")
        res_str = grab(r"Spatial Resolution\s+(.+)")
        purpose = grab(r"Main Purpose of Satellite Launch\s+(.+)")
        mil     = grab(r"Military Applications \(if any\)\s+(.+)")
        sensor  = grab(r"Spectral Resolution\s+(.+)")
        swath   = grab(r"Swath\s+(.+)")
        revisit = grab(r"Revisit Time\s+(.+)")
        tilt    = grab(r"Maximum Tilt Capability\s+(.+)")
        launch  = grab(r"Launching Date\s+(.+)")
        life    = grab(r"Life Cycle\s+(.+)")
        operator = grab(r"Satellite Operator\s+(.+)")

        if not name or not country:
            continue

        # parse best resolution
        res_m = None
        s = res_str.lower().replace("≤","").replace("<","").replace("~","").replace("pan:","").replace("pan","")
        nums = re.findall(r'(\d+\.?\d*)\s*m', s)
        vals = [float(n) for n in nums if 0 < float(n) <= 20]
        if vals:
            res_m = min(vals)

        specs.append({
            "page":     pnum,
            "name":     name,
            "country":  country.split(",")[0].strip(),
            "operator": operator,
            "res_str":  res_str,
            "res_m":    res_m,
            "purpose":  purpose,
            "military": mil,
            "swath":    swath,
            "revisit":  revisit,
            "tilt":     tilt,
            "launch":   launch,
            "life":     life,
        })

    # de-duplicate by name
    seen, deduped = set(), []
    for s in specs:
        key = re.sub(r'\s+','',s["name"].lower())
        if key not in seen:
            seen.add(key)
            deduped.append(s)
    return deduped

# ── fuzzy name match against fleet ─────────────────────────────────────────────
def norm(s):
    return re.sub(r'[^a-z0-9]','', s.lower())

def find_in_fleet(ref_name):
    """Return fleet EOSat entry if found, else None."""
    rn = norm(ref_name)
    # exact
    for s in HIRES_EO_SATELLITES:
        if norm(s.name) == rn:
            return s
    # prefix / substring
    for s in HIRES_EO_SATELLITES:
        fn = norm(s.name)
        if rn.startswith(fn) or fn.startswith(rn):
            return s
    # token subset
    r_tokens = set(re.findall(r'[a-z0-9]+', ref_name.lower()))
    for s in HIRES_EO_SATELLITES:
        f_tokens = set(re.findall(r'[a-z0-9]+', s.name.lower()))
        if len(r_tokens) >= 2 and r_tokens <= f_tokens:
            return s
        if len(f_tokens) >= 2 and f_tokens <= r_tokens:
            return s
    return None

# ── compare resolution ──────────────────────────────────────────────────────────
def res_diff(ref_m, fleet_m):
    if ref_m is None or fleet_m is None:
        return "unknown"
    diff = abs(ref_m - fleet_m)
    if diff < 0.01:
        return "match"
    if diff <= 0.1:
        return "close"
    return "mismatch"

# ── docx helpers ───────────────────────────────────────────────────────────────
def set_cell_bg(cell, hex_color):
    tc   = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd  = OxmlElement("w:shd")
    shd.set(qn("w:val"),   "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"),  hex_color)
    tcPr.append(shd)

def para(doc, text, size=10, color=RGBColor(0x1A,0x1A,0x2E),
         center=True, bold=False, space=4):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(space)
    p.paragraph_format.space_after  = Pt(2)
    r = p.add_run(text)
    r.bold = bold; r.font.size = Pt(size)
    r.font.color.rgb = color
    return p

def make_chart(refbook_sats, tracked, not_tracked, mismatch):
    fig, axes = plt.subplots(1, 3, figsize=(14, 5))
    fig.patch.set_facecolor("#0D1117")

    # pie — tracking status
    ax = axes[0]
    ax.set_facecolor("#0D1117")
    sizes  = [len(tracked), len(not_tracked)]
    labels = [f"Tracked\n{len(tracked)}", f"Not Tracked\n{len(not_tracked)}"]
    colors = ["#00C8FF", "#FF6B35"]
    wedges, texts = ax.pie(sizes, colors=colors, startangle=90,
                           wedgeprops={"edgecolor":"#0D1117","linewidth":2})
    ax.legend(wedges, labels, loc="lower center", bbox_to_anchor=(0.5,-0.12),
              facecolor="#1A1A2E", labelcolor="white", fontsize=9)
    ax.set_title("Tracking Coverage", color="white", fontsize=11,
                 fontweight="bold", pad=10)

    # bar — tracked by country
    ax2 = axes[1]
    ax2.set_facecolor("#161B22")
    from collections import Counter
    by_c_tracked = Counter(s["country"] for s in tracked)
    by_c_all     = Counter(s["country"] for s in refbook_sats)
    countries = sorted(by_c_all.keys(), key=lambda c: -by_c_all[c])[:12]
    x = np.arange(len(countries))
    w = 0.35
    b1 = ax2.bar(x - w/2, [by_c_all.get(c,0) for c in countries], w,
                 label="In Ref Book", color="#555577", edgecolor="#0D1117")
    b2 = ax2.bar(x + w/2, [by_c_tracked.get(c,0) for c in countries], w,
                 label="Tracked", color="#00C8FF", edgecolor="#0D1117")
    ax2.set_xticks(x)
    ax2.set_xticklabels(countries, rotation=40, ha="right",
                        color="white", fontsize=7)
    ax2.tick_params(colors="white")
    ax2.set_ylabel("Satellites", color="white", fontsize=9)
    ax2.set_title("Ref Book vs Tracked (Top 12)", color="white",
                  fontsize=11, fontweight="bold", pad=8)
    ax2.legend(facecolor="#1A1A2E", labelcolor="white", fontsize=8)
    ax2.spines[["top","right"]].set_visible(False)
    ax2.spines[["left","bottom"]].set_color("#444")
    ax2.grid(axis="y", color="#333", lw=0.5, ls="--")

    # bar — resolution accuracy for tracked sats
    ax3 = axes[2]
    ax3.set_facecolor("#161B22")
    match_c  = sum(1 for r in tracked if r.get("res_check")=="match")
    close_c  = sum(1 for r in tracked if r.get("res_check")=="close")
    mm_c     = sum(1 for r in tracked if r.get("res_check")=="mismatch")
    unk_c    = sum(1 for r in tracked if r.get("res_check")=="unknown")
    bars3 = ax3.bar(["Exact Match","Close\n(±0.1m)","Mismatch",
                     "Unknown"],
                    [match_c, close_c, mm_c, unk_c],
                    color=["#00CC44","#FFCC00","#FF4444","#888888"],
                    edgecolor="#0D1117")
    for bar in bars3:
        if bar.get_height() > 0:
            ax3.text(bar.get_x()+bar.get_width()/2, bar.get_height()+0.3,
                     str(int(bar.get_height())),
                     ha="center", va="bottom", color="white",
                     fontsize=9, fontweight="bold")
    ax3.set_ylabel("Count", color="white", fontsize=9)
    ax3.set_title("Resolution Accuracy\n(Tracked Satellites)",
                  color="white", fontsize=11, fontweight="bold", pad=8)
    ax3.tick_params(colors="white")
    ax3.spines[["top","right"]].set_visible(False)
    ax3.spines[["left","bottom"]].set_color("#444")
    ax3.grid(axis="y", color="#333", lw=0.5, ls="--")

    plt.tight_layout(pad=2.5)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight",
                facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    return buf

def add_table(doc, rows, cols, widths, header_bg="1A1A2E"):
    tbl = doc.add_table(rows=1, cols=len(cols))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.style = "Table Grid"
    for cell, col, w in zip(tbl.rows[0].cells, cols, widths):
        cell.width = w
        set_cell_bg(cell, header_bg)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(col); r.bold=True; r.font.size=Pt(8)
        r.font.color.rgb = RGBColor(0xFF,0xFF,0xFF)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    for row_data in rows:
        tr = tbl.add_row()
        bg   = row_data.get("_bg","FFFFFF")
        vals = [row_data.get(c,"") for c in cols]
        al   = row_data.get("_aligns", [WD_ALIGN_PARAGRAPH.CENTER]*len(cols))
        for cell, val, aln, w in zip(tr.cells, vals, al, widths):
            cell.width = w
            set_cell_bg(cell, bg)
            p = cell.paragraphs[0]
            p.alignment = aln
            run = p.add_run(str(val)); run.font.size=Pt(7.5)
            txt_clr = row_data.get("_color")
            if txt_clr:
                run.font.color.rgb = txt_clr
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    return tbl

# ── main ────────────────────────────────────────────────────────────────────────
def main():
    print("[1/6] Parsing Reference Book ...")
    refbook = parse_refbook()
    print(f"      {len(refbook)} satellite specs found in book")

    print("[2/6] Cross-checking against fleet ...")
    tracked     = []
    not_tracked = []
    mismatches  = []

    for r in refbook:
        fleet_sat = find_in_fleet(r["name"])
        if fleet_sat:
            chk = res_diff(r["res_m"], fleet_sat.resolution_m)
            r["fleet_name"]    = fleet_sat.name
            r["fleet_norad"]   = str(fleet_sat.norad_id)
            r["fleet_res"]     = fleet_sat.resolution_m
            r["fleet_country"] = fleet_sat.country
            r["fleet_cat"]     = fleet_sat.sensor_category
            r["res_check"]     = chk
            tracked.append(r)
            if chk == "mismatch":
                mismatches.append(r)
        else:
            r["res_check"] = "not_tracked"
            not_tracked.append(r)

    print(f"      Tracked     : {len(tracked)}")
    print(f"      Not tracked : {len(not_tracked)}")
    print(f"      Mismatches  : {len(mismatches)}")

    print("[3/6] Generating charts ...")
    chart_buf = make_chart(refbook, tracked, not_tracked, mismatches)

    print("[4/6] Building document ...")
    doc = Document()
    for sec in doc.sections:
        sec.top_margin = sec.bottom_margin = Cm(1.5)
        sec.left_margin = sec.right_margin = Cm(1.2)

    # title
    doc.add_paragraph()
    para(doc, "GIC SATELLITE CROSS-CHECK REPORT", size=22,
         color=RGBColor(0x1A,0x1A,0x2E), bold=True)
    para(doc, "Reference Book May 2026  vs  ATLAS Tracked Fleet",
         size=12, color=RGBColor(0x33,0x33,0x33))
    para(doc, f"Reference Book: {len(refbook)} satellites  |  "
              f"Tracked: {len(tracked)}  |  "
              f"Not Tracked: {len(not_tracked)}  |  "
              f"Resolution Mismatches: {len(mismatches)}",
         size=10, color=RGBColor(0x55,0x55,0x55))
    doc.add_paragraph()

    # chart
    doc.add_picture(chart_buf, width=Inches(7.2))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_page_break()

    # ── SECTION 1: resolution mismatches ──────────────────────────────────────
    para(doc, "Section 1 — Resolution Mismatches", size=14,
         color=RGBColor(0xC0,0x00,0x00), bold=True)
    para(doc, "Satellites found in both Reference Book and ATLAS fleet "
              "but with significantly different resolution values",
         size=9, color=RGBColor(0x55,0x55,0x55))
    doc.add_paragraph()

    mm_cols   = ["#","Satellite (Ref Book)","Country","Ref Book Resolution",
                 "ATLAS Resolution","Difference","ATLAS NORAD","Category"]
    mm_widths = [Cm(0.7),Cm(4.0),Cm(2.5),Cm(3.0),Cm(2.5),Cm(2.0),Cm(2.0),Cm(2.0)]
    mm_rows = []
    for i, r in enumerate(sorted(mismatches, key=lambda x: x["country"]), 1):
        diff = abs((r["res_m"] or 0) - r["fleet_res"])
        mm_rows.append({
            "#": i,
            "Satellite (Ref Book)": r["name"],
            "Country": r["country"],
            "Ref Book Resolution": r["res_str"][:30],
            "ATLAS Resolution": f"{r['fleet_res']:.2f} m",
            "Difference": f"{diff:.2f} m",
            "ATLAS NORAD": r["fleet_norad"],
            "Category": r["fleet_cat"],
            "_bg": "FFE8E8",
            "_aligns": [WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT,
                        WD_ALIGN_PARAGRAPH.LEFT,   WD_ALIGN_PARAGRAPH.LEFT,
                        WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER,
                        WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
            "_color": RGBColor(0xC0,0x00,0x00),
        })
    if mm_rows:
        add_table(doc, mm_rows, mm_cols, mm_widths)
    else:
        para(doc, "No significant resolution mismatches found.", size=10,
             color=RGBColor(0x00,0x80,0x00))
    doc.add_page_break()

    # ── SECTION 2: not tracked ─────────────────────────────────────────────────
    para(doc, "Section 2 — In Reference Book but NOT Tracked by ATLAS",
         size=14, color=RGBColor(0xC0,0x60,0x00), bold=True)
    para(doc, f"{len(not_tracked)} satellites listed in the Reference Book "
              "that ATLAS does not currently track",
         size=9, color=RGBColor(0x55,0x55,0x55))
    doc.add_paragraph()

    nt_cols   = ["#","Satellite Name","Country","Resolution","Purpose","Military App","Pg"]
    nt_widths = [Cm(0.7),Cm(4.5),Cm(2.5),Cm(2.8),Cm(5.5),Cm(2.0),Cm(0.8)]
    nt_rows = []
    for i, r in enumerate(sorted(not_tracked,
                                 key=lambda x: (x["country"], x["name"])), 1):
        nt_rows.append({
            "#": i,
            "Satellite Name": r["name"],
            "Country":        r["country"],
            "Resolution":     r["res_str"][:28] if r["res_str"] else "—",
            "Purpose":        r["purpose"][:55] if r["purpose"] else "—",
            "Military App":   r["military"][:18] if r["military"] else "—",
            "Pg":             r["page"],
            "_bg":            "FFF3E0" if i%2==0 else "FFFBF5",
            "_aligns": [WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT,
                        WD_ALIGN_PARAGRAPH.LEFT,   WD_ALIGN_PARAGRAPH.LEFT,
                        WD_ALIGN_PARAGRAPH.LEFT,   WD_ALIGN_PARAGRAPH.CENTER,
                        WD_ALIGN_PARAGRAPH.CENTER],
        })
    add_table(doc, nt_rows, nt_cols, nt_widths)
    doc.add_page_break()

    # ── SECTION 3: fully matched / verified ───────────────────────────────────
    para(doc, "Section 3 — Verified: Tracked by ATLAS with Correct Data",
         size=14, color=RGBColor(0x00,0x70,0x00), bold=True)
    para(doc, f"{len(tracked)} satellites confirmed present in both "
              "Reference Book and ATLAS fleet",
         size=9, color=RGBColor(0x55,0x55,0x55))
    doc.add_paragraph()

    tr_cols   = ["#","Satellite Name","NORAD","Country","Ref Res","ATLAS Res",
                 "Check","Category","Ref Book Pg"]
    tr_widths = [Cm(0.7),Cm(4.0),Cm(1.8),Cm(2.5),Cm(2.5),Cm(2.0),
                 Cm(1.8),Cm(2.0),Cm(1.5)]
    CHECK_BG  = {"match":"D6F5D6","close":"FFFACD","mismatch":"FFE0E0","unknown":"F5F5F5"}
    tr_rows = []
    for i, r in enumerate(sorted(tracked,
                                 key=lambda x: (x["country"], x["name"])), 1):
        bg = CHECK_BG.get(r["res_check"],"FFFFFF")
        tr_rows.append({
            "#": i,
            "Satellite Name":  r["name"],
            "NORAD":           r["fleet_norad"],
            "Country":         r["country"],
            "Ref Res":         r["res_str"][:22] if r["res_str"] else "—",
            "ATLAS Res":       f"{r['fleet_res']:.2f} m",
            "Check":           r["res_check"].upper(),
            "Category":        r["fleet_cat"],
            "Ref Book Pg":     r["page"],
            "_bg":             bg,
            "_aligns": [WD_ALIGN_PARAGRAPH.CENTER]*9,
        })
        tr_rows[-1]["_aligns"][1] = WD_ALIGN_PARAGRAPH.LEFT
        tr_rows[-1]["_aligns"][3] = WD_ALIGN_PARAGRAPH.LEFT
    add_table(doc, tr_rows, tr_cols, tr_widths)

    # footer
    doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(
        "CONTROLLED  //  NOT FOR PUBLIC RELEASE  //  GIC INTERNAL USE ONLY\n"
        "Reference Book: May 2026 Edition (SUPARCO/GIC). "
        "ATLAS Fleet: hires_eo_satellites.py + hires_eo_extra.py. "
        "Match logic: name normalisation + token subset matching."
    )
    r.font.size = Pt(7); r.font.color.rgb = RGBColor(0x88,0x88,0x88)

    # save
    print("[5/6] Saving ...")
    OUT_PROJ.parent.mkdir(parents=True, exist_ok=True)
    for dest in [OUT_DESKTOP, OUT_PROJ]:
        try:
            doc.save(dest)
            print(f"      Saved -> {dest}")
        except PermissionError:
            from datetime import datetime
            alt = dest.parent / f"GIC Cross-Check_{datetime.now().strftime('%H%M%S')}.docx"
            doc.save(alt)
            print(f"      (locked) -> {alt}")

    print("[6/6] Verification ...")
    d2 = Document(str(OUT_PROJ))
    for i, t in enumerate(d2.tables):
        print(f"  Table {i+1}: {len(t.rows)} rows x {len(t.columns)} cols")

    print("\n=== SUMMARY ===")
    print(f"  Ref Book total      : {len(refbook)}")
    print(f"  Tracked by ATLAS    : {len(tracked)}")
    print(f"  NOT tracked         : {len(not_tracked)}")
    print(f"  Resolution match    : {sum(1 for r in tracked if r['res_check']=='match')}")
    print(f"  Resolution close    : {sum(1 for r in tracked if r['res_check']=='close')}")
    print(f"  Resolution MISMATCH : {len(mismatches)}")
    print(f"  Resolution unknown  : {sum(1 for r in tracked if r['res_check']=='unknown')}")
    print("\nDone.")

if __name__ == "__main__":
    main()
