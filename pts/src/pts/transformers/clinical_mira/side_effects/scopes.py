"""Scope statements carried over the contexts in page order, and the label-level regimen defaults."""

import re
import unicodedata
from collections.abc import Collection

import polars as pl

from pts.transformers.clinical_mira.side_effects.regimens import names_several_regimens, regimen_candidate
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


_PREFIX = 40
"""How many characters of a statement's text are enough to find it when the whole text is not on its page."""


def _position(page: pl.Expr, alt: pl.Expr, following: pl.Expr) -> pl.Expr:
    """Where a statement's ``scopeKey`` is in the searchable ``page`` text (see :py:func:`scopes_frame`)."""
    key = pl.col('scopeKey')
    squashed = key.str.replace_all(r'[\s-]+', '')
    in_alt = pl.when(squashed != '').then(alt.str.find(squashed, literal=True))
    scaled = (in_alt * page.str.len_bytes() / alt.str.len_bytes().clip(lower_bound=1)).floor().cast(pl.Int64)
    return pl.coalesce(
        page.str.find(key, literal=True),
        page.str.find(key.str.slice(0, _PREFIX), literal=True),
        scaled,
        pl.when(following).then(page.str.len_bytes()).otherwise(0),
    ).cast(pl.Int64)


def scopes_frame(extractions: pl.DataFrame, units: pl.DataFrame, runs: int) -> pl.DataFrame:
    """The scope statements merged across runs, one row per product, SmPC, page, scope key and ``appliesTo``.

    ``scopeKey`` is the statement's searchable text and ``appliesTo`` the table key of a table number, else
    ``following text`` or ``section``. ``level`` is ``caption``, ``heading`` or ``section`` from it; a statement
    applying to anything else is dropped. A statement disclaiming the rates as the treatment's own (Opdivo "may not
    be fully attributable to nivolumab alone or in combination …") states no treatment. ``text``, ``treatment`` and
    ``source`` are the most frequent over the runs, and ``agreement`` the share of the ``runs`` configured runs that
    give the statement. A statement whose text names both clinical trials and post-marketing data has no source. A
    statement is kept when at least half the runs give it. ``position`` is where the statement's text is in its
    unit's page text: the whole text, else its first :py:data:`_PREFIX` characters, else where it is in the page's
    pdfium-order text (squashed, scaled to the page text's length). Not found, a ``following text`` statement is at
    the end of its page, so it never applies to the text above it; any other is at the top (0).
    """
    applies = _searchable(pl.col('applies_to'))
    tables = table_key_expr(pl.col('applies_to'))
    alt = units['page_text_alt'] if 'page_text_alt' in units.columns else pl.lit(None, dtype=pl.String)
    page = _searchable(pl.col('page_text'))
    alt_text = _squashed(pl.col('_alt').fill_null(''))
    merged = (
        extractions
        .filter(pl.col('output').is_not_null())
        .select('unit_key', 'run', pl.col('output').str.json_decode(_SCOPES_DTYPE).struct.field('scope_statements'))
        .explode('scope_statements')
        .filter(pl.col('scope_statements').is_not_null())
        .unnest('scope_statements')
        .join(
            units.with_columns(_alt=alt).select(
                'unit_key', 'ema_product_number', 'smpc_id', 'page', 'page_text', '_alt'
            ),
            on='unit_key',
        )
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
            pl
            .when(~_disclaims(pl.col('scopeKey')))
            .then(pl.col('treatment').str.strip_chars().replace('', None))
            .alias('treatment'),
            pl.when(~_both_sources(pl.col('scopeKey'))).then(pl.col('source')).alias('source'),
            'level',
            'tableKey',
            _position(page, alt_text, pl.col('level') == 'heading').alias('position'),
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


_DISCLAIMER = r'\bnot (?:be )?(?:fully |entirely |solely )?attributable\b'
"""A statement that the rates may not be the treatment's own: Opdivo "may not be fully attributable to nivolumab
alone or in combination with other therapeutic agents"."""


def _disclaims(text: pl.Expr) -> pl.Expr:
    """True for a statement disclaiming that the rates are the treatment's own: it states no treatment."""
    return text.str.contains(_DISCLAIMER)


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
        .select(*by, '_order', 'treatment', 'source', *(['text'] if 'text' in scopes.columns else []))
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
    frame: pl.DataFrame,
    scopes: pl.DataFrame,
    level: str,
    field: str,
    name: str,
    *,
    by: list[str],
    strategy: str,
    stated_only: bool = True,
) -> pl.DataFrame:
    """``frame`` with ``name``, the ``field`` of the nearest ``level`` statement, and ``_<name>Order``.

    The nearest statement stating the ``field``; with ``stated_only`` false, the nearest statement, which may state
    none.
    """
    candidates = scopes.filter(pl.col(field).is_not_null()) if stated_only else scopes
    statements = _statements(candidates, level, by=by)
    said = [pl.col('text').alias(f'_{name}Said')] if field == 'treatment' and 'text' in statements.columns else []
    stated = statements.select(*by, pl.col('_order').alias(f'_{name}Order'), pl.col(field).alias(name), *said)
    return frame.join_asof(
        stated,
        left_on='_order',
        right_on=f'_{name}Order',
        by=by,
        strategy=strategy,  # ty: ignore[invalid-argument-type]
        # both sides are sorted by order, so sorted within each group
        check_sortedness=False,
    )


