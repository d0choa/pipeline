"""Check the Part C sample snapshot against Part A's and Part B's on the same products. No Claude calls.

``SAMPLE_SNAP PARTA_SNAP PARTB_SNAP OUT`` reads three local snapshot copies (``contexts``, ``summary``, ``rejected``,
``products``) and prints, and writes to ``OUT/gates.json``:

- fill rates: ``tableNumber`` among table contexts, a caption among numbered tables, and table contexts with a null
  treatment (no level states one) and with an ``unspecified`` source, beside Part A's and B's;
- provenance: contexts by ``treatmentFrom`` and by ``sourceFrom``, overall and per product;
- the scope packets: per reader label, 40 contexts (seed 0) a scope or default reached and 10 left ``unstated``,
  written to ``OUT/scope-packets/``;
- footnotes: ``marks_resolved / marks`` per product;
- the rows that waited for table structure (:py:func:`headline_wait_set`): the share of those on sample products that
  now have a product headline, and the leak draw of 40 of them (seed 11), written to ``OUT/leak_sample.{parquet,md}``;
- capped units: capped unit-runs, halved, quartered and failed products;
- named checks: Rybelsus' six p9 headlines, Kalydeco dizziness, Influenza† and Hypoglycaemia†, Rybelsus
  "Gastro-oesophageal reflux disease" (a cut cell), and Rybelsus hypoglycaemia's entries and bands;
- cut-cell joins, the all-scope entries with a stated band and 0%, and the tables the safety net holds back that have
  a component column (Akynzeo);
- rows gained and lost against Part A and B, by attribution.

Usage (from ``pts``):
    uv run --frozen python -I ../experiments/side_effects/partC/checks.py SAMPLE_SNAP PARTA_SNAP PARTB_SNAP OUT
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import polars as pl
from pts.transformers.clinical_mira.side_effects import layers
from pts.transformers.clinical_mira.side_effects.labels import LEVEL_COLUMNS, context_table_key
from pts.transformers.clinical_mira.side_effects.scopes import LEVELS
from pts.transformers.clinical_mira.side_effects.terms import event_key

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from partA.postrun_measure import keyed, stored_rows

KEYS = ['emaProductNumber', 'eventKey']
READERS = {
    'EMEA/H/C/003820': 'Keytruda',
    'EMEA/H/C/003853': 'Ibrance',
    'EMEA/H/C/000823': 'Thalidomide BMS',
    'EMEA/H/C/006279': 'Kyinsu',
    'EMEA/H/C/001114': 'Onbrez',
    'EMEA/H/C/002679': 'Ultibro',
    'EMEA/H/C/004075': 'Afstyla',
    'EMEA/H/C/005269': 'Kaftrio',
    'EMEA/H/C/002494': 'Kalydeco',
    'EMEA/H/C/004953': 'Rybelsus',
}
KALYDECO, RYBELSUS = 'EMEA/H/C/002494', 'EMEA/H/C/004953'
SCOPED = 'combination-scoped'
"""Expected: no drug-alone headline, and the band scoped to a combination (see :py:func:`combination_scoped`)."""
NAMED = [
    # Rybelsus' six p9 headlines: Table 1's "Common" and "Uncommon" columns (reading-batch-b.md)
    (RYBELSUS, 'Flatulence', 'product', 'common'),
    (RYBELSUS, 'Fatigue', 'product', 'common'),
    (RYBELSUS, 'Increased lipase', 'product', 'common'),
    (RYBELSUS, 'Increased amylase', 'product', 'common'),
    (RYBELSUS, 'Cholelithiasis', 'product', 'uncommon'),
    (RYBELSUS, 'Weight decreased', 'product', 'uncommon'),
    # Kalydeco: very common in the table over the prose's 9.2%; the dagger rows are IVA/TEZ/ELX, common
    (KALYDECO, 'Dizziness', 'product', 'very common'),
    (KALYDECO, 'Influenza', SCOPED, 'common'),
    (KALYDECO, 'Hypoglycaemia', SCOPED, 'common'),
]
"""Product, term as the label prints it, expected attribution (or :py:data:`SCOPED`) and headline."""
CUT_CELL = (RYBELSUS, 'Gastro-oesophageal reflux disease', 'Gastro-oesophageal')
"""A term cut at a page break: the joined row, and the fragment that must be gone."""
PACKET_SCOPED, PACKET_UNSTATED, PACKET_SEED = 40, 10, 0
LEAK_SIZE, LEAK_SEED = 40, 11
PART_A_TABLE = r'(?i)^\s*(table\s*\d+[a-z]?)'
"""Part A's table block: the "Table N" ``tableLocation`` starts with."""
PACKET_COLUMNS = [
    'drawn',
    'adverseEvent',
    'page',
    'regimenType',
    'scopedTreatment',
    'treatmentFrom',
    'source',
    'sourceFrom',
    'scopeText',
]


