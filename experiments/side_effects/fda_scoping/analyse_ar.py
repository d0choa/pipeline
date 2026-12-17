"""AR section and AR table features for Rx labels in the partition sample.

Usage: python -I analyse_ar.py AR_TEXTS_JSONL LABELS_JSONL
"""

import collections
import html
import json
import re
import statistics
import sys


def read_lines(path):
    """Yield the lines of a text file."""
    with open(path, encoding='utf-8') as fh:
        yield from fh


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


meta = {json.loads(rec)['set_id']: json.loads(rec) for rec in read_lines(sys.argv[2])}


def cells(t, tag):
    return [
        ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', c)).split())
        for c in re.findall(rf'<{tag}\b[^>]*>(.*?)</{tag}>', t, flags=re.DOTALL)
    ]


def header(t):
    th = cells(t, 'th')
    if th:
        return th
    first = re.search(r'<tr\b.*?</tr>', t, flags=re.DOTALL)
    return cells(first.group(0), 'td') if first else []


PLACEBO = re.compile(r'placebo|vehicle|sham', re.IGNORECASE)
COMBO = re.compile(r'\+|\bplus\b|in combination|combined with|\bwith\b|/(?!kg|m2|day|d\b|L\b|dL)', re.IGNORECASE)
DOSE = re.compile(r'\d\s*(mg|mcg|µg|mg/kg|units|iu)\b', re.IGNORECASE)
SEV = re.compile(r'grade\s*(3|≥\s*3|>=\s*3|3\s*[-\u2013]\s*4|3/4|iii)|severe|serious', re.IGNORECASE)
ALLG = re.compile(r'all grades|any grade', re.IGNORECASE)
GENERIC = re.compile(
    r'^(adverse|reaction|event|system|organ|preferred|term|body|n\b|%|incidence|grade|all|total|any|number|patients|percent|placebo|vehicle|sham|\(|\d)',
    re.IGNORECASE,
)
CIOMS = re.compile(
    r'very common|\buncommon\b|very rare|frequency not known|not known \(cannot|≥\s*1/10\b|1/1,?000|1/100\b',
    re.IGNORECASE,
)
ELSEWHERE = re.compile(
    r'(described|discussed)\s+(in\s+(greater|more)\s+detail\s+)?'
    r'(elsewhere|in other sections|in the warnings|below and elsewhere)',
    re.IGNORECASE,
)


def grp(m):
    a = (m.get('appno') or [''])[0]
    if m['cls'] == 'rx_h' and a[:3] in ('NDA', 'BLA') and m.get('orig_pack') is True:
        return 'core: Rx NDA/BLA original packager'
    if m['cls'] == 'rx_h' and a.startswith('ANDA') and m.get('orig_pack') is True:
        return 'Rx ANDA original packager'
    if m['cls'] == 'rx_h':
        return 'Rx other (repackager, none, BN)'
    if m['cls'] == 'rx_like':
        return 'Rx-like, no openfda block'
    return None


S = collections.defaultdict(collections.Counter)
L = collections.defaultdict(list)
for rec in read_lines(sys.argv[1]):
    r = json.loads(rec)
    m = meta.get(r['set_id'])
    if not m:
        continue
    g = grp(m)
    if not g:
        continue
    s = S[g]
    ar = r['ar']
    tabs = r['tables']
    s['labels'] += 1
    s['with_ar'] += bool(ar)
    if not ar:
        continue
    L[g].append(len(ar))
    s['plr(W&C present)'] += bool(r['wac'])
    s['old(warnings+precautions, no W&C)'] += bool(r['warnings'] and r['precautions'] and not r['wac'])
    s['boxed'] += bool(r['boxed'])
    s['has 6.1 heading'] += bool(re.search(r'\b6\.1\b', ar))
    s['has 6.2 heading'] += bool(re.search(r'\b6\.2\b', ar))
    s['postmarketing text'] += bool(re.search(r'post-?marketing|postapproval|post-approval', ar, re.IGNORECASE))
    s['described-elsewhere list'] += bool(ELSEWHERE.search(ar[:1500]))
    s['CIOMS band words'] += bool(CIOMS.search(ar))
    s['percent sign'] += '%' in ar
    s['placebo in text'] += bool(PLACEBO.search(ar))
    s['"in combination" in text'] += bool(re.search(r'in combination with', ar, re.IGNORECASE))
    s['fatal/death in text'] += bool(re.search(r'\bfatal|\bdeaths?\b', ar, re.IGNORECASE))
    s['with tables'] += bool(tabs)
    s['tables'] += len(tabs)
    brandish = [w.lower() for w in (m.get('brand') or []) + (m.get('generic') or [])]
    lab_flags = collections.Counter()
    for t in tabs:
        h = header(t)
        htxt = ' | '.join(h)
        s['t: caption'] += '<caption' in t
        s['t: thead'] += '<thead' in t
        s['t: footnote'] += '<footnote' in t or '<tfoot' in t
        s['t: colspan/rowspan'] += bool(re.search(r'(colspan|rowspan)="[2-9]', t))
        pl = bool(PLACEBO.search(htxt))
        co = bool(any(COMBO.search(c) and not PLACEBO.search(c) for c in h[1:]))
        do = bool(DOSE.search(htxt))
        sv = bool(SEV.search(htxt))
        ag = bool(ALLG.search(htxt))
        other = [
            c
            for c in h[1:]
            if c and not GENERIC.search(c) and not any(b.split()[0] in c.lower() for b in brandish if b)
        ]
        s['t: placebo column'] += pl
        s['t: combination-like column'] += co
        s['t: dose columns'] += do
        s['t: severity column'] += sv
        s['t: all-grades column'] += ag
        s['t: other-arm-like column'] += bool(other)
        n_num_cols = max((len(cells(row, 'td')) for row in re.findall(r'<tr\b.*?</tr>', t, flags=re.DOTALL)), default=0)
        s['t: >=3 data columns'] += n_num_cols >= 4
        lab_flags.update({'placebo': pl, 'combo': co, 'dose': do, 'sev': sv, 'other': bool(other)})
        if '<caption' in t:
            cap = ' '.join(cells(t, 'caption'))
            s['t: caption names population/indication'] += bool(
                re.search(r'patients with|in (adult|pediatric)|trial|study|studies', cap, re.IGNORECASE)
            )
            s['t: caption says combination'] += bool(
                re.search(r'in combination|combined with|\bplus\b|\+', cap, re.IGNORECASE)
            )
    for k, v in lab_flags.items():
        s[f'label: any table with {k}'] += v > 0
order = [
    'core: Rx NDA/BLA original packager',
    'Rx ANDA original packager',
    'Rx other (repackager, none, BN)',
    'Rx-like, no openfda block',
]
keys = sorted({k for g in order for k in S[g]}, key=lambda k: (k.startswith('t:'), k.startswith('label:'), k))
say('metric'.ljust(42) + ''.join(g[:24].rjust(26) for g in order))
for k in keys:
    row = k.ljust(42)
    for g in order:
        s = S[g]
        base = s['tables'] if k.startswith('t:') else (s['with_ar'] if k not in ('labels', 'with_ar') else 1)
        row += (f'{s[k]} ({s[k] / base:.0%})' if base > 1 else str(s[k])).rjust(26)
    say(row)
for g in order:
    v = L[g]
    q = statistics.quantiles(v, n=10)
    say(g, 'AR chars median', int(statistics.median(v)), 'p90', int(q[-1]), 'max', max(v), 'sum', sum(v))
