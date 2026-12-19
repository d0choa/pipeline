"""Build the side-effect layers from the extractions: grounded contexts, dropped contexts and the product summary."""

import itertools
import re

import polars as pl

from pts.transformers.clinical_mira.side_effects.grounding import ground, quote_from_page, widen_quote
from pts.transformers.clinical_mira.side_effects.labels import (
    ATTRIBUTIONS,
    canonical_event_key,
    context_table_key,
    family,
    filled_canonical,
    page_vote,
    states_rate,
)
from pts.transformers.clinical_mira.side_effects.scopes import LEVELS
from pts.transformers.clinical_mira.side_effects.structure import (
    caption_orders,
    column_bands,
    footnotes_frame,
    join_cut_cells,
    marker_key_expr,
    nearest_caption,
)
from pts.transformers.clinical_mira.side_effects.terms import display_term, severity_scope
from pts.transformers.clinical_mira.side_effects.units import Unit

BANDS = ('very common', 'common', 'uncommon', 'rare', 'very rare', 'not known')
"""Frequency categories, highest first."""
RUNS = 3

_CONTEXT_FIELDS = (
    'frequency_percent',
    'frequency_prefix',
    'frequency_unit',
    'frequency_word',
    'severity',
    'dose',
    'dose_unit',
    'treatment_description',
    'table_location',
    'evidence_quote',
    'patient_population',
    'source',
    'table_number',
    'table_caption',
    'column_header',
    'term_as_written',
)
_OUTPUT_DTYPE = pl.Struct({
    'adverse_events': pl.List(
        pl.Struct({
            'adverse_event': pl.String,
            'term_canonical': pl.String,
            'assertion': pl.String,
            'role': pl.String,
            'parent_event': pl.String,
            'contexts': pl.List(
                pl.Struct(dict.fromkeys(_CONTEXT_FIELDS, pl.String) | {'row_marks': pl.List(pl.String)})
            ),
        })
    )
})
_RENAMES = {
    'ema_product_number': 'emaProductNumber',
    'smpc_id': 'smpcId',
    'adverse_event': 'adverseEvent',
    'term_canonical': 'termCanonical',
    'role': 'eventRole',
    'parent_event': 'parentEvent',
    'frequency_prefix': 'frequencyPrefix',
    'frequency_unit': 'frequencyUnit',
    'frequency_word': 'frequencyWord',
    'dose_unit': 'doseUnit',
    'treatment_description': 'treatmentDescription',
    'patient_population': 'patientPopulation',
    'table_location': 'tableLocation',
    'evidence_quote': 'evidenceQuote',
    'frequency_percent': 'frequencyPercent',
    'table_number': 'tableNumber',
    'table_caption': 'tableCaption',
    'column_header': 'columnHeader',
    'row_marks': 'rowMarks',
    'term_as_written': 'termAsWritten',
}
_CONTEXT_COLUMNS = [
    *(
        'emaProductNumber',
        'smpcId',
        'page',
        'adverseEvent',
        'termCanonical',
        'assertion',
        'eventRole',
        'parentEvent',
        'source',
    ),
    *('frequencyPercent', 'frequencyPrefix', 'frequencyUnit', 'frequencyWord', 'severity', 'dose', 'doseUnit'),
    *('treatmentDescription', 'patientPopulation', 'tableLocation', 'evidenceQuote', 'agreement'),
    *('documentUrl', 'documentDate', 'eventAgreement', 'unitKeys', 'quoteFromPage', 'quoteWidened'),
    *('tableNumber', 'tableCaption', 'columnHeader', 'rowMarks', 'termAsWritten', 'cutCellJoined'),
]
# v8 structure, the most frequent value over the merged runs and not in the merge key
_STRUCTURE_COLUMNS = ('tableNumber', 'tableCaption', 'columnHeader', 'rowMarks', 'termAsWritten')
_QUOTE_FLAGS = ('quoteFromPage', 'quoteWidened')
_SUMMARY_ORDER = [c for c in _CONTEXT_COLUMNS if c not in _QUOTE_FLAGS]
# a model quote ahead of a page or widened quote
_SUMMARY_ORDER[_SUMMARY_ORDER.index('evidenceQuote') : _SUMMARY_ORDER.index('evidenceQuote')] = _QUOTE_FLAGS
_DROPPED_COLUMNS = [
    *('emaProductNumber', 'smpcId', 'page', 'run', 'adverseEvent', 'evidenceQuote', 'dropReason'),
    *('documentUrl', 'documentDate'),
]
_GROUNDING = pl.Struct({
    'dropReason': pl.String,
    'contextOnly': pl.Boolean,
    'quoteFromPage': pl.Boolean,
    'pageQuote': pl.String,
    'quoteWidened': pl.Boolean,
    'widenedQuote': pl.String,
})
_BAND_RANK = {band: rank for rank, band in enumerate(BANDS)}


def units_frame(units: list[Unit]) -> pl.DataFrame:
    """The page units' metadata and text, without their PDFs."""
    return pl.DataFrame(
        {
            'unit_key': [u.unit_key for u in units],
            'ema_product_number': [u.ema_product_number for u in units],
            'smpc_id': [u.smpc_id for u in units],
            'page': [u.page for u in units],
            'page_text': [u.page_text for u in units],
            'has_context': [u.has_context for u in units],
            'page_text_alt': [u.page_text_alt for u in units],
            'context_text': [u.context_text for u in units],
            'context_page': [u.context_page for u in units],
        },
        schema={
            'unit_key': pl.String,
            'ema_product_number': pl.String,
            'smpc_id': pl.String,
            'page': pl.Int64,
            'page_text': pl.String,
            'has_context': pl.Boolean,
            'page_text_alt': pl.String,
            'context_text': pl.String,
            'context_page': pl.Int64,
        },
    )


def _ground(row: dict) -> dict:
    """Ground a context: quote the page for a manifestation without a quote, widen a quote that misses its event."""
    texts = {
        'alt_text': row['page_text_alt'] or '',
        'context_text': row['context_text'] or '',
        'term_canonical': row['termCanonical'],
    }
    event, page_text = row['adverseEvent'], row['page_text']
    reason, context_only = ground(event, row['evidenceQuote'], page_text, **texts)
    from_page, page_quote, widened, widened_quote = False, None, False, None
    if reason == 'no_quote' and row['eventRole'] == 'manifestation' and row['parentEvent']:
        found = quote_from_page(event, row['parentEvent'], page_text, **texts)
        if found:
            (page_quote, context_only), reason, from_page = found, None, True
    elif reason == 'event_not_in_quote':
        found = widen_quote(event, row['evidenceQuote'], page_text, **texts)
        if found:
            (widened_quote, context_only), reason, widened = found, None, True
    return {
        'dropReason': reason,
        'contextOnly': context_only,
        'quoteFromPage': from_page,
        'pageQuote': page_quote,
        'quoteWidened': widened,
        'widenedQuote': widened_quote,
    }


