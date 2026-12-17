"""Compare spike events on archived TAC labels with TAC AR-section mentions (asserted only), by normalised string.

Usage: python -I tac_compare.py TAC_DIR PARSED_DIR
"""

import json
import pathlib
import re
import sys

from defusedxml.ElementTree import parse


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


def norm(s):
    s = re.sub(r'[^a-z0-9 ]+', ' ', s.lower())
    return ' '.join(w[:-1] if w.endswith('s') and len(w) > 4 else w for w in s.split())


pairs = {'striverdi_2016__spl': 'Striverdi', 'xofigo_2016__spl': 'Xofigo'}
for stem, name in pairs.items():
    f = next(p for p in pathlib.Path(sys.argv[1]).rglob('*.xml') if p.stem.lower() == name.lower())
    root = parse(f).getroot()
    secs = {s.get('id'): s.get('name') for s in root.iter('Section')}
    ments = {m.get('id'): m for m in root.iter('Mention')}
    neg_hyp = set()
    for r in root.iter('Relation'):
        if r.get('type') in ('Negated', 'Hypothetical'):
            neg_hyp.add(r.get('arg1'))
            neg_hyp.add(r.get('arg2'))
    gold = {
        norm(m.get('str'))
        for m in ments.values()
        if m.get('type') == 'AdverseReaction'
        and secs.get(m.get('section')) == 'adverse reactions'
        and m.get('id') not in neg_hyp
    }
    ev = json.loads((pathlib.Path(sys.argv[2]) / f'{stem}.json').read_text())
    pred = {norm(e['adverse_event']) for e in ev if e['assertion'] == 'observed'}
    tp = gold & pred
    fuzzy = {g for g in gold - pred if any(g in p or p in g for p in pred)}
    say(
        f'{name}: TAC AR-section asserted mentions {len(gold)}, our observed events {len(pred)}, '
        f'exact match {len(tp)}, + contained {len(fuzzy)}'
    )
    say(
        f'   recall exact {len(tp) / len(gold):.2f}, with containment {(len(tp) + len(fuzzy)) / len(gold):.2f}; '
        f'precision exact {len(tp) / len(pred):.2f}'
    )
    say('   TAC only:', sorted(gold - pred - fuzzy)[:25])
    say('   ours only:', sorted(p for p in pred - gold if not any(p in g or g in p for g in gold))[:25])
