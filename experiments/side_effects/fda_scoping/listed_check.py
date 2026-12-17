"""Random rx_like (unharmonised) labels from the partition sample: is each currently listed on DailyMed?

Usage: python -I listed_check.py LABELS_JSONL OUT_JSON N
"""

import json
import pathlib
import random
import sys
import time
import urllib.request


def read_lines(path):
    """Yield the lines of a text file."""
    with open(path, encoding='utf-8') as fh:
        yield from fh


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


rows = [json.loads(rec) for rec in read_lines(sys.argv[1])]
random.seed(99)
sub = random.sample([r for r in rows if r['cls'] == 'rx_like'], int(sys.argv[3]))
res = []
for r in sub:
    with urllib.request.urlopen(
        f'https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?setid={r["set_id"]}', timeout=60
    ) as resp:
        d = json.load(resp)['data']
    res.append({
        'set_id': r['set_id'],
        'eff': r['effective_time'],
        'listed': bool(d),
        'title': d[0]['title'][:90] if d else r['spde'][:90],
    })
    time.sleep(0.35)
pathlib.Path(sys.argv[2]).write_text(json.dumps(res, indent=1))
n = len(res)
k = sum(x['listed'] for x in res)
say(f'listed {k}/{n}')
for x in res:
    if x['listed']:
        say('  ', x['eff'], x['title'])