def _grounded(extractions: pl.DataFrame, units: pl.DataFrame, manifest: pl.DataFrame) -> pl.DataFrame:
    """One row per extracted context with its unit, document metadata and ``dropReason`` (null when grounded).

    A context grounded on the unit's context page only takes that page as its ``page``. ``evidenceQuote`` is the page
    quote of a manifestation without a quote (``quoteFromPage``), else the widened quote of one that missed its event
    (``quoteWidened``, see :py:func:`widen_quote`), else the model's. ``eventIndex`` is the event's position in its
    output. Cells a page break cut are joined (see :py:func:`.structure.join_cut_cells`, ``cutCellJoined``), and a
    "column N" cell without a band takes the table's printed band header's (see :py:func:`.structure.column_bands`),
    before the rows split into contexts and drops.
    """
    parsed = (
        extractions
        .filter(pl.col('output').is_not_null())
        .select('unit_key', 'run', pl.col('output').str.json_decode(_OUTPUT_DTYPE).struct.field('adverse_events'))
        .explode('adverse_events')
        .filter(pl.col('adverse_events').is_not_null())
        .with_columns(eventIndex=pl.int_range(pl.len()).over('unit_key', 'run'))
        .unnest('adverse_events')
        .explode('contexts', empty_as_null=True)
        .unnest('contexts')
    )
    document = manifest.select('emaProductNumber', 'documentUrl', 'documentDate').unique(
        'emaProductNumber', keep='first', maintain_order=True
    )
    return (
        parsed
        .join(units, on='unit_key', how='inner', maintain_order='left')
        .rename(_RENAMES)
        .with_columns(
            pl.col('frequencyPercent').str.replace(',', '.').cast(pl.Float64, strict=False),
            pl.col('eventRole').fill_null('reaction'),  # a record of a prompt before v4 has no role
        )
        .with_columns(
            pl
            .struct(
                *('adverseEvent', 'evidenceQuote', 'termCanonical', 'eventRole', 'parentEvent'),
                *('page_text', 'page_text_alt', 'context_text'),
            )
            .map_elements(_ground, return_dtype=_GROUNDING, skip_nulls=False)
            .alias('grounding'),
        )
        .unnest('grounding')
        .with_columns(pl.coalesce('pageQuote', 'widenedQuote', 'evidenceQuote').alias('evidenceQuote'))
        .pipe(join_cut_cells, units)
        .pipe(column_bands, units)
        .with_columns(
            page=pl.when(pl.col('contextOnly') & pl.col('dropReason').is_null()).then('context_page').otherwise('page')
        )
        .drop('page_text_alt', 'context_text', 'context_page', 'contextOnly', 'pageQuote', 'widenedQuote')
        .join(document, on='emaProductNumber', how='left', maintain_order='left')
    )


def grounded_frames(
    extractions: pl.DataFrame, units: pl.DataFrame, manifest: pl.DataFrame, runs: int = RUNS
) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """The contexts, the dropped contexts and the page footnotes of the extractions.

    See :py:func:`contexts_frame`, :py:func:`dropped_frame` and :py:func:`footnotes_frame`. Grounds the extractions
    once, where calling the two functions grounds them twice.
    """
    grounded = _grounded(extractions, units, manifest)
    return _contexts_from(grounded, runs), _dropped_from(grounded), footnotes_frame(extractions, units, runs)


def dropped_frame(extractions: pl.DataFrame, units: pl.DataFrame, manifest: pl.DataFrame) -> pl.DataFrame:
    """The contexts whose quote did not ground their event, one row per run, with the failed quote and the reason."""
    return _dropped_from(_grounded(extractions, units, manifest))


def _dropped_from(grounded: pl.DataFrame) -> pl.DataFrame:
    return grounded.filter(pl.col('dropReason').is_not_null()).select(_DROPPED_COLUMNS).sort(_DROPPED_COLUMNS)


def contexts_frame(
    extractions: pl.DataFrame, units: pl.DataFrame, manifest: pl.DataFrame, runs: int = RUNS
) -> pl.DataFrame:
    """The grounded contexts merged across runs.

    Contexts agreeing on event, frequency, severity, dose, treatment, population, source, assertion and SmPC are
    one row, whose ``agreement`` is the share of the ``runs`` configured runs that produced it;
    ``eventAgreement`` is the share naming the event on the product, whatever its context. Runs without output count as
    disagreeing. ``quoteFromPage`` and ``quoteWidened`` are true when every run's quote is a page or widened one, and
    ``evidenceQuote`` is a model quote when any run has one.

    ``tableNumber``, ``tableCaption``, ``columnHeader``, ``termAsWritten`` and ``rowMarks`` (the sorted marker keys) are
    the most frequent value over the merged runs, ties taking the sorted first; runs giving different table numbers
    take the one whose caption is nearest before the context (see :py:func:`.structure.nearest_caption`), when any
    is. They are null, and ``rowMarks`` empty, for a prompt before v8. ``cutCellJoined`` is true when any run's
    context is a cell joined across a page break.
    """
    return _contexts_from(_grounded(extractions, units, manifest), runs)


def _contexts_from(grounded_all: pl.DataFrame, runs: int) -> pl.DataFrame:
    grounded_columns = ['run', 'unit_key', *[c for c in grounded_all.columns if c not in ('run', 'unit_key')]]
    grounded = (
        grounded_all
        .filter(pl.col('dropReason').is_null())
        .with_columns(
            termCanonical=filled_canonical(),
            rowMarks=pl
            .col('rowMarks')
            .fill_null([])
            .list.eval(marker_key_expr(pl.element()))
            .list.eval(pl.element().filter(pl.element() != ''))
            .list.unique()
            .list.sort(),
        )
        .with_columns(eventKey=canonical_event_key())
        .with_columns(
            pl.col(c).str.strip_chars().str.to_lowercase().fill_null('').alias(f'{c}Key')
            for c in (
                'frequencyPrefix',
                'frequencyWord',
                'severity',
                'dose',
                'treatmentDescription',
                'patientPopulation',
                'source',
                'assertion',
            )
        )
        .with_columns(eventAgreement=pl.col('run').n_unique().over('emaProductNumber', 'eventKey') / runs)
        # a total order, so first values and modes of a group do not depend on the order of the extractions
        .sort([c for c in grounded_columns if c != 'page_text'], nulls_last=True)
    )
    key = [
        'emaProductNumber',
        'smpcId',
        'eventKey',
        'frequencyPercent',
        *[c for c in grounded.columns if c.endswith('Key') and c != 'eventKey'],
    ]
    first = [
        pl.col(c).drop_nulls().first()
        for c in _CONTEXT_COLUMNS
        if c
        not in {
            'adverseEvent',
            'agreement',
            'eventAgreement',
            'emaProductNumber',
            'smpcId',
            'page',
            'frequencyPercent',
            'unitKeys',
            'eventRole',
            'parentEvent',
            *_QUOTE_FLAGS,
            'evidenceQuote',
            *_STRUCTURE_COLUMNS,
            'cutCellJoined',
        }
    ]
    orders = caption_orders(grounded)
    return (
        grounded
        .group_by(key, maintain_order=True)
        .agg(
            pl.col('page').first(),
            pl.col('unit_key').unique().sort().alias('unitKeys'),
            pl.col('adverseEvent').mode().sort().first(),
            *first,
            # the model's quote over a page or widened one, so a context shows one only when no run has a model quote
            pl
            .col('evidenceQuote')
            .sort_by(pl.col('quoteFromPage') | pl.col('quoteWidened'), maintain_order=True)
            .drop_nulls()
            .first(),
            # role and parent from one run, so a context never pairs one run's role with another's parent
            pl.struct('eventRole', 'parentEvent').first().alias('role'),
            pl.col('eventAgreement').first(),
            pl.col('quoteFromPage').all(),
            pl.col('quoteWidened').all(),
            (pl.col('run').n_unique() / runs).alias('agreement'),
            *(pl.col(c).drop_nulls().mode().sort().first() for c in _STRUCTURE_COLUMNS),
            pl.col('cutCellJoined').any(),
            pl.col('tableNumber').drop_nulls().unique().sort().alias('votes'),
            pl.col('page_text').first(),
        )
        .unnest('role')
        .with_columns(
            tableNumber=pl
            .when(pl.col('votes').list.len() > 1)
            .then(
                pl.struct('emaProductNumber', 'smpcId', 'page', 'evidenceQuote', 'page_text', 'votes').map_elements(
                    lambda row: nearest_caption(row, orders), return_dtype=pl.String, skip_nulls=False
                )
            )
            .fill_null(pl.col('tableNumber'))
        )
        .select(_CONTEXT_COLUMNS)
        .sort(_CONTEXT_COLUMNS, nulls_last=True)
    )


_NOT_KNOWN = _BAND_RANK['not known']
_PERCENT_BANDS = ((10.0, 'very common'), (1.0, 'common'), (0.1, 'uncommon'), (0.01, 'rare'))