_DESCRIPTION = re.compile(
    r'description of (?:selected |specific |certain |some )?(?:adverse (?:drug )?reactions?|undesirable effects)'
)
"""The sub-section of 4.8 whose sub-headings each start a scope of their own."""
_SUBHEADING_CHARS = 80
_SUBHEADING_WORDS = 10
_BULLET = '•▪-\u2013· '


def _searchable_text(text: str) -> str:
    """:py:func:`_searchable` on one string."""
    return ' '.join(unicodedata.normalize('NFKC', text).replace('\u00ad', '').split()).lower()


def is_subheading(line: str, before: str | None, after: str | None) -> bool:
    """True for a pdfium text line that is a sub-heading: a short title between two sentences.

    It has at most :py:data:`_SUBHEADING_WORDS` words, starts with a capital, does not end a sentence or a clause
    (``.``, ``,``, ``;``) and is not a table caption; the line before ends a sentence (``.``, ``:``, ``)``) or is
    the sub-section's title, and the line after starts one. Revlimid "Venous thromboembolism", "Allergic reactions
    and severe skin reactions", Akynzeo "Palonosetron:".
    """
    text = line.strip().lstrip(_BULLET).strip()
    following = (after or '').strip().lstrip(_BULLET).strip()
    return bool(
        3 <= len(text) <= _SUBHEADING_CHARS
        and len(text.split()) <= _SUBHEADING_WORDS
        and text[0].isupper()
        and text[-1] not in '.,;'
        and not text.lower().startswith('table')
        and bool(before)
        and ((before or '').rstrip()[-1:] in ('.', ':', ')') or _DESCRIPTION.search(_searchable_text(before or '')))
        and bool(following)
        and (following[0].isupper() or following[0].isdigit())
    )


def _subheadings(units: pl.DataFrame) -> pl.DataFrame:
    """The sub-headings after "Description of selected adverse reactions", as heading statements stating nothing.

    One row per sub-heading (see :py:func:`is_subheading`) of each SmPC's pdfium-order text from the page where the
    sub-section starts on, placed where it is in the searchable page text; a line not found there is left out.
    """
    alt = units['page_text_alt'] if 'page_text_alt' in units.columns else pl.lit(None, dtype=pl.String)
    pages = (
        units
        .with_columns(_alt=alt)
        .select('ema_product_number', 'smpc_id', 'page', 'page_text', '_alt')
        .unique(['smpc_id', 'page'], keep='first')
        .sort('smpc_id', 'page')
    )
    started: set[str] = set()
    rows = []
    for product, smpc, page, text, alt_text in pages.iter_rows():
        lines = [line for line in (alt_text or '').split('\n') if line.strip()]
        start = 0
        if smpc not in started:
            found = next((i for i, line in enumerate(lines) if _DESCRIPTION.search(_searchable_text(line))), None)
            if found is None:
                continue
            started.add(smpc)
            start = found + 1
        searchable, at = _searchable_text(text or ''), 0
        for i in range(start, len(lines)):
            before = lines[i - 1] if i > 0 else None
            after = lines[i + 1] if i + 1 < len(lines) else None
            if not is_subheading(lines[i], before, after):
                continue
            position = searchable.find(_searchable_text(lines[i].strip().lstrip(_BULLET)), at)
            if position >= 0:
                rows.append((product, smpc, page, position))
                at = position
    return pl.DataFrame(
        rows,
        schema={'emaProductNumber': pl.String, 'smpcId': pl.String, 'page': pl.Int64, 'position': pl.Int64},
        orient='row',
    ).with_columns(
        level=pl.lit('heading'),
        agreement=pl.lit(0.0),
        scopeKey=pl.lit(''),
        treatment=pl.lit(None, dtype=pl.String),
        source=pl.lit(None, dtype=pl.String),
    )


