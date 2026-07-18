"""
Parse Reference Book and build a verified whitelist of
imagery/surveillance satellites (<=1m) for India, Israel, USA, France.
Outputs a JSON file used by the report generator.
"""
from pypdf import PdfReader
import re, json
from pathlib import Path

PDF = r"C:\Users\TEMP.AI-4\Desktop\08052026\Reference Book  May_2026_P2.pdf"
OUT = Path(__file__).parent / "refbook_verified_sats.json"

reader = PdfReader(PDF)
pages  = [(i+1, p.extract_text() or "") for i, p in enumerate(reader.pages)]

TARGET_COUNTRIES = {
    "india":         "India",
    "israel":        "Israel",
    "france":        "France",
    "u.s.a.":        "USA",
    "usa":           "USA",
    "united states": "USA",
}

# Satellites explicitly excluded — agriculture / non-surveillance
EXCLUDE_NAMES = {
    "resourcesat", "awifs", "liss", "nisar", "firefly", "leap-1", "afr-1",
    "emisat", "tsat-1a", "flock", "dove", "nusat", "belka", "lapan",
    "alsat", "vrss", "facsat", "balkan", "diwata", "theos-1",
}

# Satellites we KNOW are surveillance even if purpose text is ambiguous
FORCE_INCLUDE = {
    "cartosat", "risat", "tes", "ofeq", "tecsar", "techsar", "optsat",
    "eros", "runner", "pleiades", "cso", "geoeye", "worldview", "skysat",
    "legion", "pelican", "umbra", "capella", "blacksky", "pathfinder",
    "clarity", "kompsat", "sar-lupe", "terrasar", "tandem", "paz",
    "cosmo", "csg", "iceye", "strix", "qps-sar", "igs", "gaofen-11",
    "yaogan", "tecsar", "1hopsat",
}

def parse_res(s):
    """Return best (lowest) resolution in metres, or None."""
    s = s.lower().replace("≤","").replace("<","").replace("~","")
    nums = re.findall(r'(\d+\.?\d*)\s*m', s)
    vals = [float(n) for n in nums if 0 < float(n) <= 10]
    return min(vals) if vals else None

def is_surveillance(name, purpose, apps, military):
    nl = name.lower()
    if any(ex in nl for ex in EXCLUDE_NAMES):
        return False
    if any(inc in nl for inc in FORCE_INCLUDE):
        return True
    text = (purpose + " " + apps + " " + military).lower()
    surv_kw = ["reconnaissance","surveillance","intelligence","military",
               "defence","defense","security","imaging","strategic","radar",
               "high resolution","very high resolution"]
    ag_kw   = ["agriculture","crop","forestry","vegetation","land planning",
               "mineral","oil resource","fisheries","disaster monitoring only"]
    s = sum(1 for k in surv_kw if k in text)
    a = sum(1 for k in ag_kw   if k in text)
    return s >= a

# ── parse all spec pages ────────────────────────────────────────────────────────
verified = []

for pnum, text in pages:
    if "Satellite Name" not in text or "Spatial Resolution" not in text:
        continue

    def grab(pattern, t=text):
        m = re.search(pattern, t, re.IGNORECASE)
        return m.group(1).strip() if m else ""

    name    = grab(r"Satellite Name\s+(.+)")
    country = grab(r"Operator.s Country Name\s+(.+)")
    res_str = grab(r"Spatial Resolution\s+(.+)")
    purpose = grab(r"Main Purpose of Satellite Launch\s+(.+)")
    apps    = grab(r"Major Application Areas\s+(.+)")
    mil     = grab(r"Military Applications \(if any\)\s+(.+)")

    if not name or not country:
        continue

    country_norm = None
    for k, v in TARGET_COUNTRIES.items():
        if k in country.lower():
            country_norm = v
            break
    if not country_norm:
        continue

    res_m = parse_res(res_str)
    if res_m is None or res_m > 1.0:
        continue

    if not is_surveillance(name, purpose, apps, mil):
        continue

    verified.append({
        "name":          name,
        "country":       country_norm,
        "resolution_m":  res_m,
        "res_string":    res_str,
        "sensor":        "SAR" if any(x in res_str.lower() for x in ["sar","radar"]) else "OPT",
        "military":      mil,
        "purpose":       purpose,
    })

# de-duplicate by name (keep first occurrence)
seen_names = set()
deduped = []
for s in verified:
    key = re.sub(r'\s+','',s["name"].lower())
    if key not in seen_names:
        seen_names.add(key)
        deduped.append(s)

deduped.sort(key=lambda x: (x["country"], x["resolution_m"]))

# save
OUT.write_text(json.dumps(deduped, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Saved {len(deduped)} verified satellites -> {OUT}")
print()

# summary
from collections import Counter
cc = Counter(s["country"] for s in deduped)
for country in ["India","Israel","France","USA"]:
    sats = [s for s in deduped if s["country"]==country]
    print(f"\n{country} ({len(sats)} satellites):")
    for s in sats:
        print(f"  {s['name']:<42} {s['res_string']:<30} mil={s['military'][:3]}")
