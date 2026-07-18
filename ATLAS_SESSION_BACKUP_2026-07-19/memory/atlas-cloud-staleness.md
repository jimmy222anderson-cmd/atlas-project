---
name: atlas-cloud-staleness
description: "The mobile APK reads Upcoming/threats from the STALE cloud, not local — cloud source must be synced AND Render redeployed"
metadata: 
  node_type: memory
  type: project
  originSessionId: 01a678a3-e808-4c05-a425-f1e5aaf6f1b2
---

**The exe and the APK do NOT share a data source.** The desktop exe serves its own local FastAPI backend (frozen, reads bundled `_internal/Satellite_Tracker/forecast_15day.json`). The APK's dashboard talks to the CLOUD via `ATLAS_CFG` — Cloudflare gate `atlas-gate.jimmy222anderson.workers.dev` (+ `recompute` = Render `atlas-backend-gnzf.onrender.com`). So a fix in the project source lands in the exe on rebuild but NOT on the phone until the cloud is redeployed.

Discovered 2026-07-17: after fixing the exe (satellite_count 369, phantom passes removed), the CLOUD still served the OLD 372 with phantom sats (CSO-1 43813, decayed JILIN-1 GAOFEN 03D54 54254) because the cloud copy `atlas-cloud/render-backend/` had never been synced with the propagatability fix, fleet-adoption, or ICEYE/resolution corrections. The cloud copy is a straight mirror of main + whatever fixes weren't propagated; `hires_eo_satellites.py` matched but `forecast_15day.py` (17 lines) and `hires_eo_extra.py` (124 lines = the resolution corrections) had drifted. Fix: copy the fixed files main→`atlas-cloud/render-backend/` (forecast_15day.py, hires_eo_extra.py, hires_eo_satellites.py, backend/main.py, backend/hires_eo_ext_backend.py + the fresh forecast/analysis JSONs). Backend main.py is now identical desktop↔cloud (the gate-push code no-ops on desktop without GATE_URL/ADMIN_KEY).

**Two things I CANNOT do from here** — flag to the user every time cloud data matters:
1. Deploy to Render (their hosting) — needs their git push / Render trigger.
2. Refresh the Cloudflare gate cache — it serves a cached summary updated only by a POST `/update` with the secret `X-Admin-Key`. The gate stays stale until the Render backend pushes a fresh summary (happens after mobile "Refresh Forecast" once Render runs the fixed code).

So "update the exe and installer" is fully in my control; "make the phone show the new data" requires the user to redeploy Render. See [[atlas-mobile-cloud-arch]], [[atlas-surface-data-parity]].