def _lead_ins(placed: pl.DataFrame, headings: pl.DataFrame, by: list[str]) -> pl.DataFrame:
    """The heading treatment each numbered table takes: its lead-in's, when the latest heading before it is one.

    The lead-in is the latest heading statement before the table's first context with no other context between the
    two (Kaftrio "Table 4 reflects adverse reactions observed with …"). A heading printed inside the table's span or
    after it never applies to it, and neither does one with other text between it and the table (Keytruda SmPC 2's
    TKI paragraph before Table 2).
    """
    tables = (
        placed
        .filter(pl.col('_tableKey').is_not_null())
        .group_by(*by, '_tableKey')
        .agg((pl.col('_order').min() - 1).alias('_before'))
        .sort('_before')
    )
    stated = _statements(headings, 'heading', by=by).select(
        *by, pl.col('_order').alias('_leadOrder'), pl.col('treatment').alias('_leadText')
    )
    last = placed.select(*by, pl.col('_order').alias('_lastOrder')).unique().sort('_lastOrder')
    return (
        tables
        .join_asof(stated, left_on='_before', right_on='_leadOrder', by=by, strategy='backward', check_sortedness=False)
        .join_asof(last, left_on='_before', right_on='_lastOrder', by=by, strategy='backward', check_sortedness=False)
        .filter(
            pl.col('_leadOrder').is_not_null()
            & (pl.col('_lastOrder').is_null() | (pl.col('_lastOrder') < pl.col('_leadOrder')))
        )
        .select(*by, '_tableKey', '_leadOrder', '_leadText')
    )


def _caption_leads(placed: pl.DataFrame, captions: pl.DataFrame, table: list[str]) -> pl.DataFrame:
    """Per numbered table, the treatment of the latest ``caption`` statement stating one before its first context.

    Only a lead-in naming several regimens (see :py:func:`.regimens.names_several_regimens`) is kept: Kaftrio's "Table
    4 reflects adverse reactions observed with …" leads into the table; Kyinsu's footnotes, which the model gives as
    Table 2 statements after the table starts, do not, and neither does a lead-in naming the product alone (005556
    "Table 1 provides all adverse reactions … with bevacizumab").
    """
    starts = (
        placed
        .filter(pl.col('_tableKey').is_not_null())
        .group_by(*table)
        .agg((pl.col('_order').min() - 1).alias('_start'))
        .sort('_start')
    )
    stated = _statements(captions.filter(pl.col('treatment').is_not_null()), 'caption', by=table).select(
        *table, '_order', pl.col('treatment').alias('_captionLead')
    )
    several = pl.col('_captionLead').map_elements(names_several_regimens, return_dtype=pl.Boolean)
    return (
        starts
        .join_asof(stated, left_on='_start', right_on='_order', by=table, strategy='backward', check_sortedness=False)
        .filter(several.fill_null(value=False))
        .select(*table, '_captionLead')
    )


_SAID = ('_sectionTextSaid', '__headingTextSaid')
_POOL = re.compile(r'\bphase\s*(\d+\w?)\b[^.]*\b(?:trials|studies)\b|\bpool(?:ed)?\b', re.IGNORECASE)
_PHASE = re.compile(r'\bphase\s*(\d+\w?)\b', re.IGNORECASE)
_ONE_TRIAL = re.compile(r'\b(?i:a|another|one)\s+(?:[\w-]+\s+){0,3}(?i:trial|study)\s+(?i:with|of|in)\b')
_NOT_TRIALS = frozenset((
    *('CTCAE', 'COVID', 'NCI', 'SMPC', 'NOTE', 'TABLE', 'MEDDRA', 'HIV', 'AIDS', 'ADRS'),
    *('NSCLC', 'SCLC', 'NAION', 'COPD', 'GERD', 'DRESS', 'PRES', 'TEAE', 'SCAR'),
    *('VEGFR', 'PDGFR', 'CTLA', 'SGLT', 'BRCA'),
))
"""Disease and term abbreviations, never a trial's name."""
_WORD = re.compile(r'([A-Za-z]+)[A-Za-z0-9]*(?:-[A-Za-z0-9]+)*')
_NUMBERED = re.compile(r'[A-Za-z]+-?\d{3,}')
_SHORT_NUMBER = re.compile(r'[\s-]\d{1,2}(?=\s*(?:[,;:)]|\.(?!\d)|$)|\s+(?i:and|or|trials?|stud(?:y|ies))\b)')
_HYPHEN_NUMBER = re.compile(r'(?:-\d+)+')
_NEXT_BEFORE = re.compile(r'(?:\b(?i:trials?|stud(?:y|ies))|\b(?i:phase)\s*\d+\w?)\s+$')
_NEXT_AFTER = re.compile(r'^(?:\s+\d+\w?)?\s*(?:\(NCT\d{8}\)|\s(?i:trials?|stud(?:y|ies)|phase)\b)')


