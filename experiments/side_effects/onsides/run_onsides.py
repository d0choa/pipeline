"""Stage the matched OnSIDES-ANNOT EU products with ``side_effects_ema`` and score events against the annotations.

Real Message Batches through ``AnthropicGoogleCloud`` as ``clinical-staging-llm`` unless ``--unjudged`` (stored
extractions only, no spend). Downloads the matched PDFs into ``<out>/pdf``, writes a pis-format ``manifest.jsonl``, and
``report.json`` with pooled and per-label recall and precision (string and concept) per arm, the missed annotations
that are our manifestation or grouping events, and the most frequent missed and extra terms.

Usage (from ``pts``): uv run --frozen --extra llm python -I ../experiments/side_effects/onsides/run_onsides.py
       <onsides-manifest.jsonl> <vocab.csv> <out_dir> [--ema-root gs://...] [--prompt P] [--effort E]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import get_args

import polars as pl
from otter.config.model import Config
from pts.transformers.clinical_mira.side_effects.extract import EXTRACT_PROMPT, extract_units
from pts.transformers.clinical_mira.side_effects.layers import contexts_frame, units_frame
from pts.transformers.clinical_mira.side_effects.schemas import ExtractPrompt
from pts.transformers.clinical_mira.side_effects.units import build_units
from pts.transformers.clinical_mira.side_effects_ema import (
    SideEffectsEmaSettings,
    _product_units,
    read_manifest,
    stage_side_effects,
)

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'parity'))
from run_parity import GOLD_SMPC, client, cost, unjudged_tables  # noqa: E402
from score_onsides import (  # noqa: E402
    RULES,
    SHIFTED,
    Forms,
    annotated_events,
    clean_annotations,
    load_vocabulary,
    matches,
    normalise,
    pool,
    score_label,
    terms_ids,
)

EMA_ROOT = 'gs://side_effects_staging/ema/2026-12-10'
TOP = 10


def download(rows: list[dict], ema_root: str, out: Path) -> list[dict]:
    """Copy each product's PDF to ``<out>/pdf`` and write the pis-format manifest; returns its rows."""
    pdf_dir = out / 'pdf'
    pdf_dir.mkdir(parents=True, exist_ok=True)
    manifest = []
    for row in rows:
        name = row['emaProductNumber'].replace('/', '_') + '.pdf'
        target = pdf_dir / name
        if not target.exists():
            subprocess.run(['gcloud', 'storage', 'cp', f'{ema_root}/{row["pdfPath"]}', str(target)], check=True)
        manifest.append({
            'emaProductNumber': row['emaProductNumber'],
            'documentUrl': row['documentUrl'],
            'documentDate': row['documentDate'],
            'pdfPath': name,
            'status': 'downloaded',
        })
    (out / 'manifest.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in manifest), encoding='utf-8')
    return manifest


def events_by_product(contexts: pl.DataFrame, *, reactions_only: bool = False) -> dict[str, set[str]]:
    """Distinct normalised events of each product's first SmPC."""
    first = contexts.filter(pl.col('smpcId').str.ends_with(GOLD_SMPC))
    if reactions_only:
        first = first.filter(pl.col('eventRole') == 'reaction')
    result: dict[str, set[str]] = {}
    for number, event in first.select('emaProductNumber', 'adverseEvent').iter_rows():
        result.setdefault(number, set()).add(normalise(event))
    return result


def forms_by_product(contexts: pl.DataFrame) -> dict[str, Forms]:
    """Each product's first-SmPC normalised events to their raw texts (for the concept lookup)."""
    first = contexts.filter(pl.col('smpcId').str.ends_with(GOLD_SMPC))
    result: dict[str, Forms] = {}
    for number, event in first.select('emaProductNumber', 'adverseEvent').unique().iter_rows():
        result.setdefault(number, {}).setdefault(normalise(event), set()).add(event)
    return result


def roles_by_product(contexts: pl.DataFrame) -> dict[str, dict[str, set[str]]]:
    """Each product's first-SmPC normalised events by ``eventRole`` (a missing role is a reaction)."""
    first = contexts.filter(pl.col('smpcId').str.ends_with(GOLD_SMPC)).with_columns(
        pl.col('eventRole').fill_null('reaction')
    )
    result: dict[str, dict[str, set[str]]] = {}
    for number, role, event in first.select('emaProductNumber', 'eventRole', 'adverseEvent').iter_rows():
        result.setdefault(number, {}).setdefault(role, set()).add(normalise(event))
    return result


def with_label_text(rows: list[dict], pdf_dir: Path) -> list[dict]:
    """The rows with ``label_text``, our PDF's 4.8 text, which ``clean_annotations`` checks phrases against."""
    result = []
    for row in rows:
        pdf = pdf_dir / (row['emaProductNumber'].replace('/', '_') + '.pdf')
        units = build_units(pdf.read_bytes(), row['emaProductNumber']) if pdf.exists() else []
        result.append({
            **row,
            'label_text': ' '.join(' '.join((u.page_text, u.page_text_alt, u.context_text)) for u in units)
            if units
            else None,
        })
    return result


def majority_events(contexts: pl.DataFrame, *, runs: int = 3) -> dict[str, set[str]]:
    """The events at least two of three runs state: ``eventAgreement`` (``agreement`` is per context)."""
    return events_by_product(contexts.filter(pl.col('eventAgreement') >= 2 / runs - 1e-9))


def clean_rows(rows: list[dict]) -> tuple[list[dict], Counter]:
    """The rows with cleaned annotations, and how many annotations each rule dropped (or read shifted) over all rows."""
    cleaned, dropped = [], Counter()
    for row in rows:
        kept, counts = clean_annotations(row['adverse_events'], row.get('section_text'), row.get('label_text'))
        dropped.update(counts)
        cleaned.append({**row, 'adverse_events': kept})
    return cleaned, dropped


def score_arm(
    rows: list[dict],
    ours: dict[str, set[str]],
    roles: dict[str, dict[str, set[str]]],
    vocabulary: dict,
    no_section: frozenset[str] | set[str] = frozenset(),
    forms: dict[str, Forms] | None = None,
) -> dict:
    """Pooled and per-label scores of one arm, and its missed and extra terms.

    ``roles`` maps a product to ``{eventRole: normalised events}`` of the full arm (including manifestations and
    groupings): ``missed_by_our_role`` counts the missed annotations we hold under such a role (the arm leaves them
    out), ``found_only_by_our_role`` the found ones only such events match (a union arm misses none by role). A
    label whose product has no 4.8 (``no_section``, from the products table, not from missing contexts) is listed
    under ``no_4_8`` and left out of every count. ``forms`` holds each product's raw event texts.
    """
    per_label, missed, extra = {}, Counter(), Counter()
    role_missed, role_found = Counter(), Counter()
    no_4_8 = []
    for row in rows:
        if row['emaProductNumber'] in no_section:
            no_4_8.append(row['label'])
            continue
        mine = ours.get(row['emaProductNumber'], set())
        raw = (forms or {}).get(row['emaProductNumber'])
        per_label[row['label']] = score_label(row['adverse_events'], mine, vocabulary, raw)
        events = annotated_events(row['adverse_events'], vocabulary)
        mine_ids = terms_ids(mine, vocabulary, raw)
        by_role = {
            role: (names, terms_ids(names, vocabulary, raw))
            for role, names in roles.get(row['emaProductNumber'], {}).items()
        }
        for event in events:
            hit = matches(event, mine, mine_ids, concept=True)
            others = [r for r, (n, i) in by_role.items() if r != 'reaction' and matches(event, n, i, concept=True)]
            if hit:
                reaction = by_role.get('reaction', (set(), set()))
                if others and not matches(event, *reaction, concept=True):
                    role_found.update(others)  # found only through our manifestation or grouping events
                continue
            missed[event.key] += 1
            role_missed.update(others)  # we hold it under such a role, but this arm leaves it out
        known = set().union(*(e.names for e in events)) if events else set()
        extra.update(mine - known)
    return {
        'no_4_8': no_4_8,
        'pooled': pool(per_label),
        'per_label': per_label,
        'missed_total': sum(missed.values()),
        'missed_by_our_role': dict(role_missed),
        'found_only_by_our_role': dict(role_found),
        'top_missed': missed.most_common(TOP),
        'top_extra': extra.most_common(TOP),
    }


def per_run_contexts(args, config: Config, out: Path, settings) -> list[pl.DataFrame]:
    """Each run's grounded contexts alone, from the stored extractions."""
    manifest = read_manifest(str(out / 'manifest.jsonl'), config)
    units, errors = _product_units(manifest, str(out / 'pdf'), config)
    for number, error in errors.items():  # staging tolerates these: the products table has them as failed
        print(f'skipping {number} (no units): {error}', file=sys.stderr)  # noqa: T201
    distinct = list({u.unit_key: u for u in units}.values())
    frame = units_frame(units)
    return [
        contexts_frame(
            extract_units(
                distinct,
                run=run,
                store_uri=settings.store_uri,
                snapshot=settings.snapshot,
                config=config,
                client=None,
                effort=settings.extract_effort,
                prompt=settings.extract_prompt,
            ),
            frame,
            manifest,
            runs=1,
        )
        for run in range(1, settings.runs + 1)
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('onsides_manifest', type=Path)
    parser.add_argument('vocabulary', type=Path)
    parser.add_argument('out_dir', type=Path)
    parser.add_argument('--ema-root', default=EMA_ROOT)
    parser.add_argument('--store-uri', default='gs://side_effects_staging/store')
    parser.add_argument('--max-compute', type=int, default=700)
    parser.add_argument('--max-judge', type=int, default=0)
    parser.add_argument('--effort', choices=['low', 'medium', 'high'], default='medium', help='Haiku extraction effort')
    parser.add_argument('--prompt', choices=get_args(ExtractPrompt), default=EXTRACT_PROMPT)
    parser.add_argument('--snapshot', default='onsides', help='the staging version')
    parser.add_argument('--unjudged', action='store_true', help='score the stored extractions only (no spend)')
    args = parser.parse_args()

    out = args.out_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(x) for x in args.onsides_manifest.read_text(encoding='utf-8').splitlines() if x.strip()]
    download(rows, args.ema_root, out)
    args.pdf_dir = out / 'pdf'
    vocabulary = load_vocabulary(args.vocabulary)
    config = Config(step='side_effects_ema', steps=['side_effects_ema'], work_path=out / 'work')
    settings = SideEffectsEmaSettings(
        store_uri=args.store_uri,
        snapshot=args.snapshot,
        max_compute=args.max_compute,
        max_judge=args.max_judge,
        extract_effort=args.effort,
        extract_prompt=args.prompt,
    )
    if args.unjudged:
        tables = unjudged_tables(args, config, out, settings)
        stats = {k: v.height for k, v in tables.items()}
    else:
        stats = stage_side_effects(
            {'manifest': str(out / 'manifest.jsonl'), 'pdf_dir': str(args.pdf_dir)},
            str(out / 'side_effects'),
            settings,
            config,
            client=client(),
        )
        snapshot = out / 'side_effects' / stats['tag']
        tables = {t: pl.read_parquet(snapshot / t / 'data.parquet') for t in ('contexts', 'products')}
    print(json.dumps(stats, indent=1), flush=True)  # noqa: T201
    contexts = tables['contexts']
    no_section = set(tables['products'].filter(pl.col('status') == 'no_section')['emaProductNumber'])

    full = events_by_product(contexts)
    roles = roles_by_product(contexts)
    forms = forms_by_product(contexts)
    arms = {
        'union': full,
        'union_reactions': events_by_product(contexts, reactions_only=True),
        'majority': majority_events(contexts, runs=settings.runs),
    }
    report = {'stats': stats, 'cost': cost(config.work_path), 'prompt': args.prompt, 'effort': args.effort, 'arms': {}}
    cleaned, dropped = clean_rows(with_label_text(rows, args.pdf_dir))
    report['annotations'] = {
        'raw': sum(len(r['adverse_events']) for r in rows),
        'clean': sum(len(r['adverse_events']) for r in cleaned),
        'dropped_by_rule': {rule: dropped[rule] for rule in RULES if dropped[rule]},
        'shifted_mention': dropped[SHIFTED],
    }
    print(json.dumps(report['annotations']), flush=True)  # noqa: T201
    per_run = per_run_contexts(args, config, out, settings)
    for kind, label_rows in (('raw', rows), ('clean', cleaned)):
        scored = {
            name: score_arm(label_rows, ours, roles, vocabulary, no_section, forms) for name, ours in arms.items()
        }
        runs = [
            score_arm(label_rows, events_by_product(c), roles, vocabulary, no_section, forms_by_product(c))
            for c in per_run
        ]
        scored['per_run'] = [{'pooled': r['pooled'], 'missed_total': r['missed_total']} for r in runs]
        report['arms'][kind] = scored
    report['labels'] = len(rows)
    print(  # noqa: T201
        json.dumps(
            {a: {k: v['pooled'] for k, v in arms_.items() if k != 'per_run'} for a, arms_ in report['arms'].items()},
            indent=1,
        )
    )
    (out / 'report.json').write_text(json.dumps(report, indent=1, default=str), encoding='utf-8')


if __name__ == '__main__':
    main()