_ROLES = ('reaction', 'manifestation', 'grouping')
"""Event roles, the most specific first."""


def _role_rank() -> pl.Expr:
    """Rank of the context's role in :py:data:`_ROLES`; no role is a reaction."""
    return pl.col('eventRole').replace_strict(
        {role: rank for rank, role in enumerate(_ROLES)}, default=0, return_dtype=pl.Int64
    )


def _word_rank(column: str = 'frequencyWord') -> pl.Expr:
    """Rank of the band a frequency word states; the unknown spellings are ``not known``."""
    word = pl.col(column).str.strip_chars().str.to_lowercase()
    return (
        pl
        .when(word.is_in(['unknown', 'not known']) | word.str.contains('cannot be estimated'))
        .then(pl.lit(_NOT_KNOWN))
        .otherwise(word.replace_strict(_BAND_RANK, default=None, return_dtype=pl.Int64))
    )


def _percent_rank(percent: pl.Expr) -> pl.Expr:
    """Rank of the band a percentage falls in; none for a percentage of 0 or below."""
    chain = (
        pl
        .when(percent.is_null() | (percent <= 0))
        .then(pl.lit(None, dtype=pl.Int64))
        .when(percent >= _PERCENT_BANDS[0][0])
        .then(pl.lit(_BAND_RANK[_PERCENT_BANDS[0][1]]))
    )
    for threshold, band in _PERCENT_BANDS[1:]:
        chain = chain.when(percent >= threshold).then(pl.lit(_BAND_RANK[band]))
    return chain.otherwise(pl.lit(_BAND_RANK['very rare'])).cast(pl.Int64)


_BELOW_PREFIXES = ('<', '\u2264')
_BELOW = 0.999
"""A percentage stated as ``<`` or ``≤`` derives the band of the value just below it."""

_POPULATION_ENTRY = pl.Struct({
    'patientPopulation': pl.String,
    'treatmentDescription': pl.String,
    'frequencyCategory': pl.String,
    'frequencyPercent': pl.Float64,
    'frequencyPrefix': pl.String,
    'agreement': pl.Float64,
    'regimenType': pl.String,
    'regimenPartners': pl.List(pl.String),
    'source': pl.String,
    'dose': pl.String,
    'doseUnit': pl.String,
    'severityScope': pl.String,
    'attribution': pl.String,
    'isSubset': pl.Boolean,
    'study': pl.String,
    'outvoted': pl.Boolean,
    'treatmentFrom': pl.String,
    'sharedRate': pl.Boolean,
    'termAsWritten': pl.String,
    'footnotes': pl.List(pl.String),
})
_LEVEL_RANK = {level: rank for rank, level in enumerate(LEVELS)}
_ROW_ATTRIBUTION_ORDER = {attribution: rank for rank, attribution in enumerate(ATTRIBUTIONS)}


def _weighted_rank(frame: pl.DataFrame, keys: list[str], name: str) -> pl.DataFrame:
    """Per ``keys``, the band of ``rank`` with the largest maximum ``agreement``; ties go to the higher band.

    A band weighs the largest agreement of its contexts, not their sum, so one run splitting a statement into several
    contexts cannot outvote two runs. ``not known`` counts only when the group states no other band.
    """
    return (
        frame
        .filter(pl.col('rank').is_not_null())
        .group_by(*keys, 'rank')
        .agg(pl.col('agreement').max().round(6).alias('weight'))
        .with_columns(weight=pl.when(pl.col('rank') == _NOT_KNOWN).then(pl.lit(-1.0)).otherwise('weight'))
        .sort('weight', 'rank', descending=[True, False])
        .group_by(*keys, maintain_order=True)
        .agg(pl.col('rank').first().alias(name))
    )


def _regimen_key() -> pl.Expr:
    """The structured regimen of a context, so wordings of one regimen share an entry.

    The drug alone is one regimen; a combination is its partners and the doses its wording states; a comparator is its
    ``treatmentKey``; any other regimen is its type and partners, whatever its wording (Ibrance Table 4's cells read
    with the caption, or with the 4.8 opening the row copies, are one ``pooled`` entry).
    """
    doses = pl.col('treatmentKey').str.extract_all(r'\S*\d\S*').list.join(' ')
    regimen = pl.col('regimenType')
    partners = pl.col('regimenPartners').list.join('+')
    structured = pl.concat_str(regimen, partners, doses, separator='|', ignore_nulls=True)
    typed = pl.concat_str(regimen, partners, separator='|', ignore_nulls=True)
    return (
        pl
        .when(regimen.is_in(['alone', 'combination']))
        .then(structured)
        .when((regimen == 'comparator') | regimen.is_null())
        .then('treatmentKey')
        .otherwise(typed)
    )


def _dose_key() -> pl.Expr:
    return pl.concat_str(
        pl.col('dose').str.strip_chars().str.to_lowercase().fill_null(''),
        pl.col('doseUnit').str.strip_chars().str.to_lowercase().fill_null(''),
        separator='|',
    )


def _with_entry_columns(kept: pl.DataFrame) -> pl.DataFrame:
    """``kept`` with ``treatmentDescription`` the ``scopedTreatment``, and the columns an entry takes.

    A caption's regimen is "with" and its partners, null without: a caption's text is never a treatment.

    A column the contexts lack (a frame not labelled by :py:func:`.labels.label_contexts`) is empty.
    """
    empty = {
        'treatmentFrom': pl.lit(None, dtype=pl.String),
        'sharedRate': pl.lit(value=False),
        'termAsWritten': pl.lit(None, dtype=pl.String),
        'rowFootnotes': pl.lit(
            [], dtype=pl.List(pl.Struct({'marker': pl.String, 'text': pl.String, 'page': pl.Int64}))
        ),
    }
    framed = kept.with_columns(**{c: e for c, e in empty.items() if c not in kept.columns})
    if 'scopedTreatment' in kept.columns:
        # a caption is the table's title, not a treatment: its regimen is named by its partners
        partners = pl.col('regimenPartners').fill_null([])
        named = pl.when(partners.list.len() > 0).then(pl.lit('with ') + partners.list.join(' and '))
        framed = framed.with_columns(
            treatmentDescription=pl.when(pl.col('treatmentFrom') == 'caption').then(named).otherwise('scopedTreatment')
        )
    return framed


