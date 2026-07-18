"""
Space-Track TLE source — for satellites NOT carried by public CelesTrak.

CelesTrak (the free source ATLAS uses) omits classified/military recon sats
(CSO, OFEQ, SAR-Lupe, SARah) and lags on some very recent launches. Space-Track
(space-track.org) is the authoritative US catalog and DOES list them — it just
needs a free login.

── SETUP (one time) ─────────────────────────────────────────────────────────
  1. Create a free account at  https://www.space-track.org
  2. Put your login in a file next to this one called
        spacetrack_credentials.json
     with:
        {"identity": "you@example.com", "password": "your-password"}
     (a template  spacetrack_credentials.example.json  is provided — copy it)
     …or set env vars  SPACETRACK_IDENTITY  and  SPACETRACK_PASSWORD.

Without credentials this module is a SILENT NO-OP, so the app keeps working on
CelesTrak alone. With them, it fetches the curated NORAD list below and merges
the still-in-orbit ones into the forecast's TLE cache
(tle_cache_celestrak.json). Decayed objects are simply not returned by
Space-Track, so they're skipped automatically.
"""
from __future__ import annotations
import json
import os
import time

BASE_DIR       = os.path.dirname(os.path.abspath(__file__))
CRED_FILE      = os.path.join(BASE_DIR, "spacetrack_credentials.json")
FORECAST_CACHE = os.path.join(BASE_DIR, "tle_cache_celestrak.json")
CACHE_FILE     = os.path.join(BASE_DIR, "spacetrack_tle_cache.json")
TTL_SECONDS    = 12 * 3600
LOGIN_URL      = "https://www.space-track.org/ajaxauth/login"
LOGOUT_URL     = "https://www.space-track.org/ajaxauth/logout"

# NORAD -> display name. These are the fleet satellites missing from CelesTrak.
# Space-Track returns only the ones still in orbit; decayed ones (ALOS, RESURS,
# RISAT-1, Sentinel-1B, Dove-3, some SAR-Lupe/Flock) come back empty and are
# skipped, so listing them here is harmless.
SPACETRACK_NORADS: dict[str, str] = {
    "43813": "CSO-1",        "47305": "CSO 2",
    "36608": "OFEQ 9",       "56083": "OFEQ 13",
    "29658": "SAR-LUPE 1",   "32750": "SAR-LUPE 4",   "33244": "SAR-LUPE 5",
    "52887": "SARAH-1",
    "44389": "ICEYE-X5",     "68995": "ICEYE-X78",    "68996": "ICEYE-X82",
    "69177": "STRIX-7",      "69701": "STRIX-8",
    "56954": "HOTSAT-1",     "42900": "OPTSAT-3000",  "42901": "VENUS",
    "58918": "XINGSHIDAI 20","61232": "XINGSHIDAI 21 (SCA-2)",
    "60560": "FLOCK 4BE-12", "62638": "FLOCK 4G-16",  "62683": "FLOCK 4G-35",
    "66720": "FLOCK 4H-17",  "58275": "FLOCK 4Q-12",
    "28931": "ALOS (DAICHI)","39429": "DOVE 3",       "23342": "RESURS O1",
    "25394": "RESURS O1-N4", "38248": "RISAT-1",      "41456": "SENTINEL-1B",
    # Russian Bars-M mapping/recon series — manually added to the fleet.
    "40420": "COSMOS 2503 (BARS-M 1)", "41394": "COSMOS 2515 (BARS-M 2)",
    "52713": "COSMOS 2556 (BARS-M 3)", "58614": "COSMOS 2573 (BARS-M 5)",
    # ── 2026-07 brochure reconciliation: 55 live+public commercial imaging sats
    #    (Satellogic NuSat, iQPS QPS-SAR, Umbra, WorldView Legion, TripleSat/DMC3,
    #     ASNARO, Kondor-FKA, TeLEOS-2, DS-SAR, EtihadSat, MBZ-SAT, NAOS, NovaSAR,
    #     OBZOR-R, SpaceEye-T, SSTL S1-4, Runner-1). Each NORAD verified live on
    #     Space-Track (DECAY null) at add time.
    "40298": "ASNARO",
    "43152": "ASNARO-2",
    "40715": "DMC 3-FM1",
    "40716": "DMC 3-FM2",
    "40717": "DMC 3-FM3",
    "57481": "DS-SAR",
    "63226": "ETIHAD-SAT",
    "56756": "KONDOR FKA 1",
    "62138": "KONDOR FKA 2",
    "59625": "LEGION 1",
    "59626": "LEGION 2",
    "60452": "LEGION 3",
    "60453": "LEGION 4",
    "62900": "LEGION 5",
    "62901": "LEGION 6",
    "62626": "MBZ-SAT",
    "65317": "NAOS",
    "43619": "NOVASAR 1",
    "52184": "NUSAT-26",
    "55047": "NUSAT-33",
    "55048": "NUSAT-35",
    "56203": "NUSAT-37",
    "56202": "NUSAT-38",
    "56201": "NUSAT-39",
    "56943": "NUSAT-40",
    "56944": "NUSAT-41",
    "56966": "NUSAT-42",
    "59122": "NUSAT-44 MARIA MITCHELL",
    "62640": "NUSAT-45",
    "66743": "NUSAT-47",
    "60498": "NUSAT-48",
    "60500": "NUSAT-49",
    "60493": "NUSAT-50",
    "66740": "NUSAT-51",
    "66692": "NUSAT-52",
    "68432": "NUSAT-53",
    "68442": "NUSAT-54",
    "67234": "OBZOR-R 01",
    "64055": "QPS-SAR-10 WADATSUMI-I",
    "64340": "QPS-SAR-11 YAMATSUMI",
    "65116": "QPS-SAR-12 KUSHINADA-I",
    "66316": "QPS-SAR-14 YACHIHOKO-1",
    "67228": "QPS-SAR-15 SUKUNAMI-1",
    "58578": "QPS-SAR-5 TSUKUYOMI-I",
    "59447": "QPS-SAR-7 TSUKUYOMI-II",
    "60542": "QPS-SAR-8 AMATERU-IV",
    "63205": "QPS-SAR-9 SUSANOO-I",
    "56953": "RUNNER-1",
    "63229": "SPACEEYE-T1",
    "43618": "SSTL S1-4",
    "56310": "TELEOS 2",
    "60541": "UMBRA-09",
    "60547": "UMBRA-10",
    "66748": "UMBRA-11",
    "67371": "UMBRA-12",
}


