---
name: atlas-resolution-corrections
description: ATLAS satellite resolution policy + the 2026-07-16 corrections; the GIC Cross-Check Report is unreliable
metadata: 
  node_type: memory
  type: project
  originSessionId: cd7743b3-34ea-4d7c-bd89-551674e5e3a6
---

**SAR resolution policy (operator decision 2026-07-16): record the FINEST published mode (spotlight), not strip/scan.** ICEYE ×51 was the outlier at 3.0 m (strip) while every peer was already at spotlight — Umbra 0.25, Capella 0.5, QPS-SAR 0.46 — which understated 13% of the fleet and wrongly excluded ICEYE from the ≤1 m tier. Now 0.25 m. Apply this rule to any new SAR entry.

Corrections applied to `Satellite_Tracker/hires_eo_extra.py` (all verified in the shipped build):
- ICEYE ×51: 3.0 → **0.25** (spotlight)
- GAOFEN-11 series 43585/46396/49492/54818/60249 → all **0.1** (operator chose to align the series up; the book itself is self-contradictory — GAOFEN-11 = 0.8 m but Gaofen 11-03/04 = 0.1/≤0.1 m)
- CARTOSAT-2A 32783, 2B 36795: 1.0 → **0.8** (ISRO PAN spec; 2C–2F correctly 0.65)
- PLEIADES NEO 3 48268, NEO 4 49070: 0.5 → **0.30** (Airbus spec; 0.5 had been copied from the older Pleiades 1A/1B)
- RISAT-2BR2 46905: 1.0 → **0.5** (identical twin of 2BR1)

Effect: fleet stays 380 (all still ≤3 m), ≤1 m tier 315 → **330**. Any ≤1 m GIC document predating this is stale — Finland now contributes 51 sub-metre SAR sats.

**The user's "GIC Satellite Cross-Check Report.docx" is NOT trustworthy — do not act on it directly.** Its name→NORAD matching is broken: it maps many distinct sats onto one NORAD (32289 = YAOGAN-3 was compared against Yaogan-33 R/33-03/33-04/30/35-05; 40961 = JILIN-1 vs six Jilin variants; 39150 = GAOFEN-1 vs Gaofen-12/14; 33396 = THEOS-1 vs Theos-2; 31598 = COSMO-SkyMed 1 vs CSG). Its Difference column is bogus (claimed "12.00 m" for book "1~3 m" vs ATLAS 1.00 m), it flags agreeing range-vs-point pairs as mismatches (RISAT-2B "≤1 m" vs 0.5 m), and it falsely lists 8 tracked sats as untracked over a "Jiling"/"Jilin" spelling. Roughly half its 41 "mismatches" are artefacts. Verify any claim from it by NORAD against the catalog first.

**External audit 2026-07-16 (21 agents, 546 source lookups, all 380):** CONFIRMED 179 (47%) · WRONG 102 · AMBIGUOUS 72 · NO_SOURCE 27. Findings REPORTED not applied — operator chose report-only; no value was changed. Full results: `Desktop/ATLAS Resolution Audit Findings.csv` (per-satellite verdict + source URL) and §4 of `Desktop/ATLAS Satellite Catalogue.docx`. Headline: **24 satellites fail our own ≤3 m criterion** and inject 463 phantom passes (4.4% of the forecast) — GAOFEN-4 is GEO@36,000 km/50 m yet catalogued at 0.8 m; RESURS O1/O1-N4 are 33 m 1994-era; GAOFEN-5 ×3 are 30 m hyperspectral; ZHUHAI-1 ×4 are 10 m hyperspectral; FLOCK 4H ×11 are 3.7 m. Pattern: the reference-book import assigned a generic optical resolution to hyperspectral/GEO platforms. Also 11 sats wrongly in the ≤1 m tier (GAOFEN-1 02/03/04 are 2 m — 0.8 is the *GAOFEN-2* figure) → tier should be 319 not 330; and 57 UNDERSTATE real capability (KOMPSAT-7 1.0→0.3, STRIX-1/2 1.0→0.46, ALOS-2/4 →1.0 spotlight). Audit is evidence not verdict — a sanity pass caught 2 auditor errors (RADARSAT-2 compared vs Ultra-Fine not Spotlight; JILIN GAOFEN OBJECTs identified by inference).

Gotcha: `hires_eo_extra.py` holds a duplicate 43585 ('GAOFEN-11 01', 0.8) that is dead — `hires_eo_satellites.py` merges EXTRA_FLEET only for NORADs the core hasn't already defined, so the core value wins. Check the LOADED catalog, not the raw file. See [[atlas-surface-data-parity]] and [[atlas-country-filter-data]].
