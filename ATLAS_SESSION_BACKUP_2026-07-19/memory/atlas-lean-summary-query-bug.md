---
name: atlas-lean-summary-query-bug
description: ATLAS backend gotcha — calling a FastAPI endpoint fn internally with a Query() default makes the param truthy
metadata: 
  node_type: memory
  type: project
  originSessionId: 1f902825-2102-416c-9a88-87a546de49e4
---

ATLAS backend `main.py` `forecast_summary(lean: int = Query(0))` is BOTH a FastAPI route and an internal helper (the recompute calls `forecast_summary()` and pushes the result to the Cloudflare gate). When called internally with no arg, `lean` is FastAPI's `Query(0)` FieldInfo object, which is **truthy** → `if lean:` took the lean branch → the recompute pushed the sched-stripped LEAN summary AS the full copy, so the gate's full summary lost `sched` (breaks the dashboard day drill-down + blind-calendar hover, which read `d.sched`).

Fix: coerce at the top of the fn — `try: lean = int(lean) except (TypeError,ValueError): lean = 0`. `int(FieldInfo)` raises → falls back to 0 (full). Verified: gate FULL = 1.05 MB *with* sched, LEAN = 130 KB *without* (88% smaller first paint, the #7 win). General rule: never call a FastAPI endpoint function internally relying on its `Query()`/`Header()` defaults — pass explicit values or coerce. See [[atlas-mobile-cloud-arch]].