def show(*args: object) -> None:
    print(*args)  # noqa: T201


def _read(snap: Path, table: str) -> pl.DataFrame:
    return pl.read_parquet(snap / table / 'data.parquet')


def _rows(snap: Path) -> pl.DataFrame:
    """The summary and the judge's rejected rows, keyed by ``eventKey``, one per key."""
    return keyed(stored_rows(snap)).unique(KEYS, keep='first', maintain_order=True)


def _rate(count: int, of: int) -> dict[str, Any]:
    return {'count': count, 'of': of, 'share': round(count / of, 4) if of else None}


def _key(term: str) -> str:
    return event_key(term)


# ---------------------------------------------------------------------------------------------------------------------
# fill rates and provenance


def _stated_treatment(contexts: pl.DataFrame) -> pl.Expr:
    """True when any level states the context's treatment (a Part A or B snapshot has only the row)."""
    texts = [pl.col(c).is_not_null() for c in LEVEL_COLUMNS.values() if c in contexts.columns]
    if 'treatmentFrom' in contexts.columns:
        texts.append(pl.col('treatmentFrom').is_not_null())
    return pl.any_horizontal(texts)


def fill_rates(contexts: pl.DataFrame) -> dict[str, Any]:
    """Table structure and stated treatment and source among a snapshot's table contexts."""
    table = contexts.filter(pl.col('tableLocation').is_not_null())
    rates: dict[str, Any] = {'tableContexts': table.height}
    if 'tableNumber' in table.columns:
        numbered = table.filter(pl.col('tableNumber').is_not_null())
        rates['tableNumber'] = _rate(numbered.height, table.height)
        tables = numbered.group_by('emaProductNumber', 'smpcId', context_table_key()).agg(
            captioned=pl.col('tableCaption').is_not_null().any()
        )
        rates['captionedTables'] = _rate(int(tables['captioned'].sum()), tables.height)
    stated = table.select(_stated_treatment(table)).to_series()
    rates['nullTreatment'] = _rate(int((~stated).sum()), table.height)
    unspecified = table['source'].fill_null('unspecified') == 'unspecified'
    rates['unspecifiedSource'] = _rate(int(unspecified.sum()), table.height)
    return rates


def provenance(contexts: pl.DataFrame, names: dict[str, str]) -> dict[str, Any]:
    """Contexts by ``treatmentFrom`` and ``sourceFrom``: overall, and per product."""
    result: dict[str, Any] = {}
    for column in ('treatmentFrom', 'sourceFrom'):
        level = pl.col(column).fill_null('null')
        result[column] = {str(k): int(n) for k, n in contexts.group_by(level).len().sort(column).iter_rows() if n}
        per = (
            contexts
            .with_columns(level)
            .pivot(column, index='emaProductNumber', values='adverseEvent', aggregate_function='len')
            .fill_null(0)
            .with_columns(medicineName=pl.col('emaProductNumber').replace_strict(names, default=None))
            .sort('emaProductNumber')
        )
        ordered = [c for c in (*LEVELS, 'null') if c in per.columns]
        per = per.select('emaProductNumber', 'medicineName', *ordered)
        show(f'== contexts by {column}, per product')
        show(per)
        result[f'{column}ByProduct'] = per.to_dicts()
    show('== contexts by level, overall:', {k: result[k] for k in ('treatmentFrom', 'sourceFrom')})
    return result