def _population_entries(kept: pl.DataFrame) -> pl.DataFrame:
    """One list of rate entries per product and event: one per population, study, regimen, severity, attribution, dose.

    Every context :py:func:`_voted_pages` keeps but a comparator arm's counts, whatever its attribution, severity or
    page vote (a shadowed context gives none); a subset of patients (``isSubset``) and the contexts that lose their
    page's vote (``outvoted``) are entries of their own, and so are rates of different studies (``study``, the one the
    quote names). Two different rates (the percentage, else the stated band) never share an entry; an entry without a
    percentage folds into one with a percentage and the same band and key. Labels that differ only in wording share an
    entry (see :py:func:`population_key`, :py:func:`treatment_key` and :py:func:`_regimen_key`), labelled as its most
    agreed context. The entry with neither
    population nor treatment folds into a labelled one with the same band, percentage, severity, attribution and dose.
    An ``unstated`` entry folds into an ``alone`` one with the same population and study as well (Kaftrio rash in
    females, 16.3%, read with and without "IVA/TEZ/ELX-treated patients"). A folded entry lends its agreement when
    larger.

    An all-grades entry's band is its stated word, else the band of its percentage. A severity-restricted entry's band
    is the band of its own percentage only (Ibrance "very common 0.1% (grade 4)" is uncommon), null for 0%; without a
    percentage the entry is dropped. A context whose scope comes from a folded ``severe`` or ``serious`` prefix (see
    :py:func:`.variants.variant_keys`) states its word for the scoped event itself, so that word is its band when it
    has no percentage (Truxima "serious viral infection", rare, folded into "viral infections").

    An entry's ``treatmentDescription`` is its contexts' ``scopedTreatment`` (the text that set the regimen, see
    :py:func:`.labels.label_contexts`). Its contexts give it the nearest ``treatmentFrom`` in
    :py:data:`.scopes.LEVELS` order, ``sharedRate`` when any has one, the first ``termAsWritten`` and ``footnotes``,
    the sorted texts of their row footnotes.
    """
    scope = ['severityScope', 'attribution', 'isSubset', 'outvoted', 'doseKey']
    keys = ['emaProductNumber', 'eventKey', 'populationKey', 'study', 'regimenKey', *scope, 'rateKey']
    same_rate = [*keys[:-1], 'frequencyCategory']
    value = ['emaProductNumber', 'eventKey', *scope, 'frequencyCategory', 'frequencyPercent']
    same_population = [*value, 'populationKey', 'study']
    contexts = (
        _with_entry_columns(kept)
        .filter(~pl.col('isComparator'))
        .with_columns(
            levelRank=pl.col('treatmentFrom').replace_strict(_LEVEL_RANK, default=None, return_dtype=pl.Int64),
            footnotes=pl.col('rowFootnotes').list.eval(pl.element().struct.field('text')),
            regimenKey=_regimen_key(),
            doseKey=_dose_key(),
            derivedRank=_percent_rank(pl.col('belowPercent')),
            outvoted=~pl.col('won').fill_null(value=False),
            rateKey=pl.coalesce(pl.col('frequencyPercent').cast(pl.String), pl.format('band {}', 'rank')),
            ownWord=(pl.col('severityScope') == 'all')
            | (
                pl.col('severityScope')
                != pl.col('severity').map_elements(severity_scope, return_dtype=pl.String, skip_nulls=False)
            ),
        )
        .sort(
            ['agreement', 'patientPopulation', 'treatmentDescription'],
            descending=[True, False, False],
            nulls_last=True,
            maintain_order=True,
        )
    )
    unlabelled = pl.col('patientPopulation').is_null() & pl.col('treatmentDescription').is_null()
    word_only = pl.col('frequencyPercent').is_null()
    scoped = (pl.col('severityScope') != 'all').fill_null(value=False)
    unstated = (pl.col('regimenType') == 'unstated').fill_null(value=False)
    alone = (pl.col('regimenType') == 'alone').fill_null(value=False)
    return (
        contexts
        .group_by(keys, maintain_order=True)
        .agg(
            *(
                pl.col(c).first()
                for c in ('patientPopulation', 'treatmentDescription', 'regimenType', 'regimenPartners', 'source')
            ),
            *(pl.col(c).first() for c in ('dose', 'doseUnit')),
            pl.col('frequencyPercent').max(),
            pl.col('frequencyPrefix').filter(pl.col('frequencyPercent') == pl.col('frequencyPercent').max()).first(),
            pl.col('agreement').max(),
            pl.col('derivedRank').min(),
            pl.col('treatmentFrom').sort_by('levelRank', nulls_last=True).first(),
            pl.col('sharedRate').any(),
            pl.col('termAsWritten').drop_nulls().first(),
            pl.col('footnotes').list.explode(keep_nulls=False, empty_as_null=False).unique().sort(),
        )
        .join(
            _weighted_rank(contexts.filter('ownWord'), keys, 'statedRank'),
            on=keys,
            how='left',
            nulls_equal=True,
            maintain_order='left',
        )
        .with_columns(
            rank=pl
            .when(scoped)
            .then(pl.coalesce('derivedRank', 'statedRank'))
            .otherwise(pl.coalesce('statedRank', 'derivedRank'))
        )
        .filter(pl.col('rank').is_not_null() | (scoped & pl.col('frequencyPercent').is_not_null()))
        .with_columns(
            frequencyCategory=pl.col('rank').replace_strict(
                dict(enumerate(BANDS)), default=None, return_dtype=pl.String
            )
        )
        .with_columns(
            folded=word_only & (~word_only).any().over(same_rate),
            wordAgreement=pl.col('agreement').filter(word_only).max().over(same_rate),
        )
        .filter(~pl.col('folded'))
        .with_columns(
            agreement=pl.when(word_only).then('agreement').otherwise(pl.max_horizontal('agreement', 'wordAgreement'))
        )
        .with_columns(
            folded=unlabelled & (~unlabelled).any().over(value),
            bareAgreement=pl.col('agreement').filter(unlabelled).max().over(value),
        )
        .filter(~pl.col('folded'))
        .with_columns(
            agreement=pl.when(unlabelled).then('agreement').otherwise(pl.max_horizontal('agreement', 'bareAgreement'))
        )
        .with_columns(
            folded=unstated & alone.any().over(same_population),
            unstatedAgreement=pl.col('agreement').filter(unstated).max().over(same_population),
        )
        .filter(~pl.col('folded'))
        .with_columns(
            agreement=pl.when(alone).then(pl.max_horizontal('agreement', 'unstatedAgreement')).otherwise('agreement')
        )
        .sort(
            ['agreement', 'rank', 'patientPopulation', 'treatmentDescription'],
            descending=[True, False, False, False],
            nulls_last=True,
            maintain_order=True,
        )
        .group_by('emaProductNumber', 'eventKey', maintain_order=True)
        .agg(pl.struct(*_POPULATION_ENTRY.to_schema()).alias('frequencyByPopulation'))
    )


_OTHER_ATTRIBUTIONS = ('class', 'component', 'other_product')


def _rated_attribution(kept: pl.DataFrame) -> pl.DataFrame:
    """``ratedAttribution`` of each product and event whose rates are all of another attribution.

    Its rates are its contexts that state a band or a percentage, of any severity, whatever their page vote, but a
    comparator arm's. When every one is ``class``, ``component`` or ``other_product``, ``ratedAttribution`` is the
    commonest of them, ties in the order of :py:data:`ATTRIBUTIONS` (Afstyla anaphylaxis: a bandless observed
    context beside a "rare" class statement, both severe).
    """
    keys = ['emaProductNumber', 'eventKey']
    rated = pl.col('rank').is_not_null() | pl.col('frequencyPercent').is_not_null()
    counts = (
        kept
        .filter(rated & ~pl.col('isComparator'))
        .group_by(*keys, 'attribution')
        .agg(pl.len().alias('count'))
        .with_columns(order=pl.col('attribution').replace_strict(_ROW_ATTRIBUTION_ORDER, return_dtype=pl.Int64))
    )
    return (
        counts
        .sort('count', 'order', descending=[True, False])
        .group_by(keys, maintain_order=True)
        .agg(
            pl.col('attribution').first().alias('ratedAttribution'),
            pl.col('attribution').is_in(_OTHER_ATTRIBUTIONS).all().alias('others'),
        )
        .filter('others')
        .drop('others')
    )


