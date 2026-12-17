"""Label classes, flags, effective years and application kinds in the partition sample.

Usage: python -I analyse_classes.py LABELS_JSONL
"""

import collections
import json
import sys


def read_lines(path):
    """Yield the lines of a text file."""
    with open(path, encoding='utf-8') as fh:
        yield from fh


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


rows = [json.loads(rec) for rec in read_lines(sys.argv[1])]
C = collections.Counter
say('labels', len(rows))
byp = collections.defaultdict(C)
for r in rows:
    byp[r['part']][r['cls']] += 1
for p, c in sorted(byp.items()):
    say('part', p, dict(c))
cls = C(r['cls'] for r in rows)
say('classes', dict(cls))


def year(r):
    return (r['effective_time'] or '0000')[:4]


for k in ('rx_h', 'rx_like', 'otc_h', 'otc_like', 'mixed', 'other'):
    sub = [r for r in rows if r['cls'] == k]
    ys = C(year(r) for r in sub)
    recent = sum(v for y, v in ys.items() if y >= '2025')
    say(
        f'\n== {k}: n={len(sub)} effective>=2025: {recent} ({recent / max(1, len(sub)):.0%}); years',
        sorted(ys.items())[-8:],
    )
    fl = C(f for r in sub for f in r['flags'])
    say('   flags', dict(fl.most_common()))
    say(
        '   has AR',
        sum(1 for r in sub if r['len']['adverse_reactions']),
        ' AR table',
        sum(1 for r in sub if r['ar_tables']),
        ' W&C',
        sum(1 for r in sub if r['len']['warnings_and_cautions']),
        ' warnings',
        sum(1 for r in sub if r['len']['warnings']),
        ' precautions',
        sum(1 for r in sub if r['len']['precautions']),
        ' boxed',
        sum(1 for r in sub if r['len']['boxed_warning']),
    )


# application types among harmonised Rx
def apptype(r):
    a = r['appno'] or []
    if not a:
        return 'none'
    kinds = sorted({''.join(ch for ch in x if ch.isalpha()) for x in a})
    return '+'.join(kinds)


say('\nrx_h application kinds', C(apptype(r) for r in rows if r['cls'] == 'rx_h').most_common(10))
say('otc_h application kinds', C(apptype(r) for r in rows if r['cls'] == 'otc_h').most_common(10))
ndabla = [r for r in rows if r['cls'] == 'rx_h' and apptype(r) in ('NDA', 'BLA', 'BLA+NDA')]
say('rx_h NDA/BLA', len(ndabla), 'orig_pack', C(r['orig_pack'] for r in ndabla))
say('rx_h NDA/BLA with AR', sum(1 for r in ndabla if r['len']['adverse_reactions']))
