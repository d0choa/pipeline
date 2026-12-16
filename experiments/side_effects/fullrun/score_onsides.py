"""Score a full-run snapshot's ``summary`` rows against the OnSIDES-ANNOT EU annotations.

Two arms, ``full`` (every row) and ``default`` (``attribution = product``; a snapshot without ``attribution`` reads as
all product), each as ``union`` (every row), ``union_reactions`` (``eventRole`` reaction) and ``majority`` (rows the
runs agree on, ``agreement`` of two of three or more). Annotations are cleaned as ``run_onsides`` does, with the
phrase check against our PDF's 4.8 text. Labels whose SmPC set changed since OnSIDES annotated them
(``CHANGED_LABELS``) are scored apart, not pooled.

Usage (from ``pts``): uv run --frozen python -I ../experiments/side_effects/fullrun/score_onsides.py
       SNAP ONSIDES_MANIFEST VOCAB BENCH OUT [--no-text-check]

``--no-text-check`` keeps the annotations whose phrase our PDF text lacks (to see what that rule drops).
``OUT/label_text.json`` caches the PDF texts (parsing them takes minutes).

``BENCH`` is a ``run_onsides`` output directory (its ``manifest.jsonl`` picks the labels, its ``pdf`` the text).
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'onsides'))
sys.path.insert(0, str(HERE.parent / 'parity'))
sys.path.append(str(HERE))
import run_onsides as ro  # noqa: E402
from arms import arm_frames  # noqa: E402
from score_onsides import load_vocabulary  # noqa: E402

CHANGED_LABELS = {
    'iasibon': (
        'OnSIDES annotated April 2026 labels with an infusion SmPC; the current PDF holds only the film-coated '
        'tablets SmPC, so most annotated terms (alopecia, cataract, migraine, arthralgia) cannot occur in it'
    ),
}
"""Label name to why its annotations no longer describe the text we extract."""
ARMS = ('union', 'union_reactions', 'majority')
MAJORITY = 2 / 3 - 1e-9


def as_contexts(summary: pl.DataFrame) -> pl.DataFrame:
    """``summary`` rows shaped as contexts, one per SmPC, for ``run_onsides``' per-product lookups."""
    return summary.select('emaProductNumber', 'adverseEvent', 'eventRole', 'agreement', smpcId='smpcIds').explode(
        'smpcId'
    )


def arm_events(rows: pl.DataFrame) -> dict[str, dict]:
    """Each arm's events by product, with the roles and raw forms of all the rows."""
    contexts = as_contexts(rows)
    return {
        'union': ro.events_by_product(contexts),
        'union_reactions': ro.events_by_product(contexts, reactions_only=True),
        'majority': ro.events_by_product(contexts.filter(pl.col('agreement') >= MAJORITY)),
    }


def median_label(per_label: dict) -> dict[str, dict[str, float]]:
    """Median recall and precision over the labels with annotated events, per measure."""
    result = {}
    for measure in ('string', 'concept'):
        scores = [s[measure] for s in per_label.values() if s is not None]
        result[measure] = {
            'recall': statistics.median(s['found'] / s['annotated'] for s in scores) if scores else 0.0,
            'precision': statistics.median(s['ours_matched'] / s['ours'] if s['ours'] else 0.0 for s in scores)
            if scores
            else 0.0,
        }
    return result


def score(
    summary: pl.DataFrame,
    rows: list[dict],
    vocabulary: dict,
    *,
    no_section: set[str],
    changed: dict[str, str] = CHANGED_LABELS,
) -> dict:
    """Each arm's scores per attribution arm: pooled without the ``changed`` labels, those apart under ``apart``."""
    pooled_rows = [r for r in rows if r['label'] not in changed]
    apart_rows = [r for r in rows if r['label'] in changed]
    result: dict = {'full': {}, 'default': {}, 'apart': {'full': {}, 'default': {}}}
    for name, frame in zip(('full', 'default'), arm_frames(summary), strict=True):
        contexts = as_contexts(frame)
        roles, forms = ro.roles_by_product(contexts), ro.forms_by_product(contexts)
        for arm, ours in arm_events(frame).items():
            scored = ro.score_arm(pooled_rows, ours, roles, vocabulary, no_section, forms)
            scored['median_label'] = median_label(scored['per_label'])
            result[name][arm] = scored
            apart = ro.score_arm(apart_rows, ours, roles, vocabulary, no_section, forms)
            result['apart'][name][arm] = {
                row['label']: {'reason': changed[row['label']], 'score': apart['per_label'].get(row['label'])}
                for row in apart_rows
                if row['label'] in apart['per_label']
            }
    return result


def main() -> None:
    no_text_check = '--no-text-check' in sys.argv
    snap, manifest, vocab, bench, out = map(Path, [a for a in sys.argv[1:] if not a.startswith('--')][:5])
    rows = [json.loads(x) for x in manifest.read_text(encoding='utf-8').splitlines() if x.strip()]
    ours = {json.loads(x)['emaProductNumber'] for x in (bench / 'manifest.jsonl').read_text().splitlines() if x.strip()}
    rows = [r for r in rows if r['emaProductNumber'] in ours]
    cache = out / 'label_text.json'
    if cache.exists():
        texts = json.loads(cache.read_text(encoding='utf-8'))
    else:
        texts = {r['label']: r['label_text'] for r in ro.with_label_text(rows, bench / 'pdf')}
        out.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(texts), encoding='utf-8')
    with_text = [{**r, 'label_text': None if no_text_check else texts[r['label']]} for r in rows]
    cleaned, dropped = ro.clean_rows(with_text)
    products = pl.read_parquet(snap / 'products' / 'data.parquet')
    no_section = set(products.filter(pl.col('status') == 'no_section')['emaProductNumber'])
    summary = pl.read_parquet(snap / 'summary' / 'data.parquet')
    result = score(summary, cleaned, load_vocabulary(vocab), no_section=no_section)
    result['annotations_dropped'] = dict(dropped)
    out.mkdir(parents=True, exist_ok=True)
    (out / ('scores_onsides_nocheck.json' if no_text_check else 'scores_onsides.json')).write_text(
        json.dumps(result, indent=1, default=str), encoding='utf-8'
    )
    sys.stdout.write(f'labels {len(rows)}, summary rows {summary.height}, dropped {dict(dropped)}\n')
    for arm_set in ('full', 'default'):
        for arm, scored in result[arm_set].items():
            line = {
                m: {k: round(v, 3) for k, v in scored['pooled'][m].items() if k != 'labels'} for m in scored['pooled']
            }
            med = {m: {k: round(v, 3) for k, v in scored['median_label'][m].items()} for m in scored['median_label']}
            sys.stdout.write(f'{arm_set:<8}{arm:<16}pooled {json.dumps(line)} median {json.dumps(med)}\n')
    sys.stdout.write(f'apart: {json.dumps(result["apart"]["default"]["union"], default=str)}\n')


if __name__ == '__main__':
    main()
