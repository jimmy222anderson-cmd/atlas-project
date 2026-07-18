import csv, sys
from collections import defaultdict
from pathlib import Path

TEMP = Path(r'C:/Users/TEMP.AI-4/AppData/Local/Temp')
files = {0: TEMP/'baloch_2026-01-17.csv',
         1: TEMP/'baloch_2026-01-24.csv',
         2: TEMP/'baloch_2026-01-31.csv'}
WK = ['Week 1 (Jan 17-24)', 'Week 2 (Jan 24-31)', 'Week 3 (Jan 31-Feb 7)']
TARGET = {'India','Israel','USA','France'}

def load(path):
    rows = []
    with open(path, encoding='utf-8', newline='') as f:
        reader = csv.reader(f)
        header = next(reader)
        for raw in reader:
            if len(raw) == len(header):
                rec = dict(zip(header, raw))
            elif len(raw) > len(header):
                tail = raw[2:]
                if len(tail) >= 4:
                    rec = {'name':raw[0],'norad':raw[1],
                           'country':','.join(tail[:-3]).strip(),
                           'sensor':tail[-4],'resolution_m':tail[-3],
                           'overhead_passes':tail[-2],'tilt_passes':tail[-1]}
                else:
                    continue
            else:
                continue
            try:
                country = rec['country'].split(',')[0].strip()
                res = float(rec['resolution_m'])
                oh  = int(float(rec['overhead_passes']))
                tl  = int(float(rec['tilt_passes']))
            except:
                continue
            if country not in TARGET or res > 1.0:
                continue
            rows.append({'name':rec['name'].strip(),'norad':rec['norad'].strip(),
                         'country':country,'sensor':rec['sensor'].strip(),
                         'res':res,'overhead':oh,'tilt':tl,'total':oh+tl})
    return rows

weekly = [load(files[i]) for i in range(3)]
pass_map = defaultdict(dict)
meta = {}
for wi, d in enumerate(weekly):
    for r in d:
        pass_map[r['norad']][wi] = r['total']
        meta[r['norad']] = r

sep = '='*90

print(sep)
print('SURGE  (>=40% increase between consecutive weeks)')
print(sep)
for norad, counts in pass_map.items():
    r = meta[norad]
    for wi in range(2):
        if wi in counts and wi+1 in counts and counts[wi] > 0:
            pct = (counts[wi+1] - counts[wi]) / counts[wi] * 100
            if pct >= 40:
                print(f"  {r['name']:32s} | {r['country']:8s} | {r['sensor']:4s} | {r['res']}m "
                      f"| {counts[wi]} -> {counts[wi+1]} passes  +{int(pct)}%  "
                      f"({WK[wi]} -> {WK[wi+1]})")

print()
print(sep)
print('DROP  (>=40% decrease between consecutive weeks)')
print(sep)
for norad, counts in pass_map.items():
    r = meta[norad]
    for wi in range(2):
        if wi in counts and wi+1 in counts and counts[wi] > 0:
            pct = (counts[wi] - counts[wi+1]) / counts[wi] * 100
            if pct >= 40:
                print(f"  {r['name']:32s} | {r['country']:8s} | {r['sensor']:4s} | {r['res']}m "
                      f"| {counts[wi]} -> {counts[wi+1]} passes  -{int(pct)}%  "
                      f"({WK[wi]} -> {WK[wi+1]})")

print()
print(sep)
print('NEW IN WINDOW  (no passes Week 1, appeared in Week 2 or 3)')
print(sep)
for norad, counts in pass_map.items():
    r = meta[norad]
    if 0 not in counts:
        seen = sorted(counts.keys())
        detail = '  |  '.join(f"{WK[i]}: {counts[i]} passes" for i in seen)
        print(f"  {r['name']:32s} | {r['country']:8s} | {r['sensor']:4s} | {r['res']}m | {detail}")

print()
print(sep)
print('ABSENT FINAL WEEK  (present Week 1, not seen Week 3)')
print(sep)
for norad, counts in pass_map.items():
    r = meta[norad]
    if 0 in counts and 2 not in counts:
        seen = sorted(counts.keys())
        detail = '  |  '.join(f"{WK[i]}: {counts[i]} passes" for i in seen)
        print(f"  {r['name']:32s} | {r['country']:8s} | {r['sensor']:4s} | {r['res']}m | {detail}")

print()
print(sep)
print('ISRAEL — FULL PASS DETAIL ALL 3 WEEKS')
print(sep)
for norad, counts in pass_map.items():
    r = meta[norad]
    if r['country'] == 'Israel':
        detail = '  |  '.join(f"{WK[i]}: {counts.get(i,0)} passes" for i in range(3))
        print(f"  {r['name']:32s} | {r['sensor']:4s} | {r['res']}m | {detail}")

print()
print(sep)
print('ALL INDIA SATELLITES — PASS TREND')
print(sep)
for norad, counts in sorted(pass_map.items(), key=lambda x: meta[x[0]]['res']):
    r = meta[norad]
    if r['country'] == 'India':
        trend = '  |  '.join(f"W{i+1}: {counts.get(i,'-')}" for i in range(3))
        print(f"  {r['name']:32s} | {r['sensor']:4s} | {r['res']}m | {trend}")
