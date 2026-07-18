---
name: atlas-surface-data-parity
description: ATLAS surfaces (Upcoming/Blind/Threats/Live Tracker) must share one fleet + one inclusion rule; how they drifted and the fix
metadata: 
  node_type: memory
  type: project
  originSessionId: cd7743b3-34ea-4d7c-bd89-551674e5e3a6
---

All ATLAS surfaces derive from ONE fleet with ONE inclusion rule (unified 2026-07-16). Upcoming Satellites, Blind Windows and Threats-Inbound all come from the same forecast `crossings` (backend `forecast_summary()` builds `upcoming` and `opt_windows`/`sar_windows` from one loop), so they are consistent by construction. The Live Tracker + its sidebar come from `/api/positions/hires-eo`. Three bugs had made them disagree:

1. **Two parallel fleet catalogs.** The backend kept its own (inline `HIRES_EO_SATS` core + `hires_eo_ext_backend.EXTRA_HIRES_EO`) which drifted from `Satellite_Tracker/hires_eo_satellites.py` — the same NORAD carried different `resolution_m` in each (YAOGAN-3 = 1.0 m in the forecast, 10.0 m in the backend), so the ≤3 m filter kept it on one surface and dropped it on the other. Fixed: backend now adopts the forecast catalog (`HIRES_EO_SATS[:] = canonical`) — same pattern the strategic-site catalog already used. Guard: the adoption is wrapped in try/except and **falls back silently** to the legacy list, so after any rebuild verify `/api/hires-eo/catalog` returns 380, not ~369.
2. **Phantom passes.** `forecast_15day.propagate()` fell through to `_propagate_handrolled` when SGP4 *errored*, so the Kepler model invented positions for objects SGP4 rejected — decayed (err 6) and year-stale (err 1) sats got real-looking passes the tracker refused to show. The hand-rolled propagator is now only used when the sgp4 package is absent. `aoi_forecast.py` imports `propagate` from `forecast_15day`, so it inherits the fix.
3. **`satellite_count` counted TLEs held, not sats trackable.** Now un-propagatable objects are dropped from `tles` in `build_forecast`, so the count (369) matches the tracker's live positions.

Reference numbers after the fix: catalog 380 → 8 have no TLE, 3 un-propagatable (CSO-1 43813, DS-SAR 57481, JILIN-1 GAOFEN 03D54 54254 = decayed) → **369 tracked on every surface**. ~26 sats are stale >14 d but still propagate (TECSAR 272 d, OFEQ-16/19 ~80 d — Israeli TLEs are withheld and inherently stale); these are deliberately KEPT, since dropping them would hide real threats. Note `aoi_forecast.py` alone applies `MAX_TLE_AGE_DAYS = 14`, so the AOI panel legitimately shows fewer sats.

The dashboard's fabricated 48-row `POOL`/`UP` sample was deleted — Upcoming and the next-90-min popup now render live `RU` only (honest "Loading…" state instead). See [[atlas-exe-build-ui]]; backend + forecast engine are frozen, so any of this needs a full rebuild.
