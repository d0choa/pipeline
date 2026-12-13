"""Build the side-effect layers from the extractions: grounded contexts, dropped contexts and the product summary."""

import polars as pl

from pts.transformers.clinical_mira.side_effects.grounding import ground, quote_from_page
from pts.transformers.clinical_mira.side_effects.terms import display_term, event_key, label_key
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
            'role': pl.String,
            'parent_event': pl.String,
            'contexts': pl.List(pl.Struct(dict.fromkeys(_CONTEXT_FIELDS, pl.String))),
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
    *('documentUrl', 'documentDate', 'eventAgreement', 'unitKeys', 'quoteFromPage'),
]
_SUMMARY_ORDER = [c for c in _CONTEXT_COLUMNS if c != 'quoteFromPage']
_SUMMARY_ORDER.insert(_SUMMARY_ORDER.index('evidenceQuote'), 'quoteFromPage')  # a model quote ahead of a page quote
_DROPPED_COLUMNS = [
    *('emaProductNumber', 'smpcId', 'page', 'run', 'adverseEvent', 'evidenceQuote', 'dropReason'),
    *('documentUrl', 'documentDate'),
]
_GROUNDING = pl.Struct({
    'dropReason': pl.String,
    'contextOnly': pl.Boolean,
    'quoteFromPage': pl.Boolean,
    'pageQuote': pl.String,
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


def _filled_canonical() -> pl.Expr:
    """``termCanonical``, or when null the most common one among the product's contexts stating the same event."""
    stated = pl.col('adverseEvent').map_elements(event_key, return_dtype=pl.String, skip_nulls=True)
    return pl.col('termCanonical').fill_null(
        pl.col('termCanonical').drop_nulls().mode().sort().first().over('emaProductNumber', stated)
    )


def _event_key() -> pl.Expr:
    """The merge key of the canonical term, or of the stated one when there is none.

    Fill ``termCanonical`` with :py:func:`_filled_canonical` first, so a context without one keys with the others.
    """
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
    from_page, page_quote = False, None
    if reason == 'no_quote' and row['eventRole'] == 'manifestation' and row['parentEvent']:
        found = quote_from_page(
            row['adverseEvent'],
            row['parentEvent'],
            row['page_text'],
            alt_text=row['page_text_alt'] or '',
            context_text=row['context_text'] or '',
            term_canonical=row['termCanonical'],
        )
        if found:
            (page_quote, context_only), reason, from_page = found, None, True
    return {'dropReason': reason, 'contextOnly': context_only, 'quoteFromPage': from_page, 'pageQuote': page_quote}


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
        .with_columns(pl.coalesce('pageQuote', 'evidenceQuote').alias('evidenceQuote'))
        .with_columns(
            page=pl.when(pl.col('contextOnly') & pl.col('dropReason').is_null()).then('context_page').otherwise('page')
        )
        .drop('page_text_alt', 'context_text', 'context_page', 'contextOnly', 'pageQuote')
        .join(document, on='emaProductNumber', how='left', maintain_order='left')
    )


def grounded_frames(
    extractions: pl.DataFrame, units: pl.DataFrame, manifest: pl.DataFrame, runs: int = RUNS
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """The contexts (see :py:func:`contexts_frame`) and the dropped contexts (see :py:func:`dropped_frame`).

    Grounds the extractions once, where calling the two functions grounds them twice.
    """
    grounded = _grounded(extractions, units, manifest)
    return _contexts_from(grounded, runs), _dropped_from(grounded)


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
    disagreeing.
    """
    return _contexts_from(_grounded(extractions, units, manifest), runs)


def _contexts_from(grounded_all: pl.DataFrame, runs: int) -> pl.DataFrame:
    grounded_columns = ['run', 'unit_key', *[c for c in grounded_all.columns if c not in ('run', 'unit_key')]]
    grounded = (
        grounded_all
        .filter(pl.col('dropReason').is_null())
        .with_columns(termCanonical=_filled_canonical())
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
            'eventRole',
            'parentEvent',
            'quoteFromPage',
            'evidenceQuote',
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
            # the model's quote over a page quote, so a context shows a page quote only when every run has one
            pl.col('evidenceQuote').sort_by('quoteFromPage', maintain_order=True).drop_nulls().first(),
            # role and parent from one run, so a context never pairs one run's role with another's parent
            pl.struct('eventRole', 'parentEvent').first().alias('role'),
            pl.col('eventAgreement').first(),
            pl.col('quoteFromPage').all(),
            (pl.col('run').n_unique() / runs).alias('agreement'),
        )
        .unnest('role')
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


def _word_rank() -> pl.Expr:
    """Rank of the band a frequency word states; the unknown spellings are ``not known``."""
    word = pl.col('frequencyWord').str.strip_chars().str.to_lowercase()
    return (
        pl
        .when(word.is_in(['unknown', 'not known']) | word.str.contains('cannot be estimated'))
        .then(pl.lit(_NOT_KNOWN))
        .otherwise(word.replace_strict(_BAND_RANK, default=None, return_dtype=pl.Int64))
    )


def _percent_rank(percent: pl.Expr) -> pl.Expr:
    """Rank of the band a percentage falls in."""
    chain = (
        pl
        .when(percent.is_null())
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
})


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


def _comparator() -> pl.Expr:
    """True when the context's treatment is a comparator arm."""
    pattern = r'^\s*(comparator\b|placebo\b|vehicle\b|soct?\b|standard of care|best supportive care)'
    return pl.col('treatmentDescription').str.strip_chars().str.to_lowercase().str.contains(pattern).fill_null(False)


def _subset() -> pl.Expr:
    """True when the context's rate counts a subset: a severity beyond all grades, or patients with another event.

    A manifestation quoted as a rate ``among patients with`` another reaction is a subset too, whatever its population.
    """
    severity = pl.col('severity').str.strip_chars().str.to_lowercase()
    population = pl.col('patientPopulation').str.strip_chars().str.to_lowercase()
    quote = pl.col('evidenceQuote').str.to_lowercase()
    overall = (
        r'^((all|any)( grades?)?|any severity|all severities|overall|total)$'
        r'|^(mostly|generally|usually|predominantly|majority)\b'
    )
    pattern = r'\b(who|that) (experienced|developed|had)\b|\bamong\b|\bwith (a|an) [\w -]*\b(reaction|event)s?\b'
    ordinary = r'\bhad (undergone|received|been|normal)\b'  # no look-around in the regex engine
    among = (pl.col('eventRole') == 'manifestation') & quote.str.contains(
        r'\bamong (patients|those|subjects) (with|who)\b'
    )
    return (
        (severity.is_not_null() & ~severity.str.contains(overall))
        | (population.str.contains(pattern) & ~population.str.contains(ordinary)).fill_null(False)
        | among.fill_null(False)
    )


def _population_entries(observed: pl.DataFrame) -> pl.DataFrame:
    """One list of frequency entries per product and event, one entry per population and treatment.

    Labels that differ only in wording share an entry (see :py:func:`label_key`), labelled as its most agreed context.
    The entry with neither label folds into a labelled one with the same band and percentage.
    """
    keys = ['emaProductNumber', 'eventKey', 'populationKey', 'treatmentKey']
    value = ['emaProductNumber', 'eventKey', 'frequencyCategory', 'frequencyPercent']
    contexts = (
        observed
        .filter(~_subset() & ~_comparator())
        .with_columns(
            populationKey=pl.col('patientPopulation').map_elements(label_key, return_dtype=pl.String),
            treatmentKey=pl.col('treatmentDescription').map_elements(label_key, return_dtype=pl.String),
            derivedRank=_percent_rank(pl.col('belowPercent')),
        )
        .sort(
            ['agreement', 'patientPopulation', 'treatmentDescription'],
            descending=[True, False, False],
            nulls_last=True,
            maintain_order=True,
        )
    )
    unlabelled = pl.col('patientPopulation').is_null() & pl.col('treatmentDescription').is_null()
    return (
        contexts
        .group_by(keys, maintain_order=True)
        .agg(
            pl.col('patientPopulation').first(),
            pl.col('treatmentDescription').first(),
            pl.col('frequencyPercent').max(),
            pl.col('frequencyPrefix').filter(pl.col('frequencyPercent') == pl.col('frequencyPercent').max()).first(),
            pl.col('agreement').max(),
            pl.col('derivedRank').min(),
        )
        .join(
            _weighted_rank(contexts, keys, 'statedRank'), on=keys, how='left', nulls_equal=True, maintain_order='left'
        )
        .with_columns(rank=pl.coalesce('statedRank', 'derivedRank'))
        .filter(pl.col('rank').is_not_null())
        .with_columns(
            frequencyCategory=pl.col('rank').replace_strict(
                dict(enumerate(BANDS)), default=None, return_dtype=pl.String
            )
        )
        .with_columns(
            folded=unlabelled & (~unlabelled).any().over(value),
            bareAgreement=pl.col('agreement').filter(unlabelled).max().over(value),
        )
        .filter(~pl.col('folded'))
        .with_columns(
            agreement=pl.when(unlabelled).then('agreement').otherwise(pl.max_horizontal('agreement', 'bareAgreement'))
        )
        .sort(
            ['agreement', 'rank', 'patientPopulation', 'treatmentDescription'],
            descending=[True, False, False, False],
            nulls_last=True,
            maintain_order=True,
        )
        .group_by('emaProductNumber', 'eventKey', maintain_order=True)
        .agg(
            pl.struct(
                *('patientPopulation', 'treatmentDescription', 'frequencyCategory', 'frequencyPercent'),
                *('frequencyPrefix', 'agreement'),
            ).alias('frequencyByPopulation')
        )
    )


def _observed_pages(contexts: pl.DataFrame) -> pl.DataFrame:
    """The observed contexts of the pages where the event is observed by agreement.

    On a page the event is observed when the maximum ``agreement`` of its observed contexts is at least that of its
    ``class_effect`` and ``other_product`` contexts there (observed wins ties); other assertions do not count against
    it. The canonical term is filled over every assertion, so the vote and the kept rows share one event key.

    A manifestation context also drops when its parent is not observed on the same page. The parent is voted on its
    stated term, not its merge key: it is not observed when its ``class_effect`` and ``other_product`` contexts there
    have a maximum ``agreement`` above its observed ones, or it has no observed context there.
    """
    page = ['emaProductNumber', 'smpcId', 'page', 'eventKey']
    assertion = pl.col('assertion')
    observed_max = pl.col('agreement').filter(assertion == 'observed').max()
    class_max = pl.col('agreement').filter(assertion.is_in(['class_effect', 'other_product'])).max()
    keyed = contexts.with_columns(termCanonical=_filled_canonical()).with_columns(eventKey=_event_key())
    votes = keyed.group_by(page).agg(keep=observed_max >= class_max)
    parents = (
        contexts
        .with_columns(parentKey=pl.col('adverseEvent').map_elements(event_key, return_dtype=pl.String, skip_nulls=True))
        .group_by(*page[:-1], 'parentKey')
        .agg(
            parentDropped=((observed_max.is_null() & class_max.is_not_null()) | (observed_max < class_max)).fill_null(
                value=False
            )
        )
    )
    return (
        keyed
        .filter(assertion == 'observed')
        .join(votes, on=page, how='left')
        .with_columns(
            parentKey=pl.when(pl.col('eventRole') == 'manifestation').then(
                pl.col('parentEvent').map_elements(event_key, return_dtype=pl.String, skip_nulls=True)
            )
        )
        .join(parents, on=[*page[:-1], 'parentKey'], how='left')
        .filter(pl.col('keep').fill_null(value=True) & ~pl.col('parentDropped').fill_null(value=False))
        .drop('keep', 'parentKey', 'parentDropped')
    )


def summary_frame(contexts: pl.DataFrame) -> pl.DataFrame:
    """One row per product and event stated as observed in at least one context.

    Only the pages where the event is observed by agreement count (see :py:func:`_observed_pages`).
    ``frequencyCategory`` is the band with the largest maximum ``agreement`` among the stated frequency words of the
    main contexts (no population, no treatment, not a subset), else among all contexts' words, ties to the higher band
    and ``not known`` only when no other band is stated;
    ``not known`` when every context is post-marketing without a percentage; else derived from the highest percentage
    of the contexts without a treatment that are not a subset (a ``<`` or ``≤`` percentage derives the band just below
    it). ``frequencyByPopulation`` lists one frequency per population and treatment, subset rates (a severity other than
    all grades, patients with another event) and comparator arms aside, most agreed first.
    ``frequencyCategorySource`` is ``stated`` or ``derived``. ``categoryVariesBySmpc`` flags SmPCs of the product
    stating different bands, ``categoryVariesByPopulation`` more than one stated band overall, ``not known`` aside.
    ``tableContext`` flags a context from a table. ``agreement`` is the contexts' ``eventAgreement``; ``unitKeys`` are
    the sorted keys of the units the observed contexts come from; ``evidenceQuote`` comes from the highest-``agreement``
    context with the category (or its percentage), else the highest-``agreement`` context. ``eventRole`` is the role
    with the largest single-context ``agreement``, ties to the more specific role;
    ``parentEvent`` is the commonest parent of the manifestation contexts, only when the role is
    ``manifestation``. ``eventKey`` is the merge key, unique per product.
    """
    no_treatment = pl.col('treatmentDescription').is_null()
    observed = (
        _observed_pages(contexts)
        .with_columns(
            rank=_word_rank(),
            belowPercent=pl
            .when(pl.col('frequencyPrefix').is_in(_BELOW_PREFIXES))
            .then(pl.col('frequencyPercent') * _BELOW)
            .otherwise(pl.col('frequencyPercent')),
            main=no_treatment & pl.col('patientPopulation').is_null() & ~_subset(),
        )
        .with_columns(derivable=pl.when(no_treatment & ~_subset()).then(pl.col('belowPercent')))
        .sort([c for c in _SUMMARY_ORDER if c in contexts.columns], nulls_last=True)
        .sort('agreement', descending=True, maintain_order=True)
    )
    keys = ['emaProductNumber', 'eventKey']
    observed = observed.join(
        _weighted_rank(observed.filter(pl.col('main')), keys, 'mainRank'), on=keys, how='left', maintain_order='left'
    ).join(_weighted_rank(observed, keys, 'anyRank'), on=keys, how='left', maintain_order='left')
    per_smpc = observed.group_by('emaProductNumber', 'eventKey', 'smpcId').agg(pl.col('rank').min())
    varies = per_smpc.group_by('emaProductNumber', 'eventKey').agg(
        (pl.col('rank').drop_nulls().n_unique() > 1).alias('categoryVariesBySmpc')
    )
    main_rank = pl.col('rank').filter(pl.col('main')).min()
    stated = pl.coalesce(pl.col('mainRank').first(), pl.col('anyRank').first())
    postmarketing = (pl.col('source') == 'postmarketing').fill_null(False).all() & pl.col(
        'frequencyPercent'
    ).is_null().all()
    top_percent = pl.col('derivable').max()
    return (
        observed
        .group_by('emaProductNumber', 'eventKey', maintain_order=True)
        .agg(
            pl
            .col('adverseEvent')
            .map_elements(display_term, return_dtype=pl.String)
            .filter(pl.col('tableLocation').is_not_null() | ~pl.col('tableLocation').is_not_null().any())
            .mode()
            .sort()
            .first(),
            pl.col('termCanonical').drop_nulls().first(),
            stated.alias('statedRank'),
            pl.when(postmarketing).then(pl.lit(_NOT_KNOWN)).alias('postmarketingRank'),
            _percent_rank(top_percent).alias('derivedRank'),
            (pl.col('rank').filter(pl.col('rank') != _NOT_KNOWN).n_unique() > 1).alias('categoryVariesByPopulation'),
            pl.col('tableLocation').is_not_null().any().alias('tableContext'),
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
            pl.col('eventAgreement').max().alias('agreement'),
            pl.col('smpcId').unique().sort().alias('smpcIds'),
            pl.col('page').unique().sort().alias('pages'),
            pl.col('unitKeys').explode().unique().sort().alias('unitKeys'),
            pl.coalesce(
                pl
                .col('evidenceQuote')
                .filter((pl.col('rank') == stated) & (pl.col('main') | main_rank.is_null()))
                .first(),
                pl.col('evidenceQuote').filter(pl.col('derivable') == top_percent).first(),
                pl.col('evidenceQuote').first(),
            ).alias('evidenceQuote'),
            pl.col('documentUrl').first(),
            pl.col('documentDate').first(),
        )
        .join(varies, on=['emaProductNumber', 'eventKey'], how='left')
        .join(_population_entries(observed), on=['emaProductNumber', 'eventKey'], how='left')
        .with_columns(
            pl.col('frequencyByPopulation').fill_null(pl.lit([], dtype=pl.List(_POPULATION_ENTRY))),
            rank=pl.coalesce('statedRank', 'postmarketingRank', 'derivedRank'),
            frequencyCategorySource=pl
            .when(pl.col('statedRank').is_not_null() | pl.col('postmarketingRank').is_not_null())
            .then(pl.lit('stated'))
            .when(pl.col('derivedRank').is_not_null())
            .then(pl.lit('derived')),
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
            'frequencyCategory',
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
            'eventKey',
        )
    )
