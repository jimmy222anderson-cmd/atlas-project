---
name: atlas-accuracy-honesty-fix
description: "Accuracy Check 'Fair — drift' verdicts were a fleet-growth + corrupt-archive artifact, not SGP4 drift; fixed by quarantine + fleet-mismatch exclusion"
metadata:
  node_type: memory
  type: project
  originSessionId: 01a678a3-e808-4c05-a425-f1e5aaf6f1b2
---

**Fixed 2026-07-18.** The Accuracy Check modal showed 7–14 day accuracy at 56–74% labeled "⚠ Fair — drift", implying SGP4 was drifting. That was FALSE — an artifact, verified by recomputation:
- The prediction archive fleet grew through regimes (17 → 27 → 40 → 47 → ~365 unique NORADs). A prediction made under a small fleet, compared to a later grown-fleet ground truth, scores the new satellites as "missed" → low %.
- Two archives are CORRUPT from the old fleet-overcount bug: **2026-07-07 = 527** and **2026-07-09 = 580** unique NORADs (real curated fleet is ≤380; 2026-07-09 recorded actual_count=1213 passes). These poisoned every comparison touching them.
- Same-fleet, non-corrupt comparisons score **96.7–100% across ALL 15 lookback days** — no real drift.

Fix in `Satellite_Tracker/accuracy_tracker.py`: added `_archive_fleet_size()` (unique NORADs per archive) and two constants — `FLEET_SANITY_MAX=450` (quarantine archives above it) and `FLEET_MISMATCH_RATIO=1.15` (flag comparisons whose two sides' fleets differ >15%; same-regime jitter is <2%, smallest real jump was 40→47=1.18). `build_accuracy_record` now stamps each record with `pred_fleet`/`actual_fleet`/`fleet_mismatch`/`quarantined_archive`, and `by_lookback` excludes quarantined + fleet_mismatch + methodology_mismatch (output adds `excluded_fleet_mismatch`, `excluded_quarantined`, `quarantined_dates`). Result: 27 corrupt + 63 fleet-change + 16 methodology excluded. Regenerate cheaply (no TLE fetch) via `python -c "import accuracy_tracker as a; a.build_accuracy_record()"`.

**Same root cause hit Maneuver + Schedule Changes (fixed same day):**
- `maneuver_detect.py` scanned the full ~587-object `tle_cache_celestrak.json` superset, so 12 of 95 maneuvers were non-fleet strays (Flock 4BE-12/4G-16/4Q-12, filtered out by the ≤3 m cut). Fixed: `detect_maneuvers` + `build_report` now skip NORADs not in `cat.BY_NORAD` → **83 maneuvers**, note reads "372 fleet satellites" not "587 satellites".
- `forecast_diff.py` (Schedule Changes) anchors on the most-recent prior-day archive; if a corrupt Jul 7/9 snapshot were the baseline it would report hundreds of phantom "removed" passes. Added `_forecast_fleet_size()` + `_is_corrupt_baseline()` (>450 NORADs) guard in both baseline loops. Current data was already clean (baseline 2026-07-16) — guard is preventive.
- Observation (NOT fixed, flag to user): RISAT-1 (dead since ~2017) still appears in forecast/schedule crossings — a fleet-curation question, not a diff-engine bug.

Dashboard `renderAccuracy` (intel_analyst.html) updated to: use the REAL `accuracy_pct` (not matched/actual which hid phantoms), show newest records first, badge ⛔ CORRUPT / ≠ FLEET / ⚠ MIXED, and print the "Excluded from averages" note. Found by the full-app audit workflow; the perf + verification agents died on the session limit so I re-verified the numbers myself. Root of the whole thing traces to the fleet-catalog overcount — see [[atlas-surface-data-parity]], [[atlas-refresh-regenerates-analyses]].
