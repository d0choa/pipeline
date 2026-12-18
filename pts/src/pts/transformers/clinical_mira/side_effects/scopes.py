"""Scope statements carried over the contexts in page order, and the label-level regimen defaults."""

import polars as pl

from pts.transformers.clinical_mira.side_effects.structure import CLINICAL, POSTMARKETING, table_key_expr

LEVELS = ('row', 'footnote', 'column', 'caption', 'heading', 'section', 'main_regimen', 'indication')
"""Where a context's treatment or source can be stated, nearest first."""

_PAGE_SPAN = 10_000_000
"""Order key per page: a position on a page is below it."""
_SCOPES_DTYPE = pl.Struct({
    'scope_statements': pl.List(
        pl.Struct({'text': pl.String, 'treatment': pl.String, 'source': pl.String, 'applies_to': pl.String})
    )
})
SCOPES_SCHEMA = pl.Schema({
    'emaProductNumber': pl.String,
    'smpcId': pl.String,
    'page': pl.Int64,
    'scopeKey': pl.String,
    'appliesTo': pl.String,
    'text': pl.String,
    'treatment': pl.String,
    'source': pl.String,
    'agreement': pl.Float64,
    'level': pl.String,
    'tableKey': pl.String,
    'position': pl.Int64,
})
_DEFAULTS_SCHEMA = pl.Schema({'emaProductNumber': pl.String, 'mainRegimenText': pl.String, 'indicationText': pl.String})


def _searchable(text: pl.Expr) -> pl.Expr:
    """Text in NFKC, lower case, without soft hyphens and with spaces collapsed, to find one text in another."""
    return (
        text.str
        .normalize('NFKC')
        .str.replace_all('\u00ad', '', literal=True)
        .str.replace_all(r'\s+', ' ')
        .str.strip_chars()
        .str.to_lowercase()
    )


def _mode(column: str) -> pl.Expr:
    """The most frequent value, null included; ties take a stated value, then the sorted first."""
    return pl.col(column).fill_null('').mode().replace('', None).sort(nulls_last=True).first()


def _squashed(text: pl.Expr) -> pl.Expr:
    """:py:func:`_searchable` text without spaces and hyphens, so a word broken over a cell's lines is found."""
    return _searchable(text).str.replace_all(r'[\s-]+', '')


def _page_texts(units: pl.DataFrame) -> pl.DataFrame:
    """One searchable text per SmPC page, and its pdfium-order text squashed (``altText``, see :py:func:`_squashed`)."""
    alt = units['page_text_alt'] if 'page_text_alt' in units.columns else pl.lit(None, dtype=pl.String)
    return (
        units
        .with_columns(alt.alias('_alt'))
        .select(
            pl.col('smpc_id').alias('smpcId'),
            'page',
            _searchable(pl.col('page_text')).alias('pageText'),
            _squashed(pl.col('_alt').fill_null('')).alias('altText'),
        )
        .sort('smpcId', 'page', 'pageText')
        .unique(['smpcId', 'page'], keep='first')
    )


def scopes_frame(extractions: pl.DataFrame, units: pl.DataFrame, runs: int) -> pl.DataFrame:
    """The scope statements merged across runs, one row per product, SmPC, page, scope key and ``appliesTo``.

    ``scopeKey`` is the statement's searchable text and ``appliesTo`` the table key of a table number, else
    ``following text`` or ``section``. ``level`` is ``caption``, ``heading`` or ``section`` from it; a statement
    applying to anything else is dropped. ``text``, ``treatment`` and ``source`` are the most frequent over the runs,
    and ``agreement`` the share of the ``runs`` configured runs that give the statement. A statement whose text names
    both clinical trials and post-marketing data has no source. A statement is kept when at
    least half the runs give it. ``position`` is where the statement's text is in its unit's page text, or 0 (the top
    of the page) when it is not found.
    """
    applies = _searchable(pl.col('applies_to'))
    tables = table_key_expr(pl.col('applies_to'))
    merged = (
        extractions
        .filter(pl.col('output').is_not_null())
        .select('unit_key', 'run', pl.col('output').str.json_decode(_SCOPES_DTYPE).struct.field('scope_statements'))
        .explode('scope_statements')
        .filter(pl.col('scope_statements').is_not_null())
        .unnest('scope_statements')
        .join(units.select('unit_key', 'ema_product_number', 'smpc_id', 'page', 'page_text'), on='unit_key')
        .with_columns(
            level=pl
            .when(applies == 'section')
            .then(pl.lit('section'))
            .when(applies == 'following text')
            .then(pl.lit('heading'))
            .when(tables.is_not_null())
            .then(pl.lit('caption')),
            tableKey=tables,
            scopeKey=_searchable(pl.col('text')),
        )
        .filter(pl.col('level').is_not_null(), pl.col('scopeKey') != '')
        .select(
            pl.col('ema_product_number').alias('emaProductNumber'),
            pl.col('smpc_id').alias('smpcId'),
            'page',
            'scopeKey',
            pl.when(pl.col('level') == 'caption').then('tableKey').otherwise(applies).alias('appliesTo'),
            'run',
            pl.col('text').str.normalize('NFKC').str.replace_all(r'\s+', ' ').str.strip_chars(),
            pl.col('treatment').str.strip_chars().replace('', None),
            pl.when(~_both_sources(pl.col('scopeKey'))).then(pl.col('source')).alias('source'),
            'level',
            'tableKey',
            pl
            .col('page_text')
            .pipe(_searchable)
            .str.find(pl.col('scopeKey'), literal=True)
            .fill_null(0)
            .cast(pl.Int64)
            .alias('position'),
        )
    )
    return (
        merged
        .group_by('emaProductNumber', 'smpcId', 'page', 'scopeKey', 'appliesTo')
        .agg(
            _mode('text'),
            _mode('treatment'),
            _mode('source'),
            (pl.col('run').n_unique() / runs).alias('agreement'),
            pl.col('level').first(),
            pl.col('tableKey').first(),
            pl.col('position').min(),
        )
        .filter(pl.col('agreement') >= 0.5)
        .select(SCOPES_SCHEMA.names())
        .cast(SCOPES_SCHEMA)
        .sort('emaProductNumber', 'smpcId', 'page', 'position', 'scopeKey', 'appliesTo')
    )


