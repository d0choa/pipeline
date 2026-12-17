"""Fetch the DailyMed archived SPL version of TAC labels closest before a cut-off and compare its AR text with TAC's.

Usage: python -I tac_archive_match.py TAC_XML_DIR TSV OUTDIR CUTOFF(YYYY-MM-DD) N
"""

import io
import json
import pathlib
import random
import re
import sys
import time
import urllib.request
import zipfile
from datetime import datetime

from defusedxml.ElementTree import fromstring, parse


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


tac_dir, tsv, out, cutoff, n = (
    pathlib.Path(sys.argv[1]),
    sys.argv[2],
    pathlib.Path(sys.argv[3]),
    sys.argv[4],
    int(sys.argv[5]),
)
sids = dict(rec.split('\t')[::-1] for rec in pathlib.Path(tsv).read_text().splitlines())  # drug name -> set id
random.seed(5)
names = random.sample(sorted(sids), n)


def get(url):
    with urllib.request.urlopen(url, timeout=90) as r:  # noqa: S310 (fixed https URL)
        return r.read()


def words(t):
    return set(re.findall(r'[a-z]{3,}', t.lower()))


def ar_text(xml):
    root = fromstring(xml)
    ns = '{urn:hl7-org:v3}'
    for sec in root.iter(ns + 'section'):
        c = sec.find(ns + 'code')
        if c is not None and c.get('code') == '34084-4':
            return ' '.join(''.join(sec.itertext()).split())
    return ''


res = []
for name in names:
    sid = sids[name]
    tac_file = next((f for f in tac_dir.rglob('*.xml') if f.stem.lower() == name.lower()), None)
    if tac_file is None:
        say('no TAC file for', name)
        continue
    root = parse(tac_file).getroot()
    tac_ar = ' '.join(s.text or '' for s in root.iter('Section') if s.get('name') == 'adverse reactions')
    versions = []
    for page in range(1, 12):
        h = get(
            f'https://dailymed.nlm.nih.gov/dailymed/archives/index.cfm?query={sid}&searchdb=all&page={page}'
        ).decode('utf-8', 'replace')
        found = []
        for m in re.finditer(r'archiveid=(\d+)', h):
            seg = ' '.join(re.sub(r'<[^>]+>', ' ', h[m.start() : m.start() + 1500]).split())
            v = re.search(r'Version: (\d+) Date Posted (\w+ \d+, \d{4})', seg)
            if v:
                found.append((m.group(1), v.group(1), v.group(2)))
        found = list(dict.fromkeys(found))
        if not found:
            break
        versions += [(a, int(v), datetime.strptime(d, '%b %d, %Y').date().isoformat()) for a, v, d in found]
        if min(x[2] for x in versions) < cutoff:
            break
        time.sleep(0.3)
    before = [v for v in versions if v[2] <= cutoff]
    pick = max(before, key=lambda v: v[2]) if before else None
    row = {'drug': name, 'set_id': sid, 'n_archived_seen': len(versions), 'picked': pick}
    if pick:
        z = zipfile.ZipFile(
            io.BytesIO(get(f'https://dailymed.nlm.nih.gov/dailymed/getArchivalFile.cfm?archive_id={pick[0]}'))
        )
        xml = z.read([x for x in z.namelist() if x.endswith('.xml')][0])
        (out / f'{name}_v{pick[1]}.xml').write_bytes(xml)
        spl_ar = ar_text(xml)
        a, b = words(tac_ar), words(spl_ar)
        row.update({
            'tac_chars': len(tac_ar),
            'spl_chars': len(spl_ar),
            'word_jaccard': round(len(a & b) / max(1, len(a | b)), 3),
            'tac_words_missing_in_spl': len(a - b),
            'spl_tables': xml.count(b'<table'),
        })
    res.append(row)
    say(json.dumps(row), flush=True)
    time.sleep(0.3)
(out / 'match.json').write_text(json.dumps(res, indent=1))
