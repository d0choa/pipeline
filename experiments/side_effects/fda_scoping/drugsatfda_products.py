"""Marketed Rx ingredient sets in Drugs@FDA: NDA/BLA vs ANDA-only, with and without route.

Usage: python -I drugsatfda_products.py ZIP
"""

import collections
import csv
import io
import random
import re
import sys
import zipfile


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


z = zipfile.ZipFile(sys.argv[1])


def read(name):
    return list(csv.DictReader(io.TextIOWrapper(z.open(name), encoding='latin-1'), delimiter='\t'))


apps = {a['ApplNo']: a['ApplType'] for a in read('Applications.txt')}
status = {(m['ApplNo'], m['ProductNo']): m['MarketingStatusID'] for m in read('MarketingStatus.txt')}
SALTS = (
    r'\b(hydrochloride|hcl|sodium|potassium|calcium|magnesium|sulfate|sulphate|maleate|mesylate|tartrate|'
    r'bitartrate|citrate|acetate|fumarate|succinate|besylate|bromide|hydrobromide|phosphate|dihydrate|'
    r'monohydrate|trihydrate|hemihydrate|anhydrous|lactate|gluconate|nitrate|tosylate|dipropionate|propionate|'
    r'valerate|furoate|disodium|dimesylate|hyclate|benzoate|pamoate|xinafoate|tromethamine|meglumine|chloride|'
    r'hydrate)\b'
)


def ingr(s, strip):
    parts = [p.strip().lower() for p in re.split(r';|,\s(?=[A-Z])', s) if p.strip()]
    if strip:
        parts = [' '.join(re.sub(SALTS, ' ', p).split()) for p in parts]
    return tuple(sorted(set(parts)))


def route(form):
    return form.split(';')[-1].strip().lower() if ';' in form else form.lower()


for strip in (False, True):
    for with_route in (False, True):
        kinds = collections.defaultdict(lambda: collections.Counter())
        for p in read('Products.txt'):
            st = status.get((p['ApplNo'], p['ProductNo']))
            at = apps.get(p['ApplNo'])
            key = ingr(p['ActiveIngredient'], strip) + ((route(p['Form']),) if with_route else ())
            kinds[key][(at, st)] += 1
        n_rx = 0
        ndabla_rx = 0
        anda_only = 0
        ndabla_disc_anda_rx = 0
        bla_rx = 0
        otc_only = 0
        for c in kinds.values():
            rx = {at for (at, st) in c if st == '1'}
            if not rx:
                if any(st == '2' for (_, st) in c):
                    otc_only += 1
                continue
            n_rx += 1
            if rx & {'NDA', 'BLA'}:
                ndabla_rx += 1
            else:
                anda_only += 1
                if any(at in ('NDA', 'BLA') for (at, st) in c):
                    ndabla_disc_anda_rx += 1
            if 'BLA' in rx:
                bla_rx += 1
        say(
            f'salt-stripped={strip} route={with_route}: marketed Rx keys {n_rx}; '
            f'with a marketed NDA/BLA {ndabla_rx}; ANDA-only {anda_only} '
            f'({anda_only / n_rx:.0%}; of which NDA/BLA exists but discontinued {ndabla_disc_anda_rx}); '
            f'with BLA {bla_rx}; OTC-only keys {otc_only}'
        )
c = collections.Counter(
    apps.get(p['ApplNo'], 'missing') for p in read('Products.txt') if status.get((p['ApplNo'], p['ProductNo'])) == '1'
)
say('marketed Rx products by application type', dict(c))


random.seed(3)
kinds = collections.defaultdict(lambda: collections.Counter())
for p in read('Products.txt'):
    st = status.get((p['ApplNo'], p['ProductNo']))
    at = apps.get(p['ApplNo'])
    kinds[ingr(p['ActiveIngredient'], True)][(at, st)] += 1
ex = [
    k
    for k, c in kinds.items()
    if {at for (at, st) in c if st == '1'} and not ({at for (at, st) in c if st == '1'} & {'NDA', 'BLA'})
]
say('ANDA-only examples:', ['+'.join(k) for k in random.sample(ex, 25)])
