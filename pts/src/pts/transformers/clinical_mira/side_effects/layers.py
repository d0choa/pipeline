"""Build the side-effect layers from the extractions: grounded contexts, dropped contexts and the product summary."""

import polars as pl

from pts.transformers.clinical_mira.side_effects.grounding import ground
from pts.transformers.clinical_mira.side_effects.terms import display_term, event_key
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
)
_OUTPUT_DTYPE = pl.Struct({
    'adverse_events': pl.List(
        pl.Struct({
            'adverse_event': pl.String,
            'term_canonical': pl.String,
            'assertion': pl.String,
            'contexts': pl.List(pl.Struct(dict.fromkeys(_CONTEXT_FIELDS, pl.String))),
        })
    )
})
_RENAMES = {
    'ema_product_number': 'emaProductNumber',
    'smpc_id': 'smpcId',
    'adverse_event': 'adverseEvent',
    'term_canonical': 'termCanonical',
    'frequency_prefix': 'frequencyPrefix',
    'frequency_unit': 'frequencyUnit',
    'frequency_word': 'frequencyWord',
    'dose_unit': 'doseUnit',
    'treatment_description': 'treatmentDescription',
    'patient_population': 'patientPopulation',
    'table_location': 'tableLocation',
    'evidence_quote': 'evidenceQuote',
    'frequency_percent': 'frequencyPercent',
}
_CONTEXT_COLUMNS = [
    *('emaProductNumber', 'smpcId', 'page', 'adverseEvent', 'termCanonical', 'assertion', 'source'),
    *('frequencyPercent', 'frequencyPrefix', 'frequencyUnit', 'frequencyWord', 'severity', 'dose', 'doseUnit'),
    *('treatmentDescription', 'patientPopulation', 'tableLocation', 'evidenceQuote', 'agreement'),
    *('documentUrl', 'documentDate', 'eventAgreement', 'unitKeys'),
]
_DROPPED_COLUMNS = [
    *('emaProductNumber', 'smpcId', 'page', 'run', 'adverseEvent', 'evidenceQuote', 'dropReason'),
    *('documentUrl', 'documentDate'),
]
_GROUNDING = pl.Struct({'dropReason': pl.String, 'contextOnly': pl.Boolean})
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


def _event_key() -> pl.Expr:
    """The merge key of the canonical term, or of the stated one when there is none."""
    return pl.coalesce('termCanonical', 'adverseEvent').map_elements(event_key, return_dtype=pl.String, skip_nulls=True)


def _ground(row: dict) -> dict:
    reason, context_only = ground(
        row['adverseEvent'],
        row['evidenceQuote'],
        row['page_text'],
        alt_text=row['page_text_alt'] or '',
        context_text=row['context_text'] or '',
        term_canonical=row['termCanonical'],
    )
    return {'dropReason': reason, 'contextOnly': context_only}


def _grounded(extractions: pl.DataFrame, units: pl.DataFrame, manifest: pl.DataFrame) -> pl.DataFrame:
    """One row per extracted context with its unit, document metadata and ``dropReason`` (null when grounded).

    A context grounded on the unit's context page only takes that page as its ``page``.
    """
    parsed = (
        extractions
        .filter(pl.col('output').is_not_null())
        .select('unit_key', 'run', pl.col('output').str.json_decode(_OUTPUT_DTYPE).struct.field('adverse_events'))
        .explode('adverse_events')
        .filter(pl.col('adverse_events').is_not_null())
        .unnest('adverse_events')
        .explode('contexts', empty_as_null=True)
        .unnest('contexts')
    )
    document = manifest.select('emaProductNumber', 'documentUrl', 'documentDate').unique(
        'emaProductNumber', keep='first', maintain_order=True
    )
    return (
        parsed
        .join(units, on='unit_key', how='inner')
        .rename(_RENAMES)
        .with_columns(
            pl.col('frequencyPercent').str.replace(',', '.').cast(pl.Float64, strict=False),
            pl
            .struct('adverseEvent', 'evidenceQuote', 'termCanonical', 'page_text', 'page_text_alt', 'context_text')
            .map_elements(_ground, return_dtype=_GROUNDING, skip_nulls=False)
            .alias('grounding'),
        )
        .unnest('grounding')
        .with_columns(
            page=pl.when(pl.col('contextOnly') & pl.col('dropReason').is_null()).then('context_page').otherwise('page')
        )
        .drop('page_text_alt', 'context_text', 'context_page', 'contextOnly')
        .join(document, on='emaProductNumber', how='left')
    )


