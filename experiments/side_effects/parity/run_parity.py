"""Parity run: stage the 12 gold PDFs with ``side_effects_ema`` and score them with the bake-off's scorers.

Real Message Batches through ``AnthropicGoogleCloud`` as ``clinical-staging-llm``. Writes, under ``<out>``, a
``manifest.jsonl`` in the pis format, the snapshot, the prototype-layout ``predictions/<doc>/predictions.json`` and
``report.json`` (scores, cost, drops, judge verdicts).

Usage (from ``pts``): uv run --frozen --extra llm python -I ../experiments/side_effects/parity/run_parity.py
       <gold_pdf_dir> <gold_csv_dir> <out_dir> <safety2_src_dir> [--store-uri URI]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import google.auth
import polars as pl
from anthropic import AnthropicGoogleCloud
from google.auth import impersonated_credentials
from otter.config.model import Config
from pts.transformers.clinical_mira.moa.claude import read_usage
from pts.transformers.clinical_mira.side_effects_ema import SideEffectsEmaSettings, stage_side_effects

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'bakeoff'))
import split_score
from score import PRICES, load_scorer

SERVICE_ACCOUNT = 'clinical-staging-llm@open-targets-eu-dev.iam.gserviceaccount.com'
PROJECT = 'open-targets-eu-dev'
WORKSPACE = 'wrkspc_01PEuYsbEifFUZBttcpwP49Q'
SECTION = 'undesirable effects'
GOLD_SMPC = '#1'  # SmPC indices count every "1. NAME OF THE MEDICINAL PRODUCT" from 1 (units.py)


def client() -> AnthropicGoogleCloud:
    source, _ = google.auth.default(scopes=['https://www.googleapis.com/auth/cloud-platform'])
    credentials = impersonated_credentials.Credentials(
        source_credentials=source,
        target_principal=SERVICE_ACCOUNT,
        target_scopes=['https://www.googleapis.com/auth/cloud-platform'],
    )
    return AnthropicGoogleCloud(project=PROJECT, workspace_id=WORKSPACE, credentials=credentials)


def write_manifest(pdf_dir: Path, out: Path) -> dict[str, str]:
    """A pis-format manifest of the gold PDFs; returns the gold document id (file stem) per product number."""
    rows, ids = [], {}
    for n, pdf in enumerate(sorted(pdf_dir.glob('*.pdf')), start=1):
        number = f'EMEA/H/C/{900000 + n:06d}'  # synthetic: the gold file names carry no product number
        ids[number] = pdf.stem
        rows.append({
            'emaProductNumber': number,
            'documentUrl': f'https://www.ema.europa.eu/en/documents/product-information/{pdf.name}',
            'documentDate': '2026-01-01',
            'pdfPath': pdf.name,
            'status': 'downloaded',
        })
    (out / 'manifest.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows), encoding='utf-8')
    return ids


def predictions(
    summary: pl.DataFrame, contexts: pl.DataFrame, ids: dict[str, str], out: Path, *, category: str
) -> None:
    """Write ``<out>/<doc>/predictions.json`` from the first SmPC's rows.

    ``category`` ``contexts``: frequency words as the contexts state them (as the bake-off scored); ``summary``: the
    summary's one category per event.
    """
    first_summary = summary.filter(pl.col('smpcIds').list.eval(pl.element().str.ends_with(GOLD_SMPC)).list.any())
    first_contexts = contexts.filter(pl.col('smpcId').str.ends_with(GOLD_SMPC))
    for number, doc in ids.items():
        events = first_summary.filter(pl.col('emaProductNumber') == number)
        grouped: dict[str, list[dict]] = {}
        for row in first_contexts.filter(pl.col('emaProductNumber') == number).iter_rows(named=True):
            grouped.setdefault(row['adverseEvent'], []).append({
                'frequency_percent': None if row['frequencyPercent'] is None else f"{row['frequencyPercent']:g}",
                'frequency_prefix': row['frequencyPrefix'],
                'frequency_word': row['frequencyWord'] if category == 'contexts' else None,
            })
        if category == 'summary':
            for row in events.iter_rows(named=True):
                grouped.setdefault(row['adverseEvent'], []).append({'frequency_word': row['frequencyCategory']})
        section = {
            'predicted_labels': sorted(events['adverseEvent'].to_list()),
            'predicted_label_contexts': [{'adverse_event': e, 'contexts': c} for e, c in grouped.items()],
        }
        target = out / doc
        target.mkdir(parents=True, exist_ok=True)
        (target / 'predictions.json').write_text(
            json.dumps({'predictions': {SECTION: section}}, indent=1, ensure_ascii=False), encoding='utf-8'
        )


def per_document(src: Path, gold_dir: Path, run: Path) -> dict[str, dict[str, list[int]]]:
    exact = load_scorer(src)
    result = {}
    for gold_csv in sorted(gold_dir.glob('*.csv')):
        gold = exact.build_gold_doc(gold_csv, gold_csv.stem)['gold'][SECTION]
        pred = json.loads((run / gold_csv.stem / 'predictions.json').read_text())['predictions'][SECTION]
        g_events = {exact.normalise_label(x) for x in gold['gold_labels']} - {None}
        p_events = {exact.normalise_label(x) for x in pred['predicted_labels']} - {None}
        pg, pn = split_score.pairs(exact, pred['predicted_label_contexts'])
        gg, gn = split_score.pairs(exact, gold['gold_label_contexts'])
        result[gold_csv.stem] = {
            k: [len(p & g), len(p - g), len(g - p)]
            for k, (p, g) in {'events': (p_events, g_events), 'category': (pg, gg), 'percent': (pn, gn)}.items()
        }
    return result


def cost(work: Path) -> dict[str, dict[str, float]]:
    """Tokens and USD per record model from the batch caches in ``work``."""
    totals: dict[str, dict[str, float]] = {}
    for model, key in (('side_effects_extract', 'claude-haiku-5-5'), ('side_effects_judge', 'claude-sonnet-5-5')):
        t = {'input': 0, 'output': 0, 'cache_read': 0, 'cache_write': 0, 'requests': 0}
        for cache in work.glob(f'{model}_cache-*.jsonl'):
            for usage in read_usage(cache).values():
                t['requests'] += 1
                t['input'] += usage['input_tokens']
                t['output'] += usage['output_tokens']
                t['cache_read'] += usage['cache_read_input_tokens']
                t['cache_write'] += usage['cache_creation_input_tokens']
        p_in, p_out = PRICES[key]
        input_cost = t['input'] + t['cache_write'] * 1.25 + t['cache_read'] * 0.1
        t['usd'] = (input_cost * p_in + t['output'] * p_out) / 1e6
        totals[key] = t
    return totals


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('pdf_dir', type=Path)
    parser.add_argument('csv_dir', type=Path)
    parser.add_argument('out_dir', type=Path)
    parser.add_argument('safety2_src', type=Path)
    parser.add_argument('--store-uri', default='gs://side_effects_staging/store')
    parser.add_argument('--max-compute', type=int, default=700)
    parser.add_argument('--max-judge', type=int, default=300)
    parser.add_argument('--snapshot', default='parity', help='the staging version')
    parser.add_argument('--score-only', action='store_true')
    args = parser.parse_args()

    out = args.out_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    ids = write_manifest(args.pdf_dir.resolve(), out)
    config = Config(step='side_effects_ema', steps=['side_effects_ema'], work_path=out / 'work')
    settings = SideEffectsEmaSettings(
        store_uri=args.store_uri, snapshot=args.snapshot, max_compute=args.max_compute, max_judge=args.max_judge
    )
    published = sorted((out / 'side_effects').glob('*/summary/data.parquet'))
    if args.score_only and published:  # the snapshot is write-once: score the one already published
        stats = json.loads((published[-1].parent / 'metadata.json').read_text())['counts']
        stats['tag'] = published[-1].parents[1].name
    else:
        stats = stage_side_effects(
            {'manifest': str(out / 'manifest.jsonl'), 'pdf_dir': str(args.pdf_dir.resolve())},
            str(out / 'side_effects'),
            settings,
            config,
            client=client(),
        )
    print(json.dumps(stats, indent=1), flush=True)  # noqa: T201

    snapshot = out / 'side_effects' / stats['tag']
    summary = pl.read_parquet(snapshot / 'summary' / 'data.parquet')
    contexts = pl.read_parquet(snapshot / 'contexts' / 'data.parquet')
    dropped = pl.read_parquet(snapshot / 'dropped' / 'data.parquet')
    products = pl.read_parquet(snapshot / 'products' / 'data.parquet')
    report = {'stats': stats, 'ids': ids, 'cost': cost(config.work_path), 'scores': {}, 'per_document': {}}
    for category in ('contexts', 'summary'):
        run = out / f'predictions_{category}'
        predictions(summary, contexts, ids, run, category=category)
        split_score.main(args.safety2_src, args.csv_dir, [run])
        report['per_document'][category] = per_document(args.safety2_src, args.csv_dir, run)
    report['dropped_by_reason'] = dict(dropped['dropReason'].value_counts().iter_rows())
    report['judge'] = {
        'reason': dict(summary['judgeReason'].value_counts().iter_rows()),
        'verdict': dict(summary['judgeVerdict'].value_counts().iter_rows()),
        'error': summary['judgeError'].drop_nulls().to_list(),
    }
    report['products'] = {
        'status': dict(products['status'].value_counts().iter_rows()),
        'units': products.select(['emaProductNumber', 'units', 'status']).rows(),
    }
    (out / 'report.json').write_text(json.dumps(report, indent=1, default=str), encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('cost', 'dropped_by_reason', 'judge')}, indent=1, default=str))  # noqa: T201


if __name__ == '__main__':
    main()