# ---------------------------------------------------------------------------------------------------------------------
# scope packets


def _scope_text(contexts: pl.DataFrame) -> pl.Expr:
    """The text of the level that set the treatment: its column, else (a label default) ``scopedTreatment``."""
    branches = [
        pl.when(pl.col('treatmentFrom') == level).then(pl.col(column))
        for level, column in LEVEL_COLUMNS.items()
        if level != 'row' and column in contexts.columns
    ]
    scoped = pl.when(pl.col('treatmentFrom').is_not_null()).then(pl.col('scopedTreatment'))
    return pl.coalesce(*branches, scoped).alias('scopeText')


def scope_packet(
    contexts: pl.DataFrame,
    number: str,
    seed: int = PACKET_SEED,
    scoped: int = PACKET_SCOPED,
    unstated: int = PACKET_UNSTATED,
) -> pl.DataFrame:
    """A label's draw: ``scoped`` contexts a scope or default reached (not ``row``), ``unstated`` ones left so."""
    own = (
        contexts
        .filter(pl.col('emaProductNumber') == number)
        .with_columns(_scope_text(contexts))
        .sort(
            'page',
            'adverseEvent',
            'treatmentFrom',
            'scopedTreatment',
            'sourceFrom',
            nulls_last=True,
            maintain_order=True,
        )
    )
    reached = own.filter(pl.col('treatmentFrom').is_not_null() & (pl.col('treatmentFrom') != 'row'))
    left = own.filter(pl.col('regimenType') == 'unstated')

    def draw(frame: pl.DataFrame, n: int, name: str) -> pl.DataFrame:
        picked = frame.sample(n=min(n, frame.height), seed=seed, shuffle=True)
        return picked.with_columns(drawn=pl.lit(name))

    return pl.concat([draw(reached, scoped, 'scope'), draw(left, unstated, 'unstated')]).select(PACKET_COLUMNS)


def _markdown(frame: pl.DataFrame) -> str:
    cells = [
        [('' if v is None else str(v)).replace('|', '\\|').replace('\n', ' ') for v in row] for row in frame.rows()
    ]
    lines = ['| ' + ' | '.join(frame.columns) + ' |', '|' + '---|' * len(frame.columns)]
    return '\n'.join([*lines, *('| ' + ' | '.join(row) + ' |' for row in cells)]) + '\n'


def scope_packets(contexts: pl.DataFrame, out: Path) -> dict[str, Any]:
    folder = out / 'scope-packets'
    folder.mkdir(parents=True, exist_ok=True)
    sizes = {}
    show('== scope packets')
    for number, name in READERS.items():
        packet = scope_packet(contexts, number)
        stem = name.replace(' ', '-')
        packet.write_parquet(folder / f'{stem}.parquet')
        title = f'# {name} ({number}): scope packet\n\n'
        note = (
            f'{PACKET_SCOPED} contexts a scope or default reached and {PACKET_UNSTATED} left `unstated`, '
            f'seed {PACKET_SEED}.\n\n'
        )
        (folder / f'{stem}.md').write_text(title + note + _markdown(packet), encoding='utf-8')
        sizes[name] = {d: int(n) for d, n in packet.group_by('drawn').len().sort('drawn').iter_rows()}
        show(f'{name}: {sizes[name]}')
    return sizes


# ---------------------------------------------------------------------------------------------------------------------
# footnotes, capped units


