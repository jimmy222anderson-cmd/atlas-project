# placeholder

"""
Step 1: Match CSV satellite names against reference-book verified list.
Step 2: Filter CSVs to only verified imagery/surveillance satellites.
Step 3: Write new filtered CSVs and print match report.
"""
import csv, json, re
from pathlib import Path
from collections import defaultdict

TEMP     = Path(r"C:/Users/TEMP.AI-4/AppData/Local/Temp")
BASE     = Path(__file__).parent
VERIFIED = json.loads((BASE / "refbook_verified_sats.json").read_text(encoding="utf-8"))

CSV_IN = {
    "17-24 Jan 2026":    TEMP / "baloch_2026-01-17.csv",
    "24-31 Jan 2026":    TEMP / "baloch_2026-01-24.csv",
    "31 Jan-7 Feb 2026": TEMP / "baloch_2026-01-31.csv",
}
CSV_OUT = {
    "17-24 Jan 2026":    TEMP / "verified_2026-01-17.csv",
    "24-31 Jan 2026":    TEMP / "verified_2026-01-24.csv",
    "31 Jan-7 Feb 2026": TEMP / "verified_2026-01-31.csv",
}

TARGET = {"India","Israel","USA","France"}

def norm(s):
    """Normalise name for fuzzy matching."""
    s = s.lower()
    s = re.sub(r'[^a-z0-9]', '', s)
    return s

# Build normalised lookup from verified list
# Each entry maps to its refbook resolution
verified_lookup = {}   # norm_name -> refbook entry
for v in VERIFIED:
    key = norm(v["name"])
    verified_lookup[key] = v
    # also add shorter tokens for constellation entries like "Umbra 7 - 12"
    base = re.sub(r'[\d\s\-–,()]+$', '', v["name"]).strip()
    bkey = norm(base)
    if bkey and bkey not in verified_lookup:
        verified_lookup[bkey] = v

# Manual aliases: CSV name fragment -> refbook entry name
# Handles cases where constellation numbering differs
ALIASES = {
    # USA
    "legion":    ("USA", "Legion"),
    "geoeye":    ("USA", "GeoEYE-01 (OrbView-5)"),
    "worldviewlegion": ("USA", "Legion"),
    "wvlegion":  ("USA", "Legion"),
    # India
    "risat1a":   ("India", "RISAT-1A (Radar Imaging Satellite)"),
    "risat2br2": ("India", "RISAT-2BR2 (Radar Imaging Satellite)"),
    "risat2br1": ("India", "RISAT-2BR1 (Radar Imaging Satellite)"),
    "risat2b":   ("India", "RISAT-2B (Radar Imaging Satellite)"),
    "risat1":    ("India", "RISAT-1A (Radar Imaging Satellite)"),
    # France
    "cso1":      ("France", "CSO"),
    "cso2":      ("France", "CSO-2"),
    "cso3":      ("France", "CSO-2"),
}
alias_lookup = {}   # norm_name -> refbook entry
for alias_key, (ctry, refname) in ALIASES.items():
    match = next((v for v in VERIFIED if norm(v["name"]) == norm(refname) and v["country"] == ctry), None)
    if match:
        alias_lookup[norm(alias_key)] = match

def find_verified(csv_name, csv_country):
    """Return refbook entry if this CSV satellite is in the verified list."""
    if csv_country not in TARGET:
        return None
    n = norm(csv_name)

    # 1. exact
    if n in verified_lookup and verified_lookup[n]["country"] == csv_country:
        return verified_lookup[n]

    # 2. alias check — check if any alias key is a prefix/substring of the csv name
    for akey, v in alias_lookup.items():
        if v["country"] == csv_country and (n.startswith(akey) or akey in n):
            return v

    # 3. prefix / suffix match
    for key, v in verified_lookup.items():
        if v["country"] != csv_country:
            continue
        if n.startswith(key) or key.startswith(n):
            return v

    # 4. token subset match
    csv_tokens = set(re.findall(r'[a-z0-9]+', csv_name.lower()))
    for key, v in verified_lookup.items():
        if v["country"] != csv_country:
            continue
        ref_tokens = set(re.findall(r'[a-z0-9]+', v["name"].lower()))
        if len(csv_tokens) >= 2 and csv_tokens <= ref_tokens:
            return v

    return None

