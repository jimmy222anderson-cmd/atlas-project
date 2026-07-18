import csv
from pathlib import Path

TEMP = Path(r'C:/Users/TEMP.AI-4/AppData/Local/Temp')

CHECK = [
    'RESOURCESAT-2A', 'RESOURCESAT-2', 'TSAT-1A', 'EROS C3', 'RUNNER-1',
    'CARTOSAT-3', 'CARTOSAT-2F', 'CARTOSAT-2E', 'CARTOSAT-2D', 'CARTOSAT-2C',
    'CARTOSAT-2B', 'CARTOSAT-2A', 'RISAT-2B', 'RISAT-2BR1', 'RISAT-2BR2',
    'EOS-4', 'RISAT-1', 'LEGION 5', 'LEGION 6', 'PELICAN-1', 'PELICAN-2',
    'PELICAN-5', 'UMBRA-12', 'CAPELLA-18 (ACADIA-8)', 'CAPELLA-19 (ACADIA-9)',
]

# load all three weeks, deduplicate by name
rows_all = []
for fname in ['baloch_2026-01-17.csv', 'baloch_2026-01-24.csv', 'baloch_2026-01-31.csv']:
    with open(TEMP / fname, encoding='utf-8') as f:
        rows_all += list(csv.DictReader(f))

seen = {}
for r in rows_all:
    name = r['name'].strip()
    if name not in seen:
        seen[name] = r

# also check the fleet/catalog for the "true" resolution
# (the CSV resolution_m IS the catalog value — same source)

print(f"  {'Satellite':<32} {'Country':<12} {'Sensor':<6} {'Res in CSV':<12} {'Status'}")
print('-' * 90)
for name in CHECK:
    if name in seen:
        r = seen[name]
        res_raw = r['resolution_m'].strip()
        country = r['country'].strip().split(',')[0].strip()
        sensor  = r['sensor'].strip()
        try:
            v = float(res_raw)
            if v < 1.0:
                status = 'OK  sub-1m'
            elif v == 1.0:
                status = 'OK  exactly 1m (on the boundary)'
            else:
                status = f'!! {v}m — ABOVE 1m filter, should NOT be here'
        except ValueError:
            status = '!! UNREADABLE resolution value'
        print(f"  {name:<32} {country:<12} {sensor:<6} {res_raw:<12} {status}")
    else:
        print(f"  {name:<32} {'—':<12} {'—':<6} {'—':<12} NOT FOUND IN ANY WEEK CSV")