def _voted_pages(contexts: pl.DataFrame) -> pl.DataFrame:
    """The contexts that state a side effect, with ``pageAttribution``, ``rowAttribution`` and ``won``.

    Contexts without attribution (not side effects) and shadowed ones (``isShadowed``, an ``unstated`` context beside
    a regimen-typed table column of the same event) stay out: no vote, no row, no entry. On each product, SmPC, page
    and row key (``variantKey`` when present, else ``eventKey``, both set by :py:func:`label_contexts`; it becomes
    ``eventKey``, the context's own key ``termKey``) the vote of :py:func:`page_vote` sets the page's attribution;
    ``won`` marks the contexts of the winning family. Only those count for the row and its headline; the others still
    give rate entries and another regimen's band. A context stating nothing beside a combination (see
    :py:func:`_muted`) takes no part in the vote. ``termCanonical`` is filled over every context, as for the event
    key, before any leaves.

    The row is ``product`` when any page is; otherwise the attribution of the most pages, ties in the order
    ``component``, ``combination``, ``other_product``, ``class``.
    """
    page = ['emaProductNumber', 'smpcId', 'page', 'eventKey']
    row_key = pl.col('variantKey') if 'variantKey' in contexts.columns else pl.col('eventKey')
    keyed = (
        contexts
        .with_columns(termCanonical=filled_canonical(), termKey='eventKey')
        .with_columns(eventKey=row_key)
        .filter(pl.col('attribution').is_not_null() & ~pl.col('isShadowed'))
    )
    keyed = keyed.with_columns((_muted() if 'treatmentFrom' in keyed.columns else pl.lit(value=False)).alias('_muted'))
    votes = page_vote(keyed.filter(~pl.col('_muted')), page)
    rows = (
        votes
        .group_by('emaProductNumber', 'eventKey', 'pageAttribution')
        .agg(pl.len().alias('pageCount'))
        .with_columns(
            order=pl.col('pageAttribution').replace_strict(_ROW_ATTRIBUTION_ORDER, return_dtype=pl.Int64),
            pageCount=pl.when(pl.col('pageAttribution') == 'product').then(pl.lit(2**31)).otherwise('pageCount'),
        )
        .sort('pageCount', 'order', descending=[True, False])
        .group_by('emaProductNumber', 'eventKey', maintain_order=True)
        .agg(pl.col('pageAttribution').first().alias('rowAttribution'))
    )
    return (
        keyed
        .join(votes, on=page, how='left')
        .with_columns(won=(family() == pl.col('keptFamily')).fill_null(value=False) & ~pl.col('_muted'))
        .join(rows, on=['emaProductNumber', 'eventKey'], how='left')
        .drop('keptFamily', '_muted')
    )


def _muted() -> pl.Expr:
    """True for a ``product`` context stating nothing of its regimen that stays out of the vote; it still gives entries.

    It is ``unstated`` and no level gave it its treatment (``treatmentFrom`` null). It is muted when its product,
    SmPC, page, table key and row key also hold a ``combination`` context typed by the caption (a cell read without its
    table's caption: Revlimid Table 2 on p30), or when every context of the row stating a rate is ``combination``, at
    least one (Revlimid's p40 list of haemorrhagic disorders, whose banded rows are all from Table 2).
    """
    stated_nothing = (
        (pl.col('attribution') == 'product') & (pl.col('regimenType') == 'unstated') & pl.col('treatmentFrom').is_null()
    )
    combination = pl.col('attribution') == 'combination'
    cell = ['emaProductNumber', 'smpcId', 'page', context_table_key().fill_null(''), 'eventKey']
    captioned = (combination & (pl.col('treatmentFrom') == 'caption')).any().over(cell)
    banded = states_rate() & pl.col('attribution').is_in(['product', 'combination'])
    row = ['emaProductNumber', 'eventKey']
    all_combination = banded.any().over(row) & (banded & ~combination).not_().all().over(row)
    return (stated_nothing & (captioned | all_combination)).fill_null(value=False)


def _all_combination_table() -> pl.Expr:
    """True for a context in a table whose typed contexts are all ``combination``, at least one of them.

    A context's table is its product, SmPC and table key (:py:func:`.labels.context_table_key`: ``tableNumber``, else
    the "Table N" a v7 ``tableLocation`` starts with), so a continuation page of a numbered table is in that table
    (Cabometyx Table 3 on p15). The typed contexts are those stating a rate for a side effect
    (:py:func:`.labels.states_rate`) of the product or a combination with a ``regimenType`` other than ``unstated``;
    a negated or bandless combination mention types nothing (Libtayo's "was not observed"); comparator arms are not
    the drug's regimens and do not count (Revlimid's placebo column). A context without a table key is in no table:
    false (Isentress' prose beside its darunavir rash).
    """
    table = context_table_key()
    over = ('emaProductNumber', 'smpcId', table)
    regimen = pl.col('regimenType')
    typed = (
        (regimen != 'unstated')
        & ~pl.col('isComparator')
        & pl.col('attribution').is_in(['product', 'combination'])
        & states_rate()
    ).fill_null(value=False)
    other = typed & (regimen != 'combination').fill_null(value=False)
    return table.is_not_null() & typed.any().over(over) & ~other.any().over(over)


def _headline_flags() -> list[pl.Expr]:
    """``primary``: the contexts the headline votes on; ``fallback``: another regimen's, for when they state no band.

    Only the product's own contexts that win their page, on a ``product`` row, all grades, not a subset or comparator,
    nor from one of several listed regimens (``regimenAmbiguous``), are primary:

    1. with drug-alone data, the ``alone`` and main-regimen contexts, and the ``unstated`` ones except those in a table
       whose typed contexts are all ``combination`` (see :py:func:`_all_combination_table`): every context the label
       does not state as another regimen. ``combination``, ``sequence``, ``comparator`` and ``component`` contexts never
       vote, and ``pooled`` ones only as the fallback below;
    2. without, the main regimen's, ``pooled`` and ``unstated`` contexts;
    3. when the read returned nothing, the ``alone``, ``pooled`` and ``unstated`` contexts.

    A stated band of a primary context, in a table column or in prose, comes before a band derived from a percentage
    (see :py:func:`summary_frame`): Kalydeco's Table 4, captioned for ivacaftor alone, makes dizziness very common
    over the prose's 9.2%.

    The fallback contexts are the ``combination`` ones, all grades, not a subset, whether or not they win their page,
    of a ``combination`` row, or of a ``product`` row whose primary contexts name the event and none of whose own
    contexts states a band (Thalidomide syncope). On a drug-alone label, a ``product`` row with no eligible ``alone``
    or ``unstated`` own context but an eligible ``pooled`` one takes its own ``pooled`` ones (Talzenna's "patients
    receiving talazoparib in these clinical studies"). On a drug-alone label, a ``product`` row with a context of the
    product or the drug alone never takes a ``combination`` band: no headline rather than another regimen's (Sprycel
    decreased appetite, Opdivo's rows banded only in its combination tables), as on Capecitabine. A ``product`` row
    whose own rates are all severity-restricted has no headline.
    """
    ambiguous = pl.col('regimenAmbiguous').fill_null(value=False)
    eligible = (pl.col('severityScope') == 'all') & ~pl.col('isSubset') & ~pl.col('isComparator') & ~ambiguous
    regimen = pl.col('regimenType')
    event = ('emaProductNumber', 'eventKey')
    alone = pl.col('hasDrugAloneData')
    regimen_votes = (
        pl
        .when(alone)
        .then((regimen == 'alone') | pl.col('isMainRegimen') | ((regimen == 'unstated') & ~_all_combination_table()))
        .when(alone.not_())
        .then(pl.col('isMainRegimen') | regimen.is_in(['pooled', 'unstated']))
        .otherwise(regimen.is_in(['alone', 'pooled', 'unstated']))
    )
    own = (pl.col('attribution') == 'product') & pl.col('won')
    primary = ((pl.col('rowAttribution') == 'product') & own & eligible & regimen_votes).fill_null(value=False)
    banded = pl.col('rank').is_not_null() | pl.col('belowPercent').is_not_null()
    own_banded = (own & ~pl.col('isComparator') & banded).fill_null(value=False)
    bandless = (pl.col('rowAttribution') == 'product') & primary.any().over(event) & ~own_banded.any().over(event)
    own_eligible = (own & eligible).fill_null(value=False)
    own_pooled = own_eligible & (regimen == 'pooled').fill_null(value=False)
    pooled_only = (
        (pl.col('rowAttribution') == 'product')
        & alone.fill_null(value=False)
        & ~(own_eligible & regimen.is_in(['alone', 'unstated']).fill_null(value=False)).any().over(event)
        & own_pooled.any().over(event)
    )
    # a drug-alone label's product row never takes a combination band
    own_row = alone.fill_null(value=False) & ((pl.col('attribution') == 'product') | (regimen == 'alone')).fill_null(
        value=False
    ).any().over(event)
    return [
        primary.alias('primary'),
        (
            (
                ((pl.col('rowAttribution') == 'combination') | ((bandless | pooled_only) & ~own_row))
                & (pl.col('attribution') == 'combination')
                & eligible
            )
            | (pooled_only & own_pooled)
        )
        .fill_null(value=False)
        .alias('fallback'),
    ]


