"""Check the Part B rules on a ``rebuild_local.py`` run against Part A's stored snapshot. No Claude calls.

``rules SNAP OUT`` reads the ``--rules-only`` rebuild in ``OUT`` and prints:
- rows by attribution, how each Part A row maps to a rebuilt one (kept, folded by a variant merge, shadowed), the
  attribution moves by rule and every merge;
- entries per row on the 10 Part A reader labels, and the no-rate-lost check (every ``(frequencyPercent,
  frequencyCategory, severityScope)`` of a Part A entry is in an entry of the row its event maps to), with the
  scoped-band changes, the shadowed contexts' entries and the severity folds listed apart;
- headlines gained and lost by rule, the 16 rows of Part A's headline table, the Kaftrio and Ibrance regimen counts
  and the ledger's follow-up lists;
- the leak sample: 40 rows (seed 11) that gained a headline from the block split or the stated table band, written to
  ``OUT/leak_sample.parquet`` and ``OUT/leak_sample.md`` for a reader.

``widening SNAP RULES OUT`` compares the ``--products`` rebuild in ``OUT`` with the rules-only one in ``RULES``: the
``event_not_in_quote`` drops recovered, the new rows and 10 widened quotes.

Usage (from ``pts``):
    uv run --frozen python -I ../experiments/side_effects/partB/checks.py rules SNAP OUT
    uv run --frozen python -I ../experiments/side_effects/partB/checks.py widening SNAP RULES OUT
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import polars as pl
from pts.transformers.clinical_mira.side_effects import layers
from pts.transformers.clinical_mira.side_effects.grounding import _holds, _squash, normalise
from pts.transformers.clinical_mira.side_effects.terms import event_key

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from partA.postrun_measure import flags, keyed, reasons, stored_rows

KEYS = ['emaProductNumber', 'eventKey']
READERS = {
    'EMEA/H/C/003820': 'Keytruda',
    'EMEA/H/C/000823': 'Thalidomide BMS',
    'EMEA/H/C/006279': 'Kyinsu',
    'EMEA/H/C/001114': 'Onbrez',
    'EMEA/H/C/004075': 'Afstyla',
    'EMEA/H/C/003853': 'Ibrance',
    'EMEA/H/C/005269': 'Kaftrio',
    'EMEA/H/C/002679': 'Ultibro',
    'EMEA/H/C/002494': 'Kalydeco',
    'EMEA/H/C/004953': 'Rybelsus',
}
KAFTRIO, IBRANCE, KALYDECO, RYBELSUS = 'EMEA/H/C/005269', 'EMEA/H/C/003853', 'EMEA/H/C/002494', 'EMEA/H/C/004953'
# Part A's headline table (research note 2026-12-16, "Headlines"): the lost headlines whose reason is "no eligible own
# context" (13) or "not primary" (3), from postrun_measure.py compare against the baseline
SIXTEEN = [
    ('EMEA/H/C/002539', 'lymphoedema', 'no eligible own context'),
    ('EMEA/H/C/001075', 'alanine aminotransferase increased', 'no eligible own context'),
    ('EMEA/H/C/000558', 'mucositis', 'not primary: alone'),
    ('EMEA/H/C/000558', 'disease interstitial lung', 'not primary: alone'),
    ('EMEA/H/C/002325', 'lymphoedema', 'no eligible own context'),
    ('EMEA/H/C/000073', 'amenorrhoea', 'no eligible own context'),
    ('EMEA/H/C/004857', 'basal carcinoma cell', 'no eligible own context'),
    ('EMEA/H/C/005306', 'cancer skin squamous', 'no eligible own context'),
    ('EMEA/H/C/002324', 'oedema', 'no eligible own context'),
    ('EMEA/H/C/005734', 'acute leukaemia myeloid', 'not primary: pooled'),
    ('EMEA/H/C/005483', 'thrombocytopenia', 'no eligible own context'),
    ('EMEA/H/C/002325', 'neuropathy peripheral sensory', 'no eligible own context'),
    ('EMEA/H/C/002325', 'amenorrhoea', 'no eligible own context'),
    ('EMEA/H/C/001075', 'aminotransferase aspartate increased', 'no eligible own context'),
    ('EMEA/H/C/002539', 'amenorrhoea', 'no eligible own context'),
    ('EMEA/H/C/005483', 'lymphopenia', 'no eligible own context'),
]
OTHERS = ('class', 'component', 'other_product')
RULE_ORDER = (
    'entries-only',
    'shadowed',
    'block split',
    'stated table band',
    'canonical partners',
    'variant fold',
    '0% has no band',
)
"""The Part B rules a headline or attribution change is put down to, first match wins."""
LEAK_RULES = ('stated table band', 'block split')
LEAK_SIZE, LEAK_SEED = 40, 11  # the drawn sample; see leak-reading.md
ENTRY_VALUE = ['frequencyPercent', 'frequencyCategory', 'severityScope']


def show(*args: object) -> None:
    print(*args)  # noqa: T201


def _key(column: str) -> pl.Expr:
    return pl.col(column).map_elements(event_key, return_dtype=pl.String, skip_nulls=True)


# ---------------------------------------------------------------------------------------------------------------------
# Part A rows and where they went


def part_a_rows(snap: Path) -> pl.DataFrame:
    """Part A's rows (summary and judge-rejected) keyed by ``eventKey``, one per key."""
    return keyed(stored_rows(snap)).unique(KEYS, keep='first', maintain_order=True)


