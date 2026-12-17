"""Marketed Rx NDA/BLA applications (Drugs@FDA) with and without a harmonised Rx label in openFDA.

Usage: python -I apps_harmonised.py DRUGSATFDA_ZIP APPCOUNT_DIR
"""

import collections
import csv
import io
import json
import pathlib
import sys
import zipfile


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


z = zipfile.ZipFile(sys.argv[1])


def read(name):
    return list(csv.DictReader(io.TextIOWrapper(z.open(name), encoding='latin-1'), delimiter='\t'))


apps = {a['ApplNo'].strip(): a['ApplType'].strip() for a in read('Applications.txt')}
names = collections.defaultdict(set)
for p in read('Products.txt'):
    names[p['ApplNo'].strip()].add(p['DrugName'].strip())
marketed = {m['ApplNo'].strip() for m in read('MarketingStatus.txt') if m['MarketingStatusID'].strip() == '1'}
target = {a for a in marketed if apps.get(a) in ('NDA', 'BLA')}
seen = set()
for f in pathlib.Path(sys.argv[2]).glob('*.json'):
    if f.stem == 'NDA0':
        continue  # capped at 1,000; the finer queries cover it
    for r in json.loads(f.read_text())['results']:
        seen.add(r['term'][3:].lstrip('0') or '0')
by_type = collections.Counter(apps[a] for a in target)
missing = sorted(a for a in target if a.lstrip('0') not in seen)
say('marketed Rx NDA/BLA applications:', len(target), dict(by_type))
say(
    'with a harmonised Rx label in openFDA:',
    len(target) - len(missing),
    '; without:',
    len(missing),
    dict(collections.Counter(apps[a] for a in missing)),
)
for a in missing[:40]:
    say(' ', apps[a], a, sorted(names[a])[:2])
