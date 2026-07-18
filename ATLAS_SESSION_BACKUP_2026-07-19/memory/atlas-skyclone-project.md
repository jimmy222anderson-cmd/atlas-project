---
name: atlas-skyclone-project
description: Location and stack of the ATLAS Space & Data Systems project (skyclone-suite) the user asked to review
metadata: 
  node_type: memory
  type: project
  originSessionId: f928a6c6-c69c-4837-b459-be5015af9f80
---

The user has a second project at `D:\Business\skyclone-suite-main\skyclone-suite-main` — "ATLAS Space & Data Systems", a satellite-imagery marketplace. Frontend: React 18 + Vite + TS + Leaflet + shadcn (Lovable-generated), tests via Vitest. Backend: `backend/` folder, Express 5 + Mongoose/MongoDB Atlas, JWT auth, Jest + mongodb-memory-server tests. Reviewed in detail on 2026-07-03: 25 test failures all traced to a required `phone` field added to ImageryRequest model/form after tests were written; backend `.env` contains live MongoDB Atlas credentials and a Resend API key.
