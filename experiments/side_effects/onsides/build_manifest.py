"""Match OnSIDES-ANNOT EU labels to downloaded EMA products by normalised medicine name.

Writes ``onsides-manifest.jsonl`` (one row per matched label: product number, name, ``pdfPath`` relative to the EMA
version folder, and the annotated events) and ``unmatched.json`` (label and reason). The annotations carry no EMA
number, so there is no number fallback.

Usage: python -I build_manifest.py <eu-annot.json> <ema manifest.jsonl> <out_dir> [--exclude-manifest gold.jsonl]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

_PREVIOUSLY = re.compile(r'\s*\((?:previously|formerly)[^)]*\)', re.IGNORECASE)


# Normalised names of the 12 gold labels (first page of each gold PDF): the gold manifest's numbers are synthetic.
GOLD_KEYS = frozenset({
    'exelon',
    'invega',
    'thalidomidecelgene',
    'sustiva',
    'eliquis',
    'rivastigmineactavis',
    'docetaxelmylan',
    'agamree',
    'olanzapineapotex',
    'palbociclibviatris',
    'vaxchora',
    'xerava',
})


def key(name: str) -> str:
    """Lowercase alphanumerics only."""
    return re.sub(r'[^a-z0-9]', '', name.lower())


def match_labels(annotations: list[dict], manifest: list[dict], excluded: set[str]) -> tuple[list[dict], list[dict]]:
    """Matched rows and ``{label, reason}`` for the rest. Reasons: no_name_match, ambiguous, not_downloaded, gold."""
    by_name: dict[str, list[dict]] = {}
    for product in manifest:
        by_name.setdefault(key(product['medicineName']), []).append(product)
    matched, unmatched = [], []
    for entry in annotations:
        label = entry['label_id']
        candidates = by_name.get(key(label)) or by_name.get(key(_PREVIOUSLY.sub('', label))) or []
        if not candidates:
            unmatched.append({'label': label, 'reason': 'no_name_match'})
            continue
        if len({c['emaProductNumber'] for c in candidates}) > 1:
            unmatched.append({'label': label, 'reason': 'ambiguous'})
            continue
        product = next((c for c in candidates if c.get('status') == 'downloaded'), candidates[0])
        names = {key(product['medicineName']), key(label), key(_PREVIOUSLY.sub('', label))}
        names |= {key(m) for m in re.findall(r'\((?:previously|formerly)\s+([^)]*)\)', label, re.IGNORECASE)}
        if product['emaProductNumber'] in excluded or names & GOLD_KEYS:
            unmatched.append({'label': label, 'reason': 'gold'})
        elif product.get('status') != 'downloaded' or not product.get('pdfPath'):
            unmatched.append({'label': label, 'reason': 'not_downloaded'})
        else:
            matched.append({
                'label': label,
                'emaProductNumber': product['emaProductNumber'],
                'medicineName': product['medicineName'],
                'pdfPath': product['pdfPath'],
                'documentUrl': product.get('documentUrl'),
                'documentDate': product.get('documentDate'),
                'adverse_events': entry['adverse_events'],
                'section_text': entry.get('section_text'),
            })
    return matched, unmatched


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('annotations', type=Path)
    parser.add_argument('ema_manifest', type=Path)
    parser.add_argument('out_dir', type=Path)
    parser.add_argument('--exclude-manifest', type=Path, help='gold manifest whose emaProductNumber values are dropped')
    args = parser.parse_args()
    excluded = {r['emaProductNumber'] for r in read_jsonl(args.exclude_manifest)} if args.exclude_manifest else set()
    matched, unmatched = match_labels(
        json.loads(args.annotations.read_text(encoding='utf-8')), read_jsonl(args.ema_manifest), excluded
    )
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / 'onsides-manifest.jsonl').write_text(
        ''.join(json.dumps(r) + '\n' for r in matched), encoding='utf-8'
    )
    (args.out_dir / 'unmatched.json').write_text(json.dumps(unmatched, indent=1), encoding='utf-8')
    reasons: dict[str, int] = {}
    for u in unmatched:
        reasons[u['reason']] = reasons.get(u['reason'], 0) + 1
    if args.exclude_manifest and not excluded & {p['emaProductNumber'] for p in read_jsonl(args.ema_manifest)}:
        print('warning: --exclude-manifest numbers match no EMA product; gold excluded by name only', file=sys.stderr)  # noqa: T201
    print(json.dumps({'matched': len(matched), 'unmatched': reasons}, indent=1))  # noqa: T201


if __name__ == '__main__':
    main()
