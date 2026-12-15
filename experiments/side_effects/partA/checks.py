"""The design's acceptance rows that need only the nine Part A products, on a rebuilt summary.

``EXPECTED`` is the prototype's output for Keytruda (``regimens/regimen_rules.py``, run on the pre-Part A code, which it
needs: its ``summary_frame`` call predates the products argument). Its ``adverseEvent``, ``has_alone`` and
``aloneBand`` columns are the alone column's headlines.

Usage (from ``pts``): uv run --frozen python -I ../experiments/side_effects/partA/checks.py
       SNAP OUT EXPECTED.parquet
"""

from __future__ import annotations

import sys
from pathlib import Path

import polars as pl
from pts.transformers.clinical_mira.side_effects.terms import event_key

KEYTRUDA = 'EMEA/H/C/003820'
IBRANCH = 'EMEA/H/C/003853'
THALIDOMIDE = {'EMEA/H/C/000823': 'BMS', 'EMEA/H/C/005715': 'Lipomed'}
KYINSU = 'EMEA/H/C/006279'
NINE = [
    KEYTRUDA,
    IBRANCH,
    'EMEA/H/C/006624',
    *THALIDOMIDE,
    KYINSU,
    'EMEA/H/C/001114',
    'EMEA/H/C/004075',
    'EMEA/H/C/002494',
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
            (pl.col('emaProductNumber') == IBRANCH)
            & (pl.col('attribution') == 'product')
            & (pl.col('eventKey') == event_key(term))
        )
        band = row['frequencyCategory'].to_list()
        ok &= verdict(f'Ibrance {term}', band == ['very common'], f'{band}')
    return ok


def thalidomide(summary: pl.DataFrame, reads: pl.DataFrame, stored: pl.DataFrame) -> bool:
    ok = True
    for number, name in THALIDOMIDE.items():
        every = summary.filter(pl.col('emaProductNumber') == number)
        rows = every.filter(pl.col('attribution') == 'product')
        scoped = every.filter(
            pl.col('frequencyCategoryRegimen').str.contains('dexamethasone', literal=True).fill_null(value=False)
        )
        studied = reads.filter(pl.col('emaProductNumber') == number)['studiedWith'].to_list()
        ok &= verdict(
            f'Thalidomide {name} studiedWith',
            len(studied) == 1 and (studied[0] or '').endswith('with melphalan and prednisone'),
            f'{studied}',
        )
        ok &= verdict(f'Thalidomide {name} dexamethasone-scoped events', scoped.height == 15, f'{scoped.height}')
        old = stored.filter(pl.col('emaProductNumber') == number).with_columns(
            eventKey=pl.struct('adverseEvent', 'termCanonical').map_elements(
                lambda r: key_of(r['adverseEvent'], r['termCanonical']), return_dtype=pl.String
            )
        )
        both = old.select('eventKey', pl.col('frequencyCategory').alias('old')).join(
            rows.select('eventKey', pl.col('frequencyCategory').alias('new'), 'frequencyCategoryRegimen'),
            on='eventKey',
            how='inner',
        )
        unscoped = both.filter(pl.col('frequencyCategoryRegimen').is_null())
        changed = unscoped.filter(pl.col('old').ne_missing(pl.col('new')))
        if changed.height:
            show(changed)
        ok &= verdict(
            f'Thalidomide {name} unscoped bands unchanged',
            changed.height == 0,
            f'{unscoped.height - changed.height} of {unscoped.height}',
        )
    return ok


def kyinsu(summary: pl.DataFrame) -> bool:
    rows = summary.filter((pl.col('emaProductNumber') == KYINSU) & (pl.col('attribution') == 'component'))
    show(rows.select('adverseEvent', 'frequencyCategory', 'frequencyCategoryRegimen'))
    return verdict('Kyinsu component rows', rows.height == 5, f'{rows.height}')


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
        'Keytruda lymphocytes decreased', ok, f'headline={row["frequencyCategory"]} alone9.9={alone} chemo31.7={chemo}'
    )


def sjogren(summary: pl.DataFrame) -> bool:
    rows = summary.filter(
        (pl.col('emaProductNumber') == KEYTRUDA) & pl.col('adverseEvent').str.to_lowercase().str.contains('sj.gren')
    )
    show(rows.select('adverseEvent', 'attribution', 'frequencyCategory'))
    return verdict("Keytruda Sjogren's syndrome", rows.height == 1, f'{rows.height} rows')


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
    snap, out, expected = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    summary = pl.read_parquet(out / 'summary.parquet')
    reads = pl.read_parquet(out / 'reads.parquet')
    stored = pl.read_parquet(snap / 'summary' / 'data.parquet')
    results = [
        keytruda_alone(summary, pl.read_parquet(expected)),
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
