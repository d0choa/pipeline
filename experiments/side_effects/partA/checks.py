"""The design's acceptance rows that need only the nine Part A products, on a rebuilt summary.

``EXPECTED`` is the prototype's output for Keytruda (``regimens/regimen_rules.py``, run on the pre-Part A code
``f34c9401``, whose ``summary_frame`` call it needs): its ``adverseEvent``, ``has_alone`` and ``headline`` columns are
the alone column's headlines.

Usage (from ``pts``): uv run --frozen python -I ../experiments/side_effects/partA/checks.py
       SNAP OUT EXPECTED.parquet
"""

from __future__ import annotations

import argparse
from pathlib import Path

import polars as pl
from pts.transformers.clinical_mira.side_effects.terms import event_key

KEYTRUDA = 'EMEA/H/C/003820'
IBRANCE = 'EMEA/H/C/003853'
THALIDOMIDE = {'EMEA/H/C/000823': 'BMS', 'EMEA/H/C/005715': 'Lipomed'}
KYINSU = 'EMEA/H/C/006279'
NINE = [
    KEYTRUDA,
    IBRANCE,
    'EMEA/H/C/006624',
    *THALIDOMIDE,
    KYINSU,
    'EMEA/H/C/001114',
    'EMEA/H/C/004075',
    'EMEA/H/C/002494',
]
KEYTRUDA_ALONE_ROWS = 106
STUDIED_WITH = 'with melphalan and prednisone'
STUDIED_PARTNERS = ['melphalan', 'prednisone']
DEXAMETHASONE_SCOPE = 'with dexamethasone'
# the 15 events of thalidomide's dexamethasone column (BMS and Lipomed alike): event key and band, from the stored
# contexts whose treatment names dexamethasone and neither melphalan nor prednisone
DEXAMETHASONE_EVENTS = {
    'accident cerebrovascular': 'uncommon',
    'altered mood': 'common',
    'anxiety': 'common',
    'blurred vision': 'common',
    'bronchitis': 'uncommon',
    'diverticular perforation': 'uncommon',
    'dyspepsia': 'common',
    'event ischaemic transient': 'common',
    'fatigue': 'very common',
    'hypotension': 'common',
    'hypotension orthostatic': 'uncommon',
    'nausea': 'common',
    'peritonitis': 'uncommon',
    'syncope': 'common',
    'vertigo': 'common',
}
# Kyinsu's semaglutide-alone events (terms as the summary shows them)
KYINSU_COMPONENT_EVENTS = [
    'Angioedema',
    'Delayed gastric emptying',
    'Increased amylase',
    'Increased lipase',
    'Intestinal obstruction',
]


def show(*args: object) -> None:
    print(*args)  # noqa: T201


def key_of(term: str | None, canonical: str | None) -> str:
    return event_key(canonical or term or '')


def verdict(name: str, ok: bool, detail: str) -> bool:
    show(f'[{"PASS" if ok else "FAIL"}] {name}: {detail}')
    return ok


def keytruda_alone(summary: pl.DataFrame, expected: pl.DataFrame) -> bool:
    """Each alone-column headline against the new product row, joined by the key of the displayed term.

    The prototype keys on the old event key; two of its rows differing only in apostrophe style are one row now.
    """

    def keyed(frame: pl.DataFrame) -> pl.DataFrame:
        return frame.with_columns(
            joinKey=pl.col('adverseEvent').map_elements(event_key, return_dtype=pl.String)
        ).unique('joinKey', keep='first')

    want = keyed(
        expected.filter(pl.col('has_alone') & pl.col('headline').is_not_null()).select(
            'adverseEvent', pl.col('headline').alias('want')
        )
    )
    if want.height != KEYTRUDA_ALONE_ROWS:
        return verdict('Keytruda against the alone column', False, f'expected list has {want.height} rows')
    rows = keyed(
        summary.filter((pl.col('emaProductNumber') == KEYTRUDA) & (pl.col('attribution') == 'product')).select(
            'adverseEvent', 'frequencyCategory'
        )
    )
    joined = want.join(rows.drop('adverseEvent'), on='joinKey', how='left')
    wrong = joined.filter(pl.col('frequencyCategory').ne_missing(pl.col('want')))
    if wrong.height:
        show(wrong)
    return verdict(
        'Keytruda against the alone column', wrong.height == 0, f'{joined.height - wrong.height} of {joined.height}'
    )


