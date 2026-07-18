---
name: atlas-aoi-speedup
description: "AOI compute was minutes-long AND froze the whole backend; fixed with multiprocessing + parse-TLE-once → ~30s, non-blocking, identical results"
metadata:
  node_type: memory
  type: project
  originSessionId: 01a678a3-e808-4c05-a425-f1e5aaf6f1b2
---

**Fixed 2026-07-19.** Drawing an AOI (`/api/aoi/compute` → `Satellite_Tracker/aoi_forecast.py:compute_aoi_forecast`) was painfully slow and made the app look totally frozen. Two root causes:
1. It's pure CPU — `_sat_day_passes` does a coarse (COARSE_SEC=90 → ~960 steps/day) + fine SGP4 scan for every ≤3 m sat × 15 days ≈ **~5M SGP4 calls**, single-threaded.
2. That ran GIL-bound in the backend's daemon thread, so uvicorn couldn't even answer `/api/aoi/status` — the whole backend returned HTTP 000 until it finished (looked frozen, not just slow). **NOT a CelesTrak issue** — AOI reads the local TLE cache (which IS the CelesTrak/Space-Track data written by Refresh Forecast); the cost is compute, unrelated to the network.

Fix (two parts, both verified identical output — day0 blind_min=312 over=464 tilt=188 sats=369, total 9934 passes):
- **Parallelise across CPU cores** (`_parallel_sat_passes` + module-level worker `_sat_passes_all_days`, `ProcessPoolExecutor`, ≤8 workers, serial fallback on any error / tiny load). Runs in separate PROCESSES so the GIL is released → backend stays responsive (verified: health=200 + live elapsed_s during compute). **Safe in the frozen exe because `atlas_launcher.py` already calls `multiprocessing.freeze_support()`** (else the classic cascading-window bug).
- **Parse the TLE once per satellite** — `propagate()`→`Satrec.twoline2rv` re-parsed the TLE on every one of ~14,400 calls/sat. Added `_prop_from_satrec(sat, dt)` (math byte-identical to `forecast_15day._propagate_sgp4`) and made `_sat_day_passes` parse one Satrec up front and call a local `_prop(t)` (falls back to `propagate()` if sgp4 missing / TLE won't parse).

Result: **~133 s (parallel only) → ~30 s (parallel + parse-once)**, from minutes-and-freezing. Decision (user chose): keep AOI reading the shared refresh cache (= single source of truth, consistent with the Pakistan forecast) rather than fetching its own live TLEs — to stay fresh, hit Refresh Forecast first. Backend-only change → exe rebuilt, synced to cloud mirror, APK unchanged. See [[atlas-refresh-perf]], [[atlas-surface-data-parity]].
