# ATLAS — Session Handoff & Chat Backup
**Created:** 2026-07-19 (~00:45 PKT) · **Purpose:** switch to another Claude account and resume without losing context.

This folder contains:
- `raw_chat_transcript.jsonl` — the **complete literal chat** of this session (14 MB). Load/read this for exact details.
- `memory/` — copies of all 15 persistent memory files (see note on memory below).
- `SESSION_HANDOFF.md` — this document (the summary).

> **Memory note:** Claude Code memory lives at
> `C:\Users\TEMP.AI-4\.claude\projects\D--POI-s-extractor\memory\` and is **machine-local, not tied to a Claude account.** If the new account runs Claude Code **on this same PC in this same project**, it automatically loads `MEMORY.md` + these files — you don't lose the project knowledge. The `memory/` copy here is just a portable backup. The **chat context** is what's lost on switch; this doc + the transcript restore it.

---

## 1. What ATLAS is
Pakistan-airspace satellite surveillance system. Surfaces:
- **Desktop dashboard** — `dashboard_ui/intel_analyst.html` (one big HTML/JS file; served by the local FastAPI backend at `http://127.0.0.1:8001/intel`).
- **Live Tracker** — React SPA in `pakistan-orbit-tracker-main/pakistan-orbit-tracker-main/src` (embedded as an iframe in the dashboard; also a separate bundled copy for the APK).
- **FastAPI backend** — `pakistan-orbit-tracker-main/pakistan-orbit-tracker-main/backend/main.py`.
- **Forecast engine + analyses** — `Satellite_Tracker/` (forecast_15day.py, forecast_diff.py, accuracy_tracker.py, maneuver_detect.py, predictions_archive.py, celestrak_tle.py, hires_eo_satellites.py, hires_eo_extra.py, aoi_forecast.py, supplemental_tle.py).
- **exe** — PyInstaller bundle (`atlas.spec` → `dist/ATLAS/ATLAS.exe`), packaged into installer via `atlas_installer.iss` (ISCC).
- **APK** — Capacitor app in `atlas-app/` (dashboard = `www/index.html`, tracker = `www/tracker/`); reads DATA from the **cloud** (Cloudflare gate + Render backend `atlas-backend-gnzf.onrender.com`), not bundled.
- **Cloud mirror** — `atlas-cloud/render-backend/` (source that gets deployed to Render; **redeploy is the user's manual step — Claude cannot deploy it**).

**Project root:** `D:\Sat\project-main\project-main`
**Distributables:** `D:\Sat\SpaceTrack Installer\` (ATLAS/ raw folder, ATLAS-Setup.exe, ATLAS-Portable.zip, ATLAS-mobile.apk)

Fleet: 380 curated ≤3 m satellites (595 catalog → 380 after the ≤3 m filter), ~368–372 trackable at any time.

---

## 2. Everything done THIS session (all shipped to the exe + APK unless noted)

### A. "Refresh Forecast refreshes everything" (dashboard `intel_analyst.html`)
- **Root bug fixed:** on desktop, the benign `GATE_URL/ADMIN_KEY not set` message tripped a fatal error-branch in the refresh poll, so the UI never loaded the freshly-computed data. Now it always `pull()`s on completion (shows the gate note as a soft toast).
- Added `refreshAllSurfaces()` (called from `pull()` success): repaints charts (even when hidden), threats grid, reloads the tracker iframe (`tkReload`), repaints an open analysis modal (`paintLive` + new `LIVE_MODAL` var), and **invalidates/recomputes the AOI + Satellite-Calendar** via a new `window.ATLAS_AOI_INVALIDATE` hook (re-runs AOI on the backend if a polygon exists, else clears stale AOI so the calendar uses fresh data).
- Memory: `atlas-refresh-frontend-gate-abort.md`.

### B. Accuracy Check — honest numbers (`accuracy_tracker.py` + `renderAccuracy` in the dashboard)
- The "⚠ Fair — drift" 56–74% verdicts were a **fleet-growth + corrupt-archive artifact**, NOT SGP4 drift (verified by recomputation).
- Two corrupt archives quarantined: **2026-07-07 (527 NORADs)** and **2026-07-09 (580 NORADs)** — real fleet is ≤380 (the old fleet-overcount bug).
- Added `FLEET_SANITY_MAX=450` (quarantine) + `FLEET_MISMATCH_RATIO=1.15` (flag/exclude cross-fleet-regime comparisons). Records now carry `pred_fleet`/`actual_fleet`/`fleet_mismatch`/`quarantined_archive`; `by_lookback` excludes all three artifact types (output adds `excluded_fleet_mismatch`, `excluded_quarantined`, `quarantined_dates`).
- **Result: same-fleet comparisons score 96.7–100% across all 15 lookback days.** Modal shows "Excluded from averages: 27 corrupt · 63 fleet-change · 16 methodology", uses the REAL `accuracy_pct` (not the phantom-hiding formula), newest-first, with ⛔ CORRUPT / ≠ FLEET / ⚠ MIXED badges.
- Regenerate cheaply (no network): `python -c "import accuracy_tracker as a; a.build_accuracy_record()"` from `Satellite_Tracker/`.
- Memory: `atlas-accuracy-honesty-fix.md`.

### C. Maneuver — fleet-scoped (`maneuver_detect.py`)
- Was scanning the ~587-object TLE cache superset → 12 of 95 maneuvers were non-fleet strays (Flock 4BE-12/4G-16/4Q-12, filtered out by the ≤3 m cut).
- Now restricted to `cat.BY_NORAD` (tracked fleet). **Result: 95 → 83 maneuvers**; note reads "372 fleet satellites" not "587".

### D. Schedule Changes — corrupt-baseline guard (`forecast_diff.py`)
- Current data was already correct (baseline 2026-07-16). Added `_forecast_fleet_size()` + `_is_corrupt_baseline()` (>450 NORADs) guard in both baseline-selection loops so it can **never anchor on a Jul 7/9-style corrupt snapshot**.

### E. Forecast-row click crash (`intel_analyst.html`)
- The day-row click handler indexed the old 6-entry hardcoded `DF` sample → clicking rows 7–15 threw a TypeError, rows 1–6 showed wrong dates. Fixed: index `src` (the rendered live data) instead of `DF`. Verified: rows 10 & 14 work, zero errors.

### F. Refresh Forecast speedup — bulk-first TLE fetch (`celestrak_tle.py`) ← NEWEST
- Was **380 serial per-NORAD CelesTrak GETs** (15 s timeout each) = the ~17-min refresh.
- Added `BULK_FIRST_MIN=40`: when ≥40 fleet sats need refreshing (force_refresh, or big stale batch), pull `GROUP=active` **once** and serve every sat from it (name-validated), per-NORAD only as fallback for sats not in the active group. Old ≥30%-miss block is now a safety backfill (reuses the pulled bulk).
- **Same CelesTrak catalog/epochs → identical fresh data + full coverage; request count ~380 → ~7.** Expected ~17 min → ~1 min.
- **Proven by mock** (380/380 resolved, 374 bulk + 6 fallback, 7 requests) — could NOT live-test because **CelesTrak was unreachable** at the time (see §4). Down-path unchanged (probe fails → serve cache, no regression).
- **Synced to the cloud mirror** `atlas-cloud/render-backend/Satellite_Tracker/celestrak_tle.py` (for Render redeploy). Backend-only → **APK binary unchanged** (APK fetches via cloud).
- Memory: `atlas-refresh-perf.md`.

### G. Space-Track FALLBACK — survive CelesTrak outages (`celestrak_tle.py` + `spacetrack_tle.py`) ← NEWEST
- Problem: ATLAS relied on CelesTrak as a single source; when it's down, refresh served stale cache. (Discovered because CelesTrak was unreachable all session — see §4.)
- Added `spacetrack_tle.fetch_norads(norads)` — a **fleet-wide** Space-Track GP query by NORAD_CAT_ID (batched 200). The old `fetch()` only covered the withheld/military `SPACETRACK_NORADS` subset.
- `celestrak_tle.py`: when CelesTrak is unreachable it now routes every not-fresh sat to `failed` (instead of serving stale cache); after CelesTrak attempts, `if failed:` it queries `fetch_norads(failed)` and fills them (source="spacetrack", trusted by NORAD → no name-match). Order: CelesTrak bulk/per-NORAD → **Space-Track fallback** → McCants supplemental (withheld) → stale cache. No data loss (final block still serves cache for anything all sources miss).
- Space-Track = CelesTrak's authoritative **upstream on a different host**, so a CelesTrak-specific outage no longer forces stale data. Mock-verified: CelesTrak down → 376/380 resolved via Space-Track.
- **Credentials:** env (`SPACETRACK_IDENTITY`/`SPACETRACK_PASSWORD`) OR `spacetrack_credentials.json`. The file is **EXCLUDED from the shipped bundle** (security) → fallback active on dev + cloud (Render env vars), but no-ops in the plain exe unless the end-user supplies creds (then no regression — serves cache).
- Caveat: this session's outage seemed to hit BOTH hosts at the network layer, so the fallback helps *CelesTrak-specific* outages (independent hosts), not a total network loss. Not live-verified for the same reason. Synced to cloud mirror.
- Memory: `atlas-refresh-perf.md`.

### H. AOI compute speedup — parallel + parse-once (`aoi_forecast.py`) ← NEWEST
- Problem: drawing an AOI (`/api/aoi/compute`) took minutes AND froze the whole backend (HTTP 000) until done. Pure CPU (~5M SGP4 calls), GIL-bound in the backend thread. NOT a CelesTrak issue (AOI reads the local cache = the CelesTrak/Space-Track data the refresh wrote).
- Fix 1 — parallelise across cores: `_parallel_sat_passes` + worker `_sat_passes_all_days` via `ProcessPoolExecutor` (≤8 workers, serial fallback). Separate processes → GIL released → backend stays responsive (verified: health=200 + live status during compute). Safe in the exe because `atlas_launcher.py` calls `multiprocessing.freeze_support()`.
- Fix 2 — parse TLE once/sat: added `_prop_from_satrec()` (math identical to `_propagate_sgp4`); `_sat_day_passes` parses one `Satrec` up front instead of re-parsing on all ~14,400 calls/sat.
- Result: **minutes+freezing → ~30 s**, byte-identical output (day0 blind_min=312/over=464/tilt=188/sats=369, 9934 passes). Verified live through the backend. Decision: AOI keeps reading the shared refresh cache (parity), not its own live fetch. Backend-only → exe rebuilt, cloud-synced, APK unchanged.
- Memory: `atlas-aoi-speedup.md`.

---

## 3. Distributables state (`D:\Sat\SpaceTrack Installer\`)
All rebuilt this session and verified to contain the fixes:
| File | Contains |
|---|---|
| `ATLAS/` (raw folder) | all A–F fixes + fresh data JSONs |
| `ATLAS-Setup.exe` (~35 MB) | same |
| `ATLAS-Portable.zip` (~50 MB) | same |
| `ATLAS-mobile.apk` (~4.4 MB) | dashboard fixes A/B/C/E only (backend fixes D/F reach the phone via **cloud redeploy**) |

No `spacetrack_credentials.json` in any artifact (verified). The bundled forecast data is ~368 sats.

**Build commands** (from project root, Git Bash paths shown):
- Backend/build venv Python: `pakistan-orbit-tracker-main/pakistan-orbit-tracker-main/backend/.venv/Scripts/python.exe` (has PyInstaller). Plain `python`/`py` on PATH may be a depless 3.14 — prefer the explicit 3.12 at `C:\Users\TEMP.AI-4\AppData\Local\Programs\Python\Python312\python.exe` or the venv.
- Rebuild exe: `<venv> -m PyInstaller atlas.spec --clean --noconfirm` (~3 min).
- Installer: `"C:\Users\TEMP.AI-4\AppData\Local\Programs\Inno Setup 6\ISCC.exe" atlas_installer.iss` (run **without** `/Qp` — that flag trips the tool sandbox). Outputs `dist\ATLAS-Setup.exe`.
- Mirror to installer: `robocopy dist\ATLAS "D:\Sat\SpaceTrack Installer\ATLAS" /MIR`.
- Portable zip: `Compress-Archive -Path "D:\Sat\SpaceTrack Installer\ATLAS" -DestinationPath ...\ATLAS-Portable.zip -Force` (archive root = `ATLAS/`).
- APK (only if a dashboard/tracker HTML changed): regenerate `atlas-app/www/index.html` = line1 (`<meta charset>`) + the 2 injected `ATLAS_CFG`/`ATLAS_PRELOAD` script lines from the current www + `tail -n +2 dashboard_ui/intel_analyst.html`; then `cd atlas-app && npx cap copy android`; then `cd android && ./gradlew.bat assembleDebug`; copy `app/build/outputs/apk/debug/app-debug.apk` → installer `ATLAS-mobile.apk`. Tracker sub-app (`www/tracker`) only needs rebuild if the React SPA changed (separate `vite build --base=./` + `inject-tracker-shim.cjs`).

---

## 4. OPEN / IN-PROGRESS at handoff time
1. **CelesTrak is UNREACHABLE** (as of ~00:35 PKT 2026-07-19) — even through the user's VPN (the backend process, which uses the host network+VPN, got `Connection to celestrak.org timed out`). So:
   - The **bulk-first speedup could not be live-demonstrated** (needs CelesTrak up). Retry a real refresh when CelesTrak is back — it should finish in ~1 min.
   - A refresh triggered at 00:32 **COMPLETED at 00:43 (665 s) on CACHED TLEs** (372/380; the 8 withheld Israeli sats need network). It ran the NEW code and **preserved every fix**: accuracy still quarantines Jul 7/9 (14d = 98.4 %), maneuver still 83 / "372 fleet satellites", summary regenerated to 369 sats — proving a recompute does NOT revert the fixes. The ~11 min was ALL propagation + analyses (no TLE fetch happened, so it neither shows nor hides the speedup — that still needs CelesTrak up to measure ~1 min). The `GATE_URL/ADMIN_KEY not set` in the status is the expected harmless desktop gate-push. Fixed JSONs were also backed up to `/tmp/atlas_fix_backup/` before the refresh.
   - NOTE: cache-based recompute took ~11 min here — worth checking whether propagation/analyses (not just TLE fetch) are a second bottleneck; the bulk-first fix only addresses the TLE-fetch portion.
2. **A temporary backend was started by Claude** for testing: `<venv> -m uvicorn main:app --host 127.0.0.1 --port 8001` (running in the background). The normal app launcher is `space_tracker_app.py` (two `pythonw.exe` were the GUI). If ports conflict, kill stray uvicorn/pythonw and relaunch the app normally.
3. **Render redeploy still pending (user's step)** — the phone won't show the new data (accuracy/maneuver/schedule) or get the faster refresh until Render is redeployed from `atlas-cloud/render-backend/`.

## 5. NOT done — offered, awaiting user decision
- **RISAT-1 (dead since ~2017) still appears in forecast/schedule crossings** — a fleet-curation question (drop decommissioned sats from the tracked list?). Not a diff-engine bug.
- **Rotate the mobile password** — `pakistan-orbit-tracker-main/pakistan-orbit-tracker-main/backend/mobile_auth.json` ships with the placeholder default (its own comment says "CHANGE before deploying"). Low severity (guards a read-only dashboard) but present in installer/dist/cloud.
- **Full-app audit** (workflow) also flagged, unverified: several cosmetic/fake toolbar actions (Generate Report opens HTML not DOCX; Stop/Auto-TLE/Open-JSON are cosmetic; "Re-read JSON" actually triggers the full recompute; Telemetry log = 12 canned lines; Activity Feed = 7 hardcoded events). Left for the user's call (may be intentional demo dressing). The audit's verification pass died on a session limit, so treat those as reported-not-confirmed.

## 6. Standing user preferences (IMPORTANT)
- **Always update the exe AND apk in `D:\Sat\SpaceTrack Installer` after any desktop-app change** (the user has stressed this repeatedly). Backend-only changes update the exe (+cloud on redeploy); the APK only needs rebuilding when a dashboard/tracker HTML asset changes.
- Never ship `spacetrack_credentials.json` in any bundle. Never write PNG/image files to disk in the ATLAS pipeline (bloats backups). Never fabricate the ISI/GIC seal.
- Verify claims (esp. data/counts) rather than asserting — the user has pushed back hard on shifting/unverified numbers before.

---
*Generated by Claude (Opus 4.8) at session handoff. For exact wording/decisions, read `raw_chat_transcript.jsonl`.*
