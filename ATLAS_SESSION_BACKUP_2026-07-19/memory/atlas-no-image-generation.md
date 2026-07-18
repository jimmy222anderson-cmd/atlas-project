---
name: atlas-no-image-generation
description: ATLAS project — never generate/save image files (PNGs etc.); they bloat the database/backups
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 513a4b4d-df54-4e15-913d-d916eac862aa
---

For the ATLAS project (D:\Sat\project-main\project-main), do NOT write image files (PNG/JPG/etc.) to disk in project code. The user removed ~1 GB of generated coverage-map PNGs from `Satellite_Tracker/documents` and `Satellite_Tracker/backups` and explicitly said "in future don't make images as it increases the size of the database."

**Why:** the forecast/report generators used to render intermediate coverage PNGs and leave them on disk, and the daily backup copied them into every snapshot (30 snapshots ≈ 1 GB).

**How to apply:** when building PDFs/reports, delete intermediate PNGs after embedding (`_cleanup_pngs()` in forecast_15day.py), keep `backup_manager.py` skipping images, and prefer client-side/canvas rendering (e.g. the intel UI's chart PNG export happens in-browser via `canvas.toDataURL`, not saved server-side). Related: [[atlas-skyclone-project]].
