"""Write one reading packet per label for readers who check the rebuilt rows against the PDF.

Each packet holds the label's summary rows (attribution, headline, regimen, scope, entries) and the 4.8 page texts
its units hold.

Usage (from ``pts``): uv run --frozen python -I ../experiments/side_effects/partA/reader_packets.py
       SNAP PDF_DIR OUT NUMBER=NAME ...

``PDF_DIR`` holds ``EMEA_H_C_<number>.pdf``. The rows are the snapshot's summary and its judge-rejected rows (marked).
"""

from __future__ import annotations

import sys
import textwrap
from pathlib import Path

import polars as pl
from pts.transformers.clinical_mira.side_effects.units import build_units

WIDTH = 120
READ = ['hasDrugAloneData', 'studiedWith', 'studiedWithPartners', 'regimenColumns', 'regimenReadError']


def cell(value: object) -> str:
    if value is None:
        return ''
    if isinstance(value, float):
        return f'{value:.2f}'
    if isinstance(value, list):
        return ', '.join(str(v) for v in value)
    return str(value).replace('|', '/').replace('\n', ' ')


def entry(e: dict) -> str:
    """One ``frequencyByPopulation`` entry on one line."""
    band = e['frequencyCategory'] or ''
    if e['frequencyPercent'] is not None:
        band += f' {e["frequencyPrefix"] or ""}{e["frequencyPercent"]:g}%'
    regimen = e['regimenType'] or ''
    if e['regimenPartners']:
        regimen += f' [{", ".join(e["regimenPartners"])}]'
    extras = [
        f'scope {e["severityScope"]}' if e['severityScope'] and e['severityScope'] != 'all' else '',
        f'dose {e["dose"]} {e["doseUnit"] or ""}'.strip() if e['dose'] else '',
        'subset' if e['isSubset'] else '',
        e['attribution'] or '',
    ]
    who = ' / '.join(x or '-' for x in (e['patientPopulation'], e['treatmentDescription']))
    tail = '; '.join(x for x in extras if x)
    return f'{who}: {band.strip() or "no band"} ({regimen}{"; " + tail if tail else ""})'


def rows_table(rows: pl.DataFrame) -> list[str]:
    lines = [
        '| # | adverseEvent | role | attribution | headline | headline regimen | source | conf | agr | pages | judge |',
        '|---|---|---|---|---|---|---|---|---|---|---|',
    ]
    for i, r in enumerate(rows.iter_rows(named=True), 1):
        judge = r.get('judgeVerdict') or ''
        if r['rejected']:
            judge = 'REJECTED (no)'
        name = r['adverseEvent'] + (f' → {r["termCanonical"]}' if r['termCanonical'] else '')
        lines.append(
            f'| {i} | {cell(name)} | {cell(r["eventRole"])} | {cell(r["attribution"])} | '
            f'{cell(r["frequencyCategory"])} | {cell(r["frequencyCategoryRegimen"])} | '
            f'{cell(r["frequencyCategorySource"])} | {cell(r["confidence"])} | {cell(r["agreement"])} | '
            f'{cell(r["pages"])} | {cell(judge)} |'
        )
    return lines


def entries_list(rows: pl.DataFrame) -> list[str]:
    lines = []
    for i, r in enumerate(rows.iter_rows(named=True), 1):
        entries = r['frequencyByPopulation'] or []
        if len(entries) < 2 and not any(
            e['regimenType'] not in (None, 'alone', 'unstated') or (e['severityScope'] or 'all') != 'all'
            for e in entries
        ):
            continue
        lines.append(f'- **{i}. {r["adverseEvent"]}** ({r["attribution"]})')
        lines.extend(f'  - {entry(e)}' for e in entries)
    return lines or ['(no row has more than one entry or a scoped entry)']


def packet(number: str, name: str, rows: pl.DataFrame, product: dict, pdf: Path) -> str:
    units = build_units(pdf.read_bytes(), number)
    read = '; '.join(f'{k} = {cell(product[k])}' for k in READ if product[k] not in (None, []))
    by_attribution = dict(rows['attribution'].value_counts().sort('count', descending=True).iter_rows())
    lines = [
        f'# {name} ({number})',
        '',
        f'- PDF: `{pdf}` ({product["documentUrl"]}, dated {product["documentDate"]})',
        f'- Active substances: {cell(product["activeSubstances"])}',
        f'- Main-regimen read: {read or "none"}',
        (
            f'- Summary rows: {rows.height} ({", ".join(f"{k} {v}" for k, v in by_attribution.items())}); '
            f'headline filled on {rows["frequencyCategory"].is_not_null().sum()}'
        ),
        (
            f'- Section 4.8 units: {len(units)} (SmPC and page: '
            f'{", ".join(f"{u.smpc_id.split("#")[-1]}/p{u.page}" for u in units)})'
        ),
        '',
        '## Summary rows',
        '',
        (
            'Sorted by attribution, then event. `headline` is `frequencyCategory`; `headline regimen` is '
            '`frequencyCategoryRegimen` (null: the product alone or unstated). '
            '`conf` is `confidence`, `agr` `agreement`.'
        ),
        '',
        *rows_table(rows),
        '',
        '## Entries (`frequencyByPopulation`)',
        '',
        (
            'Rows with more than one entry, or with a regimen other than alone or unstated, or a severity scope. '
            'Format: population / treatment: band (regimenType [partners]; scope; dose; subset; attribution).'
        ),
        '',
        *entries_list(rows),
        '',
        '## Section 4.8 page texts (pdfplumber order, whitespace collapsed)',
        '',
    ]
    for unit in units:
        lines += [f'### SmPC {unit.smpc_id.split("#")[-1]}, page {unit.page}', '', '```']
        lines += textwrap.wrap(unit.page_text, WIDTH) or ['(empty)']
        lines += ['```', '']
    return '\n'.join(lines)


def main() -> None:
    snap, pdf_dir, out = map(Path, sys.argv[1:4])
    labels = dict(arg.split('=', 1) for arg in sys.argv[4:])
    summary = pl.read_parquet(snap / 'summary' / 'data.parquet').with_columns(rejected=pl.lit(value=False))
    rejected = pl.read_parquet(snap / 'rejected' / 'data.parquet').with_columns(rejected=pl.lit(value=True))
    rows = pl.concat([summary, rejected], how='diagonal_relaxed')
    products = pl.read_parquet(snap / 'products' / 'data.parquet')
    out.mkdir(parents=True, exist_ok=True)
    order = pl.col('attribution').replace_strict(
        {'product': 0, 'combination': 1, 'component': 2, 'other_product': 3, 'class': 4}, default=5
    )
    for number, name in labels.items():
        mine = rows.filter(pl.col('emaProductNumber') == number).sort(order, pl.col('adverseEvent').str.to_lowercase())
        product = products.filter(pl.col('emaProductNumber') == number).to_dicts()[0]
        pdf = pdf_dir / f'{number.replace("/", "_")}.pdf'
        target = out / f'{name}.md'
        target.write_text(packet(number, name, mine, product, pdf), encoding='utf-8')
        print(f'{target}: {mine.height} rows')  # noqa: T201


if __name__ == '__main__':
    main()
