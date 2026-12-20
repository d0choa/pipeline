"""Headlines lost by Part A, before and after the post-run fix, from the stored snapshots. No Claude calls.

``rebuild`` relabels the new snapshot's contexts with the code on the path: the stored typing pass is kept for the
treatments the rules leave undecided, so a treatment the rules now decide takes the rules' type. The main-regimen
reads come from the snapshot's products. It writes ``contexts``, ``summary`` and ``reads`` parquet files, and the nine
Part A products' ``summary`` and ``reads`` under ``nine/`` for ``checks.py``.

``compare`` prints the product rows with a null headline in the old snapshot, the new one and the rebuild (the
snapshots' rows include the judge's rejected ones), the headlines lost against the old snapshot and why, the rows whose
headline changed, and Capecitabine's Table 6 events.

Usage (from ``pts``):
    uv run --frozen python -I ../experiments/side_effects/partA/postrun_measure.py rebuild NEW_SNAP OUT
    uv run --frozen python -I ../experiments/side_effects/partA/postrun_measure.py compare OLD_SNAP NEW_SNAP OUT
"""

from __future__ import annotations

import argparse
from pathlib import Path

import polars as pl
from pts.transformers.clinical_mira.side_effects import layers
from pts.transformers.clinical_mira.side_effects.labels import label_contexts
from pts.transformers.clinical_mira.side_effects.terms import event_key

LABELLED = [
    'regimenType',
    'regimenPartners',
    'isMainRegimen',
    'severityScope',
    'isSubset',
    'isComparator',
    'populationKey',
    'treatmentKey',
    'attribution',
]
READS = [
    'emaProductNumber',
    'hasDrugAloneData',
    'studiedWith',
    'studiedWithPartners',
    'regimenColumns',
    'regimenReadError',
]
NINE = [
    'EMEA/H/C/003820',
    'EMEA/H/C/003853',
    'EMEA/H/C/006624',
    'EMEA/H/C/000823',
    'EMEA/H/C/005715',
    'EMEA/H/C/006279',
    'EMEA/H/C/001114',
    'EMEA/H/C/004075',
    'EMEA/H/C/002494',
]
NAMED = ['Isentress', 'Capecitabine Accord', 'Ecansya', 'Velcade', 'Bortezomib Fresenius Kabi', 'Taxotere', 'Casgevy']
CAPECITABINE = {'EMEA/H/C/002386': 'Capecitabine Accord', 'EMEA/H/C/002568': 'Capecitabine Medac'}
KEYS = ['emaProductNumber', 'eventKey']


def show(*args: object) -> None:
    print(*args)  # noqa: T201


def rebuild(new_snap: Path, out: Path) -> None:
    stored = pl.read_parquet(new_snap / 'contexts' / 'data.parquet')
    products = pl.read_parquet(new_snap / 'products' / 'data.parquet')
    typed = (
        stored
        .filter(pl.col('treatmentDescription').is_not_null())
        .select('emaProductNumber', 'treatmentDescription', 'regimenType', 'regimenPartners')
        .unique(['emaProductNumber', 'treatmentDescription'], keep='first', maintain_order=True)
        .with_columns(regimenTypeError=pl.lit(None, dtype=pl.String))
    )
    reads = products.select(READS)
    labelled = label_contexts(stored.drop(LABELLED), products.select('emaProductNumber', 'inn'), reads, typed)
    summary = layers.summary_frame(labelled, reads)
    (out / 'nine').mkdir(parents=True, exist_ok=True)
    labelled.write_parquet(out / 'contexts.parquet')
    summary.write_parquet(out / 'summary.parquet')
    reads.write_parquet(out / 'reads.parquet')
    summary.filter(pl.col('emaProductNumber').is_in(NINE)).write_parquet(out / 'nine' / 'summary.parquet')
    reads.filter(pl.col('emaProductNumber').is_in(NINE)).write_parquet(out / 'nine' / 'reads.parquet')
    show(f'{labelled.height} contexts, {summary.height} rows')


def stored_rows(snap: Path) -> pl.DataFrame:
    """A snapshot's summary with the rows the judge rejected, as ``summary_frame`` gave them."""
    parts = [pl.read_parquet(snap / name / 'data.parquet') for name in ('summary', 'rejected')]
    return pl.concat(parts, how='diagonal_relaxed')


def keyed(summary: pl.DataFrame) -> pl.DataFrame:
    """The rows keyed as ``summary_frame`` keys them; a snapshot before Part A has every row the product's."""
    if 'attribution' not in summary.columns:
        summary = summary.with_columns(attribution=pl.lit('product'))
    key = pl.coalesce('termCanonical', 'adverseEvent').map_elements(event_key, return_dtype=pl.String)
    return summary.with_columns(eventKey=key) if 'eventKey' not in summary.columns else summary


