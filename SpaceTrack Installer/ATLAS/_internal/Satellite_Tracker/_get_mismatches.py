import sys, re
sys.path.insert(0, "Satellite_Tracker")
from pypdf import PdfReader
from hires_eo_satellites import HIRES_EO_SATELLITES

def norm(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())

def parse_res(s):
    s2 = s.lower().replace('<=','').replace('<','').replace('~','').replace('pan:','').replace('pan','')
    nums = re.findall(r'(\d+\.?\d*)\s*m', s2)
    vals = [float(n) for n in nums if 0 < float(n) <= 20]
    return min(vals) if vals else None

def find_fleet(name):
    rn = norm(name)
    for s in HIRES_EO_SATELLITES:
        if norm(s.name) == rn: return s
    for s in HIRES_EO_SATELLITES:
        fn = norm(s.name)
        if rn.startswith(fn) or fn.startswith(rn): return s
    r_t = set(re.findall(r'[a-z0-9]+', name.lower()))
    for s in HIRES_EO_SATELLITES:
        f_t = set(re.findall(r'[a-z0-9]+', s.name.lower()))
        if len(r_t) >= 2 and r_t <= f_t: return s
        if len(f_t) >= 2 and f_t <= r_t: return s
    return None

reader = PdfReader(r'C:\Users\TEMP.AI-4\Desktop\08052026\Reference Book  May_2026_P2.pdf')
seen = set()
mismatches = []

for page in reader.pages:
    text = page.extract_text() or ''
    if 'Satellite Name' not in text or 'Spatial Resolution' not in text:
        continue
    def g(pat, t=text):
        m = re.search(pat, t, re.IGNORECASE)
        return m.group(1).strip().split('\n')[0].strip() if m else ''
    name    = g(r'Satellite Name\s+(.+)')
    country = g(r'Operator.s Country Name\s+(.+)').split(',')[0].strip()
    res_str = g(r'Spatial Resolution\s+(.+)')
    if not name or norm(name) in seen:
        continue
    seen.add(norm(name))
    fs = find_fleet(name)
    if not fs:
        continue
    ref_m = parse_res(res_str)
    if ref_m is None or fs.resolution_m is None:
        continue
    diff = abs(ref_m - fs.resolution_m)
    if diff >= 0.11:
        mismatches.append({
            "name":       name,
            "country":    country,
            "res_str":    res_str,
            "ref_m":      ref_m,
            "fleet_name": fs.name,
            "norad":      fs.norad_id,
            "atlas_m":    fs.resolution_m,
            "diff":       round(diff, 2),
        })

mismatches.sort(key=lambda x: (x["country"], x["diff"]), reverse=False)
print(f"Total mismatches: {len(mismatches)}\n")
print(f"{'#':<4} {'Satellite':<35} {'Country':<14} {'Ref Book':<12} {'ATLAS':<10} {'Diff':<8} {'NORAD'}")
print("-"*100)
for i, m in enumerate(mismatches, 1):
    print(f"{i:<4} {m['name']:<35} {m['country']:<14} {m['ref_m']:<12} {m['atlas_m']:<10} {m['diff']:<8} {m['norad']}")
