---
name: atlas-country-filter-data
description: "ATLAS tracker country filter — joint-attribution sats must split on , and /; reference-book import truncated country/operator fields"
metadata: 
  node_type: memory
  type: project
  originSessionId: cd7743b3-34ea-4d7c-bd89-551674e5e3a6
---

The Live Tracker's country picker (desktop only — mobile routes to the upcoming list instead of the map) filters on the catalog's `country` string. Two data problems broke it, fixed 2026-07-16:

1. **Truncated reference-book import.** `Satellite_Tracker/hires_eo_extra.py` (generated from the May-2026 Reference Book PDF) cut fields at ~16 chars and carried PUA mojibake: `'Kingdom Of Moroc'` (no "Morocco" row existed anywhere), `'South Africa, Uk'`, operator `'EADS Astrium  Airbus Defenc'`. If other book-imported fields look odd, suspect the same ~16-char truncation. Repaired in `Satellite_Tracker/hires_eo_extra.py`, the backend legacy list `backend/hires_eo_ext_backend.py`, and both `atlas-cloud/render-backend/` copies.
2. **Joint attributions were treated as one opaque country.** `'UK/China'` (DMC 3-FM1/2/3, SSTL-built + 21AT-operated), `'France, Vietnam'` (VNREDSat-1), `'South Africa, UK'` (EOSSAT-1) each became their own junk picker row AND hid those sats when a real country was ticked — filtering UK returned 2 instead of 6. Fix: `countriesOf()` in `src/pages/Index.tsx` splits on `,` and `/`; a sat is listed under EVERY nation it names and shows if ANY is enabled. No attribution is invented or discarded.

Verified counts after the fix (live feed 369): UK 6, China 122, France 6, Germany 3, India 13, Israel 5, Morocco 2, Vietnam 1, South Africa 1; All→369, None→0. Germany is legitimately only 3 — SAR-Lupe 1/4/5 are the retired constellation and SARah-1's orbit is withheld, so they have no TLE (see [[atlas-surface-data-parity]] for the 380-catalog → 369-tracked math).

**Gotcha that cost real time:** a stale `pythonw.exe` from a previous ATLAS run kept squatting on port 8001 and served OLD data, making a correct rebuild look broken. `taskkill /IM ATLAS.exe` does NOT kill it — the backend outlives the parent. Always `netstat -ano | grep :8001` and kill the owning PID before trusting a frozen-exe test. React changes also need `npm run build` (its postbuild syncs `dist` → `backend/static`, the dir the backend actually serves) before the PyInstaller rebuild — see [[atlas-exe-build-ui]].
