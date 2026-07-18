"""
ATLAS - Satellite maneuver detection + post-maneuver imaging-risk prediction.

Detects orbital maneuvers by diffing each satellite's TLE-derived orbital
elements across the dated tle_cache backups, then - for every satellite that
maneuvered - propagates its newest TLE forward and reports which Pakistani
strategic sites now fall within its imaging reach.

Run standalone for a console summary, or call build_report() from the GUI.
"""
from __future__ import annotations
import os, sys, json, glob, math, datetime
from datetime import timezone, timedelta

# Make the sibling tracker modules importable whether this file is run
# standalone or imported by the ATLAS dashboard.
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from pakistan_strategic_sites import find_targeted_sites          # noqa: E402
import hires_eo_satellites as cat                                  # noqa: E402
from forecast_15day import propagate                               # noqa: E402

TLE_CACHE     = os.path.join(_HERE, "tle_cache_celestrak.json")
BACKUPS_DIR   = os.path.join(_HERE, "backups")
# Persisted maneuver report — written by the daily pipeline so the Tk
# Maneuver panel can show today's result instantly on open, without
# waiting for a fresh scan.
MANEUVER_JSON = os.path.join(_HERE, "maneuver_report.json")

MU      = 398600.4418       # Earth GM, km^3 / s^2
EARTH_R = 6371.0            # km

# A maneuver is flagged when, between two snapshots, a satellite's
# TLE-derived altitude or inclination changes by more than these amounts -
# well above ordinary TLE-fit noise and atmospheric-drag decay.
ALT_THRESHOLD_KM   = 0.8
INCL_THRESHOLD_DEG = 0.03


# -- TLE element parsing ----------------------------------------------------
def parse_elements(line2: str) -> dict:
    """Orbital elements parsed from TLE line 2 (fixed column slices)."""
    inc  = float(line2[8:16])
    raan = float(line2[17:25])
    ecc  = float("0." + line2[26:33].strip())
    argp = float(line2[34:42])
    ma   = float(line2[43:51])
    n    = float(line2[52:63])                      # mean motion, rev/day
    n_rad_s = n * 2.0 * math.pi / 86400.0
    sma = (MU / (n_rad_s ** 2)) ** (1.0 / 3.0)      # semi-major axis, km
    return {"inc": inc, "raan": raan, "ecc": ecc, "argp": argp,
            "ma": ma, "n": n, "sma": sma, "alt_km": sma - EARTH_R}