def aliases(contexts: pl.DataFrame) -> pl.DataFrame:
    """Per product and any key a context answers to (own key, canonical or stated term), its row and fate."""
    frame = contexts.select(
        'emaProductNumber',
        'eventKey',
        'variantKey',
        'isShadowed',
        hasAttribution=pl.col('attribution').is_not_null(),
        canonicalKey=_key('termCanonical'),
        statedKey=_key('adverseEvent'),
    )
    return (
        pl
        .concat([
            frame.select('emaProductNumber', pl.col(c).alias('alias'), 'variantKey', 'isShadowed', 'hasAttribution')
            for c in ('eventKey', 'canonicalKey', 'statedKey')
        ])
        .filter(pl.col('alias').is_not_null())
        .unique()
    )


def row_map(old: pl.DataFrame, new: pl.DataFrame, contexts: pl.DataFrame) -> pl.DataFrame:
    """Each Part A row with ``target`` (the rebuilt row its event maps to, null when none) and ``fate``.

    ``kept``: a rebuilt row has its key. ``folded``: its contexts fold into another row of the product (variant merge).
    ``spelling``: its key is not a rebuilt context's own key, but a canonical or stated term of one, whose row it takes.
    ``shadowed``: every one of its side-effect contexts is shadowed. ``not a side effect``: none has an attribution.
    """
    rows = new.select('emaProductNumber', pl.col('eventKey').alias('target'), pl.lit(value=True).alias('isRow'))
    found = aliases(contexts).join(
        rows, left_on=['emaProductNumber', 'variantKey'], right_on=['emaProductNumber', 'target'], how='left'
    )
    per_alias = found.group_by('emaProductNumber', 'alias').agg(
        folded=pl
        .col('variantKey')
        .filter(pl.col('isRow').fill_null(value=False) & ~pl.col('isShadowed') & pl.col('hasAttribution'))
        .mode()
        .sort()
        .first(),
        shadowed=(pl.col('isShadowed') | ~pl.col('hasAttribution')).all() & pl.col('isShadowed').any(),
        noAttribution=(~pl.col('hasAttribution')).all(),
    )
    own_keys = contexts.select('emaProductNumber', pl.col('eventKey').alias('alias')).unique()
    mapped = (
        old
        .select(*KEYS, 'adverseEvent', 'attribution', 'frequencyCategory', 'frequencyCategorySource')
        .join(rows, left_on=KEYS, right_on=['emaProductNumber', 'target'], how='left')
        .join(per_alias, left_on=KEYS, right_on=['emaProductNumber', 'alias'], how='left')
        .join(
            own_keys.with_columns(isOwnKey=pl.lit(value=True)),
            left_on=KEYS,
            right_on=['emaProductNumber', 'alias'],
            how='left',
        )
    )
    return mapped.with_columns(
        target=pl.when(pl.col('isRow')).then('eventKey').when(pl.col('folded').is_not_null()).then('folded'),
        fate=pl
        .when(pl.col('isRow'))
        .then(pl.lit('kept'))
        .when(pl.col('folded').is_not_null() & pl.col('isOwnKey'))
        .then(pl.lit('folded'))
        .when(pl.col('folded').is_not_null())
        .then(pl.lit('spelling'))
        .when(pl.col('shadowed'))
        .then(pl.lit('shadowed'))
        .when(pl.col('noAttribution'))
        .then(pl.lit('not a side effect'))
        .otherwise(pl.lit('unexplained')),
    ).drop('isRow', 'folded', 'shadowed', 'noAttribution', 'isOwnKey')


# ---------------------------------------------------------------------------------------------------------------------
# what the Part B rules did, per rebuilt row


def _old_combination_block() -> pl.Expr:
    """Part A's combination block: the named table on its SmPC, else the whole page (table and prose together)."""
    table = pl.col('tableLocation').str.extract(layers._TABLE, 1).str.to_lowercase().str.replace_all(r'\s+', '')
    over = [pl.col('emaProductNumber'), pl.col('smpcId'), pl.coalesce(table, pl.format('page {}', 'page'))]
    regimen = pl.col('regimenType')
    combination = (regimen == 'combination') & pl.col('attribution').is_in(['product', 'combination']) & pl.col('won')
    alone = (regimen == 'alone') & (pl.col('attribution') == 'product')
    return combination.fill_null(value=False).any().over(over) & ~alone.fill_null(value=False).any().over(over)