def _severe_band() -> pl.Expr:
    """True for the product's own context stating a band other than ``not known`` for some grades only.

    It is the product's, wins its page on a ``product`` row, and is no subset, comparator or one of several listed
    regimens; its ``severityScope`` is not ``all``. Revlimid Table 1's "Grade 3-4 ADRs" herpes zoster, common.
    """
    return (
        (pl.col('rowAttribution') == 'product')
        & (pl.col('attribution') == 'product')
        & pl.col('won')
        & (pl.col('severityScope') != 'all')
        & ~pl.col('isSubset')
        & ~pl.col('isComparator')
        & ~pl.col('regimenAmbiguous')
        & pl.col('rank').is_not_null()
        & (pl.col('rank') != _NOT_KNOWN)
    ).fill_null(value=False)


def _not_known_outranked() -> list[pl.Expr]:
    """A ``not known`` headline (stated, or post-marketing) gives way to any band a source states for the product.

    A band derived from the product's percentage comes first (the stated and post-marketing ranks are dropped), then
    the most frequent band of a :py:func:`_severe_band` context, which is a floor for all grades (it becomes the stated
    rank, quote and provenance). Revlimid's herpes zoster is "not known" in the post-marketing Table 6 and common in
    Table 1's grade 3-4 column: common.
    """
    not_known = (pl.col('statedRank') == _NOT_KNOWN) | (
        pl.col('statedRank').is_null() & pl.col('postmarketingRank').is_not_null()
    )
    derived = not_known & pl.col('derivedRank').is_not_null()
    severe = not_known & ~derived & pl.col('severeRank').is_not_null()
    return [
        pl.when(derived).then(None).when(severe).then('severeRank').otherwise('statedRank').alias('statedRank'),
        pl.when(derived | severe).then(None).otherwise('postmarketingRank').alias('postmarketingRank'),
        pl.when(severe).then('severeQuote').otherwise('statedQuote').alias('statedQuote'),
        pl.when(severe).then('severeFrom').otherwise('statedFrom').alias('statedFrom'),
    ]


def regimen_scope(partners: list[str] | None, treatment: str | None) -> str | None:
    """A regimen's display name: "with" and its partners, joined by "or" when the treatment joins two of them so.

    Keytruda "In combination with axitinib or lenvatinib" gives "with axitinib or lenvatinib"; Thalidomide
    "with melphalan and prednisone" keeps "and". Without partners, the treatment as worded.
    """
    if not partners:
        return treatment
    text = (treatment or '').lower()
    found = sorted((m.start(), m.end()) for p in partners for m in re.finditer(rf'\b{re.escape(p)}\b', text))
    either = any(re.search(r'\bor\b', text[a_end:b_start]) for (_, a_end), (b_start, _) in itertools.pairwise(found))
    return 'with ' + (' or ' if either else ' and ').join(partners)


def _fallback(kept: pl.DataFrame) -> pl.DataFrame:
    """Per product and event, the band of another regimen: its most agreed banded context's, ties to the higher band.

    ``combination`` contexts come before ``pooled`` ones. A stated word ranks before the band its percentage derives;
    ``not known`` only when no other band is stated. The regimen is named by :py:func:`regimen_scope` of the text that
    set it (``scopedTreatment``, else ``treatmentDescription``), a ``pooled`` one without partners ``pooled``.
    """
    rank = pl.coalesce('rank', _percent_rank(pl.col('belowPercent')))
    scoped = pl.col('scopedTreatment' if 'scopedTreatment' in kept.columns else 'treatmentDescription')
    return (
        kept
        .filter(pl.col('fallback'))
        .with_columns(fallbackRank=rank, fallbackStated=pl.col('rank').is_not_null())
        .filter(pl.col('fallbackRank').is_not_null())
        .with_columns(
            fallbackRegimen=pl
            .when((pl.col('regimenType') == 'pooled') & (pl.col('regimenPartners').list.len() == 0))
            .then(pl.lit('pooled'))
            .otherwise(
                pl.struct('regimenPartners', scoped.alias('treatment')).map_elements(
                    lambda r: regimen_scope(r['regimenPartners'], r['treatment']),
                    return_dtype=pl.String,
                    skip_nulls=False,
                )
            ),
            pooled=pl.col('attribution') != 'combination',
        )
        .with_columns(weight=pl.when(pl.col('fallbackRank') == _NOT_KNOWN).then(pl.lit(-1.0)).otherwise('agreement'))
        .sort('pooled', 'weight', 'fallbackRank', descending=[False, True, False], maintain_order=True)
        .group_by('emaProductNumber', 'eventKey', maintain_order=True)
        .agg(
            pl.col('fallbackRank').first(),
            pl.col('fallbackStated').first(),
            pl.col('fallbackRegimen').first(),
            pl.col('evidenceQuote').first().alias('fallbackQuote'),
            _provenance().first().alias('fallbackFrom'),
        )
    )


def _provenance() -> pl.Expr:
    """A context's ``treatmentFrom`` and ``sourceFrom``, as one struct."""
    return pl.struct('treatmentFrom', 'sourceFrom')


def _dosed_only(banded: pl.DataFrame) -> pl.DataFrame:
    """Per product and event, ``dosedOnly``: every banded headline context states a dose other than the label's usual.

    Only a product stating banded rates at two or more doses (no dose counts as one) has a usual dose: the commonest
    among its banded contexts. A context without a dose is never at another dose. Onbrez states its table without a
    dose and tremor at 600 microgram only.
    """
    dose = pl.col('dose').str.strip_chars().str.to_lowercase().str.replace(',', '.').fill_null('')
    usual = (
        banded
        .with_columns(doseKey=dose)
        .group_by('emaProductNumber', 'doseKey')
        .agg(pl.len().alias('count'))
        .with_columns(doses=pl.len().over('emaProductNumber'))
        .filter(pl.col('doses') > 1)
        .sort('count', 'doseKey', descending=[True, False])
        .group_by('emaProductNumber', maintain_order=True)
        .agg(pl.col('doseKey').first().alias('usualDose'))
    )
    return (
        banded
        .filter(pl.col('primary') | pl.col('fallback'))
        .with_columns(doseKey=dose)
        .join(usual, on='emaProductNumber', how='inner')
        .group_by('emaProductNumber', 'eventKey')
        .agg(((pl.col('doseKey') != '') & (pl.col('doseKey') != pl.col('usualDose'))).all().alias('dosedOnly'))
    )


CONFIDENCE_FEATURES = (
    'agreement',
    'tableContext',
    'role_manifestation',
    'role_grouping',
    'quoteFromPage',
    'n_pages',
)
"""The features of the confidence model (``eventRole`` reaction is the baseline), after the ``intercept``."""


def confidence_features(summary: pl.DataFrame, contexts: pl.DataFrame) -> pl.DataFrame:
    """The summary rows' ``emaProductNumber`` and ``eventKey`` and their numeric :py:data:`CONFIDENCE_FEATURES`.

    ``quoteFromPage`` is true when any context of the row has a page quote; ``eventKey`` is taken from the rows, or
    derived as :py:func:`label_contexts` does when a table lacks it.
    """
    keys = ['emaProductNumber', 'eventKey']
    rows = summary if 'eventKey' in summary.columns else summary.with_columns(eventKey=canonical_event_key())
    if 'variantKey' in contexts.columns:
        stated = contexts.with_columns(eventKey='variantKey')
    elif 'eventKey' in contexts.columns:
        stated = contexts
    else:
        stated = contexts.with_columns(eventKey=canonical_event_key())
    if 'quoteFromPage' not in stated.columns:
        stated = stated.with_columns(quoteFromPage=pl.lit(value=False))
    quoted = stated.group_by(keys).agg(pl.col('quoteFromPage').fill_null(value=False).any())
    return rows.join(quoted, on=keys, how='left').select(
        *keys,
        pl.col('agreement').fill_null(0.0).cast(pl.Float64),
        pl.col('tableContext').fill_null(value=False).cast(pl.Float64),
        *[
            (pl.col('eventRole') == role).fill_null(value=False).cast(pl.Float64).alias(f'role_{role}')
            for role in _ROLES[1:]
        ],
        pl.col('quoteFromPage').fill_null(value=False).cast(pl.Float64),
        pl.col('pages').list.len().cast(pl.Float64).alias('n_pages'),
    )