def _credentials():
    """(identity, password) from env or the credentials file, or None."""
    ident = os.environ.get("SPACETRACK_IDENTITY")
    pw    = os.environ.get("SPACETRACK_PASSWORD")
    if ident and pw:
        return ident, pw
    try:
        with open(CRED_FILE, encoding="utf-8") as f:
            d = json.load(f)
        i, p = d.get("identity"), d.get("password")
        # Ignore an untouched template / unreplaced placeholder.
        _ph = ("your-", "you@example.com", "replace", "paste")
        bad = (not i or not p
               or any(s in str(i).lower() for s in _ph)
               or any(s in str(p).lower() for s in _ph))
        if not bad:
            return i, p
    except Exception:
        pass
    return None


def _parse_tle(text: str) -> dict:
    """Space-Track `format/tle` returns bare 2-line sets (no name line). Map
    each pair to its NORAD (from line 1, cols 3–7)."""
    lines = [ln.rstrip() for ln in text.splitlines() if ln.strip()]
    out: dict = {}
    i = 0
    while i < len(lines):
        if lines[i].startswith("1 ") and i + 1 < len(lines) and lines[i + 1].startswith("2 "):
            l1, l2 = lines[i], lines[i + 1]
            nid = l1[2:7].strip().lstrip("0") or "0"
            out[nid] = (l1, l2)
            i += 2
        else:
            i += 1
    return out


def _cached_tles():
    try:
        if os.path.isfile(CACHE_FILE):
            c = json.load(open(CACHE_FILE, encoding="utf-8"))
            return c.get("fetched_at", 0), {k: tuple(v) for k, v in c.get("tles", {}).items()}
    except Exception:
        pass
    return 0, {}


def fetch(allow_network: bool = True) -> dict:
    """Return {norad: (name, line1, line2)} for the live curated sats.
    Priority: fresh cache → online Space-Track → stale cache. Never raises."""
    now = time.time()
    fetched_at, cached = _cached_tles()
    if cached and now - fetched_at < TTL_SECONDS:
        return cached
    if not allow_network:
        return cached

    cred = _credentials()
    if not cred:
        print("[SPACETRACK] no credentials — skipping "
              "(create spacetrack_credentials.json). Using cache if any.")
        return cached

    try:
        import requests
    except Exception:
        print("[SPACETRACK] 'requests' not installed — cannot fetch.")
        return cached

    try:
        s = requests.Session()
        r = s.post(LOGIN_URL, data={"identity": cred[0], "password": cred[1]}, timeout=30)
        if r.status_code != 200 or "login" in r.url.lower() and "fail" in r.text.lower():
            print(f"[SPACETRACK] login failed (HTTP {r.status_code}) — check credentials.")
            return cached
        ids = ",".join(SPACETRACK_NORADS.keys())
        q = ("https://www.space-track.org/basicspacedata/query/class/gp/"
             f"NORAD_CAT_ID/{ids}/orderby/NORAD_CAT_ID/format/tle")
        rr = s.get(q, timeout=60)
        try:
            s.get(LOGOUT_URL, timeout=10)
        except Exception:
            pass
        if rr.status_code != 200:
            print(f"[SPACETRACK] query failed (HTTP {rr.status_code}).")
            return cached
        pairs = _parse_tle(rr.text)
        out = {}
        for nid, (l1, l2) in pairs.items():
            name = SPACETRACK_NORADS.get(nid) or SPACETRACK_NORADS.get(nid.zfill(5)) or nid
            out[nid] = (name, l1, l2)
        if out:
            tmp = CACHE_FILE + ".tmp"
            json.dump({"fetched_at": now, "tles": out}, open(tmp, "w", encoding="utf-8"))
            os.replace(tmp, CACHE_FILE)
        print(f"[SPACETRACK] fetched {len(out)} live TLE(s) of "
              f"{len(SPACETRACK_NORADS)} requested "
              f"({len(SPACETRACK_NORADS) - len(out)} decayed / not in catalog).")
        return out or cached
    except Exception as e:
        print(f"[SPACETRACK] error {type(e).__name__}: {e} — using cache if any.")
        return cached