def _order(page: pl.Expr, position: pl.Expr) -> pl.Expr:
    return page.cast(pl.Int64) * _PAGE_SPAN + position.cast(pl.Int64)


def _statements(scopes: pl.DataFrame, level: str, *, by: list[str]) -> pl.DataFrame:
    """One statement per place for a level, the higher agreement then the sorted first text taken."""
    return (
        scopes
        .filter(pl.col('level') == level)
        .with_columns(_order(pl.col('page'), pl.col('position')).alias('_order'))
        .sort([*by, '_order', 'agreement', 'scopeKey'], descending=[*[False] * len(by), False, True, False])
        .unique([*by, '_order'], keep='first', maintain_order=True)
        .select(*by, '_order', 'treatment', 'source')
        .sort('_order')
    )


def _both_sources(text: pl.Expr) -> pl.Expr:
    """True for a text naming both clinical trials and post-marketing data.

    Pass it :py:func:`_searchable`, so a line break inside "clinical studies" does not hide one.
    """
    return text.str.contains(f'(?i){POSTMARKETING.pattern}') & text.str.contains(f'(?i){CLINICAL.pattern}')


def _caption_source(caption: pl.Expr) -> pl.Expr:
    """The source a caption names; null when it names none, or both."""
    return (
        pl
        .when(_both_sources(caption))
        .then(pl.lit(None, dtype=pl.String))
        .when(caption.str.contains(f'(?i){POSTMARKETING.pattern}'))
        .then(pl.lit('postmarketing'))
        .when(caption.str.contains(f'(?i){CLINICAL.pattern}'))
        .then(pl.lit('clinical_trial'))
    )


def _carry(
    frame: pl.DataFrame, scopes: pl.DataFrame, level: str, field: str, name: str, *, by: list[str], strategy: str
) -> pl.DataFrame:
    """``frame`` with ``name``, the ``field`` of the nearest ``level`` statement stating one, and ``_<name>Order``."""
    stated = _statements(scopes.filter(pl.col(field).is_not_null()), level, by=by).select(
        *by, pl.col('_order').alias(f'_{name}Order'), pl.col(field).alias(name)
    )
    return frame.join_asof(
        stated,
        left_on='_order',
        right_on=f'_{name}Order',
        by=by,
        strategy=strategy,  # ty: ignore[invalid-argument-type]
        # both sides are sorted by order, so sorted within each group
        check_sortedness=False,
    )


