"""Draw the stratified 100-product sample from the EMA manifest.

Usage: ``select_sample.py <release_dir_uri> [--n 100]``. Reads ``input/ema/manifest.jsonl`` and
``input/ema/medicines.json`` under the release directory, writes ``input/ema/sample-100.jsonl``
and prints the per-stratum counts.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from datetime import datetime
from typing import Any

SEED = 20261210
KINDS = ('advanced_therapy', 'biosimilar', 'generic', 'vaccine', 'other')


def _era(date: str | None) -> str:
    """Era of a ``DD/MM/YYYY`` marketing authorisation date; ``undated`` when absent or unparsable."""
    try:
        year = datetime.strptime((date or '').strip(), '%d/%m/%Y').year
    except ValueError:
        return 'undated'
    if year < 2010:
        return '<2010'
    return '2010-2018' if year < 2019 else '>=2019'


def _kind(medicine: dict[str, Any]) -> str:
    """First matching kind, in the order of ``KINDS``."""
    if medicine.get('advanced_therapy') == 'Yes':
        return 'advanced_therapy'
    if medicine.get('biosimilar') == 'Yes':
        return 'biosimilar'
    if medicine.get('generic') == 'Yes':
        return 'generic'
    if (medicine.get('atc_code_human') or '').startswith('J07'):
        return 'vaccine'
    return 'other'


def _allocate(sizes: dict[str, int], n: int) -> dict[str, int]:
    """Proportional allocation, at least 1 per stratum, largest remainders to reach ``n``."""
    total = sum(sizes.values())
    n = min(n, total)
    exact = {s: n * size / total for s, size in sizes.items()}
    alloc = {s: min(max(1, int(e)), sizes[s]) for s, e in exact.items()}
    by_remainder = sorted(sizes, key=lambda s: (exact[s] - int(exact[s]), s), reverse=True)
    while sum(alloc.values()) < n:
        grown = False
        for s in by_remainder:
            if sum(alloc.values()) < n and alloc[s] < sizes[s]:
                alloc[s] += 1
                grown = True
        if not grown:
            break
    # the floor of 1 can overshoot: take back from the largest strata
    while sum(alloc.values()) > n:
        s = max((s for s in alloc if alloc[s] > 1), key=lambda s: alloc[s] - exact[s])
        alloc[s] -= 1
    return alloc


def select_sample(manifest: list[dict], medicines: list[dict], n: int = 100, seed: int = SEED) -> list[dict]:
    """Stratified sample of downloaded products: manifest rows plus ``sampleStratum`` (``era|kind``)."""
    by_number = {m.get('ema_product_number'): m for m in medicines}
    strata: dict[str, list[dict]] = {}
    for row in manifest:
        if row.get('status') != 'downloaded':
            continue
        medicine = by_number.get(row.get('emaProductNumber'), {})
        stratum = f'{_era(medicine.get("marketing_authorisation_date"))}|{_kind(medicine)}'
        strata.setdefault(stratum, []).append(row)
    if not strata:
        return []
    rng = random.Random(seed)
    alloc = _allocate({s: len(rows) for s, rows in strata.items()}, n)
    sample = []
    for stratum in sorted(strata):
        rows = sorted(strata[stratum], key=lambda r: r['emaProductNumber'])
        sample.extend({**row, 'sampleStratum': stratum} for row in rng.sample(rows, alloc[stratum]))
    return sample


def _read_lines(uri: str) -> list[dict]:
    return [json.loads(line) for line in _read(uri).splitlines() if line.strip()]


def _read(uri: str) -> str:
    if uri.startswith('gs://'):
        from google.cloud import storage

        return storage.Client().bucket(uri[5:].split('/', 1)[0]).blob(uri[5:].split('/', 1)[1]).download_as_text()
    with open(uri) as f:
        return f.read()


def _write(uri: str, text: str) -> None:
    if uri.startswith('gs://'):
        from google.cloud import storage

        storage.Client().bucket(uri[5:].split('/', 1)[0]).blob(uri[5:].split('/', 1)[1]).upload_from_string(text)
    else:
        with open(uri, 'w') as f:
            f.write(text)


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release_dir_uri')
    parser.add_argument('--n', type=int, default=100)
    args = parser.parse_args()
    base = f'{args.release_dir_uri.rstrip("/")}/input/ema'
    medicines = json.loads(_read(f'{base}/medicines.json'))
    sample = select_sample(
        _read_lines(f'{base}/manifest.jsonl'), medicines['data'] if isinstance(medicines, dict) else medicines, n=args.n
    )
    _write(f'{base}/sample-100.jsonl', ''.join(json.dumps(r) + '\n' for r in sample))
    for stratum, count in sorted(Counter(r['sampleStratum'] for r in sample).items()):
        print(f'{stratum}\t{count}')  # noqa: T201
    print(f'total\t{len(sample)}')  # noqa: T201


if __name__ == '__main__':
    main()