def fetch_norads(norads, allow_network: bool = True) -> dict:
    """FALLBACK for a CelesTrak outage: return {norad: (norad, line1, line2)} for
    an ARBITRARY NORAD list from Space-Track's GP API. Space-Track is CelesTrak's
    authoritative upstream on a different host, so it survives a CelesTrak outage,
    and we already hold credentials. Queried by NORAD_CAT_ID → the returned element
    IS that satellite (no name line / name-match needed; the caller supplies the
    fleet name). Never raises; returns {} on no-creds / no-network / any error."""
    norads = [str(n).lstrip("0") or "0" for n in norads if n]
    if not norads or not allow_network:
        return {}
    cred = _credentials()
    if not cred:
        print("[SPACETRACK] fallback: no credentials — skipping.")
        return {}
    try:
        import requests
    except Exception:
        return {}
    out: dict = {}
    try:
        s = requests.Session()
        r = s.post(LOGIN_URL, data={"identity": cred[0], "password": cred[1]}, timeout=30)
        if r.status_code != 200:
            print(f"[SPACETRACK] fallback login failed (HTTP {r.status_code}).")
            return {}
        BATCH = 200   # keep request URLs within sane limits
        for k in range(0, len(norads), BATCH):
            ids = ",".join(norads[k:k + BATCH])
            q = ("https://www.space-track.org/basicspacedata/query/class/gp/"
                 f"NORAD_CAT_ID/{ids}/orderby/NORAD_CAT_ID/format/tle")
            rr = s.get(q, timeout=90)
            if rr.status_code != 200:
                print(f"[SPACETRACK] fallback query failed (HTTP {rr.status_code}).")
                continue
            for nid, (l1, l2) in _parse_tle(rr.text).items():
                out[nid] = (nid, l1, l2)
        try:
            s.get(LOGOUT_URL, timeout=10)
        except Exception:
            pass
        print(f"[SPACETRACK] fallback fetched {len(out)}/{len(norads)} fleet TLE(s).")
        return out
    except Exception as e:
        print(f"[SPACETRACK] fallback error {type(e).__name__}: {e}")
        return {}


def merge_into_forecast_cache(fleet_lookup: dict | None = None,
                              allow_network: bool = True) -> int:
    """Fetch + write the live Space-Track sats into the forecast TLE cache with
    the full schema the forecast expects. Returns how many were written.
    No-op (returns 0) without credentials / network."""
    got = fetch(allow_network=allow_network)
    if not got:
        return 0
    try:
        cache = json.load(open(FORECAST_CACHE, encoding="utf-8"))
    except Exception:
        cache = {}
    added = 0
    for nid, (name, l1, l2) in got.items():
        meta = None
        if fleet_lookup:
            meta = fleet_lookup.get(nid) or fleet_lookup.get(nid.zfill(5)) or fleet_lookup.get(nid.lstrip("0"))
        cache[nid] = {
            "name":         (meta.name if meta else name),
            "norad_id":     (str(meta.norad_id) if meta else nid),
            "line1":        l1,
            "line2":        l2,
            "country":      (meta.country if meta else ""),
            "operator":     (meta.operator if meta else ""),
            "sensor":       (meta.sensor if meta else "Optical"),
            "resolution_m": (meta.resolution_m if meta else 1.0),
            "notes":        (meta.notes if meta else "Space-Track (military catalog)"),
            "fetched_at":   time.time(),
            "stale":        False,
            "source":       "spacetrack",
        }
        added += 1
    tmp = FORECAST_CACHE + ".tmp"
    json.dump(cache, open(tmp, "w", encoding="utf-8"))
    os.replace(tmp, FORECAST_CACHE)
    print(f"[SPACETRACK] merged {added} satellite(s) into the forecast cache.")
    return added


if __name__ == "__main__":
    lut = None
    try:
        import hires_eo_satellites as h
        lut = {}
        for s in h.HIRES_EO_SATELLITES:
            lut[str(s.norad_id)] = s
            lut[str(s.norad_id).lstrip("0")] = s
    except Exception as e:
        print(f"[SPACETRACK] fleet metadata unavailable ({e}); writing minimal entries.")
    n = merge_into_forecast_cache(lut)
    print(f"[SPACETRACK] done — added {n} satellite(s). Re-run the 15-day "
          f"forecast to see the new count.")