def footnotes(contexts: pl.DataFrame, names: dict[str, str]) -> dict[str, Any]:
    per = (
        contexts
        .group_by('emaProductNumber')
        .agg(
            marks=pl.col('rowMarks').list.len().sum(),
            resolved=pl.col('rowFootnotes').list.len().sum(),
        )
        .filter(pl.col('marks') > 0)
        .with_columns(
            share=(pl.col('resolved') / pl.col('marks')).round(3),
            medicineName=pl.col('emaProductNumber').replace_strict(names, default=None),
        )
        .sort('share', 'emaProductNumber')
    )
    show('== footnotes: marks_resolved / marks, by product')
    show(per)
    total = _rate(int(per['resolved'].sum()), int(per['marks'].sum()))
    show('overall:', total)
    return {'overall': total, 'byProduct': per.to_dicts()}


def capped(snap: Path, products: pl.DataFrame) -> dict[str, Any]:
    counts = json.loads((snap / 'summary' / 'metadata.json').read_text(encoding='utf-8')).get('counts', {})
    failed = products.filter(pl.col('status') == 'failed').select('emaProductNumber', 'medicineName', 'error')
    result = {k: counts.get(k) for k in ('capped_unit_runs', 'halved', 'quartered')} | {
        'failedProducts': failed.to_dicts()
    }
    show('== capped units:', {k: v for k, v in result.items() if k != 'failedProducts'}, f'failed: {failed.height}')
    if failed.height:
        show(failed)
    return result


# ---------------------------------------------------------------------------------------------------------------------
# the rows that waited for table structure


def _part_a_block() -> pl.Expr:
    """True in Part A's combination blocks.

    A block is the "Table N" ``tableLocation`` starts with on its SmPC, else the page. It is a combination block when
    it holds a won combination context and no ``alone`` one of the product.
    """
    table = pl.col('tableLocation').str.extract(PART_A_TABLE, 1).str.to_lowercase().str.replace_all(r'\s+', '')
    over = [pl.col('emaProductNumber'), pl.col('smpcId'), pl.coalesce(table, pl.format('page {}', 'page'))]
    regimen = pl.col('regimenType')
    combination = (regimen == 'combination') & pl.col('attribution').is_in(['product', 'combination']) & pl.col('won')
    alone = (regimen == 'alone') & (pl.col('attribution') == 'product')
    return combination.fill_null(value=False).any().over(over) & ~alone.fill_null(value=False).any().over(over)


def headline_wait_set(snap: Path) -> pl.DataFrame:
    """Part A's ``product`` rows on drug-alone labels with a null headline whose own unstated contexts wait.

    The row's eligible own contexts (won, all grades, not a subset or comparator) are ``unstated``, ``combination`` or
    ``sequence``; every ``unstated`` one sits in a Part A combination block, and one of them states a band. The judge's
    rejected rows count. These are the about 1,700 rows the Part A ruling left for table captions.
    """
    rows = _rows(snap)
    products = _read(snap, 'products')
    contexts = _read(snap, 'contexts')
    if 'eventKey' not in contexts.columns:
        key = pl.coalesce('termCanonical', 'adverseEvent').map_elements(event_key, return_dtype=pl.String)
        contexts = contexts.with_columns(eventKey=key)
    if 'isShadowed' not in contexts.columns:
        contexts = contexts.with_columns(isShadowed=pl.lit(value=False))
    voted = layers._voted_pages(contexts).with_columns(block=_part_a_block())
    eligible = (
        (pl.col('attribution') == 'product')
        & pl.col('won')
        & (pl.col('severityScope') == 'all')
        & ~pl.col('isSubset')
        & ~pl.col('isComparator')
    )
    unstated = pl.col('regimenType') == 'unstated'
    banded = pl.col('frequencyWord').is_not_null() | pl.col('frequencyPercent').is_not_null()
    waiting = (
        voted
        .filter(eligible.fill_null(value=False))
        .group_by(KEYS)
        .agg(
            waits=(unstated & pl.col('block') & banded).any()
            & (~unstated | pl.col('block')).all()
            & pl.col('regimenType').is_in(['unstated', 'combination', 'sequence']).all()
        )
        .filter('waits')
    )
    drug_alone = products.filter(pl.col('hasDrugAloneData').fill_null(value=False)).select('emaProductNumber')
    return (
        rows
        .filter((pl.col('attribution') == 'product') & pl.col('frequencyCategory').is_null())
        .join(drug_alone, on='emaProductNumber', how='semi')
        .join(waiting, on=KEYS, how='semi')
        .select(*KEYS, 'adverseEvent')
        .sort(KEYS)
    )


