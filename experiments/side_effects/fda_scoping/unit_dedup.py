"""Distinct units vs labels in complete openFDA groups.

The AR text is split at subsection numbers (6.1, 6.2, ...), then into chunks of up to 3,500 characters at sentence
ends, anchored at each subsection.

Usage: python -I unit_dedup.py GROUP_DIR
"""

import collections
import json
import pathlib
import re
import sys


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


SUB = re.compile(r'(?<![\d.])(6\.\d{1,2})\s+(?=[A-Z])')
SENT = re.compile(r'(?<=[.;:])\s+')


def norm(t):
    return re.sub(r'[^a-z0-9]+', ' ', t.lower()).strip()


def units(text, size=3500):
    parts = SUB.split(text)
    subs = [parts[0]] + [parts[i] + ' ' + parts[i + 1] for i in range(1, len(parts) - 1, 2)]
    out = []
    for s in subs:
        cur = ''
        for sent in SENT.split(s):
            if cur and len(cur) + len(sent) > size:
                out.append(cur)
                cur = ''
            cur += sent + ' '
        if cur.strip():
            out.append(cur)
    return [u for u in (norm(u) for u in out) if u]


tot = collections.Counter()
per = []
for f in sorted(pathlib.Path(sys.argv[1]).glob('*.json')):
    g = json.loads(f.read_text())
    labs = [rec for rec in g['labels'] if rec['ptype'] == 'HUMAN PRESCRIPTION DRUG' and rec['ar']]
    if not labs:
        continue
    seen, seen_chars, n_units, n_chars = set(), 0, 0, 0
    app_best = {}
    for rec in labs:
        app = rec['appno'] or 'none:' + rec['set_id']
        if rec['orig'] is True and (app not in app_best or rec['eff'] > app_best[app]['eff']):
            app_best[app] = rec
    app_units = set()
    for rec in labs:
        us = units(rec['ar'])
        n_units += len(us)
        n_chars += sum(map(len, us))
        for u in us:
            if u not in seen:
                seen.add(u)
                seen_chars += len(u)
    for rec in app_best.values():
        app_units.update(units(rec['ar']))
    per.append((len(labs), n_units, len(seen), len(app_best), len(app_units)))
    tot['labels'] += len(labs)
    tot['units'] += n_units
    tot['distinct_units'] += len(seen)
    tot['chars'] += n_chars
    tot['distinct_chars'] += seen_chars
    tot['app_labels'] += len(app_best)
    tot['app_units'] += len(app_units)
    tot['labels_distinct_text'] += len({norm(rec['ar']) for rec in labs})
say(dict(tot))
say(
    'units per label {:.2f}; distinct units {:.0%} of units; distinct chars {:.0%} of chars; '
    'distinct whole texts {:.0%} of labels'.format(
        tot['units'] / tot['labels'],
        tot['distinct_units'] / tot['units'],
        tot['distinct_chars'] / tot['chars'],
        tot['labels_distinct_text'] / tot['labels'],
    )
)
say(
    'application-level selection (original packager, newest per application number): '
    '{} labels, {} distinct units ({:.0%} of all distinct units)'.format(
        tot['app_labels'], tot['app_units'], tot['app_units'] / tot['distinct_units']
    )
)
big = sorted(per, reverse=True)[:6]
say('largest groups (labels, units, distinct units, applications, their distinct units):', big)

# Proposed selection: newest original-packager label per NDA/BLA application; for a route with no NDA/BLA label, the
# newest original-packager ANDA label (Drugs@FDA's reference standard is not in openFDA, so newest stands in).
sel_labels, sel_units, all_units_total = 0, 0, 0
for f in sorted(pathlib.Path(sys.argv[1]).glob('*.json')):
    g = json.loads(f.read_text())
    labs = [rec for rec in g['labels'] if rec['ptype'] == 'HUMAN PRESCRIPTION DRUG' and rec['ar']]
    if not labs:
        continue
    chosen = {}
    for rec in labs:
        app = rec['appno'] or ''
        if rec['orig'] is True and app[:3] in ('NDA', 'BLA') and (app not in chosen or rec['eff'] > chosen[app]['eff']):
            chosen[app] = rec
    covered = {r for rec in chosen.values() for r in rec['route']}
    for rec in labs:
        app = rec['appno'] or ''
        for r in rec['route']:
            if r in covered or not (app.startswith('ANDA') and rec['orig'] is True):
                continue
            key = 'ANDA-only:' + r
            if key not in chosen or rec['eff'] > chosen[key]['eff']:
                chosen[key] = rec
    us = set()
    for rec in {id(rec): rec for rec in chosen.values()}.values():
        us.update(units(rec['ar']))
    sel_labels += len({id(rec) for rec in chosen.values()})
    sel_units += len(us)
    all_units_total += len({u for rec in labs for u in units(rec['ar'])})
say(
    f'proposed selection: {sel_labels} labels, {sel_units} distinct units; '
    f'all labels: {all_units_total} distinct units ({all_units_total / sel_units:.2f}x)'
)