def _own_words(names: Collection[str]) -> set[str]:
    return {w.lower() for name in names for w in re.findall(r'[A-Za-z]+', name or '')}


def trial_names(text: str, names: Collection[str] = ()) -> set[str]:
    """The trial names in ``text``: capitalised tokens that are neither ``names`` (brand, INN) nor in a stop list.

    A token is a trial name when it is a trial-number form (KEYNOTE-087, MM-009, IMpower010: two capitals or more,
    then three digits or more), four capitals or more then a number of one or two digits ending a phrase ("In STEP 1,",
    "In ZUMA-7,"; not "x ULN 1.1%" or GLP-1), a word of five capitals or more (PIONEER, and SUSTAIN-6 by its stem),
    or a word of capitals next to "trial", "study", "phase N" or an NCT number ("trial SOUL").
    Disease and term abbreviations (NSCLC, NAION) and the brand in capitals (IBRANCE) are never trials.
    """
    own = _own_words(names)
    found = set()
    for match in _WORD.finditer(text):
        token = match.group()
        stem = match.group(1)
        if stem.upper() in _NOT_TRIALS or stem.lower() in own or sum(c.isupper() for c in stem) < 2:
            continue
        # a hyphenated number's stem counts as a bare word (KEYNOTE-10, SUSTAIN-6)
        capitals = stem.isupper() and (token == stem or _HYPHEN_NUMBER.fullmatch(token[len(stem) :]) is not None)
        numbered = stem[0].isupper() and _NUMBERED.fullmatch(token) is not None
        short_number = capitals and len(stem) >= 4 and _SHORT_NUMBER.match(text, match.start() + len(stem)) is not None
        next_to_trial = capitals and (
            _NEXT_BEFORE.search(text, 0, match.start()) is not None
            or _NEXT_AFTER.match(text[match.end() :]) is not None
        )
        if numbered or short_number or (capitals and len(stem) >= 5) or next_to_trial:
            found.add(token)
    return found


def _another_trial(text: str | None, phases: set[str], names: Collection[str]) -> bool | None:
    """True when ``text`` names a trial outside the pool's ``phases``, False when it names the pool, else None."""
    if not text:
        return None
    named = {p.lower() for p in _PHASE.findall(text)}
    if named and named <= phases:
        return False
    return bool(named - phases or trial_names(text, names) or _ONE_TRIAL.search(text)) or None


def names_another_trial(
    section: str | None, heading: str | None, quote: str | None, names: Collection[str] = ()
) -> bool:
    """True when a section statement about a pool of trials does not reach a context.

    Its sentence, else the heading statement above it, names another trial (see :py:func:`trial_names`, another
    phase, "a 2-year clinical trial with …"). ``names`` are the product's brand and INN.

    Rybelsus "In 10 phase 3a trials, 5 707 patients were exposed to semaglutide …" does not reach "In PIONEER PLUS
    when treated with semaglutide 25 mg and 50 mg", "In phase 3b cardiovascular outcomes trial SOUL" or "A 2-year
    clinical trial with subcutaneous semaglutide"; it reaches "reported in phase 3a trials" and "the relative risk of
    developing NAION".
    """
    if not section or not _POOL.search(section):
        return False
    phases = {p.lower() for p in _PHASE.findall(section)}
    own = _another_trial(quote, phases, names)
    return own if own is not None else bool(_another_trial(heading, phases, names))


def _product_names(products: pl.DataFrame | None) -> dict[str, list[str]]:
    """Each product's ``medicineName`` and ``inn``, the columns of the two that ``products`` has."""
    if products is None:
        return {}
    columns = [c for c in ('medicineName', 'inn') if c in products.columns]
    return {
        row['emaProductNumber']: [row[c] for c in columns if row[c]]
        for row in products.select('emaProductNumber', *columns).iter_rows(named=True)
    }