def ibrance_labs(summary: pl.DataFrame) -> bool:
    ok = True
    for term in ('white blood cell count decreased', 'neutrophil count decreased', 'platelet count decreased'):
        row = summary.filter(
            (pl.col('emaProductNumber') == IBRANCE)
            & (pl.col('attribution') == 'product')
            & (pl.col('eventKey') == event_key(term))
        )
        band = row['frequencyCategory'].to_list()
        ok &= verdict(f'Ibrance {term}', band == ['very common'], f'{band}')
    return ok


def thalidomide(summary: pl.DataFrame, reads: pl.DataFrame, stored: pl.DataFrame) -> bool:
    ok = True
    for number, name in THALIDOMIDE.items():
        read = reads.filter(pl.col('emaProductNumber') == number)
        studied = read['studiedWith'].to_list()
        partners = read['studiedWithPartners'].to_list()
        ok &= verdict(f'Thalidomide {name} studiedWith', studied == [STUDIED_WITH], f'{studied}')
        ok &= verdict(f'Thalidomide {name} studiedWithPartners', partners == [STUDIED_PARTNERS], f'{partners}')

        every = summary.filter(pl.col('emaProductNumber') == number)
        scoped = every.filter(pl.col('frequencyCategoryRegimen') == DEXAMETHASONE_SCOPE).select(
            'eventKey', 'attribution', 'frequencyCategory'
        )
        have = dict(zip(scoped['eventKey'], scoped['frequencyCategory'], strict=True))
        missing = sorted(set(DEXAMETHASONE_EVENTS) - set(have))
        extra = sorted(set(have) - set(DEXAMETHASONE_EVENTS))
        wrong_band = sorted(k for k, band in DEXAMETHASONE_EVENTS.items() if k in have and have[k] != band)
        ok &= verdict(
            f'Thalidomide {name} dexamethasone events scoped "{DEXAMETHASONE_SCOPE}"',
            not (missing or extra or wrong_band),
            f'{len(DEXAMETHASONE_EVENTS) - len(missing)} of {len(DEXAMETHASONE_EVENTS)}; missing {missing}, '
            f'extra {extra}, wrong band {wrong_band}',
        )

        old = (
            stored
            .filter(pl.col('emaProductNumber') == number)
            .with_columns(
                eventKey=pl.struct('adverseEvent', 'termCanonical').map_elements(
                    lambda r: key_of(r['adverseEvent'], r['termCanonical']), return_dtype=pl.String
                )
            )
            .select('eventKey', 'adverseEvent', pl.col('frequencyCategory').alias('old'))
            .unique('eventKey')
        )
        product = every.filter(pl.col('attribution') == 'product')
        severity_only = {
            key
            for key, entries in zip(product['eventKey'], product['frequencyByPopulation'], strict=True)
            if len(entries) > 0 and all(e['severityScope'] != 'all' for e in entries)
        }
        new = product.select('eventKey', pl.col('frequencyCategory').alias('new'))
        both = old.join(new, on='eventKey', how='left')
        has_row = both['eventKey'].is_in(new['eventKey'].implode())
        both = both.with_columns(
            why=pl
            .when(has_row & pl.col('old').eq_missing(pl.col('new')))
            .then(pl.lit('same'))
            .when(pl.col('eventKey').is_in(list(severity_only)) & pl.col('new').is_null())
            .then(pl.lit('severity-only rates, no headline (D41)'))
            .when(~has_row & pl.col('eventKey').replace_strict(have, default=None).eq_missing(pl.col('old')))
            .then(pl.lit('scoped to the dexamethasone regimen, same band'))
            .when(has_row)
            .then(pl.lit('CHANGED'))
            .otherwise(pl.lit('NO ROW'))
        )
        counts = both.group_by('why').len().sort('why')
        bad = both.filter(pl.col('why').is_in(['CHANGED', 'NO ROW']))
        if bad.height:
            show(bad)
        ok &= verdict(
            f'Thalidomide {name} stored bands accounted for',
            bad.height == 0,
            f'{dict(zip(counts["why"], counts["len"], strict=True))} of {old.height} stored events',
        )
    return ok


