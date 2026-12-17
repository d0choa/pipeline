"""Toxicity concept coverage by section: FDA SPL (BW, 5, 6.1, 6.2, 8) vs EMA SmPC (4.4, 4.6, 4.8).

Usage: python -I mtx_matrix.py SPL_XML [SPL_XML...] --ema EMA_TXT
"""

import pathlib
import re
import sys

from defusedxml.ElementTree import parse


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


NS = '{urn:hl7-org:v3}'
args = sys.argv[1:]
ema_txt = args[args.index('--ema') + 1]
spls = args[: args.index('--ema')]
CONCEPTS = {
    'embryo-fetal toxicity': r'embryo.?f(o)?etal|f(o)?etal (death|toxicity)|teratogen|congenital|miscarriage|abortion',
    'hepatotoxicity': (
        r'hepatotox|liver (fibrosis|cirrhosis|damage|injury|toxicity)|cirrhosis|fibrosis|hepatitis|transaminase'
    ),
    'renal toxicity': r'renal (toxicity|failure|impairment|damage)|nephrotox|kidney (injury|failure)|acute kidney',
    'myelosuppression': r'myelosuppress|bone marrow (suppression|depression|failure)|pancytopenia|agranulocyt|aplastic',
    'pulmonary toxicity': r'pulmonary (toxicity|fibrosis)|pneumonitis|interstitial (lung|pneumonitis)|alveolitis',
    'dermatologic reactions': (
        r'stevens.?johnson|toxic epidermal necrolysis|exfoliative|erythema multiforme|dermatologic'
    ),
    'serious infections': r'opportunistic|pneumocystis|serious infection|sepsis|fatal infection',
    'neurotoxicity': r'leukoencephalopathy|neurotox|encephalopathy|seizure|convulsion',
    'secondary malignancy': r'lymphoma|secondary malignan|malignan',
    'tumour lysis': r'tumou?r lysis',
    'GI toxicity': r'stomatitis|diarrh(o)?ea|gastrointestinal (toxicity|perforation|bleeding)|enteritis|ulcerative',
    'hypersensitivity': r'anaphyla|hypersensitivity',
    'infertility': r'infertility|oligospermia|fertility',
    'medication error (daily vs weekly)': r'medication error|daily instead|daily dosing|weekly',
    'death/fatal': r'\bfatal|\bdeath',
}


def spl_sections(path):
    root = parse(path).getroot()
    out = {}

    def txt(s):
        return ' '.join(''.join(s.itertext()).split())

    for sec in root.iter(NS + 'section'):
        c = sec.find(NS + 'code')
        t = sec.find(NS + 'title')
        code = c.get('code') if c is not None else ''
        title = ' '.join(''.join(t.itertext()).split()) if t is not None else ''
        if code == '34066-1':
            out['BW'] = txt(sec)
        elif code == '43685-7':
            out['5 W&P'] = txt(sec)
        elif title.startswith('6.1'):
            out['6.1 trials'] = txt(sec)
        elif title.startswith('6.2'):
            out['6.2 postmkt'] = txt(sec)
        elif code == '34084-4':
            out['6 lead-in'] = ' '.join(' '.join(''.join(x.itertext()) for x in sec.findall(NS + 'text')).split())
        elif title.startswith(('8.1', '8.3')):
            out['8.1/8.3'] = out.get('8.1/8.3', '') + ' ' + txt(sec)
    return out


def ema_sections(path):
    t = pathlib.Path(path).read_text(encoding='utf-8')
    out = {}
    for key, start, end in [
        ('4.4', r'\n\s*4\.4\s+Special warnings', r'\n\s*4\.5\s+Interaction'),
        ('4.6', r'\n\s*4\.6\s+Fertility', r'\n\s*4\.7\s+Effects'),
        ('4.8', r'\n\s*4\.8\s+Undesirable', r'\n\s*4\.9\s+Overdose'),
    ]:
        s = re.search(start, t)
        e = re.search(end, t[s.end() :])
        out[key] = ' '.join(t[s.start() : s.end() + e.start()].split())
    return out


cols = []
for p in spls:
    secs = spl_sections(p)
    name = p.rsplit('/', 1)[-1].split('.')[0]
    cols.extend(
        (f'{name}:{k}', secs.get(k, '')) for k in ['BW', '5 W&P', '6 lead-in', '6.1 trials', '6.2 postmkt', '8.1/8.3']
    )
for k, v in ema_sections(ema_txt).items():
    cols.append((f'EMA:{k}', v))
say('section sizes:', {k: len(v) for k, v in cols})
say('concept'.ljust(36) + ' | '.join(k.split(':')[1][:7].ljust(7) for k, _ in cols))
say(' ' * 36 + ' | '.join(k.split(':')[0][:7].ljust(7) for k, _ in cols))
for c, rx in CONCEPTS.items():
    say(c[:35].ljust(36) + ' | '.join(('x' if re.search(rx, v, re.IGNORECASE) else '.').ljust(7) for _, v in cols))
