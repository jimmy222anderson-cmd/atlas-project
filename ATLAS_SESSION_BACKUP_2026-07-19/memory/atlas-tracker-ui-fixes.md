---
name: atlas-tracker-ui-fixes
description: "ATLAS Live Tracker UI — hover names, operator source, north=globe compass, reload button, Earth-Obs removed"
metadata: 
  node_type: memory
  type: project
  originSessionId: 01a678a3-e808-4c05-a425-f1e5aaf6f1b2
---

Live-Tracker / dashboard UI changes (2026-07-17), all in the React tracker (`pakistan-orbit-tracker-main/.../src`) + `dashboard_ui/intel_analyst.html`:

- **Hover shows satellite name**: `SatelliteMap.tsx` `makeSatIcon()` now takes a `name` param and puts it as a `title=""` on the icon's root div (native tooltip on all 369 markers). Passed at both call sites (create + `setIcon` update).
- **Operator was "Unknown"**: `SatelliteDetailPanel.tsx` read `meta.operator` (SatNOGS, Unknown for most recon sats). Fixed to prefer the live feed's `sat.operator` (our curated catalog, reliable — same pattern as country) via `displayOperator`. The operator Row only renders when `meta` is loaded, but meta usually loads (with Unknown fields), so the feed value now shows.
- **"North button" = the compass in the 3D GLOBE**, not the 2D map (the 2D Leaflet map has only zoom ±). MapLibre's built-in compass calls `resetNorth()` which can silently fail on a globe projection; fix in `MapLibreGlobe.tsx` binds an explicit `easeTo({bearing:0,pitch:0})` to `.maplibregl-ctrl-compass`.
- **Reload App button**: added to `intel_analyst.html` header (id `reloadApp`), calls `window.ATLASNative.reloadApp?.()` then `location.reload()`. For recovering a frozen app.
- **Earth Observation toggle removed**: `Sidebar.tsx` category list was `["hires-eo","resource"]` → now `["hires-eo"]`. The fleet is the curated ≤3 m EO/SAR set only; `resource` (CelesTrak generic EO) was off by default and matched nothing.

React changes need `npm run build` (postbuild syncs dist → backend/static) BEFORE the PyInstaller rebuild. The SPA + dashboard HTML are bundled as DATA (not frozen), so strictly they could be patched into `dist/ATLAS/_internal` without a full rebuild — but a clean rebuild is what was done. See [[atlas-exe-build-ui]], [[atlas-surface-data-parity]].

**CRITICAL — the APK bundles its OWN copy of the tracker at `atlas-app/www/tracker/`, separate from the exe's `backend/static`.** `npm run build` (base=/) + `cap copy` of `www/index.html` do NOT update it — it silently went stale for weeks (Jul-14 build shipping while the exe was current). ANY tracker/SPA change must ALSO run the mobile-tracker rebuild or the phone map keeps the old code. The full mobile-tracker rebuild (from the tracker dir `pakistan-orbit-tracker-main/pakistan-orbit-tracker-main`):
1. `npx vite build --base=./ --outDir dist-mobile`  (RELATIVE paths for the /tracker/ subpath; use a SEPARATE outDir so it doesn't clobber backend/static which the exe needs at base=/)
2. `rm -rf atlas-app/www/tracker && mkdir atlas-app/www/tracker && cp -r dist-mobile/. atlas-app/www/tracker/`
3. `node atlas-app/inject-tracker-shim.cjs`  (injects the fetch shim: mobile tracker `/api/*` → Render `atlas-backend-gnzf.onrender.com`, else 0 sats/blank map)
4. `cap copy android` + `gradlew assembleDebug` + copy APK to installer
The mobile tracker's DATA still comes from the (stale) Render backend, so code fixes show but data fixes (369 vs 372, resolutions) need the Render redeploy — see [[atlas-cloud-staleness]]. Checklist for "update exe and apk": exe = PyInstaller rebuild; apk = dashboard (www/index.html) AND www/tracker rebuild.