def flags(contexts: pl.DataFrame, reads: pl.DataFrame) -> pl.DataFrame:
    """The labelled contexts with ``won``, ``rowAttribution``, ``primary``, ``fallback`` and ``allCombinationTable``."""
    return (
        layers
        ._voted_pages(contexts)
        .join(reads.select('emaProductNumber', 'hasDrugAloneData'), on='emaProductNumber', how='left')
        .with_columns(
            rank=layers._word_rank(),
            belowPercent=pl
            .when(pl.col('frequencyPrefix').is_in(layers._BELOW_PREFIXES))
            .then(pl.col('frequencyPercent') * layers._BELOW)
            .otherwise(pl.col('frequencyPercent')),
        )
        .with_columns(*layers._headline_flags(), allCombinationTable=layers._all_combination_table())
    )


def reasons(lost: pl.DataFrame, flagged: pl.DataFrame) -> pl.DataFrame:
    """Why each lost row of the rebuild has no headline (first matching reason)."""
    own = (pl.col('attribution') == 'product') & pl.col('won')
    eligible = own & (pl.col('severityScope') == 'all') & ~pl.col('isSubset') & ~pl.col('isComparator')
    banded = pl.col('rank').is_not_null() | pl.col('belowPercent').is_not_null()
    blocked = eligible & (
        pl.col('regimenType').is_in(['combination', 'sequence'])
        | ((pl.col('regimenType') == 'unstated') & pl.col('allCombinationTable'))
    )
    per_event = flagged.group_by(KEYS).agg(
        own=own.any(),
        severity=(own & (pl.col('severityScope') != 'all')).any() & ~(own & (pl.col('severityScope') == 'all')).any(),
        comparator=own.any() & (own & ~pl.col('isComparator')).sum().eq(0),
        subset=own.any() & (own & ~pl.col('isSubset')).sum().eq(0),
        eligible=eligible.any(),
        blocked=blocked.any(),
        primary=pl.col('primary').any(),
        primaryBanded=(pl.col('primary') & banded).any(),
        restrictedBand=(own & banded & (pl.col('severityScope') != 'all')).any(),
        restrictedRest=(own & ~blocked & (pl.col('severityScope') == 'all') & ~pl.col('isComparator')).sum().eq(0)
        & (own & (pl.col('severityScope') != 'all')).any(),
        regimens=pl.col('regimenType').filter(eligible).unique().sort(),
    )
    reason = (
        pl
        .when(pl.col('attribution') != 'product')
        .then(pl.format('{} row, no band', 'attribution'))
        .when(~pl.col('own'))
        .then(pl.lit('no own context wins its page'))
        .when(pl.col('severity'))
        .then(pl.lit('severity-only (D41)'))
        .when(pl.col('comparator'))
        .then(pl.lit('comparator-only'))
        .when(pl.col('subset'))
        .then(pl.lit('subset-only'))
        .when(~pl.col('eligible'))
        .then(pl.lit('no eligible own context'))
        .when(~pl.col('primary') & pl.col('blocked') & pl.col('restrictedRest'))
        .then(pl.lit('combination-only, drug-alone rates severity-restricted (D41)'))
        .when(~pl.col('primary') & pl.col('blocked'))
        .then(pl.lit('combination-only'))
        .when(~pl.col('primary'))
        .then(pl.format('not primary: {}', pl.col('regimens').list.join('/')))
        .when(~pl.col('primaryBanded') & pl.col('restrictedBand'))
        .then(pl.lit('all-grade rates bandless, severity-restricted band only (D41)'))
        .when(~pl.col('primaryBanded'))
        .then(pl.lit('no band stated, no fallback band'))
        .when(pl.col('dosedOnly').fill_null(value=False))
        .then(pl.lit('every band at another dose (Onbrez)'))
        .otherwise(pl.lit('unexplained'))
    )
    dosed = layers._dosed_only(flagged.filter(banded))
    return lost.join(per_event, on=KEYS, how='left').join(dosed, on=KEYS, how='left').with_columns(reason=reason)


def null_counts(rows: pl.DataFrame, reads: pl.DataFrame, name: str) -> pl.DataFrame:
    return (
        rows
        .filter(pl.col('attribution') == 'product')
        .join(reads.select('emaProductNumber', 'hasDrugAloneData'), on='emaProductNumber', how='left')
        .group_by('hasDrugAloneData')
        .agg(pl.len().alias(f'{name}_rows'), pl.col('frequencyCategory').is_null().sum().alias(f'{name}_null'))
    )


