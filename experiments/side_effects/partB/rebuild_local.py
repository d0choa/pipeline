"""Rebuild the labelled contexts and the summary of a stored snapshot with the code on the path. No Claude calls.

Both modes label through the step's own :py:func:`labelled_summary` (label defaults, regimen texts, precedence,
summary), so they cannot drift from it.

``--rules-only`` relabels the snapshot's stored contexts and rebuilds the summary; no PDF is read. The stored contexts
keep their carried scopes and footnotes (a Part C snapshot's level columns). It keeps the snapshot's main-regimen and
4.1 reads (its ``products``) and typing pass (the stored contexts' ``regimenType`` and ``regimenPartners`` per
product and winning text, see :py:func:`stored_typing`), so only the rules move rows (preflight F18). A regimen text
no stored context won with stays untyped unless the rules type it. It writes ``contexts.parquet`` (with
``contextId``, the stored context's row number), ``stored_labels.parquet`` (the stored labels by ``contextId``),
``summary.parquet``, ``reads.parquet`` and ``typed.parquet``.

``--products`` reads the named products' PDFs and their stored extractions, retries and split-page extractions as the
step does, regrounds them, resolves their footnotes and carries their scopes (:py:func:`structured_contexts`), types
the regimen texts from the stored typing records and labels them the same way. The Anthropic workspace variable is
unset and no client is given, so a unit or text without a stored record raises ``ComputeAborted`` before any request.
It writes ``contexts.parquet``, ``dropped.parquet`` and ``summary.parquet``.

Usage (from ``pts``):
    uv run --frozen python -I ../experiments/side_effects/partB/rebuild_local.py SNAP OUT --rules-only
    uv run --frozen python -I ../experiments/side_effects/partB/rebuild_local.py SNAP OUT --products NUMBER ...
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Callable
from pathlib import Path

import polars as pl
from otter.config.model import Config
from pts.transformers.clinical_mira.side_effects.extract import WORKSPACE_ID_ENV, extract_units
from pts.transformers.clinical_mira.side_effects.layers import units_frame
from pts.transformers.clinical_mira.side_effects.regimens import type_regimens
from pts.transformers.clinical_mira.side_effects_ema import (
    SIDE_EFFECTS_EMA,
    SideEffectsEmaSettings,
    _pending,
    _product_units,
    _retry_capped,
    _retry_flagged,
    labelled_summary,
    read_manifest,
    structured_contexts,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from partA.postrun_measure import LABELLED, READS
from partA.rebuild_local import SNAPSHOT, STORE_URI

INPUT_URI = 'gs://side_effects_staging/ema/2026-12-10/input/ema'
MAX_PRODUCTS = 20
"""The most products ``--products`` reads."""
PART_B_LABELLED = ['eventKey', 'study', 'variantKey', 'isShadowed']
"""Labels a Part B snapshot's contexts also store; dropped so a stored ``variantKey`` never stands in for a new one."""
PART_C_LABELLED = ['scopedTreatment', 'treatmentFrom', 'sourceFrom', 'footnoteSays', 'sharedRate']
"""Labels a Part C snapshot's contexts also store (the precedence's); dropped so the precedence runs again."""
INDICATION_READS = {
    'indicationCombinationOnly': pl.Boolean,
    'indicationMonotherapyOnly': pl.Boolean,
    'indicationRegimen': pl.String,
}
"""The 4.1 read columns the label defaults use; null in a snapshot from before them."""
TYPED_SCHEMA = {
    'emaProductNumber': pl.String,
    'text': pl.String,
    'regimenType': pl.String,
    'regimenPartners': pl.List(pl.String),
    'regimenTypeError': pl.String,
}


def stored_typing(stored: pl.DataFrame) -> pl.DataFrame:
    """The typing pass of the stored run, as ``type_regimens`` gives it (one row per product and ``text``).

    The first stored ``regimenType`` and ``regimenPartners`` per winning text: ``scopedTreatment`` in a snapshot with
    precedence (its ``regimenType`` may come from a caption, heading or default, not from ``treatmentDescription``),
    else ``treatmentDescription``.
    """
    text = 'scopedTreatment' if 'scopedTreatment' in stored.columns else 'treatmentDescription'
    return (
        stored
        .filter(pl.col(text).is_not_null())
        .select('emaProductNumber', pl.col(text).alias('text'), 'regimenType', 'regimenPartners')
        .unique(['emaProductNumber', 'text'], keep='first', maintain_order=True)
        .with_columns(regimenTypeError=pl.lit(None, dtype=pl.String))
        .cast(TYPED_SCHEMA)
    )


def typed_from(stored: pl.DataFrame) -> Callable[[pl.DataFrame], pl.DataFrame]:
    """A typing pass that answers the step's regimen texts from ``stored`` (:py:func:`stored_typing`).

    A text no stored context won with stays untyped, as a failed request leaves it.
    """
    typing = stored_typing(stored).drop('regimenTypeError')
    return lambda pairs: (
        pairs
        .join(typing, on=['emaProductNumber', 'text'], how='left', maintain_order='left')
        .with_columns(
            regimenTypeError=pl.when(pl.col('regimenType').is_null()).then(pl.lit('not stored')),
        )
        .cast(TYPED_SCHEMA)
    )