def rule_flags(contexts: pl.DataFrame, stored_labels: pl.DataFrame, reads: pl.DataFrame) -> pl.DataFrame:
    """Per rebuilt row, which Part B rules touch it.

    ``shadowed``: a context of the row is shadowed. ``statedTable``: a context gives a stated table band.
    ``blockSplit``: an own eligible ``unstated`` context is in a combination block under one block rule and not the
    other. ``canonicalPartners``: a context's ``isMainRegimen`` differs from Part A's. ``variantFold``: the row holds
    contexts of another key; ``immuneFold`` and ``severityFold`` when one of them is an immune-mediated or a severe or
    serious form. ``zeroPercent``: a context states 0% and none a frequency word. ``rowAttribution`` is the page
    vote's row attribution (before the rows-without-product-entries rule).
    """
    flagged = flags(contexts, reads).with_columns(oldCombinationBlock=_old_combination_block())
    if 'statedTable' not in flagged.columns:  # the stated-table rule was dropped (fix round 2)
        flagged = flagged.with_columns(statedTable=pl.lit(value=False))
    eligible = (
        (pl.col('attribution') == 'product')
        & pl.col('won')
        & (pl.col('severityScope') == 'all')
        & ~pl.col('isSubset')
        & ~pl.col('isComparator')
        & (pl.col('regimenType') == 'unstated')
    )
    voted = flagged.group_by(KEYS).agg(
        pl.col('rowAttribution').first(),
        statedTable=pl.col('statedTable').any(),
        blockSplit=(eligible & (pl.col('combinationBlock') != pl.col('oldCombinationBlock'))).any(),
    )
    changed_main = contexts.join(stored_labels.select('contextId', 'isMainRegimen'), on='contextId', suffix='Stored')
    term = pl.coalesce('termCanonical', 'adverseEvent').str.to_lowercase()
    per_row = (
        changed_main
        .with_columns(eventKey='variantKey', termKey='eventKey')
        .group_by(KEYS)
        .agg(
            shadowed=pl.col('isShadowed').any(),
            canonicalPartners=(pl.col('isMainRegimen') != pl.col('isMainRegimenStored')).any(),
            variantFold=(pl.col('termKey') != pl.col('eventKey')).any(),
            immuneFold=((pl.col('termKey') != pl.col('eventKey')) & term.str.contains('immune')).any(),
            severityFold=(
                (pl.col('termKey') != pl.col('eventKey')) & term.str.contains(r'^(?:severe|serious)\b')
            ).any(),
            zeroPercent=(pl.col('frequencyPercent') == 0).any() & pl.col('frequencyWord').is_null().all(),
        )
    )
    return per_row.join(voted, on=KEYS, how='left').with_columns(
        pl.col('statedTable', 'blockSplit').fill_null(value=False)
    )


def rule_of() -> pl.Expr:
    """The first Part B rule of :py:data:`RULE_ORDER` that touches a row (see :py:func:`rule_flags`), else ``other``.

    ``entries-only`` is a Part A ``product`` row the page vote keeps ``product`` whose rebuilt row is not; ``stated
    table band`` counts only for a rebuilt headline that is stated.
    """
    entries_only = (
        (pl.col('attribution') == 'product')
        & pl.col('newAttribution').is_in(OTHERS)
        & (pl.col('rowAttribution') == 'product')
    )
    stated_table = pl.col('statedTable') & (pl.col('newSource') == 'stated') & pl.col('newBand').is_not_null()
    conditions = (
        pl.col('shadowed'),
        pl.col('blockSplit'),
        stated_table,
        pl.col('canonicalPartners'),
        pl.col('variantFold'),
        pl.col('zeroPercent'),
    )
    chain = pl.when(entries_only).then(pl.lit('entries-only'))
    for rule, condition in zip(RULE_ORDER[1:], conditions, strict=True):
        chain = chain.when(condition.fill_null(value=False)).then(pl.lit(rule))
    return chain.otherwise(pl.lit('other'))


# ---------------------------------------------------------------------------------------------------------------------
# sections


def rows_section(old: pl.DataFrame, new: pl.DataFrame, mapped: pl.DataFrame, moved: pl.DataFrame) -> None:
    show('== ROWS')
    counts = (
        old
        .group_by('attribution')
        .len('partA')
        .join(new.group_by('attribution').len('partB'), on='attribution', how='full', coalesce=True)
    )
    show(counts.sort('partA', descending=True, nulls_last=True))
    show('Part A rows', old.height, '| rebuilt rows', new.height)
    show('Part A rows by fate:')
    show(mapped.group_by('fate').len().sort('len', descending=True))
    show('not kept, not folded (each must be a reader rule or a merge):')
    show(mapped.filter(~pl.col('fate').is_in(['kept', 'folded'])).select(*KEYS, 'adverseEvent', 'attribution', 'fate'))
    show('attribution moves of kept rows, by rule (old -> new):')
    show(
        moved
        .filter(pl.col('fate') == 'kept')
        .filter(pl.col('attribution') != pl.col('newAttribution'))
        .group_by('rule', 'attribution', 'newAttribution')
        .len()
        .sort('len', descending=True)
    )
    merges = mapped.filter(pl.col('fate').is_in(['folded', 'spelling']))
    show(f'merges: {merges.height} Part A rows folded into another row of the product (product, folded, target):')
    with pl.Config(tbl_rows=-1):
        show(merges.select('emaProductNumber', 'adverseEvent', 'eventKey', 'target', 'fate').sort(KEYS))


def _entries(frame: pl.DataFrame, key: str) -> pl.DataFrame:
    return (
        frame
        .select('emaProductNumber', pl.col(key).alias('target'), 'frequencyByPopulation')
        .explode('frequencyByPopulation')
        .filter(pl.col('frequencyByPopulation').is_not_null())
        .unnest('frequencyByPopulation')
    )


