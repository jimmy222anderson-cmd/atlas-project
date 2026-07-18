import json
from pathlib import Path

f = Path("Satellite_Tracker/refbook_verified_sats.json")
data = json.loads(f.read_text(encoding="utf-8"))

to_add = [
    {
        "name": "Legion", "country": "USA", "resolution_m": 0.3,
        "res_string": "0.3 m", "sensor": "OPT", "military": "Yes",
        "purpose": "High resolution land observation for defence and intelligence"
    },
    {
        "name": "GeoEye-1", "country": "USA", "resolution_m": 0.41,
        "res_string": "PAN 0.41m", "sensor": "OPT", "military": "Yes",
        "purpose": "Natural Resource Monitoring Defence Mapping"
    },
]

existing = {e["name"].lower() for e in data}
added = 0
for entry in to_add:
    if entry["name"].lower() not in existing:
        data.append(entry)
        print(f"  Added: {entry['name']}")
        added += 1
    else:
        print(f"  Already exists: {entry['name']}")

f.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Total verified: {len(data)} (+{added} new)")
