"""OTC labels in the partition sample: is every ingredient also in an Rx application, by flag category.

Rx applications come from the openFDA Drugs@FDA records.

Usage: python -I otc_rules.py DRUGSFDA_ZIP LABELS_JSONL
"""

import collections
import json
import sys
import zipfile


def read_lines(path):
    """Yield the lines of a text file."""
    with open(path, encoding='utf-8') as fh:
        yield from fh


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


z = zipfile.ZipFile(sys.argv[1])
apps = json.load(z.open(z.namelist()[0]))['results']
rx_unii = set()
otc_appl_unii = set()
for a in apps:
    u = set((a.get('openfda') or {}).get('unii') or [])
    st = {p.get('marketing_status') for p in a.get('products') or []}
    if st & {'Prescription', 'Discontinued'}:
        rx_unii |= u
    if 'Over-the-counter' in st:
        otc_appl_unii |= u
say('drugsfda applications', len(apps), '| UNIIs in Rx or discontinued applications', len(rx_unii))
labels = [json.loads(rec) for rec in read_lines(sys.argv[2])]
rx_label_unii = {u for r in labels if r['cls'] == 'rx_h' for u in (r['unii'] or [])}
rx_all = rx_unii | rx_label_unii
c = collections.Counter()
cat = collections.Counter()
ar_otc = collections.Counter()
kinds = collections.Counter()
for r in labels:
    if r['cls'] != 'otc_h':
        continue
    u = set(r['unii'] or [])
    if not u:
        c['no UNII'] += 1
        continue
    covered = u <= rx_all
    kind = (r['appno'] or ['none'])[0][:3].rstrip('0123456789') or 'none'
    flags = [f for f in r['flags'] if f in ('homeopathic', 'sunscreen', 'hand_antiseptic', 'cosmetic', 'lozenge')]
    c['all ingredients also Rx' if covered else 'has an OTC-only ingredient'] += 1
    kinds[(kind, covered)] += 1
    for f in flags or ['none of the flags']:
        cat[(f, covered)] += 1
    if r['len'].get('adverse_reactions'):
        ar_otc[('|'.join(sorted(r['substance'] or []))[:45], kind)] += 1
say('harmonised OTC labels in the sample:', dict(c))
say('by application kind (M = monograph):', sorted(kinds.items(), key=lambda kv: -kv[1]))
say('by flag (True = all ingredients also Rx):')
for (f, cov), n in sorted(cat.items()):
    say(f'  {f:20s} {"also Rx" if cov else "OTC-only ingr"}: {n}')
say('OTC labels with an adverse_reactions section:', sum(ar_otc.values()), ar_otc.most_common(15))