def entries_section(
    old: pl.DataFrame, new: pl.DataFrame, mapped: pl.DataFrame, contexts: pl.DataFrame, flagged: pl.DataFrame
) -> None:
    show('== ENTRIES')
    per_label = []
    for name, frame in (('partA', old), ('partB', new)):
        per_label.append(
            frame
            .filter(pl.col('emaProductNumber').is_in(list(READERS)))
            .group_by('emaProductNumber')
            .agg(
                pl.len().alias(f'{name}Rows'),
                pl.col('frequencyByPopulation').list.len().sum().alias(f'{name}Entries'),
                pl.col('frequencyByPopulation').list.len().max().alias(f'{name}Max'),
            )
        )
    table = (
        per_label[0]
        .join(per_label[1], on='emaProductNumber')
        .with_columns(
            label=pl.col('emaProductNumber').replace_strict(READERS),
            partAPerRow=(pl.col('partAEntries') / pl.col('partARows')).round(2),
            partBPerRow=(pl.col('partBEntries') / pl.col('partBRows')).round(2),
        )
        .sort('label')
    )
    show(table.select('label', 'partARows', 'partBRows', 'partAEntries', 'partBEntries', 'partAPerRow', 'partBPerRow'))
    show(table.select(pl.col('partARows', 'partBRows', 'partAEntries', 'partBEntries').sum()))
    show('all rows: entries per row', round(_mean_entries(old), 3), '->', round(_mean_entries(new), 3))

    old_entries = (
        mapped
        .join(old.select(*KEYS, 'frequencyByPopulation'), on=KEYS)
        .select(
            'emaProductNumber',
            'eventKey',
            'target',
            'frequencyByPopulation',
            severityFolded=(pl.col('fate') == 'folded')
            & pl.col('adverseEvent').str.contains(r'(?i)^\s*(?:severe|serious)\b'),
        )
        .explode('frequencyByPopulation')
        .filter(pl.col('frequencyByPopulation').is_not_null())
        .unnest('frequencyByPopulation')
        .select(
            'emaProductNumber',
            'eventKey',
            'target',
            'severityFolded',
            *ENTRY_VALUE,
            'frequencyPrefix',
            'treatmentDescription',
            'attribution',
        )
    )
    new_entries = _entries(new.rename({'eventKey': 'key'}), 'key')
    present = new_entries.select('emaProductNumber', 'target', *ENTRY_VALUE).unique().with_columns(found=pl.lit(True))
    loose = (
        new_entries
        .select('emaProductNumber', 'target', 'frequencyPercent', 'frequencyCategory')
        .unique()
        .with_columns(anyScope=pl.lit(True))
    )
    scoped_only = (
        new_entries
        .select('emaProductNumber', 'target', 'frequencyPercent', 'severityScope')
        .unique()
        .with_columns(sameScope=pl.lit(True))
    )
    same_band = (
        new_entries
        .select('emaProductNumber', 'target', 'frequencyCategory', 'severityScope')
        .unique()
        .with_columns(sameBand=pl.lit(True))
    )
    shadow_rates = (
        contexts
        .filter(pl.col('isShadowed'))
        .select('emaProductNumber', pl.col('eventKey').alias('partAKey'), 'frequencyPercent', 'severityScope')
        .unique()
        .with_columns(shadowRate=pl.lit(True))
    )
    keyed_old = old_entries.with_columns(partAKey='eventKey')
    checked = (
        keyed_old
        .join(present, on=['emaProductNumber', 'target', *ENTRY_VALUE], how='left', nulls_equal=True)
        .join(
            loose,
            on=['emaProductNumber', 'target', 'frequencyPercent', 'frequencyCategory'],
            how='left',
            nulls_equal=True,
        )
        .join(
            scoped_only,
            on=['emaProductNumber', 'target', 'frequencyPercent', 'severityScope'],
            how='left',
            nulls_equal=True,
        )
        .join(
            same_band,
            on=['emaProductNumber', 'target', 'frequencyCategory', 'severityScope'],
            how='left',
            nulls_equal=True,
        )
        .join(
            shadow_rates,
            on=['emaProductNumber', 'partAKey', 'frequencyPercent', 'severityScope'],
            how='left',
            nulls_equal=True,
        )
        .join(
            flagged.select('emaProductNumber', pl.col('eventKey').alias('target'), 'severityFold'),
            on=['emaProductNumber', 'target'],
            how='left',
        )
    )
    scoped = (pl.col('severityScope') != 'all').fill_null(value=False)
    status = (
        pl
        .when(pl.col('found'))
        .then(pl.lit('kept'))
        .when(pl.col('target').is_null())
        .then(pl.lit('row not mapped'))
        .when(scoped & pl.col('frequencyPercent').is_null())
        .then(pl.lit('scoped word-only entry dropped (T4)'))
        .when(scoped & pl.col('sameScope'))
        .then(pl.lit('scoped band from own percent (T4)'))
        .when(pl.col('frequencyPercent') == 0)
        .then(pl.lit('0% has no band, entry dropped (T4)'))
        .when(pl.col('anyScope') & pl.col('severityFold'))
        .then(pl.lit('scope from a severe/serious fold (T7)'))
        .when(pl.col('severityFolded') & pl.col('frequencyPercent').is_null())
        .then(pl.lit('severe/serious fold scoped a word-only rate, dropped (T7+T4)'))
        .when(pl.col('shadowRate'))
        .then(pl.lit('shadowed context, exempt (F9)'))
        .when(pl.col('frequencyPercent').is_not_null() & pl.col('sameScope') & pl.col('sameBand'))
        .then(pl.lit('percent and band kept, in entries of their own (C1)'))
        .when(pl.col('frequencyPercent').is_not_null() & pl.col('sameScope'))
        .then(pl.lit('percent kept, band re-voted in a merged entry (T6)'))
        .when(pl.col('frequencyPercent').is_null() & pl.col('sameBand'))
        .then(pl.lit('word-only rate joined a same-band entry with a percent (T6)'))
        .otherwise(pl.lit('LOST'))
    )
    checked = checked.with_columns(status=status)
    # a key folding per attribution can keep a row of its own (another attribution's contexts) while its rates fold
    # into another row: a LOST entry found in that row's entries is kept there
    split = (
        contexts
        .filter(
            (pl.col('variantKey') != pl.col('eventKey')) & pl.col('attribution').is_not_null() & ~pl.col('isShadowed')
        )
        .select('emaProductNumber', pl.col('eventKey').alias('partAKey'), pl.col('variantKey').alias('splitTarget'))
        .unique()
    )
    in_split = (
        checked
        .filter(pl.col('status') == 'LOST')
        .join(split, on=['emaProductNumber', 'partAKey'])
        .join(
            loose.rename({'target': 'splitTarget', 'anyScope': 'inSplit'}),
            on=['emaProductNumber', 'splitTarget', 'frequencyPercent', 'frequencyCategory'],
            nulls_equal=True,
        )
        .select('emaProductNumber', 'partAKey', *ENTRY_VALUE, 'inSplit')
        .unique()
    )
    checked = (
        checked
        .join(in_split, on=['emaProductNumber', 'partAKey', *ENTRY_VALUE], how='left', nulls_equal=True)
        .with_columns(
            status=pl
            .when((pl.col('status') == 'LOST') & pl.col('inSplit').fill_null(value=False))
            .then(pl.lit('in the fold target of its split key (12a)'))
            .otherwise('status')
        )
        .drop('inSplit')
    )
    show('no-rate-lost check, Part A entries by status:')
    show(checked.group_by('status').len().sort('len', descending=True))
    show('on the 10 reader labels:')
    show(
        checked
        .filter(pl.col('emaProductNumber').is_in(list(READERS)))
        .group_by('status')
        .len()
        .sort('len', descending=True)
    )
    lost = checked.filter(pl.col('status') == 'LOST')
    show(f'LOST entries ({lost.height}):')
    with pl.Config(tbl_rows=-1):
        show(lost.select('emaProductNumber', 'eventKey', 'target', *ENTRY_VALUE, 'attribution', 'treatmentDescription'))
    for status in (
        'severe/serious fold scoped a word-only rate, dropped (T7+T4)',
        '0% has no band, entry dropped (T4)',
        'percent kept, band re-voted in a merged entry (T6)',
        'percent and band kept, in entries of their own (C1)',
    ):
        listed = checked.filter(pl.col('status') == status)
        show(f'{status} ({listed.height}):')
        with pl.Config(tbl_rows=-1):
            show(listed.select('emaProductNumber', 'eventKey', 'target', *ENTRY_VALUE, 'treatmentDescription'))
    scoped_changes = checked.filter(pl.col('status').str.contains('T4'))
    show(f'T4 scoped-entry band changes, listed apart ({scoped_changes.height}); sample:')
    show(
        scoped_changes.select('emaProductNumber', 'eventKey', *ENTRY_VALUE).sample(
            min(15, scoped_changes.height), seed=1
        )
    )
    shadowed = checked.filter(pl.col('status') == 'shadowed context, exempt (F9)')
    show(f"shadowed contexts' entries, exempt (F9) ({shadowed.height}), by product (top 15):")
    show(shadowed.group_by('emaProductNumber').len().sort('len', descending=True).head(15))

    # entries that differ only by the study (T6 concern 1)
    rest = [c for c in new_entries.columns if c not in ('study', 'agreement', 'target', 'emaProductNumber')]
    by_study = (
        new_entries
        .with_columns(pl.col('regimenPartners').list.join('+'))
        .group_by('emaProductNumber', 'target', *rest)
        .agg(pl.col('study').n_unique().alias('studies'), pl.col('study').is_null().any().alias('withNone'))
        .filter(pl.col('studies') > 1)
    )
    show(
        'entry groups split only by study:',
        by_study.height,
        '| of them with a study-less entry:',
        by_study.filter('withNone').height,
        '| extra entries:',
        int((by_study['studies'] - 1).sum()),
    )
    # Kaftrio: unstated treatment wordings sharing one key (T6 concern 3)
    kaftrio = (
        contexts
        .filter((pl.col('emaProductNumber') == KAFTRIO) & (pl.col('regimenType') == 'unstated'))
        .filter(pl.col('treatmentDescription').is_not_null())
        .group_by('treatmentKey')
        .agg(pl.col('treatmentDescription').unique().sort())
        .filter(pl.col('treatmentDescription').list.len() > 1)
    )
    show('Kaftrio unstated treatment keys holding more than one wording:', kaftrio.height)
    if kaftrio.height:
        show(kaftrio)


