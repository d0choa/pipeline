"""Summarise parsed spike outputs: assertions, sources, treatment contexts, cross-reference lists.

Usage: python -I spike_analyse.py PARSED_DIR
"""

import collections
import json
import pathlib
import re
import sys


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


for f in sorted(pathlib.Path(sys.argv[1]).glob('*.json')):
    ev = json.loads(f.read_text())
    ctx = [c for e in ev for c in e['contexts']]
    a = collections.Counter(e['assertion'] for e in ev)
    role = collections.Counter(e['role'] for e in ev)
    src = collections.Counter(c['source'] for c in ctx)
    td = collections.Counter()
    for c in ctx:
        t = c.get('treatment_description') or ''
        k = (
            'none'
            if not t
            else (
                'comparator:'
                if t.lower().startswith('comparator:')
                else ('placebo (no prefix)' if 'placebo' in t.lower() else 'other text')
            )
        )
        td[k] += 1
    pct = sum(1 for c in ctx if c.get('frequency_percent'))
    sev = sum(1 for c in ctx if c.get('severity'))
    xref = sum(
        1
        for e in ev
        if any(
            re.search(
                r'warnings and precautions|described elsewhere|described in (greater )?detail|elsewhere in the label',
                (c.get('evidence_quote') or ''),
                re.IGNORECASE,
            )
            for c in e['contexts']
        )
    )
    tds = collections.Counter(c.get('treatment_description') for c in ctx if c.get('treatment_description'))
    say(
        f'== {f.stem}: events {len(ev)}, contexts {len(ctx)}, with % {pct}, with severity {sev}, '
        f'from W&P cross-ref list {xref}'
    )
    say('   assertion', dict(a), '| role', dict(role), '| source', dict(src))
    say('   treatment contexts', dict(td), '| top', [(k[:50], v) for k, v in tds.most_common(6)])
