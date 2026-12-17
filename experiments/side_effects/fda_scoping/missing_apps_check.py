"""Marketed NDA/BLA applications with no harmonised openFDA Rx label: their DailyMed SPLs, looked up in openFDA.

Finds DailyMed SPLs by drug name, then looks each set id up in openFDA.

Usage: python -I missing_apps_check.py OUTDIR NAME [NAME...]
"""

import json
import pathlib
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


out = pathlib.Path(sys.argv[1])


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=60) as r:  # noqa: S310 (fixed https URL)
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {'http': e.code}


for name in sys.argv[2:]:
    dm = get(
        'https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?'
        + urllib.parse.urlencode({'drug_name': name, 'pagesize': 100})
    )
    rows = [x for x in dm.get('data', []) if name.lower() in x['title'].lower()]
    rx = [x for x in rows if 'PRESCRIPTION' in x['title'].upper() or True]
    found = []
    for x in rx[:4]:
        of = get(
            'https://api.fda.gov/drug/label.json?'
            + urllib.parse.urlencode({'search': f'set_id:"{x["setid"]}"', 'limit': 1})
        )
        res = of.get('results', [])
        found.append((
            x['setid'][:8],
            x['spl_version'],
            x['published_date'],
            'openFDA:'
            + (
                'harmonised ' + ','.join(res[0]['openfda'].get('product_type', []))
                if res and res[0].get('openfda')
                else 'no block'
                if res
                else 'absent'
            ),
            x['title'][:70],
        ))
        time.sleep(0.3)
    (out / f'{name}.json').write_text(json.dumps(dm))
    say(name, '| DailyMed SPLs with the name in the title:', len(rows))
    for f in found:
        say('   ', f)
    time.sleep(0.3)
