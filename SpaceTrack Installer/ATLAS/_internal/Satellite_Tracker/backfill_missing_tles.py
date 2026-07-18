# -*- coding: utf-8 -*-
"""
Background backfill for the forecast's missing TLEs.
Polite strategy: fetch CelesTrak BULK group files (one request each) and extract
any of our missing NORADs, instead of hammering per-satellite CATNR requests.
Merges hits into tle_cache_celestrak.json. Logs to backfill_tles.log.
Stops when nothing fetchable remains or after MAX_CYCLES.
"""
import json, os, time, urllib.request, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'tle_cache_celestrak.json')
MISSING = os.path.join(HERE, '_missing_norads.json')
LOG = os.path.join(HERE, 'backfill_tles.log')

# Bulk group files worth scanning (cover EO / recon / active fleet).
GROUPS = [
    'active', 'resource', 'science', 'geodetic', 'engineering', 'cubesat',
]
BASE = 'https://celestrak.org/NORAD/elements/gp.php?GROUP=%s&FORMAT=TLE'

CYCLE_SLEEP = 20 * 60      # 20 min between full cycles
REQ_SPACING = 8            # seconds between bulk requests (polite)
MAX_CYCLES = 24            # ~8 hours of trying, then give up


def log(msg):
    stamp = datetime.datetime.now().strftime('%H:%M:%S')
    line = '[%s] %s' % (stamp, msg)
    print(line, flush=True)
    try:
        with open(LOG, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:
        pass


def load_json(p, default):
    try:
        return json.load(open(p, encoding='utf-8'))
    except Exception:
        return default


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (ATLAS backfill)'})
    return urllib.request.urlopen(req, timeout=25).read().decode('utf-8', 'ignore')


def parse_tle_block(text):
    """Return {norad: (line1, line2)} from a TLE-format bulk file."""
    out = {}
    lines = [l.rstrip() for l in text.splitlines() if l.strip()]
    i = 0
    while i + 2 < len(lines) + 1:
        if i + 1 < len(lines) and lines[i].startswith('1 ') and lines[i + 1].startswith('2 '):
            l1, l2 = lines[i], lines[i + 1]
            nid = l1[2:7].strip().lstrip('0') or '0'
            out[nid] = (l1, l2)
            i += 2
        elif i + 2 < len(lines) and lines[i + 1].startswith('1 ') and lines[i + 2].startswith('2 '):
            l1, l2 = lines[i + 1], lines[i + 2]
            nid = l1[2:7].strip().lstrip('0') or '0'
            out[nid] = (l1, l2)
            i += 3
        else:
            i += 1
    return out


def main():
    log('=== backfill started ===')
    missing = [str(n).lstrip('0') or '0' for n in load_json(MISSING, [])]
    missing = list(dict.fromkeys(missing))
    log('targets: %d missing satellites' % len(missing))

    for cycle in range(1, MAX_CYCLES + 1):
        cache = load_json(CACHE, {})
        # normalize cache keys for lookup
        have = set()
        for k, v in cache.items():
            if isinstance(v, dict) and (v.get('line1') or v.get('tle1')):
                have.add(str(k).lstrip('0') or '0')
        still = [n for n in missing if n not in have]
        if not still:
            log('ALL missing satellites now cached. Done.')
            break
        log('cycle %d/%d — %d still missing' % (cycle, MAX_CYCLES, len(still)))

        collected = {}
        for g in GROUPS:
            try:
                t0 = time.time()
                text = fetch(BASE % g)
                block = parse_tle_block(text)
                hits = {n: block[n] for n in still if n in block}
                collected.update(hits)
                log('  group %-12s %5d sats  (+%d of ours)  %.1fs'
                    % (g, len(block), len(hits), time.time() - t0))
            except Exception as e:
                log('  group %-12s FAILED: %s' % (g, type(e).__name__))
            time.sleep(REQ_SPACING)

        if collected:
            cache = load_json(CACHE, {})
            now = datetime.datetime.utcnow().isoformat() + 'Z'
            for nid, (l1, l2) in collected.items():
                cache[nid] = {'line1': l1, 'line2': l2, 'fetched': now, 'source': 'backfill-bulk'}
            tmp = CACHE + '.tmp'
            json.dump(cache, open(tmp, 'w', encoding='utf-8'))
            os.replace(tmp, CACHE)
            log('  merged %d new TLEs -> cache now has orbit data for them' % len(collected))
        else:
            log('  no new hits this cycle')

        remaining = [n for n in still if n not in collected]
        if not remaining:
            log('ALL fetchable satellites collected. Done.')
            break
        if cycle < MAX_CYCLES:
            log('  sleeping %d min before next cycle (%d still missing)...'
                % (CYCLE_SLEEP // 60, len(remaining)))
            time.sleep(CYCLE_SLEEP)

    log('=== backfill finished ===')


if __name__ == '__main__':
    main()