def wait_section(waiting: pl.DataFrame, rows: pl.DataFrame, names: dict[str, str], out: Path) -> dict[str, Any]:
    """The share of the waiting rows on sample products that now have a product headline, and the leak draw."""
    on_sample = waiting.filter(pl.col('emaProductNumber').is_in(list(names)))
    now = on_sample.join(
        rows.select(
            *KEYS,
            pl.col('adverseEvent').alias('nowEvent'),
            'attribution',
            'frequencyCategory',
            'frequencyCategorySource',
            'frequencyCategoryRegimen',
            *(c for c in ('treatmentFrom', 'sourceFrom') if c in rows.columns),
            'pages',
            'evidenceQuote',
            'judgeVerdict',
        ),
        on=KEYS,
        how='left',
    ).with_columns(medicineName=pl.col('emaProductNumber').replace_strict(names, default=None))
    banded = now.filter(pl.col('frequencyCategory').is_not_null())
    # only a product headline can leak; a combination row's band is scoped to its regimen
    headlined = banded.filter(pl.col('attribution') == 'product')
    result = {
        'waitingAll': waiting.height,
        'waitingOnSample': on_sample.height,
        'rowGone': int(now['attribution'].is_null().sum()),
        'headlined': _rate(headlined.height, on_sample.height),
        'combinationBand': _rate(banded.height - headlined.height, on_sample.height),
        'byAttribution': {
            str(a): int(n)
            for a, n in now.group_by(pl.col('attribution').fill_null('gone')).len().sort('attribution').iter_rows()
        },
    }
    draw = headlined.sort(KEYS, maintain_order=True).sample(
        n=min(LEAK_SIZE, headlined.height), seed=LEAK_SEED, shuffle=True
    )
    draw.write_parquet(out / 'leak_sample.parquet')
    note = (
        f'# Part C leak draw\n\n{draw.height} of the {headlined.height} rows that waited for table structure '
        f'(Part A) and now have a product headline, seed {LEAK_SEED}. Bar: at most 2 of 40 leak a combination '
        "band as the drug's own.\n\n"
    )
    shown = draw.select(
        'medicineName',
        'adverseEvent',
        'frequencyCategory',
        'frequencyCategorySource',
        *(c for c in ('treatmentFrom', 'sourceFrom') if c in draw.columns),
        'pages',
        'evidenceQuote',
    )
    (out / 'leak_sample.md').write_text(
        note + _markdown(shown.with_columns(pl.col('pages').cast(pl.List(pl.String)).list.join(','))), encoding='utf-8'
    )
    result['leakDraw'] = draw.height
    show('== rows that waited for table structure:', result)
    return result


# ---------------------------------------------------------------------------------------------------------------------
# named checks


def _entries(frame: pl.DataFrame) -> pl.DataFrame:
    return (
        frame
        .select('adverseEvent', 'attribution', 'frequencyCategory', 'frequencyByPopulation')
        .explode('frequencyByPopulation')
        .unnest('frequencyByPopulation', separator='.')
    )


def combination_scoped(found: pl.DataFrame, band: str) -> bool:
    """True when no row has a drug-alone headline (``product``, unscoped) and one carries ``band`` for a combination.

    The band is a ``combination`` row's headline, a ``product`` row's headline scoped to a regimen, or a ``product``
    row's ``combination`` entry.
    """
    product = pl.col('attribution') == 'product'
    headline = pl.col('frequencyCategory')
    unscoped = product & headline.is_not_null() & pl.col('frequencyCategoryRegimen').is_null()
    entry = (
        pl
        .col('frequencyByPopulation')
        .list.eval(
            (pl.element().struct.field('regimenType') == 'combination')
            & (pl.element().struct.field('frequencyCategory') == band)
        )
        .list.any()
    )
    carried = (
        ((pl.col('attribution') == 'combination') & (headline == band))
        | (product & (headline == band) & pl.col('frequencyCategoryRegimen').is_not_null())
        | (product & entry)
    )
    return not found.select(unscoped.any()).item() and bool(found.select(carried.fill_null(value=False).any()).item())


