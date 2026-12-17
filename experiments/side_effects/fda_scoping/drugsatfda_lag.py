"""Compare the newest Drugs@FDA label PDF date with the openFDA SPL effective date for NDA/BLA labels.

Usage: python -I drugsatfda_lag.py ZIP LABELS_JSONL
"""

import collections
import csv
import io
import json
import statistics
import sys
import zipfile
from datetime import date


def read_lines(path):
    """Yield the lines of a text file."""
    with open(path, encoding='utf-8') as fh:
        yield from fh


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


z = zipfile.ZipFile(sys.argv[1])


def read(name):
    return list(csv.DictReader(io.TextIOWrapper(z.open(name), encoding='latin-1'), delimiter='\t'))


apps = {a['ApplNo']: a for a in read('Applications.txt')}
docs = [d for d in read('ApplicationDocs.txt') if d['ApplicationDocsTypeID'] == '2']
by_app = collections.defaultdict(list)
for d in docs:
    by_app[d['ApplNo'].lstrip('0')].append(d)
ms = read('MarketingStatus.txt')
rx_apps = {m['ApplNo'].lstrip('0') for m in ms if m['MarketingStatusID'] == '1'}
ndabla_rx = {a for a in rx_apps if apps.get(a.zfill(6), {}).get('ApplType') in ('NDA', 'BLA')}
with_label = {a for a in ndabla_rx if a in by_app}
with_suppl = {a for a in with_label if any(d['SubmissionType'].strip() == 'SUPPL' for d in by_app[a])}
say(
    f'NDA/BLA apps with a marketed Rx product: {len(ndabla_rx)}; with >=1 label PDF: {len(with_label)}; '
    f'with >=1 supplement label PDF: {len(with_suppl)}'
)
lags = []
newer_spl = 0
newer_pdf = 0
same = 0
n = 0
for rec in read_lines(sys.argv[2]):
    r = json.loads(rec)
    if r['cls'] != 'rx_h' or not r['appno'] or r['orig_pack'] is not True:
        continue
    a = r['appno'][0]
    if not a.startswith(('NDA', 'BLA')):
        continue
    num = a[3:].lstrip('0')
    if num not in by_app:
        continue
    newest = max(d['ApplicationDocsDate'][:10] for d in by_app[num])
    eff = r['effective_time']
    spl = f'{eff[:4]}-{eff[4:6]}-{eff[6:8]}'
    d = (date.fromisoformat(spl) - date.fromisoformat(newest)).days
    lags.append(d)
    n += 1
    if d > 31:
        newer_spl += 1
    elif d < -31:
        newer_pdf += 1
    else:
        same += 1
say(f'original-packager NDA/BLA labels in the sample matched to Drugs@FDA label PDFs: {n}')
say(f'  SPL newer than newest PDF by >1 month: {newer_spl}; within a month: {same}; PDF newer by >1 month: {newer_pdf}')
say('  median days SPL minus newest PDF:', statistics.median(lags), ' quartiles', statistics.quantiles(lags, n=4))
