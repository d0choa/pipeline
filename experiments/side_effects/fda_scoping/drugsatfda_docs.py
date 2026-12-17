"""Label documents in Drugs@FDA ApplicationDocs.

Usage: python -I drugsatfda_docs.py ZIP
"""

import collections
import csv
import io
import sys
import zipfile


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


z = zipfile.ZipFile(sys.argv[1])


def read(name):
    return list(csv.DictReader(io.TextIOWrapper(z.open(name), encoding='latin-1'), delimiter='\t'))


types = read('ApplicationsDocsType_Lookup.txt')
say('doc types:', [(t['ApplicationDocsType_Lookup_ID'], t['ApplicationDocsType_Lookup_Description']) for t in types])
docs = read('ApplicationDocs.txt')
say('ApplicationDocs columns', list(docs[0].keys()), 'rows', len(docs))
apps = {a['ApplNo']: a for a in read('Applications.txt')}
subs = read('Submissions.txt')
say('Submissions columns', list(subs[0].keys()))
sub_type = {(s['ApplNo'], s['SubmissionType'], s['SubmissionNo']): s for s in subs}
label_type = [
    t['ApplicationDocsType_Lookup_ID']
    for t in types
    if t['ApplicationDocsType_Lookup_Description'].strip().lower() == 'label'
][0]
labels = [d for d in docs if d['ApplicationDocsTypeID'] == label_type]
say('label docs', len(labels))
by_app = collections.defaultdict(list)
for d in labels:
    by_app[d['ApplNo']].append(d)
kind = collections.Counter(apps[a]['ApplType'] for a in by_app if a in apps)
say('applications with >=1 label doc by type', kind)
n = collections.Counter(min(len(v), 20) for v in by_app.values())
say('label docs per application (capped 20):', sorted(n.items()))
subtypes = collections.Counter(d['SubmissionType'] for d in labels)
say('label docs by submission type', subtypes)
years = collections.Counter((d['ApplicationDocsDate'] or '')[:4] for d in labels)
say('label docs by year', sorted(years.items())[-30:])
# NDA/BLA applications with a marketed product: do they have post-original label docs?
ms = read('MarketingStatus.txt')
rx_apps = {m['ApplNo'] for m in ms if m['MarketingStatusID'] == '1'}  # 1 = Prescription
ndabla_rx = {a for a in rx_apps if apps.get(a, {}).get('ApplType') in ('NDA', 'BLA')}
with_label = {a for a in ndabla_rx if a in by_app}
with_suppl = {a for a in with_label if any(d['SubmissionType'] == 'SUPPL' for d in by_app[a])}
say(
    f'NDA/BLA apps with an Rx product: {len(ndabla_rx)}; with any label doc: {len(with_label)}; '
    f'with a supplement label doc: {len(with_suppl)}'
)
for appl in ('204629', '022406', '125514', '212479', '208400'):
    v = sorted(by_app.get(appl, []), key=lambda d: d['ApplicationDocsDate'])
    say(
        appl,
        apps.get(appl, {}).get('ApplType'),
        apps.get(appl, {}).get('SponsorName'),
        len(v),
        [(d['SubmissionType'], d['SubmissionNo'], d['ApplicationDocsDate'][:10]) for d in v][-6:],
    )
    if v:
        say('   url example', v[-1]['ApplicationDocsURL'])
