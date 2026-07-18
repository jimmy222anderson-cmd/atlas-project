---
name: atlas-refresh-frontend-gate-abort
description: "Desktop Refresh Forecast silently didn't update the UI — the benign 'GATE_URL/ADMIN_KEY not set' error tripped the frontend's fatal-error branch before pull()"
metadata:
  node_type: memory
  type: project
  originSessionId: 01a678a3-e808-4c05-a425-f1e5aaf6f1b2
---

**Bug (fixed 2026-07-18):** On the desktop exe, clicking **Refresh Forecast** regenerated everything on the backend (forecast_15day + forecast_changes + accuracy_track_record + maneuver_report, all fresh timestamps, fleet 369→368 as one sat became un-propagatable) — but the **UI never showed it**. The KPIs/cards/modals kept old data until a manual page reload.

**Root cause** (in `dashboard_ui/intel_analyst.html`, `refreshData`→poll): `_recompute_forecast` always sets `_REFRESH["error"]="GATE_URL/ADMIN_KEY not set on the server"` on desktop (there is no cloud gate to push to — harmless). The frontend poll did `if(st.error){toast('Recompute error');done();return;}` **before** calling `pull()`, so it aborted on EVERY desktop refresh and never loaded the fresh data. Fix: on `!st.running`, always `pull()`; show `st.error` only as a soft amber "Note ·" toast (a real recompute failure just makes pull() re-read current data, which is safe).

**Also added `refreshAllSurfaces()`** (called from `pull()` success after `applyRealData`): re-renders Charts even when hidden, rebuilds Threats grid (`recomputeThreats`), reloads the Live-Tracker iframe (`tkReload` → fresh TLEs), and repaints an OPEN analysis modal (`paintLive` + a new `LIVE_MODAL` var set by `openLive`). So Refresh now visibly updates blind windows, cards, charts, reports, schedule-changes, accuracy, maneuver, and the tracker. Reports (DOCX/timetable) already read the refreshed `RD` global.

Backend already refreshed all four datasets — the tracker's `/api/positions/hires-eo` re-seeds from `tle_cache_celestrak.json` via an mtime check (main.py ~L1133), so live orbits track the fresh forecast. Verified by stubbing the completed+gate-error poll state: KPI updated, open modal repainted, button hit "✓ Completed". See [[atlas-refresh-regenerates-analyses]], [[atlas-cloud-staleness]], [[atlas-tracker-ui-fixes]].