# -- load TLE snapshots -----------------------------------------------------
def _load_json(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def load_tle_history() -> list:
    """Chronological [(label, cache_dict), ...] from the dated backups plus
    the current tle_cache_celestrak.json."""
    snaps = []
    if os.path.isdir(BACKUPS_DIR):
        for d in sorted(glob.glob(os.path.join(BACKUPS_DIR, "*"))):
            if not os.path.isdir(d):
                continue
            p = os.path.join(d, "tle_cache_celestrak.json")
            if os.path.isfile(p):
                cache = _load_json(p)
                if cache:
                    snaps.append((os.path.basename(d), cache))
    if os.path.isfile(TLE_CACHE):
        cur = _load_json(TLE_CACHE)
        if cur:
            snaps.append(("current", cur))
    return snaps


# -- maneuver detection -----------------------------------------------------
def detect_maneuvers(snaps: list | None = None) -> list:
    """Diff each satellite's elements across consecutive snapshots and return
    a list of detected-maneuver dicts (newest first)."""
    if snaps is None:
        snaps = load_tle_history()
    if len(snaps) < 2:
        return []

    series: dict = {}
    # Restrict to the curated tracked fleet. The TLE cache is a ~587-object
    # superset (it accumulates every NORAD the forecast engine ever fetched);
    # scanning all of it reports maneuvers for satellites the app doesn't track
    # (e.g. Flock Doves filtered out by the ≤3 m resolution cut). Only fleet
    # NORADs are relevant to the operator.
    fleet = set(str(n) for n in getattr(cat, "BY_NORAD", {}) or {})
    for label, cache in snaps:
        for norad, rec in cache.items():
            if fleet and str(norad) not in fleet:
                continue
            if not isinstance(rec, dict):
                continue
            l1, l2 = rec.get("line1"), rec.get("line2")
            if not l1 or not l2 or len(l2) < 63:
                continue
            try:
                el = parse_elements(l2)
            except (ValueError, ZeroDivisionError):
                continue
            series.setdefault(str(norad), []).append({
                "label": label, "line1": l1, "line2": l2, "el": el,
                "name":     rec.get("name", str(norad)),
                "country":  rec.get("country", "?"),
                "operator": rec.get("operator", "?"),
                "sensor":   rec.get("sensor", "?"),
            })

    maneuvers = []
    for norad, hist in series.items():
        if len(hist) < 2:
            continue
        for a, b in zip(hist, hist[1:]):
            ea, eb = a["el"], b["el"]
            d_alt = eb["alt_km"] - ea["alt_km"]
            d_inc = eb["inc"]    - ea["inc"]
            d_ecc = eb["ecc"]    - ea["ecc"]
            if abs(d_alt) < ALT_THRESHOLD_KM and abs(d_inc) < INCL_THRESHOLD_DEG:
                continue
            kinds = []
            if abs(d_alt) >= ALT_THRESHOLD_KM:
                kinds.append("altitude %s %.1f km"
                             % ("raised" if d_alt > 0 else "lowered", abs(d_alt)))
            if abs(d_inc) >= INCL_THRESHOLD_DEG:
                kinds.append("inclination changed %+.3f deg" % d_inc)
            if abs(d_ecc) >= 0.0005:
                kinds.append("eccentricity changed %+.5f" % d_ecc)
            maneuvers.append({
                "norad": norad, "name": b["name"], "country": b["country"],
                "operator": b["operator"], "sensor": b["sensor"],
                "from_date": a["label"], "to_date": b["label"],
                "summary": "; ".join(kinds),
                "alt_before": round(ea["alt_km"], 1),
                "alt_after":  round(eb["alt_km"], 1),
                "d_alt_km":   round(d_alt, 2),
                "d_incl_deg": round(d_inc, 4),
                "d_ecc":      round(d_ecc, 6),
                "line1": b["line1"], "line2": b["line2"],
            })
    maneuvers.sort(key=lambda m: m["to_date"], reverse=True)
    return maneuvers


# -- post-maneuver imaging-risk prediction ----------------------------------
def predict_targets(maneuver: dict, days: int = 5) -> dict:
    """Propagate the post-maneuver TLE forward `days` days and report which
    Pakistani strategic sites fall within the satellite's imaging reach."""
    norad  = maneuver["norad"]
    l1, l2 = maneuver["line1"], maneuver["line2"]

    reach = cat.standoff_km(norad)
    if reach and reach > 0:
        reach_note = "max off-nadir tilt reach (alt x tan tilt)"
    else:
        reach = 30.0
        reach_note = "nominal swath estimate - no tilt spec on file"

    start = datetime.datetime.now(timezone.utc)
    end   = start + timedelta(days=days)
    LAT0, LAT1, LON0, LON1 = 16.0, 44.0, 53.0, 84.0     # broad gate box

    # Pass 1 - coarse 60 s scan: when is the sub-point near Pakistan?
    hits = []
    t = start
    while t < end:
        p = propagate(l1, l2, t)
        if p and LAT0 <= p[0] <= LAT1 and LON0 <= p[1] <= LON1:
            hits.append(t)
        t += timedelta(seconds=60)

    # Pass 2 - fine 3 s sampling around each coarse hit for accurate geometry
    arc = []
    seen = set()
    for h in hits:
        w0 = h - timedelta(seconds=120)
        for k in range(81):                             # 81 * 3 s = 243 s
            ft = w0 + timedelta(seconds=3 * k)
            key = int(ft.timestamp())
            if key in seen:
                continue
            seen.add(key)
            p = propagate(l1, l2, ft)
            if p:
                arc.append((ft, p[0], p[1], p[2]))
    arc.sort(key=lambda x: x[0])

    raw = find_targeted_sites(arc, reach)
    sites = []
    for s in raw:
        ratio = (s["min_dist_km"] / reach) if reach else 1.0
        risk = "HIGH" if ratio <= 0.20 else "MEDIUM" if ratio <= 0.55 else "LOW"
        s = dict(s)
        s["risk"] = risk
        sites.append(s)
    return {"reach_km": round(reach, 1), "reach_note": reach_note,
            "sites": sites[:14], "total_sites": len(raw)}


# -- atomic disk helpers ----------------------------------------------------
def _atomic_write_json(path: str, payload: dict) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
        f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)


