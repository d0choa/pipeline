"""Dedup estimates on complete openFDA groups.

Usage: python -I dedup_groups.py GROUP_DIR
"""

import collections
import difflib
import json
import pathlib
import re
import sys


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


def norm(t):
    return re.sub(r'[^a-z0-9]+', ' ', t.lower()).strip()


def greedy(texts, thr=0.95):
    reps = []  # representative normalised texts
    for t in texts:
        for r in reps:
            sm = difflib.SequenceMatcher(None, r, t)
            if sm.real_quick_ratio() >= thr and sm.quick_ratio() >= thr and sm.ratio() >= thr:
                break
        else:
            reps.append(t)
    return len(reps)


tot = collections.Counter()
rows = []
for f in sorted(pathlib.Path(sys.argv[1]).glob('*.json')):
    g = json.loads(f.read_text())
    labs = [rec for rec in g['labels'] if rec['ptype'] == 'HUMAN PRESCRIPTION DRUG']
    if not labs:
        continue
    with_ar = [rec for rec in labs if rec['ar']]
    n = len(labs)
    n_ar = len(with_ar)
    apps = {rec['appno'] for rec in labs}
    kinds = collections.Counter((rec['appno'] or 'none')[:3].rstrip('0123456789') for rec in labs)
    orig = [rec for rec in labs if rec['orig'] is True]
    exact = len({rec['ar'] for rec in with_ar})
    normd = len({norm(rec['ar']) for rec in with_ar})
    near = greedy(sorted({norm(rec['ar']) for rec in with_ar}, key=len, reverse=True))
    # SIDEKICK-like: group by product RxCUI, greedy within group, union of representative set ids;
    # labels without rxcui dropped
    by_rx = collections.defaultdict(list)
    for rec in labs:
        for rx in rec['rxcui']:
            by_rx[rx].append(rec)
    kept = set()
    for ls in by_rx.values():
        reps = []
        for rec in ls:
            if not rec['ar'] or len(ls) == 1:
                kept.add(rec['set_id'])
                continue
            t = norm(rec['ar'])
            for rt in reps:
                sm = difflib.SequenceMatcher(None, rt, t)
                if sm.real_quick_ratio() >= 0.95 and sm.quick_ratio() >= 0.95 and sm.ratio() >= 0.95:
                    break
            else:
                reps.append(t)
                kept.add(rec['set_id'])
    no_rx = sum(1 for rec in labs if not rec['rxcui'])
    # brand/RLD reference: NDA/BLA original packager with the latest effective date
    refs = sorted(
        [rec for rec in labs if (rec['appno'] or '')[:3] in ('NDA', 'BLA') and rec['orig'] is True and rec['ar']],
        key=lambda rec: rec['eff'],
        reverse=True,
    )
    sims = []
    lag = []
    if refs:
        ref = norm(refs[0]['ar'])
        sims.extend(
            difflib.SequenceMatcher(None, ref, norm(rec['ar'])).ratio()
            for rec in labs
            if (rec['appno'] or '').startswith('ANDA') and rec['orig'] is True and rec['ar']
        )
    name = (labs[0]['brand'] or '?')[:28]
    rows.append((
        g['bucket'],
        name,
        n,
        n_ar,
        len(apps),
        dict(kinds),
        len(orig),
        exact,
        normd,
        near,
        len(kept),
        no_rx,
        len(refs) > 0,
        [round(s, 2) for s in sorted(sims)][:12],
    ))
    tot['labels'] += n
    tot['with_ar'] += n_ar
    tot['apps'] += len(apps)
    tot['orig'] += len(orig)
    tot['exact'] += exact
    tot['norm'] += normd
    tot['near'] += near
    tot['sidekick_kept'] += len(kept)
    tot['no_rxcui'] += no_rx
    tot['groups'] += 1
    tot['groups_with_ndabla_ref'] += len(refs) > 0
    tot['anda_orig_compared'] += len(sims)
    tot['anda_ge95'] += sum(s >= 0.95 for s in sims)
    tot['anda_ge80'] += sum(s >= 0.80 for s in sims)
say(
    'bucket | name | labels | with AR | appl numbers | kinds | original packagers | AR exact distinct | '
    'normalised | near(.95) | SIDEKICK-like kept | no rxcui | has NDA/BLA ref | ANDA-vs-ref ratios'
)
for r in rows:
    say(' | '.join(map(str, r)))
say(dict(tot))
say(
    'reduction: SIDEKICK-like {:.0%}; near-dup distinct AR per ingredient set {:.0%}; '
    'one per appl number {:.0%}; original packagers only {:.0%}'.format(
        1 - tot['sidekick_kept'] / tot['labels'],
        1 - tot['near'] / tot['with_ar'],
        1 - tot['apps'] / tot['labels'],
        1 - tot['orig'] / tot['labels'],
    )
)