def named_checks(rows: pl.DataFrame, contexts: pl.DataFrame) -> dict[str, Any]:
    show('== named checks')
    checks = []
    for number, term, attribution, band in NAMED:
        found = rows.filter((pl.col('emaProductNumber') == number) & (pl.col('eventKey') == _key(term)))
        got = found.select('attribution', 'frequencyCategory').rows()
        ok = combination_scoped(found, band) if attribution == SCOPED else (attribution, band) in got
        checks.append({
            'product': READERS[number],
            'term': term,
            'expected': [attribution, band],
            'found': [list(r) for r in got],
            'ok': ok,
        })
        show(f'{"ok  " if ok else "FAIL"} {READERS[number]} {term}: expected {attribution} {band}, found {got}')
    number, joined, fragment = CUT_CELL
    keys = set(rows.filter(pl.col('emaProductNumber') == number)['eventKey'].to_list())
    cut = {'joined': _key(joined) in keys, 'fragmentGone': _key(fragment) not in keys}
    show(f'{READERS[number]} {joined!r}: {cut}')
    rybelsus = rows.filter(
        (pl.col('emaProductNumber') == RYBELSUS) & pl.col('adverseEvent').str.to_lowercase().str.contains('hypoglyc')
    )
    entries = _entries(rybelsus)
    show('== Rybelsus hypoglycaemia: rows and entries')
    show(rybelsus.select('adverseEvent', 'attribution', 'frequencyCategory', 'frequencyCategoryRegimen'))
    shown = [
        c
        for c in (
            'adverseEvent',
            'frequencyByPopulation.treatmentDescription',
            'frequencyByPopulation.frequencyCategory',
            'frequencyByPopulation.frequencyPercent',
            'frequencyByPopulation.regimenType',
            'frequencyByPopulation.regimenPartners',
            'frequencyByPopulation.severityScope',
            'frequencyByPopulation.attribution',
            'frequencyByPopulation.treatmentFrom',
        )
        if c in entries.columns
    ]
    show(entries.select(shown))
    return {
        'named': checks,
        'cutCell': {'product': READERS[number], 'term': joined, **cut},
        'rybelsusHypoglycaemia': {
            'rows': rybelsus.select(
                'adverseEvent', 'attribution', 'frequencyCategory', 'frequencyCategoryRegimen'
            ).to_dicts(),
            'entries': entries.select(shown).to_dicts(),
        },
        'cutCellsJoined': cut_cells(contexts),
    }


def cut_cells(contexts: pl.DataFrame) -> dict[str, Any]:
    joined = contexts.filter(pl.col('cutCellJoined').fill_null(value=False))
    per = joined.group_by('emaProductNumber').agg(contexts=pl.len(), terms=pl.col('adverseEvent').unique().sort())
    show(f'== cut-cell joins: {joined.height} contexts on {per.height} products')
    show(per.sort('emaProductNumber'))
    return {'contexts': joined.height, 'byProduct': per.sort('emaProductNumber').to_dicts()}


def zero_percent(rows: pl.DataFrame) -> int:
    """All-scope entries with a stated band and a 0% percent (usually a mis-read column)."""
    entries = rows.select('frequencyByPopulation').explode('frequencyByPopulation').unnest('frequencyByPopulation')
    return entries.filter(
        (pl.col('severityScope') == 'all')
        & pl.col('frequencyCategory').is_not_null()
        & (pl.col('frequencyPercent') == 0)
    ).height