def _mean_entries(frame: pl.DataFrame) -> float:
    return frame.select(pl.col('frequencyByPopulation').list.len().mean()).item()


def headlines_section(moved: pl.DataFrame, reasons_new: pl.DataFrame) -> pl.DataFrame:
    """Print headlines gained, lost and changed against Part A by rule; return the gained ones."""
    show('== HEADLINES')
    with_target = moved.filter(pl.col('target').is_not_null())
    change = (
        pl
        .when(pl.col('frequencyCategory').is_null() & pl.col('newBand').is_not_null())
        .then(pl.lit('gained'))
        .when(pl.col('frequencyCategory').is_not_null() & pl.col('newBand').is_null())
        .then(pl.lit('lost'))
        .when(pl.col('frequencyCategory') != pl.col('newBand'))
        .then(pl.lit('band changed'))
    )
    changes = with_target.with_columns(change=change).filter(pl.col('change').is_not_null())
    show('Part A rows whose headline changed, by rule:')
    with pl.Config(tbl_rows=40):
        show(changes.group_by('change', 'rule').len().sort('change', 'len', descending=[False, True]))
    show('rule flags behind the changes (a row may carry several):')
    show(
        changes
        .group_by('change')
        .agg(
            *(
                pl.col(f).fill_null(value=False).sum()
                for f in (
                    'shadowed',
                    'statedTable',
                    'blockSplit',
                    'canonicalPartners',
                    'variantFold',
                    'immuneFold',
                    'severityFold',
                )
            )
        )
        .sort('change')
    )
    lost = changes.filter(pl.col('change') == 'lost')
    other = lost.filter(pl.col('rule') == 'other').join(
        reasons_new.select('emaProductNumber', pl.col('eventKey').alias('target'), 'reason'),
        on=['emaProductNumber', 'target'],
        how='left',
    )
    show(f'lost with no Part B rule flag ({other.height}), why they have no headline now:')
    show(other.group_by('reason').len().sort('len', descending=True))
    with pl.Config(tbl_rows=40):
        show(
            other.select('emaProductNumber', 'adverseEvent', 'attribution', 'newAttribution', 'fate', 'reason').head(40)
        )
    gained = changes.filter(pl.col('change') == 'gained')
    show('derived -> "not known" moves:')
    show(
        changes.filter((pl.col('frequencyCategorySource') == 'derived') & (pl.col('newBand') == 'not known')).select(
            'emaProductNumber', 'adverseEvent', 'frequencyCategory', 'newBand', 'rule'
        )
    )
    immune = changes.filter(pl.col('immuneFold'))
    show(f'headline changes on rows holding an immune-mediated fold ({immune.height}):')
    with pl.Config(tbl_rows=-1):
        show(immune.select('emaProductNumber', 'adverseEvent', 'target', 'frequencyCategory', 'newBand', 'change'))
    return gained


