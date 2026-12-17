"""For each TAC set id: is it current in openFDA/DailyMed, and does DailyMed list archived versions dated 2016-2017?

Usage: python -I tac_versions.py TSV OUT_JSON
"""

import collections
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


sids = [rec.split('\t') for rec in pathlib.Path(sys.argv[1]).read_text().splitlines()]


def get_json(url):
    try:
        with urllib.request.urlopen(url, timeout=60) as r:  # noqa: S310 (fixed https URL)
            return json.load(r)
    except Exception as e:
        return {'error': str(e)}


found = {}
for i in range(0, len(sids), 40):
    q = ' OR '.join(f'set_id:"{s}"' for s, _ in sids[i : i + 40])
    d = get_json('https://api.fda.gov/drug/label.json?' + urllib.parse.urlencode({'search': q, 'limit': 100}))
    for r in d.get('results', []):
        found[r['set_id']] = {'version': r['version'], 'eff': r['effective_time'], 'harmonised': bool(r.get('openfda'))}
    time.sleep(0.5)
out = []
for sid, name in sids:
    h = get_json(f'https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/{sid}/history.json?pagesize=100')
    hist = h.get('data', {}).get('history', []) if isinstance(h.get('data'), dict) else []
    years = sorted({x['published_date'][-4:] for x in hist})
    in_2016_17 = [x for x in hist if x['published_date'][-4:] in ('2016', '2017')]
    out.append({
        'set_id': sid,
        'drug': name,
        'openfda': found.get(sid),
        'n_versions': len(hist),
        'years': years,
        'versions_2016_2017': len(in_2016_17),
    })
    time.sleep(0.3)
pathlib.Path(sys.argv[2]).write_text(json.dumps(out, indent=1))
n = len(out)
say(
    'TAC labels',
    n,
    '| in openFDA',
    sum(1 for o in out if o['openfda']),
    '| harmonised',
    sum(1 for o in out if o['openfda'] and o['openfda']['harmonised']),
    '| DailyMed history known',
    sum(1 for o in out if o['n_versions']),
    '| with a 2016-2017 version',
    sum(1 for o in out if o['versions_2016_2017']),
)

say(
    'latest openFDA effective year',
    collections.Counter((o['openfda'] or {}).get('eff', '----')[:4] for o in out).most_common(),
)