def kyinsu(summary: pl.DataFrame) -> bool:
    rows = summary.filter((pl.col('emaProductNumber') == KYINSU) & (pl.col('attribution') == 'component'))
    show(rows.select('adverseEvent', 'frequencyCategory', 'frequencyCategoryRegimen'))
    terms = sorted(rows['adverseEvent'].to_list())
    headlines = rows['frequencyCategory'].drop_nulls().to_list()
    return verdict(
        'Kyinsu component rows',
        terms == sorted(KYINSU_COMPONENT_EVENTS) and not headlines,
        f'{terms}, headlines {headlines}',
    )


def lymphocytes(summary: pl.DataFrame) -> bool:
    rows = summary.filter(
        (pl.col('emaProductNumber') == KEYTRUDA)
        & (pl.col('attribution') == 'product')
        & (pl.col('eventKey') == event_key('lymphocytes decreased'))
    )
    if rows.height != 1:
        return verdict('Keytruda lymphocytes decreased', False, f'{rows.height} rows')
    row = rows.row(0, named=True)
    grade = {
        (e['treatmentDescription'], e['frequencyPercent'], e['regimenType'])
        for e in row['frequencyByPopulation']
        if e['severityScope'] == 'grade 3-4'
    }
    alone = any(p == 9.9 and t == 'alone' for _, p, t in grade)
    chemo = any(p == 31.7 and 'chemotherapy' in (d or '') for d, p, _ in grade)
    ok = row['frequencyCategory'] is None and alone and chemo
    return verdict(
        'Keytruda lymphocytes decreased',
        ok,
        f'headline={row["frequencyCategory"]} alone9.9={alone} chemo31.7={chemo}',
    )


def sjogren(summary: pl.DataFrame) -> bool:
    rows = summary.filter(
        (pl.col('emaProductNumber') == KEYTRUDA) & pl.col('adverseEvent').str.to_lowercase().str.contains('sj.gren')
    )
    show(rows.select('adverseEvent', 'attribution', 'frequencyCategory'))
    return verdict(
        "Keytruda Sjogren's syndrome",
        rows.height == 1 and rows['attribution'].to_list() == ['product'],
        f'{rows.height} rows, attribution {rows["attribution"].to_list()}',
    )


def stored_rows_kept(summary: pl.DataFrame, stored: pl.DataFrame) -> bool:
    old = (
        stored
        .filter(pl.col('emaProductNumber').is_in(NINE))
        .with_columns(
            eventKey=pl.struct('adverseEvent', 'termCanonical').map_elements(
                lambda r: key_of(r['adverseEvent'], r['termCanonical']), return_dtype=pl.String
            )
        )
        .select('emaProductNumber', 'adverseEvent', 'eventKey', pl.col('frequencyCategory').alias('oldBand'))
    )
    new = summary.filter(pl.col('emaProductNumber').is_in(NINE)).select('emaProductNumber', 'eventKey').unique()
    missing = old.join(new, on=['emaProductNumber', 'eventKey'], how='anti')
    if missing.height:
        show(missing)
    return verdict(
        'stored rows map to a new row', missing.height == 0, f'{old.height - missing.height} of {old.height}'
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snap', type=Path, help='the stored full-run snapshot')
    parser.add_argument('out', type=Path, help='the rebuild_local.py output of the nine products')
    parser.add_argument('expected', type=Path, help="the prototype's Keytruda parquet")
    args = parser.parse_args()
    summary = pl.read_parquet(args.out / 'summary.parquet')
    reads = pl.read_parquet(args.out / 'reads.parquet')
    stored = pl.read_parquet(args.snap / 'summary' / 'data.parquet')
    results = [
        keytruda_alone(summary, pl.read_parquet(args.expected)),
        ibrance_labs(summary),
        thalidomide(summary, reads, stored),
        kyinsu(summary),
        lymphocytes(summary),
        sjogren(summary),
        stored_rows_kept(summary, stored),
    ]
    show('ALL PASS' if all(results) else 'SOME FAILED')


if __name__ == '__main__':
    main()