def sixteen_section(moved: pl.DataFrame, reasons_new: pl.DataFrame) -> None:
    show('== THE 16 ROWS (Part A: lost, "no eligible own context" or "not primary")')
    sixteen = pl.DataFrame(SIXTEEN, schema=['emaProductNumber', 'eventKey', 'partAReason'], orient='row')
    rows = (
        sixteen
        .join(moved, on=KEYS, how='left')
        .join(
            reasons_new.select('emaProductNumber', pl.col('eventKey').alias('target'), pl.col('reason').alias('why')),
            on=['emaProductNumber', 'target'],
            how='left',
        )
        .with_columns(
            after=pl
            .when(pl.col('newBand').is_not_null())
            .then(pl.format('{} ({})', 'rule', 'newSource'))
            .otherwise(pl.format('unchanged, why: {}', pl.coalesce('why', pl.lit('still no headline')))),
        )
    )
    with pl.Config(tbl_rows=-1, fmt_str_lengths=60):
        show(
            rows.select(
                'emaProductNumber',
                'eventKey',
                'partAReason',
                'attribution',
                'frequencyCategory',
                'newAttribution',
                'newBand',
                'after',
            )
        )


def regimen_section(old: pl.DataFrame, new: pl.DataFrame, contexts: pl.DataFrame, stored: pl.DataFrame) -> None:
    show('== KAFTRIO AND IBRANCE')
    combination_iva = pl.col('treatmentDescription').str.contains(r'(?i)IVA/TEZ/ELX in combination with IVA')
    for name, frame in (('Part A', old), ('Part B', new)):
        entries = _entries(frame.filter(pl.col('emaProductNumber') == KAFTRIO), 'eventKey').filter(combination_iva)
        product = entries.filter(pl.col('attribution') == 'product').height
        share = product / entries.height if entries.height else float('nan')
        show(
            f'{name} Kaftrio "IVA/TEZ/ELX in combination with IVA" entries: {entries.height}, product {product} '
            f'({share:.2f})'
        )
    endocrine = pl.col('treatmentDescription').str.contains(r'(?i)endocrine')
    ibrance = contexts.filter((pl.col('emaProductNumber') == IBRANCE) & endocrine).join(
        stored.select('contextId', pl.col('isMainRegimen').alias('stored')), on='contextId'
    )
    show(
        f'Ibrance "endocrine" contexts: {ibrance.height}; main regimen in Part A {ibrance["stored"].sum()}, '
        f'now {ibrance["isMainRegimen"].sum()}'
    )
    for name, frame in (('Part A', old), ('Part B', new)):
        entries = _entries(frame.filter(pl.col('emaProductNumber') == IBRANCE), 'eventKey').filter(endocrine)
        show(
            f'{name} Ibrance "endocrine" entries: {entries.height}, of them product (main regimen) '
            f'{entries.filter(pl.col("attribution") == "product").height}'
        )


