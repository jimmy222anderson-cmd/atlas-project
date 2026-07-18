"""
AOI coverage Word report — the desktop / exe counterpart of the dashboard's
"AOI" tab. It computes a custom polygon's real-SGP4 15-day coverage with the
SHARED aoi_forecast engine (identical numbers to the mobile app + dashboard) and
writes documents/AOI_Coverage_<date>.docx.

Polygon source (first that exists):
  1. aoi_config.json  ->  {"polygon": [[lat, lon], ...], "name": "..."}
  2. a built-in sample AOI (northern Pakistan) so it always produces output.

Run standalone:  python aoi_report.py
Or import build_aoi_report(polygon, name) from the desktop app.
"""
from __future__ import annotations

import datetime
import json
import os

import aoi_forecast

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOCS_DIR = os.path.join(BASE_DIR, "documents")
TLE_CACHE = os.path.join(BASE_DIR, "tle_cache_celestrak.json")
AOI_CONFIG = os.path.join(BASE_DIR, "aoi_config.json")

SAMPLE_AOI = {
    "name": "Sample AOI · Northern Pakistan",
    "polygon": [[33.0, 72.0], [34.5, 72.0], [34.5, 74.0], [33.0, 74.0]],
}


def _load_fleet() -> list[dict]:
    with open(TLE_CACHE, "r", encoding="utf-8") as f:
        d = json.load(f)
    sats = []
    for k, v in d.items():
        if not isinstance(v, dict) or not v.get("line1") or not v.get("line2"):
            continue
        r = v.get("resolution_m")
        if r is not None and r > 3.0:
            continue
        sats.append({"name": v.get("name"), "norad": str(k), "sensor": v.get("sensor"),
                     "resolution_m": r, "country": v.get("country"),
                     "line1": v["line1"], "line2": v["line2"]})
    return sats


def _load_aoi() -> dict:
    if os.path.isfile(AOI_CONFIG):
        try:
            with open(AOI_CONFIG, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            if cfg.get("polygon") and len(cfg["polygon"]) >= 3:
                cfg.setdefault("name", "Custom AOI")
                return cfg
        except Exception:
            pass
    return SAMPLE_AOI


def _mm(m: int) -> str:
    return "%02d:%02d" % (m // 60, m % 60)


def build_aoi_report(polygon: list[list[float]] | None = None,
                     name: str = "Custom AOI",
                     days: int = 15) -> str:
    """Compute + write the AOI coverage report. Returns the .docx path."""
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    if polygon is None:
        cfg = _load_aoi()
        polygon, name = cfg["polygon"], cfg.get("name", name)

    fleet = _load_fleet()
    res = aoi_forecast.compute_aoi_forecast(polygon, fleet, days=days)
    dd = res["days"]

    total_blind = sum(d["blind_min"] for d in dd)
    longest = max((d["longest_gap"] for d in dd), default=0)
    overhead = sum(d["over"] for d in dd)
    max_sats = max((d["sats"] for d in dd), default=0)
    avg_blind = round(total_blind / max(1, len(dd)))

    doc = Document()
    h = doc.add_heading("ATLAS · Custom AOI Coverage Forecast", level=0)
    doc.add_paragraph(name)
    p = doc.add_paragraph()
    p.add_run("Generated %s · %d-day window · real SGP4 over the polygon · ≤3 m fleet (%d sats reaching AOI)"
              % (res["generated_at"], len(dd), res["satellite_count"]))
    p.runs[0].font.size = Pt(8)
    p.runs[0].font.color.rgb = RGBColor(0x66, 0x77, 0x88)

    # Polygon vertices
    doc.add_heading("Area of interest", level=2)
    doc.add_paragraph("Polygon vertices (lat, lon): " +
                      "  ".join("(%.3f, %.3f)" % (v[0], v[1]) for v in polygon))

    # KPI summary
    doc.add_heading("Summary", level=2)
    kt = doc.add_table(rows=0, cols=2)
    kt.style = "Light Grid Accent 1"
    for k, v in [
        ("Total blind time (%dd)" % len(dd), "%.0f h  (%d%% unobserved)"
            % (total_blind / 60, round(total_blind / (len(dd) * 1440) * 100))),
        ("Average blind / day", "%d min  (%.1f h)" % (avg_blind, avg_blind / 60)),
        ("Longest single blind window", "%d min" % longest),
        ("Overhead passes (%dd)" % len(dd), "%d directly over the AOI" % overhead),
        ("Satellites reaching AOI", "%d  (≤3 m fleet)" % max_sats),
    ]:
        row = kt.add_row().cells
        row[0].text = k
        row[1].text = v

    # Per-day table
    doc.add_heading("Daily coverage", level=2)
    t = doc.add_table(rows=1, cols=6)
    t.style = "Light Grid Accent 1"
    hdr = t.rows[0].cells
    for i, c in enumerate(["Date (PKT)", "Overhead", "Tilt-range", "Blind (min)", "Longest gap", "Sats"]):
        hdr[i].text = c
    for d in dd:
        r = t.add_row().cells
        r[0].text = d["date"]
        r[1].text = str(d["over"])
        r[2].text = str(d["tilt"])
        r[3].text = str(d["blind_min"])
        r[4].text = str(d["longest_gap"])
        r[5].text = str(d["sats"])

    # Today's blind windows (the exploitable gaps)
    if dd:
        doc.add_heading("Today · unobserved (blind) windows · PKT", level=2)
        blinds = dd[0].get("blind", [])
        if blinds:
            for s, e in blinds:
                doc.add_paragraph("%s – %s   (%d min)" % (_mm(s), _mm(e), e - s), style="List Bullet")
        else:
            doc.add_paragraph("No blind windows — continuous coverage today.")

    os.makedirs(DOCS_DIR, exist_ok=True)
    today = res["generated_at"][:10]
    out = os.path.join(DOCS_DIR, "AOI_Coverage_%s.docx" % today)
    doc.save(out)
    return out


if __name__ == "__main__":
    path = build_aoi_report()
    print("[AOI-REPORT] wrote", path)
