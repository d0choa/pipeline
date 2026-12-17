"""ANDA original-packager AR text vs the closest NDA/BLA original-packager label with the same route.

Similarity is the word 3-shingle Jaccard.

Usage: python -I anda_vs_rld.py GROUP_DIR
"""

import collections
import json
import pathlib
import re
import statistics
import sys
from datetime import date


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


def sh(t):
    w = re.findall(r'[a-z0-9]+', t.lower())
    return {' '.join(w[i : i + 3]) for i in range(max(1, len(w) - 2))}


def d(s):
    return date(int(s[:4]), int(s[4:6]), int(s[6:8]))


best_all = []
lagged = 0
low = 0
newer = 0
n_groups = 0
units = collections.Counter()
ex = []
for f in sorted(pathlib.Path(sys.argv[1]).glob('*.json')):
    g = json.loads(f.read_text())
    labs = [rec for rec in g['labels'] if rec['ptype'] == 'HUMAN PRESCRIPTION DRUG' and rec['ar']]
    by_route = collections.defaultdict(list)
    for rec in labs:
        by_route[tuple(rec['route'])].append(rec)
    for rt, ls in by_route.items():
        refs = [rec for rec in ls if (rec['appno'] or '')[:3] in ('NDA', 'BLA') and rec['orig'] is True]
        andas = [rec for rec in ls if (rec['appno'] or '').startswith('ANDA') and rec['orig'] is True]
        units['ingredient+route keys'] += 1
        units['keys with NDA/BLA original-packager label'] += bool(refs)
        units['keys with only ANDA original packagers'] += bool(andas and not refs)
        units['keys with neither (repackager/unapproved only)'] += not refs and not andas
        if not refs:
            continue
        rs = [(r, sh(r['ar'])) for r in refs]
        for a in andas:
            s = sh(a['ar'])
            j, r = max(((len(s & x) / len(s | x), r) for r, x in rs), key=lambda t: t[0])
            best_all.append(j)
            if j < 0.8:
                low += 1
                if d(a['eff']) < d(r['eff']):
                    lagged += 1
                else:
                    newer += 1
                if len(ex) < 12:
                    ex.append((
                        a['brand'],
                        a['mfr'][:22] if a['mfr'] else None,
                        a['eff'],
                        r['brand'],
                        r['eff'],
                        round(j, 2),
                        rt,
                    ))
q = statistics.quantiles(best_all, n=4)
say(
    'ANDA original-packager labels compared:',
    len(best_all),
    '| best Jaccard median',
    round(statistics.median(best_all), 2),
    'quartiles',
    [round(x, 2) for x in q],
)
say(
    '>=0.9:',
    sum(j >= 0.9 for j in best_all),
    '>=0.8:',
    sum(j >= 0.8 for j in best_all),
    '<0.8:',
    low,
    '(of which ANDA label older than its closest NDA/BLA label:',
    lagged,
    '; newer or same date:',
    newer,
    ')',
)
say(dict(units))
for e in ex:
    say(e)