def followups_section(moved: pl.DataFrame, contexts: pl.DataFrame) -> None:
    show('== LEDGER FOLLOW-UPS')
    for number, event in ((RYBELSUS, 'flatulence'), (KALYDECO, 'dizziness')):
        show(f'{number} {event}:')
        show(
            moved.filter((pl.col('emaProductNumber') == number) & (pl.col('eventKey') == event)).select(
                'adverseEvent',
                'attribution',
                'frequencyCategory',
                'frequencyCategorySource',
                'newAttribution',
                'newBand',
                'newSource',
                'rule',
            )
        )
    leaving = moved.filter(pl.col('rule') == 'entries-only')
    show(f'rows leaving product because their rates are all class, component or other_product ({leaving.height}):')
    with pl.Config(tbl_rows=-1):
        show(leaving.select('emaProductNumber', 'adverseEvent', 'frequencyCategory', 'newAttribution'))

    # shadowed contexts whose band no typed context of the page states, and those shadowed by non-side-effect contexts
    page = ['emaProductNumber', 'smpcId', 'page', 'variantKey']
    typed = contexts.filter(
        pl.col('tableLocation').is_not_null()
        & pl.col('regimenType').is_in(['alone', 'combination', 'sequence', 'pooled'])
    )
    typed_bands = typed.group_by(page).agg(
        pl.col('frequencyWord').str.to_lowercase().drop_nulls().unique().alias('typedBands'),
        pl.col('attribution').is_null().all().alias('typedNotSideEffect'),
    )
    shadowed = contexts.filter(pl.col('isShadowed')).join(typed_bands, on=page, how='left')
    differs = shadowed.filter(
        pl.col('frequencyWord').is_not_null()
        & ~pl.col('typedBands').list.contains(pl.col('frequencyWord').str.to_lowercase())
    )
    by_others = shadowed.filter(pl.col('typedNotSideEffect'))
    show(
        f'shadowed contexts: {shadowed.height}; with a band no typed context of the page states: {differs.height}; '
        f'shadowed only by typed contexts that state no side effect (negated, placebo-only, ...): {by_others.height}'
    )
    show(differs.group_by('emaProductNumber').len().sort('len', descending=True).head(10))
    show(
        differs.sample(min(15, differs.height), seed=1).select(
            'emaProductNumber', 'page', 'adverseEvent', 'frequencyWord', 'typedBands', 'tableLocation'
        )
    )
    if by_others.height:
        show(by_others.select('emaProductNumber', 'page', 'adverseEvent', 'frequencyWord', 'assertion').head(20))


def leak_sample(gained: pl.DataFrame) -> None:
    """The pool the leak sample was drawn from; its 40-row draw was read once (``leak-reading.md``), not redrawn."""
    show('== LEAK SAMPLE')
    pool = gained.filter(pl.col('rule').is_in(LEAK_RULES)).unique(['emaProductNumber', 'target'])
    show('rows that gained a headline from the block split or the stated table band:', pool.height)
    show(pool.group_by('rule').len())


def rules(snap: Path, out: Path) -> None:
    pl.Config.set_tbl_rows(25)
    pl.Config.set_fmt_str_lengths(50)
    pl.Config.set_tbl_width_chars(220)
    old = part_a_rows(snap)
    new = pl.read_parquet(out / 'summary.parquet')
    contexts = pl.read_parquet(out / 'contexts.parquet')
    stored = pl.read_parquet(out / 'stored_labels.parquet')
    reads = pl.read_parquet(out / 'reads.parquet')
    mapped = row_map(old, new, contexts)
    per_row = rule_flags(contexts, stored, reads)
    moved = (
        mapped
        .join(
            new.select(
                'emaProductNumber',
                pl.col('eventKey').alias('target'),
                pl.col('attribution').alias('newAttribution'),
                pl.col('frequencyCategory').alias('newBand'),
                pl.col('frequencyCategorySource').alias('newSource'),
            ),
            on=['emaProductNumber', 'target'],
            how='left',
        )
        .join(per_row.rename({'eventKey': 'target'}), on=['emaProductNumber', 'target'], how='left')
        .with_columns(rule=rule_of())
    )
    flagged = flags(contexts, reads)
    lost_new = new.filter(pl.col('frequencyCategory').is_null()).select(*KEYS, 'attribution')
    reasons_new = reasons(lost_new, flagged)

    rows_section(old, new, mapped, moved)
    entries_section(old, new, mapped, contexts, per_row)
    gained = headlines_section(moved, reasons_new)
    sixteen_section(moved, reasons_new)
    regimen_section(old, new, contexts, stored)
    followups_section(moved, contexts)
    leak_sample(gained)


# ---------------------------------------------------------------------------------------------------------------------
# widening on the named products


