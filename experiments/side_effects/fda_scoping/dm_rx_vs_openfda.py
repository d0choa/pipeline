"""Sample current DailyMed Rx set ids and look them up in openFDA.

Usage: python -I dm_rx_vs_openfda.py OUTDIR
"""

import collections
import json
import pathlib
import random
import sys
import time
import urllib.parse
import urllib.request


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


out = pathlib.Path(sys.argv[1])


def get(url):
    with urllib.request.urlopen(url, timeout=90) as r:  # noqa: S310 (fixed https URL)
        return json.load(r)


random.seed(7)
total = get('https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?doctype=34391-3&pagesize=100')['metadata']
pages = int(total['total_pages'])
say('rx total', total['total_elements'], 'pages', pages)
sids = []
for p in sorted(random.sample(range(1, pages + 1), 6)):
    d = get(f'https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?doctype=34391-3&pagesize=100&page={p}')
    sids += [(x['setid'], x.get('spl_version'), x.get('published_date'), x.get('title', '')[:80]) for x in d['data']]
    time.sleep(0.5)
say('sampled', len(sids))
found = {}
for i in range(0, len(sids), 40):
    chunk = [s[0] for s in sids[i : i + 40]]
    q = ' OR '.join(f'set_id:"{s}"' for s in chunk)
    url = 'https://api.fda.gov/drug/label.json?' + urllib.parse.urlencode({'search': q, 'limit': 100})
    try:
        d = get(url)
        for r in d['results']:
            of = r.get('openfda') or {}
            found[r['set_id']] = {
                'version': r.get('version'),
                'pt': (of.get('product_type') or [None])[0],
                'app': of.get('application_number'),
                'eff': r.get('effective_time'),
            }
    except urllib.error.HTTPError as e:
        say('http', e.code)
    time.sleep(0.5)
rows = []
for sid, ver, pub, title in sids:
    f = found.get(sid)
    rows.append({
        'set_id': sid,
        'dm_version': ver,
        'published': pub,
        'title': title,
        'in_openfda': bool(f),
        'of_version': f and f['version'],
        'pt': f and f['pt'],
        'app': f and f['app'],
    })
(out / 'dm_rx_sample.json').write_text(json.dumps(rows, indent=1))

say(
    'in openfda',
    sum(r['in_openfda'] for r in rows),
    'harmonised Rx',
    sum(r['pt'] == 'HUMAN PRESCRIPTION DRUG' for r in rows),
    'harmonised other',
    collections.Counter(r['pt'] for r in rows if r['in_openfda']),
)
say('same version', sum(1 for r in rows if r['in_openfda'] and str(r['of_version']) == str(r['dm_version'])))