def load_csv_raw(path):
    rows = []
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        EXPECTED = len(header)
        for raw in reader:
            if len(raw) == EXPECTED:
                rec = dict(zip(header, raw))
            elif len(raw) > EXPECTED:
                tail = raw[2:]
                if len(tail) >= 4:
                    rec = {"name": raw[0], "norad": raw[1],
                           "country": ",".join(tail[:-3]),
                           "sensor": tail[-4], "resolution_m": tail[-3],
                           "overhead_passes": tail[-2], "tilt_passes": tail[-1]}
                else:
                    continue
            else:
                continue
            try:
                country = rec["country"].strip().split(",")[0].strip()
                res     = float(rec["resolution_m"])
                oh      = int(float(rec["overhead_passes"]))
                tl      = int(float(rec["tilt_passes"]))
            except:
                continue
            rows.append({"name": rec["name"].strip(), "norad": rec["norad"].strip(),
                         "country": country, "sensor": rec["sensor"].strip(),
                         "res": res, "overhead": oh, "tilt": tl, "total": oh+tl})
    return rows

print("=" * 90)
print("MATCHING CSV SATELLITES AGAINST REFERENCE BOOK VERIFIED LIST")
print("=" * 90)

# Collect all unique satellites across all weeks first
all_rows = {}
for label, path in CSV_IN.items():
    for r in load_csv_raw(path):
        if r["norad"] not in all_rows:
            all_rows[r["norad"]] = r

matched   = []
unmatched = []
for norad, r in all_rows.items():
    if r["country"] not in TARGET:
        continue
    v = find_verified(r["name"], r["country"])
    if v:
        matched.append((r, v))
    else:
        unmatched.append(r)

print(f"\nMatched   : {len(matched)}")
print(f"Unmatched : {len(unmatched)}")

print("\n--- MATCHED (will be KEPT) ---")
for r, v in sorted(matched, key=lambda x: (x[0]["country"], x[0]["res"])):
    refbook_res = v["res_string"][:35]
    print(f"  {r['name']:<35} {r['country']:<8} csv_res={r['res']}m  refbook='{refbook_res}'")

print("\n--- UNMATCHED (will be EXCLUDED) ---")
for r in sorted(unmatched, key=lambda x: (x["country"], x["res"])):
    print(f"  {r['name']:<35} {r['country']:<8} csv_res={r['res']}m  <-- EXCLUDED")

# Build set of kept NORADs
kept_norads = {r["norad"] for r, _ in matched}

# Write filtered CSVs
FIELDNAMES = ["name","norad","country","sensor","resolution_m","overhead_passes","tilt_passes"]
print("\n--- WRITING FILTERED CSVs ---")
for label, path_in in CSV_IN.items():
    path_out = CSV_OUT[label]
    rows_in  = load_csv_raw(path_in)
    rows_out = [r for r in rows_in if r["norad"] in kept_norads]
    with open(path_out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDNAMES)
        w.writeheader()
        for r in rows_out:
            w.writerow({"name": r["name"], "norad": r["norad"],
                        "country": r["country"], "sensor": r["sensor"],
                        "resolution_m": r["res"],
                        "overhead_passes": r["overhead"],
                        "tilt_passes": r["tilt"]})
    by_c = defaultdict(int)
    for r in rows_out:
        by_c[r["country"]] += 1
    summary = " | ".join(f"{c}:{by_c[c]}" for c in ["India","Israel","USA","France"] if by_c[c])
    print(f"  {label}: {len(rows_out)} satellites  [{summary}]  -> {path_out.name}")