def carry_scopes(
    contexts: pl.DataFrame, scopes: pl.DataFrame, units: pl.DataFrame, products: pl.DataFrame | None = None
) -> pl.DataFrame:
    """``contexts`` with the treatment and source each level states for them.

    Each SmPC is read in ``(page, position)`` order. A context's position is where its ``evidenceQuote`` is in its
    page text; else where it is in the page's pdfium-order text (``page_text_alt``, which keeps a cell's lines
    together; both squashed), scaled to the page text's length; else the end of the page. pdfplumber interleaves the
    lines of multi-line cells, so Invega p11's cell quotes are found only in the pdfium text. Treatment and source
    are carried apart: a statement stating only one replaces only that one. For each, a context takes:
    - the latest ``section`` statement at or before it;
    - the latest ``heading`` statement at or before it with no ``section`` statement between the two. For the
      treatment, a heading stating none ends the one before it, and so does each sub-heading after "Description of
      selected adverse reactions" (see :py:func:`_subheadings`): Revlimid's "lenalidomide with dexamethasone" DVT
      paragraph does not reach "Allergic reactions". A context of a numbered table takes only the table's lead-in
      (see :py:func:`_lead_ins`): a heading printed inside or after the table, or above other text, never reaches its
      rows, continuation pages or footnotes (Sprycel Table 6b, Keytruda's footnote list);
    - its own ``tableCaption`` when it passes :py:func:`.regimens.regimen_candidate`, else a lead-in naming
      several regimens before the table's first context (see :py:func:`_caption_leads`), else its own
      caption; without an own caption, a ``caption`` statement with its table key in the same SmPC: the latest before
      it, else the first after it (a paragraph after the table). Kaftrio's "Table 4: Adverse reactions" leaves the
      table to its lead-in, "Table 4 reflects adverse reactions observed with IVA/TEZ/ELX in combination with IVA,
      TEZ/IVA in combination with IVA, and IVA monotherapy". A source the own caption does not name comes from the
      statements.

    A caption or statement naming both clinical trials and post-marketing data states no source, and an own caption
    naming both takes no statement's source either. A section statement about a pool of trials does not reach a
    context on another trial (see :py:func:`names_another_trial`); ``products``' ``medicineName`` and ``inn``, when
    given, are each product's own names there.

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
    headings = pl.concat([scopes, _subheadings(units)], how='diagonal_relaxed')
    carried = placed
    for field, kind in (('treatment', 'Text'), ('source', 'Source')):
        treatment = field == 'treatment'
        carried = (
            carried
            .pipe(_carry, scopes, 'section', field, f'section{kind}', by=smpc, strategy='backward')
            .pipe(
                _carry,
                headings if treatment else scopes,
                'heading',
                field,
                f'_heading{kind}',
                by=smpc,
                strategy='backward',
                stated_only=not treatment,
            )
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
    carried = (
        carried
        .join(_lead_ins(placed, headings, smpc), on=[*smpc, '_tableKey'], how='left', nulls_equal=False)
        .join(_caption_leads(placed, captions, table), on=table, how='left', nulls_equal=False)
        .with_columns(
            # a section statement after the lead-in ends it too
            headingText=pl
            .when(~keyed)
            .then('headingText')
            .when(pl.col('_sectionTextOrder').is_null() | (pl.col('_leadOrder') > pl.col('_sectionTextOrder')))
            .then('_leadText')
        )
    )
    own_names = _product_names(products)
    said = {name: (pl.col(name) if name in carried.columns else pl.lit(None, pl.String)).alias(name) for name in _SAID}
    elsewhere = pl.struct(
        said['_sectionTextSaid'],
        pl.when(pl.col('headingText').is_not_null() & ~keyed).then(said['__headingTextSaid']).alias('heading'),
        'evidenceQuote',
        'emaProductNumber',
    ).map_elements(
        lambda r: names_another_trial(
            r['_sectionTextSaid'], r['heading'], r['evidenceQuote'], own_names.get(r['emaProductNumber'], ())
        ),
        return_dtype=pl.Boolean,
        skip_nulls=False,
    )
    return (
        carried
        .with_columns(
            # a trial pool's statement does not reach a sentence or passage on another trial: Rybelsus PIONEER PLUS
            sectionText=pl.when(elsewhere).then(pl.lit(None, pl.String)).otherwise('sectionText'),
            footnoteText=pl.col('rowFootnotes').list.first().struct.field('text'),
            columnText=pl.col('columnHeader'),
            # an own caption stating no treatment leaves it to the statements: Kaftrio "Table 4: Adverse reactions"
            captionText=pl
            .when(own & pl.col('tableCaption').map_elements(regimen_candidate, return_dtype=pl.Boolean))
            .then(pl.col('tableCaption'))
            .when(own)
            .then(pl.coalesce('_captionLead', 'tableCaption'))
            .otherwise('_captionText'),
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
