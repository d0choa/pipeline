"""Query the openFDA drug label API and print totals or count buckets.

Usage: python -I ofda_api.py OUTDIR < QUERIES_JSON
QUERIES_JSON is a list of [name, search, count]; an empty count asks for the total.
Each answer is saved as OUTDIR/name.json.
"""

import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


out = pathlib.Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
queries = json.loads(sys.stdin.read())
for name, search, count in queries:
    params = {}
    if search:
        params['search'] = search
    if count:
        params['count'] = count
        params['limit'] = '1000'
    else:
        params['limit'] = '1'
    url = 'https://api.fda.gov/drug/label.json?' + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode()[:300]
        say(f'{name}\tHTTP {e.code}\t{body}')
        time.sleep(0.5)
        continue
    (out / f'{name}.json').write_text(json.dumps(data))
    if count:
        res = data['results']
        say(f'{name}\tbuckets={len(res)}\t' + '; '.join(f'{r["term"]}={r["count"]}' for r in res[:15]))
    else:
        say(f'{name}\ttotal={data["meta"]["results"]["total"]}\tlast_updated={data["meta"].get("last_updated")}')
    time.sleep(0.4)