def compare(old_snap: Path, new_snap: Path, out: Path) -> None:
    pl.Config.set_tbl_rows(40)
    pl.Config.set_tbl_width_chars(220)
    pl.Config.set_fmt_str_lengths(70)
    old = keyed(stored_rows(old_snap))
    new = keyed(stored_rows(new_snap))
    after = keyed(pl.read_parquet(out / 'summary.parquet'))
    reads = pl.read_parquet(out / 'reads.parquet')
    names = pl.read_parquet(new_snap / 'products' / 'data.parquet').select('emaProductNumber', 'medicineName')

    show('== product rows with a null headline, by hasDrugAloneData')
    counts = null_counts(old, reads, 'old')
    for frame, name in ((new, 'new'), (after, 'after')):
        counts = counts.join(
            null_counts(frame, reads, name), on='hasDrugAloneData', how='full', coalesce=True, nulls_equal=True
        )
    show(counts.sort('hasDrugAloneData', nulls_last=True))
    show(counts.select(pl.exclude('hasDrugAloneData').sum()))

    show('== worst products: null product rows, old / new / after')
    per = [
        f
        .filter(pl.col('attribution') == 'product')
        .group_by('emaProductNumber')
        .agg(pl.col('frequencyCategory').is_null().sum().alias(n))
        for f, n in ((old, 'old'), (new, 'new'), (after, 'after'))
    ]
    worst = (
        per[0]
        .join(per[1], on='emaProductNumber', how='full', coalesce=True)
        .join(per[2], on='emaProductNumber', how='full', coalesce=True)
        .fill_null(0)
        .cast({'old': pl.Int64, 'new': pl.Int64, 'after': pl.Int64})
        .join(names, on='emaProductNumber', how='left')
        .with_columns(dNew=pl.col('new') - pl.col('old'), dAfter=pl.col('after') - pl.col('old'))
    )
    show('before the fix (by new - old):')
    show(worst.sort('dNew', descending=True).head(15))
    show('after the fix (by after - old):')
    show(worst.sort('dAfter', descending=True).head(15))
    show('named products:')
    show(worst.filter(pl.col('medicineName').str.contains('|'.join(NAMED))).sort('dNew', descending=True))

    show('== headlines lost against the old snapshot (old row had one, the same event now has none)')
    had = old.filter(pl.col('frequencyCategory').is_not_null()).select(KEYS).unique()
    lost = {}
    for frame, name in ((new, 'new'), (after, 'after')):
        lost[name] = had.join(
            frame.filter(pl.col('frequencyCategory').is_null()).select(*KEYS, 'attribution'), on=KEYS, how='inner'
        )
        show(name, lost[name].height, dict(lost[name]['attribution'].value_counts().iter_rows()))
    flagged = flags(pl.read_parquet(out / 'contexts.parquet'), reads)
    explained = reasons(lost['after'], flagged).join(reads.select('emaProductNumber', 'hasDrugAloneData'), on=KEYS[0])
    show('why, after the fix:')
    show(explained.group_by('reason', 'hasDrugAloneData').len().sort('len', descending=True))
    show(explained.sample(min(15, explained.height), seed=1).select(*KEYS, 'attribution', 'reason'))
    explained.write_parquet(out / 'lost_after.parquet')

    show('== rows whose headline changed against the new snapshot')
    joined = new.select(*KEYS, 'attribution', old_band='frequencyCategory').join(
        after.select(*KEYS, 'adverseEvent', 'frequencyCategory', 'frequencyCategoryRegimen', 'frequencyCategorySource'),
        on=KEYS,
        how='inner',
    )
    changed = joined.filter(pl.col('old_band').ne_missing(pl.col('frequencyCategory')))
    show(changed.height, 'of', joined.height, 'rows')
    show(
        changed
        .group_by('attribution')
        .agg(
            pl.len(),
            gained=pl.col('old_band').is_null().sum(),
            lostNow=pl.col('frequencyCategory').is_null().sum(),
        )
        .sort('len', descending=True)
    )
    show(
        changed.sample(min(10, changed.height), seed=7).select(
            'emaProductNumber',
            'adverseEvent',
            'attribution',
            'old_band',
            pl.col('frequencyCategory').alias('new_band'),
            'frequencyCategoryRegimen',
            'frequencyCategorySource',
        )
    )

    show('== Capecitabine Table 6: no unstated context of a combination block is primary')
    table = pl.col('tableLocation').str.contains(r'(?i)^\s*table\s*6\b')
    for number, name in CAPECITABINE.items():
        label = flagged.filter(pl.col('emaProductNumber') == number)
        leaked = label.filter(pl.col('primary') & (pl.col('regimenType') == 'unstated') & pl.col('allCombinationTable'))
        events = label.filter(table).select('eventKey').unique()
        rows = after.join(events, on='eventKey', how='semi').filter(pl.col('emaProductNumber') == number)
        primary = (
            label
            .filter(pl.col('primary'))
            .group_by('eventKey')
            .agg(primaryFrom=pl.col('tableLocation').str.extract(r'(?i)^\s*(table\s*\d+)').unique().sort())
        )
        show(f'{name}: {events.height} Table 6 events, unstated primary in a combination block: {leaked.height}')
        show(
            rows
            .join(primary, on='eventKey', how='left')
            .select(
                'adverseEvent',
                'attribution',
                'frequencyCategory',
                'frequencyCategoryRegimen',
                'frequencyCategorySource',
                'primaryFrom',
            )
            .sort('adverseEvent')
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    build = sub.add_parser('rebuild')
    build.add_argument('new_snap', type=Path)
    build.add_argument('out', type=Path)
    cmp = sub.add_parser('compare')
    cmp.add_argument('old_snap', type=Path)
    cmp.add_argument('new_snap', type=Path)
    cmp.add_argument('out', type=Path)
    args = parser.parse_args()
    if args.command == 'rebuild':
        rebuild(args.new_snap, args.out)
    else:
        compare(args.old_snap, args.new_snap, args.out)


if __name__ == '__main__':
    main()
