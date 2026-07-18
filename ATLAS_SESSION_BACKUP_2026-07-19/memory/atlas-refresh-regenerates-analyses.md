---
name: atlas-refresh-regenerates-analyses
description: "ATLAS \"Refresh Forecast\" now also regenerates accuracy/schedule-change/maneuver JSONs, not just the 15-day forecast"
metadata: 
  node_type: memory
  type: project
  originSessionId: cd7743b3-34ea-4d7c-bd89-551674e5e3a6
---

The backend `_recompute_forecast()` (triggered by "Refresh Forecast", `/api/mobile/refresh`) originally only ran `forecast_15day.run()`, so the Accuracy Check / Schedule Change / Maneuver panels stayed stale. As of 2026-07-16 it also runs, best-effort/isolated, `forecast_diff.run()` → forecast_changes.json, `predictions_archive.archive_current_forecast()` + `accuracy_tracker.build_accuracy_record()` → accuracy_track_record.json, and `maneuver_detect.build_report(persist=True)` → maneuver_report.json.

Edited in BOTH backend copies: `pakistan-orbit-tracker-main/.../backend/main.py` (desktop, frozen into exe) and `atlas-cloud/render-backend/.../backend/main.py` (cloud). The desktop `main` is a PyInstaller hiddenimport (frozen in the PYZ), so backend changes require a FULL rebuild via [[atlas-exe-build-ui]] — editing the bundled `_internal/.../main.py` data copy does nothing. On the cloud these steps largely no-op (no archive/backup history), so mobile still leans on the APK's bundled `window.ATLAS_PRELOAD` snapshot. Those three analysis JSONs are now shipped in the exe (un-excluded in atlas.spec) but `forecast_changes_history.json` (~70 MB) stays excluded and `spacetrack_credentials.json` must never ship.