def load_report() -> dict | None:
    """Return the persisted maneuver_report.json (written by build_report
    when called via run_daily), or None if it doesn't exist / is corrupt.
    The Tk Maneuver panel uses this for instant display on open."""
    if not os.path.isfile(MANEUVER_JSON):
        return None
    try:
        with open(MANEUVER_JSON, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


# -- report assembly (called by the ATLAS GUI + run_daily) ------------------
def build_report(persist: bool = True) -> dict:
    """Detect maneuvers across the available TLE history and, for each
    maneuvered sat, predict which Pakistani strategic sites it can now
    image. When `persist=True` (the run_daily / REFRESH FORECAST default),
    the report is also written to maneuver_report.json so the Tk panel can
    pre-populate without re-running the scan."""
    snaps  = load_tle_history()
    # Count only tracked-fleet NORADs actually present in the history — not the
    # full ~587-object cache superset (see detect_maneuvers).
    _fleet = set(str(n) for n in getattr(cat, "BY_NORAD", {}) or {})
    n_sats = len({str(nid) for _, c in snaps for nid in c
                  if not _fleet or str(nid) in _fleet}) if snaps else 0
    if snaps:
        scanned = ("Diffed %d TLE snapshot(s): %s -> %s  -  %d fleet satellites"
                   % (len(snaps), snaps[0][0], snaps[-1][0], n_sats))
    else:
        scanned = "No TLE history available to diff."

    maneuvers = detect_maneuvers(snaps)
    for i, m in enumerate(maneuvers):
        if i < 30:
            try:
                m["targets"] = predict_targets(m)
            except Exception as e:
                m["targets"] = {"reach_km": 0, "reach_note": "error: %s" % e,
                                "sites": [], "total_sites": 0}
        else:
            m["targets"] = {"reach_km": 0, "reach_note": "(not analysed)",
                            "sites": [], "total_sites": 0}
    report = {
        "generated_at": (datetime.datetime.now(timezone.utc)
                         .strftime("%Y-%m-%dT%H:%M:%SZ")),
        "scanned_note": scanned,
        "empty_note": ("All tracked satellites held stable orbits across the "
                       "available TLE history - no altitude or inclination "
                       "change above the detection threshold (%.1f km / "
                       "%.2f deg)." % (ALT_THRESHOLD_KM, INCL_THRESHOLD_DEG)),
        "maneuvers": maneuvers,
    }
    if persist:
        try:
            _atomic_write_json(MANEUVER_JSON, report)
            print("[MANEUVER] report written -> maneuver_report.json "
                  "(%d maneuver(s))" % len(maneuvers))
        except OSError as e:
            print("[MANEUVER] could not persist report: %s" % e)
    return report


if __name__ == "__main__":
    rep = build_report()
    print(rep["scanned_note"])
    ms = rep["maneuvers"]
    if not ms:
        print(rep["empty_note"])
    else:
        print("%d maneuver(s) detected:\n" % len(ms))
        for m in ms:
            print("  %s (NORAD %s)  %s -> %s : %s"
                  % (m["name"], m["norad"], m["from_date"],
                     m["to_date"], m["summary"]))
            for s in m.get("targets", {}).get("sites", [])[:6]:
                print("      [%-6s] %-44s %6.1f km"
                      % (s["risk"], s["name"][:44], s["min_dist_km"]))
