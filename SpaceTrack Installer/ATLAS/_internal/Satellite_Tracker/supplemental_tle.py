"""
Supplemental TLE source for satellites WITHHELD from the public CelesTrak /
Space-Track catalog — i.e. the Israeli Ofeq series and TecSAR. The US 18th
Space Defense Squadron does not publish elements for these, so CelesTrak never
returns them and the normal fetchers silently drop them.

This module fills that gap with **analyst-derived** elements from Mike McCants'
classified-satellite file (https://mmccants.org/tles/classfd.zip) — long the
standard free OSINT source produced by amateur optical observers. The data is
LOWER CONFIDENCE than official TLEs (older epochs, larger along-track error),
so anything sourced here should be badged "analyst-derived".

Design (hybrid, matches the rest of ATLAS):
  - A bundled SEED file (supplemental_tle_seed.json) ships with the app, so the
    feature works offline / on first run.
  - At runtime we best-effort REFRESH from McCants (24 h TTL cache); if that
    fails we fall back to the cache, then to the seed. Never raises.

Both TLE pipelines consult this as a fallback:
  - backend/main.py  _fetch_hires_eo_tle   (live map + /api/tle)
  - celestrak_tle.py fetch_hires_eo_tles    (forecast, charts, Word docs)
"""
from __future__ import annotations
import io
import json
import os
import time
import zipfile

BASE_DIR    = os.path.dirname(os.path.abspath(__file__))
SEED_FILE   = os.path.join(BASE_DIR, "supplemental_tle_seed.json")
CACHE_FILE  = os.path.join(BASE_DIR, "supplemental_tle_cache.json")
MCCANTS_URL = "https://mmccants.org/tles/classfd.zip"
TTL_SECONDS = 24 * 3600

# The withheld satellites we curate. NORAD -> canonical display name. ONLY
# these NORADs are pulled from the analyst source (so we never ingest the
# whole classified file into the app).
SUPPLEMENTAL_NORADS: dict[str, str] = {
    "45860": "OFEQ 16",   # Israeli optical recon, intl 2020-044A
    "65432": "OFEQ 19",   # Israeli optical recon, intl 2025-193A (newest)
    "32476": "TECSAR",    # Israeli SAR recon, intl 2008-002A
}

SUPPLEMENTAL_SOURCE = "analyst (McCants classified TLEs)"

# In-process memo so repeated calls within one run don't re-download.
_MEMO: dict = {"t": 0.0, "data": None}


def _load_seed() -> dict:
    try:
        with open(SEED_FILE, "r", encoding="utf-8") as f:
            return json.load(f).get("tles", {}) or {}
    except Exception:
        return {}


def _parse(text: str) -> dict:
    """Pull only our curated NORADs out of a McCants TLE block."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    out: dict = {}
    i = 0
    while i + 2 < len(lines) + 1:
        if i + 2 >= len(lines):
            break
        nm, l1, l2 = lines[i], lines[i + 1], lines[i + 2]
        if l1.startswith("1 ") and l2.startswith("2 "):
            nid = l1[2:7].strip()
            if nid in SUPPLEMENTAL_NORADS:
                out[nid] = {"name": SUPPLEMENTAL_NORADS[nid], "line1": l1, "line2": l2}
            i += 3
        else:
            i += 1
    return out


def _refresh() -> dict:
    """Best-effort download of the latest classified elements; cache + return
    the parsed curated subset. Never raises."""
    try:
        import requests
        try:
            from urllib3.exceptions import InsecureRequestWarning
            import warnings
            warnings.simplefilter("ignore", InsecureRequestWarning)
        except Exception:
            pass
        r = requests.get(MCCANTS_URL, timeout=20, verify=False,
                         headers={"User-Agent": "ATLAS-SpaceTracker/2.0"})
        if r.status_code != 200 or len(r.content) < 200:
            return {}
        zf = zipfile.ZipFile(io.BytesIO(r.content))
        name = next((n for n in zf.namelist() if n.lower().endswith(".tle")), None)
        if not name:
            return {}
        parsed = _parse(zf.read(name).decode("utf-8", "replace"))
        if parsed:
            tmp = CACHE_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"fetched_at": time.time(), "tles": parsed}, f, indent=2)
            os.replace(tmp, CACHE_FILE)
            print(f"[SUPP] refreshed {len(parsed)} analyst TLE(s) from McCants")
        return parsed
    except Exception as e:
        print(f"[SUPP] McCants refresh failed ({type(e).__name__}: {e}) — using cache/seed")
        return {}


def supplemental_tles(allow_network: bool = True) -> dict:
    """Return {norad: (name, line1, line2)} for the curated withheld sats.

    Priority: fresh runtime cache → online refresh → stale cache → bundled seed.
    Always returns whatever it can (seed guarantees offline operation)."""
    now = time.time()
    if _MEMO["data"] is not None and now - _MEMO["t"] < 300:
        return _MEMO["data"]

    merged = dict(_load_seed())

    cache = None
    try:
        if os.path.isfile(CACHE_FILE):
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                cache = json.load(f)
    except Exception:
        cache = None

    fresh = bool(cache) and (now - cache.get("fetched_at", 0) < TTL_SECONDS)
    if fresh:
        merged.update(cache.get("tles", {}))
    elif allow_network:
        got = _refresh()
        if got:
            merged.update(got)
        elif cache:
            merged.update(cache.get("tles", {}))
    elif cache:
        merged.update(cache.get("tles", {}))

    out: dict = {}
    for nid, v in merged.items():
        if v.get("line1") and v.get("line2"):
            out[nid] = (v.get("name", SUPPLEMENTAL_NORADS.get(nid, nid)),
                        v["line1"], v["line2"])
    _MEMO.update(t=now, data=out)
    return out


if __name__ == "__main__":
    for nid, (nm, l1, l2) in supplemental_tles().items():
        print(f"{nid}  {nm}")
        print(f"  {l1}")
        print(f"  {l2}")
