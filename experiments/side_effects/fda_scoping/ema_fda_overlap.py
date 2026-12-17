"""Share of EMA products whose active substances all appear in FDA names.

FDA names: Drugs@FDA products (any status), the openFDA Drugs@FDA records and the openFDA label sample.

Usage: python -I ema_fda_overlap.py EMA_PRODUCTS_PARQUET DRUGSFDA_ZIP DRUGSFDA_JSON_ZIP LABELS_JSONL
"""

import collections
import csv
import io
import json
import random
import re
import sys
import zipfile

import polars as pl


def read_lines(path):
    """Yield the lines of a text file."""
    with open(path, encoding='utf-8') as fh:
        yield from fh


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


p = pl.read_parquet(sys.argv[1])
SALTS = (
    r'\b(hydrochloride|dihydrochloride|hcl|sodium|disodium|potassium|calcium|magnesium|sulfate|sulphate|'
    r'maleate|mesilate|mesylate|tartrate|bitartrate|citrate|acetate|fumarate|hemifumarate|succinate|besilate|'
    r'besylate|bromide|hydrobromide|phosphate|dihydrate|monohydrate|trihydrate|hemihydrate|sesquihydrate|'
    r'anhydrous|lactate|gluconate|nitrate|tosilate|tosylate|dipropionate|propionate|valerate|furoate|benzoate|'
    r'pamoate|xinafoate|tromethamine|meglumine|chloride|hydrate|mofetil|medoxomil|axetil|etexilate|alfa|beta|'
    r'pegol|vedotin)\b'
)


def norm(s):
    s = s.lower().replace('ph', 'f').replace('ae', 'e').replace('oe', 'e')
    s = re.sub(r'\(.*?\)', ' ', s)
    s = re.sub(SALTS, ' ', s)
    s = re.sub(r'[^a-z0-9 ]+', ' ', s)
    return ' '.join(s.split())


fda = set()
z = zipfile.ZipFile(sys.argv[2])
for r in csv.DictReader(io.TextIOWrapper(z.open('Products.txt'), encoding='latin-1'), delimiter='\t'):
    for part in re.split(r';', r['ActiveIngredient']):
        fda.add(norm(part))
z2 = zipfile.ZipFile(sys.argv[3])
for a in json.load(z2.open(z2.namelist()[0]))['results']:
    of = a.get('openfda') or {}
    for k in ('generic_name', 'substance_name'):
        for v in of.get(k) or []:
            for part in re.split(r',| and ', v):
                fda.add(norm(part))
    for pr in a.get('products') or []:
        for ai in pr.get('active_ingredients') or []:
            fda.add(norm(ai.get('name', '')))
for rec in read_lines(sys.argv[4]):
    r = json.loads(rec)
    for v in (r.get('substance') or []) + (r.get('generic') or []):
        fda.add(norm(v))
fda.discard('')
fda_words = {w for s in fda for w in s.split() if len(w) > 4}
col = 'inn' if 'inn' in p.columns else 'activeSubstance'
rows = p.select(['emaProductNumber', 'medicineName', col]).to_dicts()
stat = collections.Counter()
miss = []
for r in rows:
    subs = [norm(x) for x in re.split(r'[,/;]| and |\+', r[col] or '') if norm(x)]
    if not subs:
        stat['no substance'] += 1
        continue
    exact = all(s in fda for s in subs)
    loose = all(s in fda or all(w in fda_words for w in s.split() if len(w) > 4) for s in subs)
    stat['all substances matched (exact name)'] += exact
    stat['all matched (exact or every long word known)'] += loose
    stat['products'] += 1
    if not loose:
        miss.append((r['medicineName'], r[col]))
say(dict(stat))
say(
    'share exact {:.0%}, loose {:.0%}'.format(
        stat['all substances matched (exact name)'] / stat['products'],
        stat['all matched (exact or every long word known)'] / stat['products'],
    )
)
random.seed(1)
say('unmatched sample:', random.sample(miss, min(30, len(miss))))
CBER = re.compile(
    r'cog\b|cog (alfa|beta|pegol)|meran\b|vaccin|virus|antigen|toxoid|factor|globulin|plasma|albumin|thrombin|'
    r'fibrinogen|autologous|allogeneic|cells|vec\b|gene|parvovec|transduced|t cell|car-t|cel\b|haemophilus|'
    r'pneumococcal|meningococcal|influenza|rabies|hepatitis|papillomavirus|rotavirus|zoster|varicella|measles|'
    r'covid|sars|dengue|chikungunya|ebola|cholera|typhoid|encephalitis|pertussis|diphtheria|tetanus|'
    r'poliomyelitis|smallpox|mpox|rsv|respiratory syncytial',
    re.IGNORECASE,
)
cber = [m for m in miss if CBER.search(f'{m[0]} {m[1]}')]
say('unmatched (loose):', len(miss), '; CBER-like by name:', len(cber), f'({len(cber) / len(miss):.0%})')
say('not CBER-like:', sorted(m[0] for m in miss if m not in cber)[:80])
