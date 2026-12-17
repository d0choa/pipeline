"""TAC 2017 XML: reactions, death/fatal strings, negation, sections.

Usage: python -I tac_stats.py DIR [DIR...]
"""

import collections
import pathlib
import re
import sys

from defusedxml.ElementTree import parse


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


files = [p for d in sys.argv[1:] for p in pathlib.Path(d).rglob('*.xml')]
death_re = re.compile(r'\b(death|deaths|fatal|fatality|fatalities|mortality|died|sudden death)\b', re.IGNORECASE)
n_lab = 0
react = collections.Counter()
death_react = collections.Counter()
death_labels = 0
mentions = collections.Counter()
rel = collections.Counter()
sect = collections.Counter()
textlen = collections.Counter()
table_like = 0
secs_total = 0
example = None
for f in files:
    root = parse(f).getroot()
    n_lab += 1
    for s in root.iter('Section'):
        sect[s.get('name')] += 1
        secs_total += 1
        t = s.text or ''
        textlen[s.get('name')] += len(t)
        if re.search(r'\d+(\.\d+)?\s+\d+(\.\d+)?\s+\d+(\.\d+)?', t):
            table_like += 1
    for m in root.iter('Mention'):
        mentions[m.get('type')] += 1
    for r in root.iter('Relation'):
        rel[r.get('type')] += 1
    has_death = False
    for r in root.iter('Reaction'):
        s = r.get('str')
        react['all'] += 1
        if death_re.search(s or ''):
            death_react[s.lower()] += 1
            has_death = True
    death_labels += has_death
    if example is None:
        example = (
            f.name,
            [s.get('name') for s in root.iter('Section')],
            [
                (r.get('str'), [(n.get('meddra_pt'), n.get('flag')) for n in r.iter('Normalization')][:1])
                for r in list(root.iter('Reaction'))[:5]
            ],
        )
say('labels', n_lab, 'sections', dict(sect), 'mean chars per section type', {k: textlen[k] // sect[k] for k in sect})
say('mentions', dict(mentions))
say('relations', dict(rel))
say('reactions (unique positive strings per label, summed)', react['all'])
say('labels with a death/fatal reaction string', death_labels)
say('death/fatal reaction strings', sum(death_react.values()), death_react.most_common(25))
say('sections with digit runs (flattened tables)', table_like, 'of', secs_total)
say('example', example)