def dropped_frame(extractions: pl.DataFrame, units: pl.DataFrame, manifest: pl.DataFrame) -> pl.DataFrame:
    """The contexts whose quote did not ground their event, one row per run, with the failed quote and the reason."""
    return (
        _grounded(extractions, units, manifest)
        .filter(pl.col('dropReason').is_not_null())
        .select(_DROPPED_COLUMNS)
        .sort(_DROPPED_COLUMNS)
    )


def contexts_frame(
    extractions: pl.DataFrame, units: pl.DataFrame, manifest: pl.DataFrame, runs: int = RUNS
) -> pl.DataFrame:
    """The grounded contexts merged across runs.

    Contexts agreeing on event, frequency, severity, dose, treatment, population, source, assertion and SmPC are
    one row, whose ``agreement`` is the share of the ``runs`` configured runs that produced it;
    ``eventAgreement`` is the share naming the event on the product, whatever its context. Runs without output count as
    disagreeing.
    """
    grounded_all = _grounded(extractions, units, manifest)
    grounded_columns = ['run', 'unit_key', *[c for c in grounded_all.columns if c not in ('run', 'unit_key')]]
    grounded = (
        grounded_all
        .filter(pl.col('dropReason').is_null())
        .with_columns(eventKey=_event_key())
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
        }
    ]
    return (
        grounded
        .group_by(key, maintain_order=True)
        .agg(
            pl.col('page').first(),
            pl.col('unit_key').unique().sort().alias('unitKeys'),
            pl.col('adverseEvent').mode().sort().first(),
            *first,
            pl.col('eventAgreement').first(),
            (pl.col('run').n_unique() / runs).alias('agreement'),
        )
        .select(_CONTEXT_COLUMNS)
        .sort(_CONTEXT_COLUMNS, nulls_last=True)
    )


def summary_frame(contexts: pl.DataFrame) -> pl.DataFrame:
    """One row per product and event stated as observed in at least one context.

    ``frequencyCategory`` is the highest band among the stated frequency words (never derived from a percentage);
    ``categoryVariesBySmpc`` flags SmPCs of the product stating different bands. ``agreement`` is the contexts'
    ``eventAgreement``; ``unitKeys`` are the sorted keys of the units the observed contexts come from; ``evidenceQuote``
    comes from the context with the highest ``agreement``.
    """
    observed = (
        contexts
        .filter(pl.col('assertion') == 'observed')
        .with_columns(
            eventKey=_event_key(),
            rank=pl.col('frequencyWord').str.strip_chars().str.to_lowercase().replace_strict(_BAND_RANK, default=None),
        )
        .sort([c for c in _CONTEXT_COLUMNS if c in contexts.columns], nulls_last=True)
        .sort('agreement', descending=True, maintain_order=True)
    )
    per_smpc = observed.group_by('emaProductNumber', 'eventKey', 'smpcId').agg(pl.col('rank').min())
    varies = per_smpc.group_by('emaProductNumber', 'eventKey').agg(
        (pl.col('rank').drop_nulls().n_unique() > 1).alias('categoryVariesBySmpc')
    )
    return (
        observed
        .group_by('emaProductNumber', 'eventKey', maintain_order=True)
        .agg(
            pl.col('adverseEvent').map_elements(display_term, return_dtype=pl.String).mode().sort().first(),
            pl.col('termCanonical').drop_nulls().first(),
            pl.col('rank').min().alias('rank'),
            pl.col('eventAgreement').max().alias('agreement'),
            pl.col('smpcId').unique().sort().alias('smpcIds'),
            pl.col('page').unique().sort().alias('pages'),
            pl.col('unitKeys').explode().unique().sort().alias('unitKeys'),
            pl.col('evidenceQuote').first(),
            pl.col('documentUrl').first(),
            pl.col('documentDate').first(),
        )
        .join(varies, on=['emaProductNumber', 'eventKey'], how='left')
        .with_columns(
            frequencyCategory=pl.col('rank').replace_strict(
                dict(enumerate(BANDS)), default=None, return_dtype=pl.String
            ),
            confidence=pl.lit(None, dtype=pl.Float64),
        )
        .sort('emaProductNumber', 'adverseEvent', 'eventKey')
        .select(
            'emaProductNumber',
            'adverseEvent',
            'termCanonical',
            'frequencyCategory',
            'categoryVariesBySmpc',
            'agreement',
            'smpcIds',
            'pages',
            'unitKeys',
            'evidenceQuote',
            'documentUrl',
            'documentDate',
            'confidence',
        )
    )
