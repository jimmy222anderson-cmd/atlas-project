"""
Quetta City — Satellite Pass Analysis
Same 3 weeks, same verified fleet (India/Israel/USA/France <=1m)
but AOI = tight polygon around Quetta city (30.18N, 66.99E)
"""
import sys, csv, json, os
sys.path.insert(0, "Satellite_Tracker")
os.chdir("D:/Sat/project-main/project-main")

import datetime
from pathlib import Path
from collections import defaultdict

# ── Quetta AOI ─────────────────────────────────────────────────────────────────
# Quetta city centre: 30.183N, 66.993E
# Tight polygon ~20km box around the city
QUETTA_POLY = [
    [30.37, 66.78],   # NW
    [30.37, 67.18],   # NE
    [29.99, 67.18],   # SE
    [29.99, 66.78],   # SW
]

WEEKS = [
    ("17-24 Jan 2026",    datetime.date(2026, 1, 17)),
    ("24-31 Jan 2026",    datetime.date(2026, 1, 24)),
    ("31 Jan-7 Feb 2026", datetime.date(2026, 1, 31)),
]

TEMP      = Path(r"C:/Users/TEMP.AI-4/AppData/Local/Temp")
CSV_FILES = {
    "17-24 Jan 2026":    TEMP / "verified_2026-01-17.csv",
    "24-31 Jan 2026":    TEMP / "verified_2026-01-24.csv",
    "31 Jan-7 Feb 2026": TEMP / "verified_2026-01-31.csv",
}

SPACETRACK_CREDS = Path("Satellite_Tracker/spacetrack_credentials.json")

# ── load fleet from verified CSVs ──────────────────────────────────────────────
def load_fleet_csv(path):
    rows = []
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for r in reader:
            try:
                rows.append({
                    "name":    r["name"].strip(),
                    "norad":   r["norad"].strip(),
                    "country": r["country"].strip(),
                    "sensor":  r["sensor"].strip(),
                    "res":     float(r["resolution_m"]),
                })
            except:
                continue
    return rows

# ── fetch historical TLEs from Space-Track ─────────────────────────────────────
def fetch_historical_tles(norads, epoch_date):
    import requests, time
    creds = json.loads(SPACETRACK_CREDS.read_text())
    session = requests.Session()
    login_url = "https://www.space-track.org/ajaxauth/login"
    session.post(login_url, data={"identity": creds["identity"],
                                   "password": creds["password"]})

    date_str = epoch_date.strftime("%Y-%m-%d")
    date_end = (epoch_date + datetime.timedelta(days=3)).strftime("%Y-%m-%d")

    tle_map = {}  # norad -> {line1, line2}
    batch_size = 100
    norad_list = list(norads)

    for i in range(0, len(norad_list), batch_size):
        batch = norad_list[i:i+batch_size]
        ids   = ",".join(batch)
        url   = (f"https://www.space-track.org/basicspacedata/query/class/gp_history"
                 f"/NORAD_CAT_ID/{ids}/EPOCH/{date_str}--{date_end}"
                 f"/orderby/EPOCH%20desc/format/json")
        resp  = session.get(url, timeout=60)
        if resp.status_code != 200:
            print(f"  [ST] batch {i//batch_size+1} HTTP {resp.status_code}")
            continue
        data = resp.json()
        for entry in data:
            nid = str(entry.get("NORAD_CAT_ID",""))
            if nid not in tle_map:
                tle_map[nid] = {
                    "line1": entry.get("TLE_LINE1",""),
                    "line2": entry.get("TLE_LINE2",""),
                }
        time.sleep(0.3)

    session.close()
    return tle_map

# ── run forecast ───────────────────────────────────────────────────────────────
def run_quetta(label, start_date, fleet_rows):
    from aoi_forecast import compute_aoi_forecast

    norads = {r["norad"] for r in fleet_rows}
    print(f"  Fetching TLEs for {label} ({len(norads)} sats) ...")
    tle_map = fetch_historical_tles(norads, start_date)
    print(f"  Got TLEs for {len(tle_map)} satellites")

    sats = []
    for r in fleet_rows:
        nid = r["norad"]
        if nid not in tle_map:
            continue
        sats.append({
            "name":         r["name"],
            "norad":        nid,
            "sensor":       r["sensor"],
            "resolution_m": r["res"],
            "line1":        tle_map[nid]["line1"],
            "line2":        tle_map[nid]["line2"],
        })

    print(f"  Computing passes over Quetta ({len(sats)} sats with TLEs) ...")
    result = compute_aoi_forecast(QUETTA_POLY, sats, days=7, start_date=start_date)

    # extract per-satellite pass counts from days[].sched[]
    # each sched entry: {"norad": ..., "p": "O"|"T", "n": name, ...}
    days_list = result.get("days", [])
    sat_passes = defaultdict(lambda: {"overhead": 0, "tilt": 0})

    for day_entry in days_list:
        for slot in day_entry.get("sched", []):
            nid  = str(slot.get("norad",""))
            kind = slot.get("p","")   # "O" = overhead, "T" = tilt
            if kind == "O":
                sat_passes[nid]["overhead"] += 1
            elif kind == "T":
                sat_passes[nid]["tilt"] += 1

    # build result rows
    rows = []
    for r in fleet_rows:
        nid = r["norad"]
        if nid not in sat_passes:
            continue
        oh = sat_passes[nid]["overhead"]
        tl = sat_passes[nid]["tilt"]
        if oh + tl == 0:
            continue
        rows.append({
            "name":     r["name"],
            "norad":    nid,
            "country":  r["country"],
            "sensor":   r["sensor"],
            "res":      r["res"],
            "overhead": oh,
            "tilt":     tl,
            "total":    oh + tl,
        })

    rows.sort(key=lambda x: x["res"])
    return rows

# ── main ───────────────────────────────────────────────────────────────────────
def main():
    print("=== Quetta City Pass Analysis ===")
    print(f"AOI: {QUETTA_POLY}")
    print()

    all_results = {}
    for label, start_date in WEEKS:
        print(f"\n[{label}]")
        fleet = load_fleet_csv(CSV_FILES[label])
        print(f"  Fleet: {len(fleet)} satellites")
        rows = run_quetta(label, start_date, fleet)
        all_results[label] = rows

        # summary
        total_oh = sum(r["overhead"] for r in rows)
        total_tl = sum(r["tilt"]     for r in rows)
        by_c = defaultdict(int)
        for r in rows:
            by_c[r["country"]] += 1
        c_summary = " | ".join(f"{c}:{by_c[c]}" for c in
                                ["India","Israel","USA","France"] if by_c[c])
        print(f"  Distinct sats over Quetta: {len(rows)}")
        print(f"  Overhead: {total_oh}  Tilt: {total_tl}  Total: {total_oh+total_tl}")
        print(f"  By country: {c_summary}")

        # save CSV
        out = TEMP / f"quetta_{start_date.strftime('%Y-%m-%d')}.csv"
        with open(out, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["name","norad","country","sensor",
                                               "resolution_m","overhead_passes","tilt_passes"])
            w.writeheader()
            for r in rows:
                w.writerow({"name": r["name"], "norad": r["norad"],
                             "country": r["country"], "sensor": r["sensor"],
                             "resolution_m": r["res"],
                             "overhead_passes": r["overhead"],
                             "tilt_passes": r["tilt"]})
        print(f"  Saved -> {out}")

    print("\n=== Done ===")
    return all_results

if __name__ == "__main__":
    main()
