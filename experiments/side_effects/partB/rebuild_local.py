"""Rebuild the labelled contexts and the summary of a stored snapshot with the Part B rules. No Claude calls.

``--rules-only`` relabels the snapshot's stored contexts and rebuilds the summary; no PDF is read. It keeps Part A's
main-regimen reads (the snapshot's ``products``) and typing pass (the stored contexts' ``regimenType`` and
``regimenPartners`` per product and treatment), so only the Part B rules move rows (preflight F18). It writes
``contexts.parquet`` (with ``contextId``, the stored context's row number), ``stored_labels.parquet`` (Part A's labels
by ``contextId``), ``summary.parquet``, ``reads.parquet`` and ``typed.parquet``.

``--products`` reads the named products' PDFs and their stored extractions, retries and half-page extractions as the
step does, regrounds them with quote widening and labels them the same way. The Anthropic workspace variable is unset
and no client is given, so a unit without a stored record raises ``ComputeAborted`` before any request. It writes
``contexts.parquet``, ``dropped.parquet`` and ``summary.parquet``.

Usage (from ``pts``):
    uv run --frozen python -I ../experiments/side_effects/partB/rebuild_local.py SNAP OUT --rules-only
    uv run --frozen python -I ../experiments/side_effects/partB/rebuild_local.py SNAP OUT --products NUMBER ...
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import polars as pl
from otter.config.model import Config
from pts.transformers.clinical_mira.side_effects.extract import WORKSPACE_ID_ENV, extract_units
from pts.transformers.clinical_mira.side_effects.labels import label_contexts
from pts.transformers.clinical_mira.side_effects.layers import grounded_frames, summary_frame, units_frame
from pts.transformers.clinical_mira.side_effects_ema import (
    SIDE_EFFECTS_EMA,
    SideEffectsEmaSettings,
    _pending,
    _product_units,
    _retry_capped,
    _retry_flagged,
    read_manifest,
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


def stored_typing(stored: pl.DataFrame) -> pl.DataFrame:
    """The typing pass of the stored run, as ``type_regimens`` gives it (one row per product and ``text``).

    The first stored ``regimenType`` and ``regimenPartners`` per treatment.
    """
    return (
        stored
        .filter(pl.col('treatmentDescription').is_not_null())
        .select('emaProductNumber', pl.col('treatmentDescription').alias('text'), 'regimenType', 'regimenPartners')
        .unique(['emaProductNumber', 'text'], keep='first', maintain_order=True)
        .with_columns(regimenTypeError=pl.lit(None, dtype=pl.String))
    )


def relabel(
    contexts: pl.DataFrame, products: pl.DataFrame, reads: pl.DataFrame, typed: pl.DataFrame
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """The contexts labelled by the code on the path, stored labels dropped, and their summary."""
    labelled = label_contexts(
        contexts.drop(*LABELLED, *PART_B_LABELLED, *PART_C_LABELLED, strict=False),
        products.select('emaProductNumber', 'inn'),
        reads,
        typed,
    )
    return labelled, summary_frame(labelled, reads)


def rules_only(snap: Path, out: Path) -> tuple[pl.DataFrame, pl.DataFrame]:
    stored = pl.read_parquet(snap / 'contexts' / 'data.parquet').with_row_index('contextId')
    products = pl.read_parquet(snap / 'products' / 'data.parquet')
    reads = products.select(READS)
    typed = stored_typing(stored)
    labelled, summary = relabel(stored, products, reads, typed)
    out.mkdir(parents=True, exist_ok=True)
    labelled.write_parquet(out / 'contexts.parquet')
    stored.select('contextId', *LABELLED).write_parquet(out / 'stored_labels.parquet')
    summary.write_parquet(out / 'summary.parquet')
    reads.write_parquet(out / 'reads.parquet')
    typed.write_parquet(out / 'typed.parquet')
    return labelled, summary


def regrounded(numbers: list[str], out: Path) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """The products' manifest rows, grounded contexts and dropped contexts, from their stored extractions."""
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
    contexts, dropped, _ = grounded_frames(extractions, units_frame(units), manifest, runs=settings.runs)
    return manifest, contexts, dropped


def named_products(snap: Path, out: Path, numbers: list[str]) -> tuple[pl.DataFrame, pl.DataFrame]:
    if len(numbers) > MAX_PRODUCTS:
        msg = f'--products takes at most {MAX_PRODUCTS} products'
        raise SystemExit(msg)
    stored = pl.read_parquet(snap / 'contexts' / 'data.parquet').filter(pl.col('emaProductNumber').is_in(numbers))
    products = pl.read_parquet(snap / 'products' / 'data.parquet').filter(pl.col('emaProductNumber').is_in(numbers))
    _, contexts, dropped = regrounded(numbers, out)
    labelled, summary = relabel(contexts, products, products.select(READS), stored_typing(stored))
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