def carry_scopes(contexts: pl.DataFrame, scopes: pl.DataFrame, units: pl.DataFrame) -> pl.DataFrame:
    """``contexts`` with the treatment and source each level states for them.

    Each SmPC is read in ``(page, position)`` order. A context's position is where its ``evidenceQuote`` is in its
    page text; else where it is in the page's pdfium-order text (``page_text_alt``, which keeps a cell's lines
    together; both squashed), scaled to the page text's length; else the end of the page. pdfplumber interleaves the
    lines of multi-line cells, so Invega p11's cell quotes are found only in the pdfium text. Treatment and source
    are carried apart: a statement stating only one replaces only that one. For each, a context takes:
    - the latest ``section`` statement at or before it;
    - the latest ``heading`` statement at or before it with no ``section`` statement between the two;
    - its own ``tableCaption``, else a ``caption`` statement with its table key in the same SmPC: the latest before
      it, else the first after it (a paragraph after the table). A source the own caption does not name comes from
      the statements.

    A caption or statement naming both clinical trials and post-marketing data states no source, and an own caption
    naming both takes no statement's source either.

    Adds ``footnoteText`` (the first row footnote's text), ``columnText`` (the column header), ``captionText``,
    ``headingText`` and ``sectionText`` (the statements' treatments, or the model's own caption), and
    ``captionSource``, ``headingSource`` and ``sectionSource`` (the statements' sources, or the model's caption read
    by :py:data:`.structure.POSTMARKETING` and :py:data:`.structure.CLINICAL`).
    """
    smpc = ['emaProductNumber', 'smpcId']
    quote = _searchable(pl.col('evidenceQuote'))
    squashed = _squashed(pl.col('evidenceQuote'))
    in_alt = pl.when(squashed != '').then(pl.col('altText').str.find(squashed, literal=True))
    scaled = (
        in_alt * pl.col('pageText').str.len_bytes() / pl.col('altText').str.len_bytes().clip(lower_bound=1)
    ).floor()
    placed = (
        contexts
        .with_row_index('_row')
        .join(_page_texts(units), on=['smpcId', 'page'], how='left')
        .with_columns(
            _order(
                pl.col('page'),
                pl.coalesce(
                    pl.col('pageText').str.find(quote, literal=True),
                    scaled.cast(pl.Int64),
                    pl.col('pageText').str.len_bytes(),
                    pl.lit(0),
                ),
            ).alias('_order'),
            table_key_expr(pl.col('tableNumber')).alias('_tableKey'),
        )
        .drop('pageText', 'altText')
        .sort('_order')
    )
    table = [*smpc, '_tableKey']
    keyed = pl.col('_tableKey').is_not_null()
    own = pl.col('tableCaption').is_not_null()
    caption = _searchable(pl.col('tableCaption'))
    captions = scopes.rename({'tableKey': '_tableKey'})
    carried = placed
    for field, kind in (('treatment', 'Text'), ('source', 'Source')):
        carried = (
            carried
            .pipe(_carry, scopes, 'section', field, f'section{kind}', by=smpc, strategy='backward')
            .pipe(_carry, scopes, 'heading', field, f'_heading{kind}', by=smpc, strategy='backward')
            .pipe(_carry, captions, 'caption', field, f'_before{kind}', by=table, strategy='backward')
            .pipe(_carry, captions, 'caption', field, f'_after{kind}', by=table, strategy='forward')
            .with_columns(
                # a section statement ends the heading before it
                pl
                .when(
                    pl.col(f'_section{kind}Order').is_null()
                    | (pl.col(f'__heading{kind}Order') > pl.col(f'_section{kind}Order'))
                )
                .then(pl.col(f'_heading{kind}'))
                .alias(f'heading{kind}'),
                pl.when(keyed).then(pl.coalesce(f'_before{kind}', f'_after{kind}')).alias(f'_caption{kind}'),
            )
        )
    return (
        carried
        .with_columns(
            footnoteText=pl.col('rowFootnotes').list.first().struct.field('text'),
            columnText=pl.col('columnHeader'),
            captionText=pl.when(own).then(pl.col('tableCaption')).otherwise(pl.col('_captionText')),
            # an own caption naming both sources states none: no statement's source fills it
            captionSource=pl
            .when(own & _both_sources(caption))
            .then(pl.lit(None, dtype=pl.String))
            .otherwise(pl.coalesce(pl.when(own).then(_caption_source(caption)), '_captionSource')),
        )
        .sort('_row')
        .select(
            *contexts.columns,
            'footnoteText',
            'columnText',
            'captionText',
            'headingText',
            'sectionText',
            'captionSource',
            'headingSource',
            'sectionSource',
        )
    )


def label_defaults(products: pl.DataFrame) -> pl.DataFrame:
    """The regimen a product's label states for the whole section, one row per product.

    ``mainRegimenText`` is ``studiedWith`` on a label without drug-alone data; drug-alone data beside other regimens
    do not say which rows are which. ``indicationText`` is the 4.1 regimen of a combination-only read on a label
    without drug-alone data (D54: such a read changes nothing on a drug-alone label), ``monotherapy`` for a
    monotherapy-only read, else null.
    """
    no_drug_alone = pl.col('hasDrugAloneData').eq(other=False).fill_null(value=False)
    return products.select(
        'emaProductNumber',
        mainRegimenText=pl.when(no_drug_alone).then(pl.col('studiedWith')),
        indicationText=pl
        .when(pl.col('indicationCombinationOnly').fill_null(value=False) & no_drug_alone)
        .then(pl.col('indicationRegimen'))
        .when(pl.col('indicationMonotherapyOnly').fill_null(value=False))
        .then(pl.lit('monotherapy')),
    ).cast(dict(_DEFAULTS_SCHEMA))