def widening(snap: Path, rules_out: Path, out: Path) -> None:
    pl.Config.set_tbl_rows(40)
    pl.Config.set_fmt_str_lengths(90)
    pl.Config.set_tbl_width_chars(240)
    contexts = pl.read_parquet(out / 'contexts.parquet')
    dropped = pl.read_parquet(out / 'dropped.parquet')
    summary = pl.read_parquet(out / 'summary.parquet')
    numbers = contexts['emaProductNumber'].unique().sort().to_list()
    names = pl.read_parquet(snap / 'products' / 'data.parquet').select('emaProductNumber', 'medicineName')
    stored_dropped = pl.read_parquet(snap / 'dropped' / 'data.parquet').filter(
        pl.col('emaProductNumber').is_in(numbers)
    )
    stored_contexts = pl.read_parquet(snap / 'contexts' / 'data.parquet').filter(
        pl.col('emaProductNumber').is_in(numbers)
    )
    rules_summary = pl.read_parquet(rules_out / 'summary.parquet').filter(pl.col('emaProductNumber').is_in(numbers))

    show('== WIDENING ON THE NAMED PRODUCTS')
    reason = 'event_not_in_quote'
    per = (
        pl
        .DataFrame({'emaProductNumber': numbers})
        .join(
            stored_dropped.filter(pl.col('dropReason') == reason).group_by('emaProductNumber').len('partADrops'),
            on='emaProductNumber',
            how='left',
        )
        .join(
            dropped.filter(pl.col('dropReason') == reason).group_by('emaProductNumber').len('partBDrops'),
            on='emaProductNumber',
            how='full',
            coalesce=True,
        )
        .join(stored_contexts.group_by('emaProductNumber').len('partAContexts'), on='emaProductNumber', how='left')
        .join(
            contexts.group_by('emaProductNumber').agg(
                pl.len().alias('partBContexts'), pl.col('quoteWidened').sum().alias('widenedContexts')
            ),
            on='emaProductNumber',
            how='left',
        )
        .join(summary.group_by('emaProductNumber').len('partBRows'), on='emaProductNumber', how='left')
        .join(rules_summary.group_by('emaProductNumber').len('rulesOnlyRows'), on='emaProductNumber', how='left')
        .join(names, on='emaProductNumber', how='left')
        .fill_null(0)
        .with_columns(recovered=pl.col('partADrops') - pl.col('partBDrops'))
        .sort('medicineName')
    )
    show(
        per.select(
            'medicineName',
            'partADrops',
            'partBDrops',
            'recovered',
            'partAContexts',
            'partBContexts',
            'widenedContexts',
            'rulesOnlyRows',
            'partBRows',
        )
    )
    show(
        per.select(
            pl.col('partADrops', 'partBDrops', 'recovered', 'widenedContexts', 'rulesOnlyRows', 'partBRows').sum()
        )
    )
    others = dropped['dropReason'].value_counts().sort('dropReason')
    show('drops by reason now:', dict(others.iter_rows()))
    show('drops by reason in Part A:', dict(stored_dropped['dropReason'].value_counts().sort('dropReason').iter_rows()))

    new_rows = summary.join(rules_summary.select(KEYS), on=KEYS, how='anti').join(names, on='emaProductNumber')
    show(f'new rows ({new_rows.height}):')
    with pl.Config(tbl_rows=-1):
        show(
            new_rows.select('medicineName', 'adverseEvent', 'attribution', 'frequencyCategory', 'quoteWidened').sort(
                'medicineName', 'adverseEvent'
            )
        )
    gone = rules_summary.join(summary.select(KEYS), on=KEYS, how='anti')
    show(f'rules-only rows without a row here ({gone.height}):')
    if gone.height:
        show(gone.select('emaProductNumber', 'adverseEvent', 'attribution'))

    widened = contexts.filter(pl.col('quoteWidened')).unique(['emaProductNumber', 'adverseEvent', 'evidenceQuote'])
    page = ['emaProductNumber', 'smpcId', 'page', 'adverseEvent']
    original = (
        stored_dropped
        .filter(pl.col('dropReason') == reason)
        .select(*page, pl.col('evidenceQuote').alias('modelQuote'))
        .unique()
    )
    # each widened context against its own drop: a Part A drop of its event and page whose quote it holds
    paired = (
        widened
        .join(original, on=page, how='left')
        .with_columns(
            holds=pl.struct('modelQuote', 'evidenceQuote').map_elements(
                lambda r: r['modelQuote'] is not None and _holds(r['modelQuote'], r['evidenceQuote'] or ''),
                return_dtype=pl.Boolean,
            )
        )
        .with_columns(anyDrop=pl.col('modelQuote').is_not_null().any().over(*page, 'evidenceQuote'))
        .sort('holds', descending=True)
        .unique([*page, 'evidenceQuote'], keep='first', maintain_order=True)
    )
    held = paired.filter(pl.col('holds')).with_columns(
        substring=pl.struct('modelQuote', 'evidenceQuote').map_elements(
            lambda r: _squash(normalise(r['modelQuote'])) in _squash(normalise(r['evidenceQuote'] or '')),
            return_dtype=pl.Boolean,
        )
    )
    unpaired = paired.filter(~pl.col('holds') & pl.col('anyDrop'))
    show(
        f'widened contexts: {paired.height}; with a Part A drop of their event and page: '
        f"{paired['anyDrop'].sum()}; holding that drop's quote as one run of words: {held.height} "
        f"({held['substring'].sum()} also as one run of characters); holding none of the drops' quotes: "
        f'{unpaired.height}'
    )
    with pl.Config(tbl_rows=-1, fmt_str_lengths=200):
        show(unpaired.select('emaProductNumber', 'page', 'adverseEvent', 'evidenceQuote'))
    first_look = held.sample(min(10, held.height), seed=1).sort(page).join(names, on='emaProductNumber')
    show('10 widened quotes, each with the drop it holds:')
    for row in first_look.iter_rows(named=True):
        show(f'- {row["medicineName"]} p{row["page"]} "{row["adverseEvent"]}"')
        show(f'    model quote: {row["modelQuote"]}')
        show(f'    widened:     {row["evidenceQuote"]}')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    rules_parser = sub.add_parser('rules')
    rules_parser.add_argument('snap', type=Path)
    rules_parser.add_argument('out', type=Path)
    widening_parser = sub.add_parser('widening')
    widening_parser.add_argument('snap', type=Path)
    widening_parser.add_argument('rules_out', type=Path)
    widening_parser.add_argument('out', type=Path)
    args = parser.parse_args()
    if args.command == 'rules':
        rules(args.snap, args.out)
    else:
        widening(args.snap, args.rules_out, args.out)


if __name__ == '__main__':
    main()
