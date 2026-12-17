"""Fetch complete openFDA label groups (all harmonised labels with exactly one UNII set) for a stratified sample.

Usage: python -I fetch_groups.py LABELS_JSONL OUTDIR PER_BUCKET SEED
"""

import collections
import json
import pathlib
import random
import sys
import time
import urllib.parse
import urllib.request


def read_lines(path):
    """Yield the lines of a text file."""
    with open(path, encoding='utf-8') as fh:
        yield from fh


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


labels, out, per, seed = sys.argv[1], pathlib.Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
cnt = collections.Counter()
route = {}
for rec in read_lines(labels):
    r = json.loads(rec)
    if r['cls'] == 'rx_h' and r['unii']:
        k = tuple(sorted(set(r['unii'])))
        cnt[k] += 1
buckets = {
    '1': [k for k, v in cnt.items() if v == 1],
    '2-4': [k for k, v in cnt.items() if 2 <= v <= 4],
    '5-14': [k for k, v in cnt.items() if 5 <= v <= 14],
    '15+': [k for k, v in cnt.items() if v >= 15],
}
say({b: len(v) for b, v in buckets.items()}, 'distinct UNII sets among', sum(cnt.values()), 'rx_h labels with UNII')
random.seed(seed)
pick = [(b, k) for b, ks in buckets.items() for k in random.sample(sorted(ks), min(per, len(ks)))]


def slim(r):
    of = r.get('openfda') or {}
    j = lambda k: '\n'.join(r.get(k) or [])
    return {
        'set_id': r['set_id'],
        'version': r.get('version'),
        'eff': r.get('effective_time'),
        'appno': (of.get('application_number') or [None])[0],
        'orig': (of.get('is_original_packager') or [None])[0],
        'mfr': (of.get('manufacturer_name') or [None])[0],
        'brand': (of.get('brand_name') or [None])[0],
        'rxcui': of.get('rxcui') or [],
        'route': of.get('route') or [],
        'unii': sorted(set(of.get('unii') or [])),
        'ptype': (of.get('product_type') or [None])[0],
        'ar': j('adverse_reactions'),
        'ar_tables': len(r.get('adverse_reactions_table') or []),
        'has_wc': 'warnings_and_cautions' in r,
        'has_warn': 'warnings' in r,
        'has_prec': 'precautions' in r,
        'has_bw': 'boxed_warning' in r,
        'len_wc': len(j('warnings_and_cautions')),
        'len_warn': len(j('warnings')),
        'len_prec': len(j('precautions')),
        'len_bw': len(j('boxed_warning')),
    }


for b, k in pick:
    q = ' AND '.join(f'openfda.unii:"{u}"' for u in k)
    rows = []
    skip = 0
    while True:
        url = 'https://api.fda.gov/drug/label.json?' + urllib.parse.urlencode({
            'search': q,
            'limit': 1000,
            'skip': skip,
        })
        try:
            with urllib.request.urlopen(url, timeout=180) as resp:
                d = json.load(resp)
        except Exception as e:
            say('error', k, e)
            break
        rows += [slim(r) for r in d['results']]
        total = d['meta']['results']['total']
        skip += 1000
        if skip >= total:
            break
        time.sleep(1)
    exact = [r for r in rows if tuple(r['unii']) == k]
    (out / f'{"_".join(k)}.json').write_text(json.dumps({'bucket': b, 'unii': k, 'n_any': len(rows), 'labels': exact}))
    say(b, k, 'labels with these UNIIs', len(rows), 'exact set', len(exact), flush=True)
    time.sleep(1)