def held_back_component_tables(contexts: pl.DataFrame, products: pl.DataFrame) -> list[dict[str, Any]]:
    """Tables the safety net holds back on drug-alone labels that have a ``component`` column.

    The net holds back a table whose typed contexts are all ``combination``; Akynzeo's "palonosetron alone" column is
    ``component`` and does not count.
    """
    drug_alone = products.filter(pl.col('hasDrugAloneData').fill_null(value=False))
    table = context_table_key().alias('tableKey')
    flagged = (
        contexts
        .join(drug_alone.select('emaProductNumber', 'medicineName'), on='emaProductNumber')
        .with_columns(table, heldBack=layers._all_combination_table())
        .filter(pl.col('heldBack'))
    )
    per = (
        flagged
        .group_by('emaProductNumber', 'medicineName', 'smpcId', 'tableKey')
        .agg(
            contexts=pl.len(),
            component=(pl.col('attribution') == 'component').sum(),
            unstatedProduct=((pl.col('regimenType') == 'unstated') & (pl.col('attribution') == 'product')).sum(),
        )
        .filter(pl.col('component') > 0)
        .sort('emaProductNumber', 'smpcId', 'tableKey')
    )
    show(f'== held-back tables with a component column: {per.height}')
    show(per)
    return per.to_dicts()


# ---------------------------------------------------------------------------------------------------------------------
# rows against Part A and B


def row_moves(rows: pl.DataFrame, before: pl.DataFrame, name: str) -> dict[str, Any]:
    gained = rows.join(before, on=KEYS, how='anti')
    lost = before.join(rows, on=KEYS, how='anti')

    def by(frame: pl.DataFrame) -> dict[str, int]:
        return {str(a): int(n) for a, n in frame.group_by('attribution').len().sort('attribution').iter_rows()}

    result = {'rows': rows.height, name: before.height, 'gained': by(gained), 'lost': by(lost)}
    show(f'== rows against {name}:', result)
    return result


def main() -> None:
    sample, part_a, part_b, out = map(Path, sys.argv[1:5])
    out.mkdir(parents=True, exist_ok=True)
    pl.Config.set_tbl_rows(60)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_fmt_str_lengths(60)
    pl.Config.set_tbl_width_chars(220)
    products = _read(sample, 'products')
    names = dict(products.select('emaProductNumber', 'medicineName').iter_rows())
    numbers = list(names)

    def on_sample(frame: pl.DataFrame) -> pl.DataFrame:
        return frame.filter(pl.col('emaProductNumber').is_in(numbers))

    contexts = _read(sample, 'contexts')
    snaps = {'C': sample, 'A': part_a, 'B': part_b}
    rows = {k: on_sample(_rows(s)) for k, s in snaps.items()}
    show(
        f'== {len(numbers)} sample products; A has {rows["A"]["emaProductNumber"].n_unique()}, '
        f'B {rows["B"]["emaProductNumber"].n_unique()} of them'
    )
    fills = {'C': fill_rates(contexts)} | {k: fill_rates(on_sample(_read(snaps[k], 'contexts'))) for k in ('A', 'B')}
    show('== fill rates (table contexts):', json.dumps(fills, indent=1))
    gates = {
        'products': len(numbers),
        'fillRates': fills,
        'provenance': provenance(contexts, names),
        'scopePackets': scope_packets(contexts, out),
        'footnotes': footnotes(contexts, names),
        'waitSet': wait_section(headline_wait_set(part_a), rows['C'], names, out),
        'cappedUnits': capped(sample, products),
        **named_checks(rows['C'], contexts),
        'zeroPercentBanded': {k: zero_percent(r) for k, r in rows.items()},
        'heldBackComponentTables': held_back_component_tables(contexts, products),
        'rowsAgainstA': row_moves(rows['C'], rows['A'], 'A'),
        'rowsAgainstB': row_moves(rows['C'], rows['B'], 'B'),
    }
    show('== all-scope entries with a stated band and 0%:', gates['zeroPercentBanded'])
    (out / 'gates.json').write_text(json.dumps(gates, indent=1, default=str), encoding='utf-8')
    show(f'-> {out / "gates.json"}')


if __name__ == '__main__':
    main()