def snapshot_regimens(products: pl.DataFrame) -> pl.DataFrame:
    """The snapshot's main-regimen and 4.1 reads, one row per product, as ``merge_indications`` gives them."""
    return products.select(*READS, *(c for c in INDICATION_READS if c in products.columns)).with_columns(
        pl.lit(None, dtype=dtype).alias(c) for c, dtype in INDICATION_READS.items() if c not in products.columns
    )


def relabel(
    contexts: pl.DataFrame,
    products: pl.DataFrame,
    type_texts: Callable[[pl.DataFrame], pl.DataFrame],
) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """The contexts labelled as the step labels them, stored labels dropped, their summary and the typing."""
    return labelled_summary(
        contexts.drop(*LABELLED, *PART_B_LABELLED, *PART_C_LABELLED, strict=False),
        products.select('emaProductNumber', 'inn'),
        snapshot_regimens(products),
        type_texts,
    )


def rules_only(snap: Path, out: Path) -> tuple[pl.DataFrame, pl.DataFrame]:
    stored = pl.read_parquet(snap / 'contexts' / 'data.parquet').with_row_index('contextId')
    products = pl.read_parquet(snap / 'products' / 'data.parquet')
    reads = snapshot_regimens(products)
    labelled, summary, typed = relabel(stored, products, typed_from(stored))
    out.mkdir(parents=True, exist_ok=True)
    labelled.write_parquet(out / 'contexts.parquet')
    stored.select('contextId', *LABELLED).write_parquet(out / 'stored_labels.parquet')
    summary.write_parquet(out / 'summary.parquet')
    reads.write_parquet(out / 'reads.parquet')
    typed.write_parquet(out / 'typed.parquet')
    return labelled, summary


def regrounded(numbers: list[str], out: Path) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """The products' manifest rows, contexts (:py:func:`structured_contexts`) and dropped contexts.

    From their stored extractions.
    """
    os.environ.pop(WORKSPACE_ID_ENV, None)  # a missing record raises ComputeAborted, never a request
    config = Config(step='partB_local', steps=['partB_local'], work_path=out / 'work')
    settings = SideEffectsEmaSettings(store_uri=STORE_URI, snapshot=SNAPSHOT, max_compute=0, workspace_id_env='')
    manifest = read_manifest(f'{INPUT_URI}/manifest.jsonl', config).filter(pl.col('emaProductNumber').is_in(numbers))
    units, errors, _ = _product_units(manifest, f'{INPUT_URI}/pdf', config)
    if errors or manifest.height != len(numbers):
        msg = f'{manifest.height} of {len(numbers)} products in the manifest; unreadable: {errors}'
        raise SystemExit(msg)
    revision = SIDE_EFFECTS_EMA.metadata(
        settings.params(), settings.max_products, settings.extract_effort, settings.extract_prompt
    )['model_revisions'][SIDE_EFFECTS_EMA.model]
    distinct = list({unit.unit_key: unit for unit in units}.values())
    pending = _pending(distinct, settings.runs, settings.store_uri, revision, config)
    if pending:
        msg = f'{pending} unit extractions have no stored record'
        raise SystemExit(msg)
    first_pass = pl.concat([
        extract_units(
            distinct,
            run=run,
            store_uri=settings.store_uri,
            snapshot=settings.snapshot,
            config=config,
            model=SIDE_EFFECTS_EMA.model,
            effort=settings.extract_effort,
            prompt=settings.extract_prompt,
        )
        for run in range(1, settings.runs + 1)
    ])
    extractions, _, _ = _retry_flagged(first_pass, distinct, settings, revision, 0, config, None)
    extractions, _, _ = _retry_capped(extractions, distinct, settings, revision, 0, config, None)
    contexts, dropped, _, _ = structured_contexts(extractions, units_frame(units), manifest, settings.runs)
    return manifest, contexts, dropped


def named_products(snap: Path, out: Path, numbers: list[str]) -> tuple[pl.DataFrame, pl.DataFrame]:
    if len(numbers) > MAX_PRODUCTS:
        msg = f'--products takes at most {MAX_PRODUCTS} products'
        raise SystemExit(msg)
    products = pl.read_parquet(snap / 'products' / 'data.parquet').filter(pl.col('emaProductNumber').is_in(numbers))
    _, contexts, dropped = regrounded(numbers, out)
    config = Config(step='partB_local', steps=['partB_local'], work_path=out / 'work')
    labelled, summary, _ = relabel(
        contexts,
        products,
        lambda pairs: type_regimens(pairs, products, store_uri=STORE_URI, snapshot=SNAPSHOT, config=config),
    )
    out.mkdir(parents=True, exist_ok=True)
    labelled.write_parquet(out / 'contexts.parquet')
    dropped.write_parquet(out / 'dropped.parquet')
    summary.write_parquet(out / 'summary.parquet')
    return labelled, summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('snap', type=Path)
    parser.add_argument('out', type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--rules-only', action='store_true')
    mode.add_argument('--products', nargs='+')
    args = parser.parse_args()
    if args.rules_only:
        labelled, summary = rules_only(args.snap, args.out)
    else:
        labelled, summary = named_products(args.snap, args.out, args.products)
    sys.stdout.write(f'{labelled.height} contexts, {summary.height} summary rows\n')


if __name__ == '__main__':
    main()
