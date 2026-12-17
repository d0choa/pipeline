"""Measure a ``rebuild_local.py --no-claude`` run over the whole stored full run (ruling R8).

Prints the rows by attribution, the rows whose headline is null only because of the dose gate (compared with the gate
off, by nulling ``dose`` on every context) with 20 examples, the rows whose headline changed against the stored summary
by reason, and what explains the lost headlines. The reasons are read off the new table and the contexts, not traced
through the code; the categories are exclusive, in the order listed.

Usage (from ``pts``): uv run --frozen python -I ../experiments/side_effects/partA/measure_full.py SNAP OUT
       (OUT holds the ``contexts.parquet`` and ``summary.parquet`` of the rebuild)
"""

from __future__ import annotations

import argparse
from pathlib import Path

import polars as pl
from pts.transformers.clinical_mira.side_effects.labels import canonical_event_key, filled_canonical
from pts.transformers.clinical_mira.side_effects.layers import summary_frame
from pts.transformers.clinical_mira.side_effects.terms import event_key

KEYS = ['emaProductNumber', 'eventKey', 'attribution']
EXAMPLES = 20
SEED = 1


def show(*args: object) -> None:
    print(*args)  # noqa: T201


def doses(entries: list[dict]) -> str:
    return '; '.join(sorted({f'{e["dose"]} {e["doseUnit"] or ""}'.strip() for e in entries if e['dose']}))


def gate_only(contexts: pl.DataFrame, summary: pl.DataFrame, products: pl.DataFrame) -> pl.DataFrame:
    """Rows without a headline that have one when no context states a dose."""
    off = summary_frame(contexts.with_columns(dose=pl.lit(None, pl.String)), products)
    joined = summary.select(*KEYS, 'adverseEvent', 'frequencyCategory', 'frequencyByPopulation').join(
        off.select(*KEYS, pl.col('frequencyCategory').alias('ungated')), on=KEYS, how='left'
    )
    return joined.filter(pl.col('frequencyCategory').is_null() & pl.col('ungated').is_not_null())


def changed_headlines(summary: pl.DataFrame, stored: pl.DataFrame, gated: pl.DataFrame) -> pl.DataFrame:
    old = stored.with_columns(
        eventKey=pl.struct('adverseEvent', 'termCanonical').map_elements(
            lambda r: event_key(r['termCanonical'] or r['adverseEvent'] or ''), return_dtype=pl.String
        )
    )
    old_keys = old.group_by('emaProductNumber', 'eventKey').agg(
        pl.col('frequencyCategory').drop_nulls().first().alias('oldBand')
    )
    new_keys = summary.group_by('emaProductNumber', 'eventKey').agg(
        pl.col('attribution').alias('atts'),
        pl.col('frequencyCategory').filter(pl.col('attribution') == 'product').first().alias('newBand'),
        pl.col('frequencyCategoryRegimen').filter(pl.col('attribution') == 'product').first().alias('regimen'),
        (pl.col('attribution') == 'product').any().alias('hasProduct'),
    )
    joined = old_keys.join(new_keys, on=['emaProductNumber', 'eventKey'], how='left')
    show(
        'stored keys without a new row (key reconstruction differs, not necessarily lost):',
        joined['atts'].is_null().sum(),
    )
    gate_keys = gated.select('emaProductNumber', 'eventKey').with_columns(gate=pl.lit(value=True))
    return (
        joined
        .filter(pl.col('atts').is_not_null() & pl.col('oldBand').ne_missing(pl.col('newBand')))
        .join(gate_keys, on=['emaProductNumber', 'eventKey'], how='left')
        .with_columns(
            reason=pl
            .when(~pl.col('hasProduct'))
            .then(pl.lit('no product row'))
            .when(pl.col('gate').fill_null(value=False))
            .then(pl.lit('dose gate'))
            .when(pl.col('regimen').is_not_null())
            .then(pl.lit('scoped to another regimen'))
            .when(pl.col('oldBand').is_not_null() & pl.col('newBand').is_null())
            .then(pl.lit('lost: other'))
            .when(pl.col('oldBand').is_null() & pl.col('newBand').is_not_null())
            .then(pl.lit('gained headline'))
            .otherwise(pl.lit('band moved'))
        )
    )


def explain_lost(contexts: pl.DataFrame, lost: pl.DataFrame) -> None:
    """Why the product row of each lost headline has none: severity-restricted or comparator-only contexts."""
    keyed = contexts.with_columns(
        eventKey=pl.coalesce('termCanonical', 'adverseEvent').map_elements(event_key, return_dtype=pl.String)
    )
    banded = keyed.join(
        lost.select('emaProductNumber', 'eventKey'), on=['emaProductNumber', 'eventKey'], how='semi'
    ).filter(
        (pl.col('attribution') == 'product')
        & (pl.col('frequencyWord').is_not_null() | pl.col('frequencyPercent').is_not_null())
    )
    per_event = banded.group_by('emaProductNumber', 'eventKey').agg(
        (pl.col('severityScope') != 'all').all().alias('severityOnly'),
        pl.col('isComparator').all().alias('comparatorOnly'),
        (pl.col('isSubset') | pl.col('isComparator') | (pl.col('severityScope') != 'all')).all().alias('excluded'),
    )
    show('lost keys', lost.height, '| with banded product contexts', per_event.height)
    show(per_event.select(pl.col('severityOnly').sum(), pl.col('comparatorOnly').sum(), pl.col('excluded').sum()))
    show('not explained by severity, subset or comparator:', per_event.filter(~pl.col('excluded')).height)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snap', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    pl.Config.set_tbl_rows(40)
    pl.Config.set_fmt_str_lengths(60)
    pl.Config.set_tbl_width_chars(200)
    contexts = pl.read_parquet(args.out / 'contexts.parquet')
    if 'isShadowed' not in contexts.columns:  # a rebuild before Part B: nothing shadowed, the event key as labelled
        contexts = contexts.with_columns(
            isShadowed=pl.lit(value=False),
            eventKey=canonical_event_key(filled_canonical()),
            study=pl.lit(None, pl.String),
        )
    summary = pl.read_parquet(args.out / 'summary.parquet')
    stored = pl.read_parquet(args.snap / 'summary' / 'data.parquet')
    products = (
        pl
        .read_parquet(args.snap / 'products' / 'data.parquet')
        .select('emaProductNumber')
        .with_columns(hasDrugAloneData=pl.lit(None, pl.Boolean))
    )

    show('ROWS BY ATTRIBUTION')
    show(summary['attribution'].value_counts().sort('count', descending=True))

    gated = gate_only(contexts, summary, products)
    show('HEADLINE NULL ONLY BECAUSE OF THE DOSE GATE:', gated.height, gated['attribution'].value_counts().to_dicts())
    show(
        gated
        .sample(min(EXAMPLES, gated.height), seed=SEED)
        .with_columns(dose=pl.col('frequencyByPopulation').map_elements(doses, return_dtype=pl.String))
        .select('emaProductNumber', 'adverseEvent', 'attribution', 'dose')
    )

    changed = changed_headlines(summary, stored, gated)
    show('STORED HEADLINE CHANGED:', changed.height)
    show(changed.group_by('reason').len().sort('len', descending=True))
    show(
        changed.group_by(
            pl.col('oldBand').is_null().alias('oldNull'), pl.col('newBand').is_null().alias('newNull')
        ).len()
    )
    explain_lost(contexts, changed.filter(pl.col('reason') == 'lost: other'))


if __name__ == '__main__':
    main()
