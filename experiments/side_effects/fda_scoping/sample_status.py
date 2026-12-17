"""Sample labels by class and year, fetch DailyMed status and SPL XML marketing data.

Usage: python -I sample_status.py LABELS_JSONL OUTDIR
"""

import json
import pathlib
import random
import sys
import time
import urllib.error
import urllib.request

from defusedxml.ElementTree import fromstring


def read_lines(path):
    """Yield the lines of a text file."""
    with open(path, encoding='utf-8') as fh:
        yield from fh


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


rows = [json.loads(rec) for rec in read_lines(sys.argv[1])]
out = pathlib.Path(sys.argv[2])
random.seed(20261217)


def pick(cls, lo, hi, n):
    sub = [r for r in rows if r['cls'] == cls and lo <= (r['effective_time'] or '0')[:4] <= hi]
    return random.sample(sub, min(n, len(sub)))


sample = (
    [('rx_like_old', r) for r in pick('rx_like', '0000', '2022', 15)]
    + [('rx_like_recent', r) for r in pick('rx_like', '2025', '2026', 15)]
    + [('rx_h', r) for r in pick('rx_h', '0000', '2026', 8)]
)
NS = {'v3': 'urn:hl7-org:v3'}


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=60) as resp:  # noqa: S310 (fixed https URL)
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, b''


results = []
for tag, r in sample:
    sid = r['set_id']
    st, body = get(f'https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?setid={sid}')
    current = json.loads(body)['data'] if st == 200 else None
    st2, xml = get(f'https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/{sid}.xml')
    info = {
        'tag': tag,
        'set_id': sid,
        'of_version': r['version'],
        'of_eff': r['effective_time'],
        'dm_list_status': st,
        'dm_listed': bool(current),
        'dm_version': current[0].get('spl_version') if current else None,
        'dm_title': (current[0].get('title') or '')[:90] if current else None,
        'xml_status': st2,
    }
    if st2 == 200 and xml:
        (out / f'{sid}.xml').write_bytes(xml)
        root = fromstring(xml)
        code = root.find('v3:code', NS)
        info['doctype'] = code.get('displayName') if code is not None else None
        info['xml_version'] = (
            root.find('v3:versionNumber', NS).get('value') if root.find('v3:versionNumber', NS) is not None else None
        )
        cats = set()
        stats = set()
        highs = set()
        for appr in root.iter('{urn:hl7-org:v3}approval'):
            c = appr.find('v3:code', NS)
            if c is not None:
                cats.add(c.get('displayName'))
        for ma in root.iter('{urn:hl7-org:v3}marketingAct'):
            s = ma.find('v3:statusCode', NS)
            if s is not None:
                stats.add(s.get('code'))
            h = ma.find('v3:effectiveTime/v3:high', NS)
            if h is not None:
                highs.add(h.get('value'))
        info['marketing_category'] = sorted(x for x in cats if x)
        info['marketing_status'] = sorted(stats)
        info['marketing_end'] = sorted(highs)[:3]
    results.append(info)
    say(json.dumps(info), flush=True)
    time.sleep(0.6)
(out / 'status_sample.json').write_text(json.dumps(results, indent=1))
