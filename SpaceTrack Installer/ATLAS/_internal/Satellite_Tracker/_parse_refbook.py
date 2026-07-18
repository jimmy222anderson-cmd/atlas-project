"""
Parse Reference Book May_2026_P2.pdf
Extract all satellite spec pages for India, Israel, USA, France.
Output: name, resolution, main purpose, military app, imagery/surveillance flag.
"""
from pypdf import PdfReader
import re

PDF = r"C:\Users\TEMP.AI-4\Desktop\08052026\Reference Book  May_2026_P2.pdf"

reader = PdfReader(PDF)
total = len(reader.pages)
print(f"Total pages: {total}\n")

# --- collect all page text ---
pages = []
for i, page in enumerate(reader.pages):
    pages.append((i+1, page.extract_text() or ""))

# --- find country section boundaries ---
COUNTRIES = ["India", "Israel", "France", "U.S.A."]

def find_country_pages(country):
    """Return list of (page_num, text) for pages belonging to a country section."""
    in_section = False
    results = []
    for pnum, text in pages:
        # Country divider page (just the country name + date)
        stripped = text.strip()
        if stripped.startswith(country) and len(stripped.split('\n')) <= 5:
            in_section = True
            continue
        # Also catch pages that start with a satellite spec for this country
        # by checking if "Operator's Country Name" contains the country
        if in_section:
            # Stop when we hit a new country divider
            for other in COUNTRIES:
                if other != country:
                    if (stripped.startswith(other) and len(stripped.split('\n')) <= 5):
                        in_section = False
                        break
            # Also stop at completely unrelated country headers
            if not in_section:
                break
            results.append((pnum, text))
    return results

# Better approach: parse ALL pages, extract satellite specs, filter by country
def extract_all_specs():
    specs = []
    i = 0
    while i < len(pages):
        pnum, text = pages[i]
        lines = [l.strip() for l in text.split('\n') if l.strip()]

        # Look for spec pages — they contain "Satellite Name" and "Spatial Resolution"
        if "Satellite Name" in text and "Spatial Resolution" in text:
            spec = {
                "page": pnum,
                "name": "",
                "country": "",
                "resolution": "",
                "purpose": "",
                "military": "",
                "applications": "",
            }

            for line in lines:
                if line.startswith("Satellite Name") and spec["name"] == "":
                    val = line.replace("Satellite Name", "").strip()
                    if val:
                        spec["name"] = val
                if line.startswith("Operator's Country Name"):
                    val = line.replace("Operator's Country Name", "").strip()
                    if val:
                        spec["country"] = val
                if line.startswith("Spatial Resolution"):
                    val = line.replace("Spatial Resolution", "").strip()
                    if val:
                        spec["resolution"] = val
                if line.startswith("Main Purpose"):
                    val = line.replace("Main Purpose of Satellite Launch", "").replace("Main Purpose", "").strip()
                    if val:
                        spec["purpose"] = val
                if line.startswith("Military Applications"):
                    val = line.replace("Military Applications (if any)", "").replace("Military Applications", "").strip()
                    if val:
                        spec["military"] = val
                if line.startswith("Major Application Areas"):
                    val = line.replace("Major Application Areas", "").strip()
                    if val:
                        spec["applications"] = val

            # Sometimes values span to next line — do a raw search
            if not spec["name"]:
                m = re.search(r"Satellite Name\s+(.+)", text)
                if m:
                    spec["name"] = m.group(1).strip()
            if not spec["country"]:
                m = re.search(r"Operator.s Country Name\s+(.+)", text)
                if m:
                    spec["country"] = m.group(1).strip()
            if not spec["resolution"]:
                m = re.search(r"Spatial Resolution\s+(.+)", text)
                if m:
                    spec["resolution"] = m.group(1).strip()
            if not spec["purpose"]:
                m = re.search(r"Main Purpose of Satellite Launch\s+(.+)", text)
                if m:
                    spec["purpose"] = m.group(1).strip()
            if not spec["military"]:
                m = re.search(r"Military Applications \(if any\)\s+(.+)", text)
                if m:
                    spec["military"] = m.group(1).strip()

            if spec["name"] or spec["country"]:
                specs.append(spec)
        i += 1
    return specs