def apply_confidence(summary: pl.DataFrame, contexts: pl.DataFrame, coefficients: dict[str, float]) -> pl.DataFrame:
    """``summary`` with ``confidence`` the logistic of ``intercept`` plus each feature times its coefficient.

    A feature without a coefficient counts for nothing.
    """
    features = confidence_features(summary, contexts)
    logit = pl.lit(coefficients.get('intercept', 0.0)) + pl.sum_horizontal(
        pl.col(name) * coefficients.get(name, 0.0) for name in CONFIDENCE_FEATURES
    )
    scored = features.select('emaProductNumber', 'eventKey', confidence=1 / (1 + (-logit).exp()))
    return summary.drop('confidence').join(
        scored, on=['emaProductNumber', 'eventKey'], how='left', maintain_order='left'
    )


def summary_frame(
    contexts: pl.DataFrame, products: pl.DataFrame, confidence_model: dict[str, float] | None = None
) -> pl.DataFrame:
    """One row per product and event the labelled contexts state as a side effect, with whose it is.

    ``contexts`` are labelled (see :py:func:`label_contexts`); ``products`` holds ``hasDrugAloneData`` from the
    main-regimen read (null when the read returned nothing).

    Only the contexts of the family that wins each page's vote count (see :py:func:`_voted_pages`), and ``attribution``
    is the row's. ``frequencyCategory`` comes only from the primary contexts (see :py:func:`_headline_flags`): the band
    with the largest maximum ``agreement`` among the stated frequency words of those without a population, else among
    all their words, ties to the higher band and ``not known`` only when no other band is stated; ``not known`` when
    every one is post-marketing without a percentage; else derived from their highest percentage (a ``<`` or ``≤``
    percentage derives the band just below it). A ``combination`` row, or a ``product`` row whose own contexts
    state no band, takes another regimen's band (see :py:func:`_fallback`), named by ``frequencyCategoryRegimen``; null
    otherwise. No headline when every banded context is at another dose than the label's usual one (see
    :py:func:`_dosed_only`, Onbrez tremor at 600 microgram). A severity-restricted rate, a subset, a comparator arm,
    another product, a component or a class statement never sets it. A manifestation copied from its parent's cell
    states the parent's band (``parentBand``) only on a row where no ``product`` context of its own states a band, in
    words or as a percentage, of all grades outside a subset or comparator arm (Sprycel's footnote member "decreased
    appetite" is common, its grade 3/4 anaemia very common; Bonviva's dysphagia keeps its own uncommon), or whose own
    contexts give it no headline (Tecvayli's "confusional state" under encephalopathy is common, its own 1.2% a pooled
    rate). ``frequencyCategorySource`` is ``stated`` (a word or post-marketing) or ``derived``.

    A ``product`` row whose contexts stating a rate are all ``class``, ``component`` or ``other_product`` takes the
    commonest of those attributions (see :py:func:`_rated_attribution`) and no headline.

    ``frequencyByPopulation`` lists every rate but comparator arms, outvoted contexts' as entries of their own (see
    :py:func:`_population_entries`), most agreed first. The other columns come from the winning contexts on the pages
    whose attribution is the row's: ``categoryVariesBySmpc`` flags SmPCs stating different bands,
    ``categoryVariesByPopulation`` more than one stated band, ``not known`` aside. ``tableContext`` flags a context from
    a table. ``agreement`` is the contexts' ``eventAgreement``; ``unitKeys`` are the sorted keys of their units;
    ``evidenceQuote`` comes from the highest-``agreement`` primary context with the category, else the primary context
    with its percentage, else the fallback's, else the highest-``agreement``
    context. ``eventRole`` is the role with the largest single-context ``agreement``, ties to the more specific role;
    ``parentEvent`` is the commonest parent of the manifestation contexts, only when the role is ``manifestation``;
    ``manifestationOf`` lists every parent the manifestation contexts name, sorted, whatever the row's role (Amversio's
    table reaction vomiting is also a symptom of cerebral oedema).
    ``adverseEvent`` and ``termCanonical`` come from the contexts stating the row key itself, when any is in the row,
    so a folded variant never lends its name (Iscover "Neutropenia" keeps no canonical term rather than "Severe
    neutropenia"). ``quoteWidened`` is true when every context in the row has a widened quote (false for contexts
    without the column). ``treatmentFrom`` and ``sourceFrom`` are those of the context that set
    ``frequencyCategory``: the one whose quote a stated or derived band takes, the first primary context of a
    post-marketing band, the fallback's; null without a band (or for contexts without the columns).
    ``eventKey`` is the merge key, unique per product.
    ``confidence`` is null, or with a ``confidence_model`` its :py:func:`apply_confidence`.
    """
    reads = products.select('emaProductNumber', 'hasDrugAloneData').unique('emaProductNumber')
    if 'quoteWidened' not in contexts.columns:
        contexts = contexts.with_columns(quoteWidened=pl.lit(value=False))
    contexts = contexts.with_columns(
        pl.lit(None, dtype=pl.String).alias(c) for c in ('treatmentFrom', 'sourceFrom') if c not in contexts.columns
    )
    if 'regimenAmbiguous' not in contexts.columns:
        contexts = contexts.with_columns(regimenAmbiguous=pl.lit(value=False))
    if 'parentBand' not in contexts.columns:
        contexts = contexts.with_columns(parentBand=pl.lit(None, dtype=pl.String))
    if contexts.get_column('parentBand').is_not_null().any():
        # a member's parent band counts only for a row stating no band of the product's own that could head it (all
        # grades, no subset, no comparator), or whose own contexts give it no headline
        own_rank = _word_rank().is_not_null() | _percent_rank(pl.col('frequencyPercent')).is_not_null()
        headable = (pl.col('severityScope') == 'all') & ~pl.col('isSubset') & ~pl.col('isComparator')
        own_band = (
            ((pl.col('attribution') == 'product') & own_rank & headable)
            .fill_null(value=False)
            .any()
            .over('emaProductNumber', 'eventKey')
        )
        own = summary_frame(contexts.with_columns(parentBand=pl.lit(None, dtype=pl.String)), products)
        bandless = own.filter(pl.col('frequencyCategory').is_null()).select(
            'emaProductNumber', 'eventKey', _bandless=pl.lit(value=True)
        )
        contexts = (
            contexts
            .with_columns(_ownBand=own_band)
            .join(bandless, on=['emaProductNumber', 'eventKey'], how='left', maintain_order='left')
            .with_columns(parentBand=pl.when(~pl.col('_ownBand') | pl.col('_bandless')).then('parentBand'))
            .drop('_ownBand', '_bandless')
        )
    kept = (
        _voted_pages(contexts)
        .join(reads, on='emaProductNumber', how='left')
        .with_columns(
            rank=pl.coalesce(_word_rank(), _word_rank('parentBand')),
            belowPercent=pl
            .when(pl.col('frequencyPrefix').is_in(_BELOW_PREFIXES))
            .then(pl.col('frequencyPercent') * _BELOW)
            .otherwise(pl.col('frequencyPercent')),
            inRow=pl.col('won') & (pl.col('pageAttribution') == pl.col('rowAttribution')),
        )
        .with_columns(*_headline_flags())
        .with_columns(severe=_severe_band())
        .with_columns(
            main=pl.col('primary') & pl.col('patientPopulation').is_null(),
            derivable=pl.when('primary').then('belowPercent'),
        )
        .sort([c for c in _SUMMARY_ORDER if c in contexts.columns], nulls_last=True)
        .sort('agreement', descending=True, maintain_order=True)
    )
    keys = ['emaProductNumber', 'eventKey']
    banded = pl.col('rank').is_not_null() | pl.col('belowPercent').is_not_null()
    dosed = _dosed_only(kept.filter(banded))
    observed = (
        kept
        .filter('inRow')
        .join(_weighted_rank(kept.filter(pl.col('main')), keys, 'mainRank'), on=keys, how='left', maintain_order='left')
        .join(_weighted_rank(kept.filter('primary'), keys, 'anyRank'), on=keys, how='left', maintain_order='left')
    )
    per_smpc = observed.group_by(*keys, 'smpcId').agg(pl.col('rank').min())
    varies = per_smpc.group_by(keys).agg((pl.col('rank').drop_nulls().n_unique() > 1).alias('categoryVariesBySmpc'))
    main_rank = pl.col('rank').filter(pl.col('main')).min()
    stated = pl.coalesce(pl.col('mainRank').first(), pl.col('anyRank').first())
    primary = pl.col('primary')
    postmarketing = (
        primary.any()
        & (pl.col('source') == 'postmarketing').fill_null(value=False).filter(primary).all()
        & pl.col('frequencyPercent').filter(primary).is_null().all()
    )
    top_percent = pl.col('derivable').max()
    own_rank = pl.coalesce('statedRank', 'postmarketingRank', 'derivedRank')
    use_fallback = own_rank.is_null() & pl.col('fallbackRank').is_not_null()
    own_term = (pl.col('termKey') == pl.col('eventKey')) | (pl.col('termKey') != pl.col('eventKey')).all()
    stated_context = primary & (pl.col('rank') == stated) & (pl.col('main') | main_rank.is_null())
    derived_context = primary & (pl.col('derivable') == top_percent)
    severe = pl.col('severe')
    in_table = pl.col('tableLocation').is_not_null()
    summary = (
        observed
        .group_by(keys, maintain_order=True)
        .agg(
            pl
            .col('adverseEvent')
            .map_elements(display_term, return_dtype=pl.String)
            .filter(own_term & (in_table | ~(own_term & in_table).any()))
            .mode()
            .sort()
            .first(),
            pl.col('termCanonical').filter(own_term).drop_nulls().first(),
            pl.col('rowAttribution').first().alias('attribution'),
            stated.alias('statedRank'),
            pl.when(postmarketing).then(pl.lit(_NOT_KNOWN)).alias('postmarketingRank'),
            _percent_rank(top_percent).alias('derivedRank'),
            (pl.col('rank').filter(pl.col('rank') != _NOT_KNOWN).n_unique() > 1).alias('categoryVariesByPopulation'),
            pl.col('tableLocation').is_not_null().any().alias('tableContext'),
            pl.col('quoteWidened').fill_null(value=False).all(),
            pl
            .concat_list([
                pl.col('agreement').filter(_role_rank() == rank).max().fill_null(0.0) for rank in range(len(_ROLES))
            ])
            .list.arg_max()
            .alias('roleRank'),
            pl
            .col('parentEvent')
            .filter(pl.col('eventRole') == 'manifestation')
            .drop_nulls()
            .mode()
            .sort()
            .first()
            .alias('manifestationParent'),
            pl
            .col('parentEvent')
            .filter(pl.col('eventRole') == 'manifestation')
            .drop_nulls()
            .unique()
            .sort()
            .alias('manifestationOf'),
            pl.col('eventAgreement').max().alias('agreement'),
            pl.col('smpcId').unique().sort().alias('smpcIds'),
            pl.col('page').unique().sort().alias('pages'),
            pl.col('unitKeys').explode().unique().sort().alias('unitKeys'),
            pl.col('evidenceQuote').filter(stated_context).first().alias('statedQuote'),
            _provenance().filter(stated_context).first().alias('statedFrom'),
            _provenance().filter(primary).first().alias('postmarketingFrom'),
            pl.col('evidenceQuote').filter(derived_context).first().alias('derivedQuote'),
            _provenance().filter(derived_context).first().alias('derivedFrom'),
            pl.col('rank').filter(severe).min().alias('severeRank'),
            pl.col('evidenceQuote').filter(severe).sort_by(pl.col('rank').filter(severe)).first().alias('severeQuote'),
            _provenance().filter(severe).sort_by(pl.col('rank').filter(severe)).first().alias('severeFrom'),
            pl.col('evidenceQuote').first().alias('firstQuote'),
            pl.col('documentUrl').first(),
            pl.col('documentDate').first(),
        )
        .join(varies, on=keys, how='left')
        .join(dosed, on=keys, how='left')
        .join(_fallback(kept), on=keys, how='left')
        .join(_population_entries(kept), on=keys, how='left')
        .join(_rated_attribution(kept), on=keys, how='left')
        .with_columns(_not_known_outranked())
        .with_columns(
            otherRates=(pl.col('attribution') == 'product') & pl.col('ratedAttribution').is_not_null(),
        )
        .with_columns(
            pl.when('otherRates').then('ratedAttribution').otherwise('attribution').alias('attribution'),
            *(
                pl
                .when(pl.col('dosedOnly').fill_null(value=False) | pl.col('otherRates'))
                .then(None)
                .otherwise(c)
                .alias(c)
                for c in ('statedRank', 'postmarketingRank', 'derivedRank', 'fallbackRank')
            ),
        )
        .with_columns(
            pl.col('frequencyByPopulation').fill_null(pl.lit([], dtype=pl.List(_POPULATION_ENTRY))),
            rank=pl.when(use_fallback).then('fallbackRank').otherwise(own_rank),
            frequencyCategoryRegimen=pl.when(use_fallback).then('fallbackRegimen'),
            frequencyCategorySource=pl
            .when(pl.coalesce('statedRank', 'postmarketingRank').is_not_null())
            .then(pl.lit('stated'))
            .when(pl.col('derivedRank').is_not_null())
            .then(pl.lit('derived'))
            .when(use_fallback)
            .then(pl.when('fallbackStated').then(pl.lit('stated')).otherwise(pl.lit('derived'))),
            evidenceQuote=pl.coalesce(
                'statedQuote',
                'derivedQuote',
                pl.when(use_fallback).then('fallbackQuote'),
                'firstQuote',
            ),
            headlineFrom=pl
            .when(pl.col('statedRank').is_not_null())
            .then('statedFrom')
            .when(pl.col('postmarketingRank').is_not_null())
            .then('postmarketingFrom')
            .when(pl.col('derivedRank').is_not_null())
            .then('derivedFrom')
            .when(use_fallback)
            .then('fallbackFrom'),
            confidence=pl.lit(None, dtype=pl.Float64),
            eventRole=pl.col('roleRank').replace_strict(dict(enumerate(_ROLES)), return_dtype=pl.String),
        )
        .with_columns(parentEvent=pl.when(pl.col('eventRole') == 'manifestation').then('manifestationParent'))
        .with_columns(
            frequencyCategory=pl.col('rank').replace_strict(
                dict(enumerate(BANDS)), default=None, return_dtype=pl.String
            ),
        )
        .sort('emaProductNumber', 'adverseEvent', 'eventKey')
        .select(
            'emaProductNumber',
            'adverseEvent',
            'termCanonical',
            'attribution',
            'frequencyCategory',
            'frequencyCategoryRegimen',
            'frequencyByPopulation',
            'categoryVariesBySmpc',
            'agreement',
            'smpcIds',
            'pages',
            'unitKeys',
            'evidenceQuote',
            'documentUrl',
            'documentDate',
            'confidence',
            'frequencyCategorySource',
            'categoryVariesByPopulation',
            'tableContext',
            'eventRole',
            'parentEvent',
            'manifestationOf',
            'quoteWidened',
            pl.col('headlineFrom').struct.field('treatmentFrom'),
            pl.col('headlineFrom').struct.field('sourceFrom'),
            'eventKey',
        )
    )
    return summary if confidence_model is None else apply_confidence(summary, contexts, confidence_model)