all_specs = extract_all_specs()
print(f"Total spec pages found: {len(all_specs)}\n")

# --- filter to our 4 countries ---
TARGET_COUNTRIES = {
    "India": "India",
    "Israel": "Israel",
    "France": "France",
    "U.S.A.": "USA",
    "USA": "USA",
    "United States": "USA",
}

def is_surveillance(spec):
    """Return True if this is an imagery/surveillance satellite, not agriculture."""
    purpose_low = (spec["purpose"] + " " + spec["applications"]).lower()
    name_low    = spec["name"].lower()

    # Explicit agriculture/resource/disaster-only exclusions
    ag_keywords = ["agriculture", "crop", "forestry", "mineral", "oil resource",
                   "land planning", "vegetation", "fisheries"]
    # Surveillance / imagery keywords
    surv_keywords = ["reconnaissance", "surveillance", "intelligence", "military",
                     "high resolution", "very high resolution", "earth observation",
                     "target", "imaging", "sar", "radar", "optical imaging",
                     "strategic", "defense", "security", "stereo", "mapping"]

    # RESOURCESAT, AWiFS, LISS — agriculture/land
    if any(x in name_low for x in ["resourcesat", "awifs", "liss", "nisar", "firefly",
                                    "leap-1", "afr-1", "emisat"]):
        return False

    # Count indicators
    ag_score   = sum(1 for k in ag_keywords   if k in purpose_low)
    surv_score = sum(1 for k in surv_keywords if k in purpose_low)

    if spec["military"].strip().lower() in ["yes", "y"]:
        surv_score += 2

    # If primary purpose mentions imaging/reconnaissance = surveillance
    if surv_score >= ag_score:
        return True
    return False

def parse_resolution_metres(res_str):
    """Try to extract a numeric resolution in metres from the spec string."""
    s = res_str.lower()
    # Pan: 0.5m or similar
    m = re.search(r'pan[:\s]+([0-9.]+)\s*m', s)
    if m:
        return float(m.group(1))
    # X m
    m = re.search(r'([0-9.]+)\s*m', s)
    if m:
        return float(m.group(1))
    return None

print("=" * 100)
print(f"{'#':<4} {'Satellite Name':<40} {'Country':<10} {'Resolution':<25} {'Military':<10} {'Surv?':<6} {'Purpose (truncated)'}")
print("=" * 100)

idx = 0
kept = []
for spec in all_specs:
    c_raw = spec["country"].strip()
    c_mapped = None
    for k, v in TARGET_COUNTRIES.items():
        if k.lower() in c_raw.lower():
            c_mapped = v
            break
    if not c_mapped:
        continue

    res_m = parse_resolution_metres(spec["resolution"])
    res_ok = (res_m is not None and res_m <= 1.0) or \
             any(x in spec["resolution"].lower() for x in
                 ["sub-meter", "sub meter", "0.", "<1", "< 1", "<=1"])

    surv = is_surveillance(spec)
    purpose_short = (spec["purpose"] + " " + spec["applications"])[:70].strip()

    idx += 1
    flag = ""
    if not res_ok:
        flag = "  [>1m]"
    if not surv:
        flag += "  [non-surv]"

    print(f"{idx:<4} {spec['name']:<40} {c_mapped:<10} {spec['resolution']:<25} {spec['military']:<10} {'YES' if surv else 'no':<6} {purpose_short}{flag}")

    if res_ok and surv:
        kept.append({**spec, "country_mapped": c_mapped, "res_m": res_m})

print()
print("=" * 100)
print(f"\nKEPT (<=1m AND imagery/surveillance): {len(kept)} satellites")
print()
print(f"{'Satellite':<40} {'Country':<10} {'Resolution':<25} {'Military'}")
print("-" * 90)
for s in kept:
    print(f"{s['name']:<40} {s['country_mapped']:<10} {s['resolution']:<25} {s['military']}")
