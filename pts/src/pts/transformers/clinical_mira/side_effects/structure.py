"""The table structure of the extractions: table and marker keys, page footnotes and the footnote join across pages."""

import re
import unicodedata
from collections.abc import Sequence
from typing import Any

import polars as pl

from pts.transformers.clinical_mira.side_effects.grounding import ground, normalise
from pts.transformers.clinical_mira.side_effects.regimens import component_alone, type_regimen
from pts.transformers.clinical_mira.side_effects.terms import display_term, event_key

FOOTNOTE_REACH = 2
"""How many pages from a marked row its footnote may be, in the same SmPC."""

POSTMARKETING = re.compile(
    r'post-?marketing|spontaneous(?:ly)? report|since (?:the )?(?:market|authori)', re.IGNORECASE
)
"""A text that says its data come from post-marketing experience."""
CLINICAL = re.compile(r'clinical (?:trial|stud)', re.IGNORECASE)
"""A text that says its data come from clinical trials."""

NOT_COMPONENTS = re.compile(r'not (?:\w+ )?with (?:the )?(?:individual|single|mono)\w* components?', re.IGNORECASE)
"""A footnote saying its row was seen with the product but not with its components (Ultibro footnote 1)."""
FOOTNOTE_SAYS = ('not_components', 'postmarketing', 'component_alone', 'combination_only')
"""What a footnote can say about where its row was seen, in the order :py:func:`footnote_says` tries them."""
CUT_REACH = 200
"""How many characters from the page break a cell cut there may be."""

# 'Table 2', 'TABLE 2.', 'Table 3 (continued)', the first of 'Tables 4 and 5', 'Table A1' or a bare '2a'; not a number
# inside other text ('in ≥ 5% of patients')
_TABLE_NUMBER = r'^\s*(?:tables?\s*(\d+[a-z]?|[a-z]\d+)|(\d+[a-z]?))(?:$|[^\w%])'
_FOOTNOTES_DTYPE = pl.Struct({
    'footnotes': pl.List(pl.Struct({'marker': pl.String, 'text': pl.String, 'table_number': pl.String}))
})
_FOOTNOTES_SCHEMA = pl.Schema({
    'emaProductNumber': pl.String,
    'smpcId': pl.String,
    'page': pl.Int64,
    'tableKey': pl.String,
    'markerKey': pl.String,
    'text': pl.String,
    'agreement': pl.Float64,
})
_ROW_FOOTNOTE = pl.Struct({'marker': pl.String, 'text': pl.String, 'page': pl.Int64})
_RATE = ('frequencyWord', 'frequencyPercent', 'frequencyPrefix', 'frequencyUnit')
_CUT_GROUP = ['emaProductNumber', 'smpcId', 'run', 'page', '_tableKey']


def table_key(table_number: str | None) -> str | None:
    """The key of a table number; None for other text.

    ``table2`` for ``Table 2``, ``TABLE 2.``, ``table 2`` or ``2``; ``table4`` for ``Tables 4 and 5``; ``tablea1``
    for ``Table A1``.
    """
    found = re.search(_TABLE_NUMBER, (table_number or '').lower())
    return f'table{found.group(1) or found.group(2)}' if found else None


def table_key_expr(table_number: pl.Expr) -> pl.Expr:
    """:py:func:`table_key` over a column."""
    lower = table_number.str.to_lowercase()
    return pl.lit('table') + pl.coalesce(lower.str.extract(_TABLE_NUMBER, 1), lower.str.extract(_TABLE_NUMBER, 2))


def plain_text(text: str) -> str:
    """Text in NFKC without soft hyphens, a word hyphenated over a line break joined and spaces collapsed."""
    return ' '.join(re.sub(r'-\s*\n\s*', '-', unicodedata.normalize('NFKC', text).replace('\u00ad', '')).split())


def footnote_says(
    text: str | None,
    substances: list[str],
    regimen: tuple[str, list[str]] | None = None,
    brands: Sequence[str] = (),
) -> str | None:
    """What a row's footnote says about where the row was seen, or None.

    Tried in order, on :py:func:`plain_text`:
    1. ``not_components``: seen with the product but not with its individual components (Ultibro footnote 1);
    2. ``postmarketing``: :py:data:`POSTMARKETING`;
    3. ``component_alone``: one of the product's substances alone (see :py:func:`.regimens.component_alone`);
    4. ``combination_only``: the text types to ``combination``, by the rules (``brands`` the product's own names, see
       :py:func:`.regimens.type_regimen`) or else as ``regimen`` (its typing pass).
    """
    if not text:
        return None
    plain = plain_text(text)
    if NOT_COMPONENTS.search(plain):
        return 'not_components'
    if POSTMARKETING.search(plain):
        return 'postmarketing'
    if component_alone(plain, substances):
        return 'component_alone'
    typed = type_regimen(plain, substances, brands) or regimen
    return 'combination_only' if typed is not None and typed[0] == 'combination' else None


def marker_key(marker: str) -> str:
    """The marker in NFKC, stripped: superscript digits become digits, and the case is kept."""
    return unicodedata.normalize('NFKC', marker).strip()


def marker_key_expr(marker: pl.Expr) -> pl.Expr:
    """:py:func:`marker_key` over a column."""
    return marker.str.normalize('NFKC').str.strip_chars()


def footnotes_frame(extractions: pl.DataFrame, units: pl.DataFrame, runs: int) -> pl.DataFrame:
    """The page footnotes merged across runs, one row per product, SmPC, page, table key and marker key.

    ``text`` is the most frequent of the runs' texts in NFKC with spaces collapsed (ties take the sorted first), and
    ``agreement`` the share of the ``runs`` configured runs that list the footnote. A footnote's page is its unit's.
    """
    return (
        extractions
        .filter(pl.col('output').is_not_null())
        .select('unit_key', 'run', pl.col('output').str.json_decode(_FOOTNOTES_DTYPE).struct.field('footnotes'))
        .explode('footnotes')
        .filter(pl.col('footnotes').is_not_null())
        .unnest('footnotes')
        .join(units.select('unit_key', 'ema_product_number', 'smpc_id', 'page'), on='unit_key', how='inner')
        .select(
            pl.col('ema_product_number').alias('emaProductNumber'),
            pl.col('smpc_id').alias('smpcId'),
            'page',
            'run',
            table_key_expr(pl.col('table_number')).alias('tableKey'),
            marker_key_expr(pl.col('marker')).alias('markerKey'),
            pl.col('text').str.normalize('NFKC').str.replace_all(r'\s+', ' ').str.strip_chars().alias('text'),
        )
        .filter(pl.col('markerKey') != '', pl.col('text') != '')
        .group_by('emaProductNumber', 'smpcId', 'page', 'tableKey', 'markerKey')
        .agg(pl.col('text').mode().sort().first(), (pl.col('run').n_unique() / runs).alias('agreement'))
        .select(_FOOTNOTES_SCHEMA.names())
        .cast(_FOOTNOTES_SCHEMA)
        .sort('emaProductNumber', 'smpcId', 'page', 'tableKey', 'markerKey', nulls_last=True)
    )


def resolve_footnotes(contexts: pl.DataFrame, footnotes: pl.DataFrame) -> pl.DataFrame:
    """``contexts`` with ``rowFootnotes`` (marker, text and page of each mark's footnote) and ``unresolvedMarks``.

    Each of a context's ``rowMarks`` takes the first footnote with its marker key in the same SmPC and a table key
    equal on both sides or null on either side. The context's page comes first; off it, an equal table key comes
    before a null one, then the pages after before the pages before, up to :py:data:`FOOTNOTE_REACH` away, nearest
    first. v8 leaves the key null on continuation pages and on footnotes printed after the table, and single-letter
    markers repeat between tables.

    On one page an equal table key comes before a null one, then the higher agreement, then the sorted first text.
    """
    product = ['emaProductNumber', 'smpcId']
    indexed = contexts.with_row_index('_row')
    marks = (
        indexed
        .select(
            '_row',
            *product,
            'page',
            table_key_expr(pl.col('tableNumber')).alias('tableKey'),
            pl.col('rowMarks').alias('mark'),
        )
        .explode('mark')
        .filter(pl.col('mark').is_not_null())
        .with_row_index('_mark')
    )
    offset = pl.col('footnotePage') - pl.col('page')
    same_table = pl.col('tableKey') == pl.col('footnoteTableKey')
    best = (
        marks
        .join(
            footnotes.select(
                *product, 'markerKey', 'text', 'agreement', footnotePage='page', footnoteTableKey='tableKey'
            ),
            left_on=[*product, 'mark'],
            right_on=[*product, 'markerKey'],
            how='inner',
        )
        .filter(
            (offset.abs() <= FOOTNOTE_REACH)
            & (pl.col('tableKey').is_null() | pl.col('footnoteTableKey').is_null() | same_table)
        )
        .with_columns(
            offPage=offset != 0,
            reach=pl.when(offset >= 0).then(offset).otherwise(FOOTNOTE_REACH - offset),
            sameTable=same_table.fill_null(value=False),
        )
        .sort(
            '_mark',
            'offPage',
            'sameTable',
            'reach',
            'agreement',
            'text',
            descending=[False, False, True, False, True, False],
            nulls_last=True,
        )
        .unique('_mark', keep='first', maintain_order=True)
        .select('_mark', 'text', 'footnotePage')
    )
    found = pl.col('text').is_not_null()
    joined = (
        marks
        .join(best, on='_mark', how='left')
        .sort('_mark')
        .group_by('_row', maintain_order=True)
        .agg(
            pl
            .struct(pl.col('mark').alias('marker'), 'text', pl.col('footnotePage').alias('page'))
            .filter(found)
            .alias('rowFootnotes'),
            pl.col('mark').filter(~found).alias('unresolvedMarks'),
        )
        .cast({'rowFootnotes': pl.List(_ROW_FOOTNOTE), 'unresolvedMarks': pl.List(pl.String)})
    )
    return (
        indexed
        .join(joined, on='_row', how='left', maintain_order='left')
        .with_columns(
            pl.col('rowFootnotes').fill_null(pl.lit([], dtype=pl.List(_ROW_FOOTNOTE))),
            pl.col('unresolvedMarks').fill_null(pl.lit([], dtype=pl.List(pl.String))),
        )
        .drop('_row')
    )


def _squashed(text: str) -> str:
    """:py:func:`.grounding.normalise`d text without hyphens and spaces, as grounding compares a quote to a page."""
    return re.sub(r'[\s-]+', '', normalise(text))


def _continues(term: str, head: str) -> bool:
    """True when the term's first word is printed in lower case where it first is in ``head``.

    That is a cell's second line, not a row of its own: a table's terms start with a capital.
    """
    words = re.findall(r'[^\W\d_]+', display_term(term))
    found = re.search(rf'(?<![^\W\d_]){re.escape(words[0])}', head, re.IGNORECASE) if words else None
    return found is not None and found.group(0)[0].islower()


def _cut_pairs(rows: pl.DataFrame) -> pl.DataFrame:
    """Each run's last event of a numbered table on a page beside its first event of that table on the next page.

    Only events with one context pair.
    """
    keyed = (
        rows
        .with_columns(
            _tableKey=table_key_expr(pl.col('tableNumber')),
            _single=pl.len().over('unit_key', 'run', 'eventIndex') == 1,
        )
        .filter(pl.col('_tableKey').is_not_null())
        .with_columns(
            _last=pl.col('eventIndex') == pl.col('eventIndex').max().over(_CUT_GROUP),
            _first=pl.col('eventIndex') == pl.col('eventIndex').min().over(_CUT_GROUP),
        )
        .filter('_single')
    )
    part = ['_cut', *_CUT_GROUP, 'adverseEvent', 'dropReason', *_RATE]
    fragments = keyed.filter('_last').select(part)
    continuations = keyed.filter('_first').select(part).with_columns(pl.col('page') - 1)
    return fragments.join(continuations, on=_CUT_GROUP, suffix='Next').sort('page', '_cut')


def _only_at_the_cut(term: str, page_text: str) -> bool:
    """True when the term is printed on the page only in its last :py:data:`CUT_REACH` characters."""
    squashed, key = _squashed(normalise(page_text)), _squashed(display_term(term))
    found = squashed.find(key) if key else -1
    return found >= 0 and found >= len(squashed) - len(_squashed(normalise(page_text)[-CUT_REACH:]))


def _joins(term: str, written: str, tail: str, head: str, whole: str) -> bool:
    """True when ``written`` on the next page is ``term`` cut at the page break and joined.

    See :py:func:`_joined_fragments`; ``tail``, ``head`` and ``whole`` are the squashed page ends and next page.
    """
    return (
        written.lower().startswith(f'{term.lower()} ')
        and _squashed(written) not in whole
        and _squashed(term) in tail
        and _squashed(written[len(term) :]) in head
    )


def _quotes_the_rest(term: str, row: dict[str, Any]) -> bool:
    """True when ``row`` did not ground because its quote is the rest of its term: ``term`` cut at a page break.

    The row's event is ``term``, a space and a continuation, the row was dropped ``event_not_in_quote`` and its quote
    starts with that continuation (Capecitabine Accord "International Normalised Ratio (INR) increased" quoting
    "increased/Prothrombin time prolonged").
    """
    written = ' '.join(display_term(row['adverseEvent']).split())
    if row['dropReason'] != 'event_not_in_quote' or not written.lower().startswith(f'{term.lower()} '):
        return False
    rest = _squashed(written[len(term) :])
    return bool(rest) and _squashed(row['evidenceQuote'] or '').startswith(rest)


def _joined_fragments(indexed: pl.DataFrame, texts: dict[tuple[str, int], str]) -> pl.DataFrame:
    """Per-run rows without a cut cell's fragment the model already joined on the next page.

    A row on page p is such a fragment when a row on page p + 1 of the same SmPC, with a table key equal or null on
    either side, has a joined term: it starts with the fragment's term and a space, is not printed whole on page
    p + 1, the fragment's term is in page p's last :py:data:`CUT_REACH` characters and the rest in page p + 1's first
    ones. The fragment must not ground as a term on page p: it did not ground (``dropReason``), or it is printed there
    only at the page's end (see :py:func:`_only_at_the_cut`). Every run's row of the fragment is removed. A joined row
    that did not ground is rescued: its quote becomes its term, ``cutCellJoined`` is set, and it takes a fragment's
    rate (its own run's first) when it states none. Rybelsus' "Gastro-oesophageal" on page 8, written whole as
    "Gastro-oesophageal reflux disease" on page 9, quoting "reflux disease".

    A row on page p + 1 whose quote is the rest of its term (see :py:func:`_quotes_the_rest`) joins the fragment
    whatever the page texts and wherever the fragment grounds: Capecitabine Accord's page 14 repeats Table 5's header
    before "increased/Prothrombin time prolonged".
    """
    rows = indexed.select(
        '_cut', 'smpcId', 'run', 'page', 'tableNumber', 'adverseEvent', 'evidenceQuote', 'dropReason', *_RATE
    )
    keyed: list[dict[str, Any]] = [r | {'_key': table_key(r['tableNumber'])} for r in rows.iter_rows(named=True)]
    by_page: dict[tuple[str, int], list[dict[str, Any]]] = {}
    for r in keyed:
        by_page.setdefault((r['smpcId'], r['page']), []).append(r)
    removed: set[int] = set()
    rescued: dict[int, dict] = {}
    for (smpc, page), fragments in by_page.items():
        page_text, following = texts.get((smpc, page), ''), by_page.get((smpc, page + 1), [])
        next_text = normalise(texts.get((smpc, page + 1), ''))
        cut = (_squashed(normalise(page_text)[-CUT_REACH:]), _squashed(next_text[:CUT_REACH]), _squashed(next_text))
        for fragment in fragments:
            term = ' '.join(display_term(fragment['adverseEvent']).split())
            joined = [
                r
                for r in following
                if _joins(term, ' '.join(display_term(r['adverseEvent']).split()), *cut)
                and (r['_key'] is None or fragment['_key'] is None or r['_key'] == fragment['_key'])
            ]
            quoted = [
                r
                for r in following
                if _quotes_the_rest(term, r)
                and (r['_key'] is None or fragment['_key'] is None or r['_key'] == fragment['_key'])
            ]
            alone = fragment['dropReason'] is None and not _only_at_the_cut(term, page_text)
            joined = quoted + [r for r in joined if not alone and r not in quoted]
            if not joined:
                continue
            removed.add(fragment['_cut'])
            for r in joined:
                if r['dropReason'] is None:
                    continue
                if r['_cut'] not in rescued or fragment['run'] == r['run']:
                    stated = any(r[c] is not None for c in ('frequencyWord', 'frequencyPercent'))
                    rescued[r['_cut']] = {c: r[c] if stated else fragment[c] for c in _RATE} | {
                        'evidenceQuote': r['adverseEvent'],
                    }
    if not removed and not rescued:
        return indexed
    updates = pl.DataFrame(
        [
            {
                '_cut': cut,
                **fields,
                'dropReason': None,
                'cutCellJoined': True,
                **{c: False for c in ('contextOnly', 'quoteFromPage', 'quoteWidened') if c in indexed.columns},
            }
            for cut, fields in rescued.items()
        ],
        schema={
            c: indexed.schema[c]
            for c in (
                '_cut',
                *_RATE,
                'evidenceQuote',
                'dropReason',
                'cutCellJoined',
                'contextOnly',
                'quoteFromPage',
                'quoteWidened',
            )
            if c in indexed.columns
        },
    )
    return indexed.update(updates, on='_cut', include_nulls=True).filter(~pl.col('_cut').is_in(removed - set(rescued)))


_HEADER_WORDS = re.compile(
    r'\b(?:meddra|system|organ|class(?:es)?|soc|body|frequency|frequencies|adverse|drug|reactions?|events?)\b'
    r'|\bv\.?\s*\d+(?:\.\d+)*|^\s*\d+\b'
)
"""The words of a table's header, a MedDRA version and the page number that start a continuation page."""
_BAND_NAMES = re.compile(r'\b(?:very common|very rare|not known|uncommon|common|rare)\b')
_BAND_LEFTOVER = re.compile(r'\b(?:very|not|known|frequency)\b|[:/,;()]')
BAND_HEADER_RUN = 3
"""The fewest band names in a row that make a band header ("Very common Common Uncommon Rare Very Rare Not known")."""


def _opens_a_parenthesis(term: str, page_text: str) -> bool:
    """True when a parenthesis opens after the term's last print on the page and does not close."""
    text, key = normalise(page_text), normalise(display_term(term))
    at = text.rfind(key) if key else -1
    rest = text[at + len(key) :] if at >= 0 else ''
    return rest.rfind('(') > rest.rfind(')')


def _starts_the_page(continuation: str, head: str) -> bool:
    """True when only the page number, table header words and a band header come before ``continuation`` in ``head``.

    A single band name before it ("Rare diabetes mellitus", "uncommon: lichenoid eruption") makes it a row of its
    own; a band header (:py:data:`BAND_HEADER_RUN` band names or more) is the table's column header, repeated on the
    page (Rybelsus "Very common Common Uncommon Rare Very Rare Not known reflux disease").
    """
    text = normalise(head)
    word = normalise(display_term(continuation)).split()[:1]
    at = re.search(rf'(?<![\w-]){re.escape(word[0])}', text) if word else None
    if at is None:
        return False
    before = _HEADER_WORDS.sub(' ', text[: at.start()])
    bands = len(_BAND_NAMES.findall(before))
    leftover = _BAND_LEFTOVER.sub(' ', _BAND_NAMES.sub(' ', before)).split()
    return not leftover and (bands == 0 or bands >= BAND_HEADER_RUN)


def join_cut_cells(rows: pl.DataFrame, units: pl.DataFrame) -> pl.DataFrame:
    """Per-run rows with the cells a page break cut joined, and ``cutCellJoined`` true on the joined rows.

    ``rows`` are grounded per-run rows with ``eventIndex``, the event's position in its output. A fragment on page p
    and a continuation join when:
    1. the fragment is the run's last event of a table on page p, and the continuation the run's first event of the
       same table on page p + 1 of the same SmPC: the same non-null :py:func:`table_key` of ``tableNumber``; each
       event has one context;
    2. the fragment's term grounds nowhere on its own (``dropReason``), or is printed on page p only in its last
       :py:data:`CUT_REACH` characters (see :py:func:`_only_at_the_cut`) and no parenthesis opens after it (000481
       "urinary tract infections (including" ends a page: the next continues the parenthesis, not the term);
    3. the continuation's first word is printed in lower case in page p + 1's first :py:data:`CUT_REACH` characters
       (a cell's second line: "reflux disease"; a row of its own starts with a capital), and only the page number,
       the table's header words and its band header come before it (see :py:func:`_starts_the_page`: Opdivo's
       "Very common dyspnoea" starts a row of its own, after "Rare vasculitis" ended the page);
    4. the joined term ``f'{a} {b}'`` grounds, as its own quote, on page p's last :py:data:`CUT_REACH` characters
       followed by page p + 1's first ones.

    The joined row is the fragment's, on page p, with the joined term as its event and quote, no canonical term and the
    rate fields (``frequencyWord``, ``frequencyPercent``, ``frequencyPrefix``, ``frequencyUnit``) of the part that
    states a band or a percentage, the continuation's when both do. The continuation's row is removed.

    Before that, a fragment the model already joined on page p + 1 goes (see :py:func:`_joined_fragments`).
    """
    texts = {
        (smpc, page): text
        for smpc, page, text in units.select('smpc_id', 'page', 'page_text').unique(['smpc_id', 'page']).iter_rows()
    }
    indexed = _joined_fragments(rows.with_row_index('_cut').with_columns(cutCellJoined=pl.lit(value=False)), texts)
    pairs = _cut_pairs(indexed)
    if pairs.is_empty():
        return indexed.drop('_cut')
    joined, removed = [], set()
    for pair in pairs.iter_rows(named=True):
        if pair['_cut'] in removed or pair['_cutNext'] in removed:
            continue
        page_text = texts.get((pair['smpcId'], pair['page']), '')
        tail, head = page_text[-CUT_REACH:], texts.get((pair['smpcId'], pair['page'] + 1), '')[:CUT_REACH]
        fragment = pair['adverseEvent']
        cut_off = pair['dropReason'] is not None or (
            _only_at_the_cut(fragment, page_text) and not _opens_a_parenthesis(fragment, page_text)
        )
        term = f'{fragment.strip()} {pair["adverseEventNext"].strip()}'
        if not cut_off or not _continues(pair['adverseEventNext'], head):
            continue
        if not _starts_the_page(pair['adverseEventNext'], head):
            continue
        if ground(term, term, f'{tail} {head}')[0] is not None:
            continue
        stated = any(pair[f'{c}Next'] is not None for c in ('frequencyWord', 'frequencyPercent'))
        rate = {c: pair[f'{c}Next'] if stated else pair[c] for c in _RATE}
        joined.append({
            '_cut': pair['_cut'],
            'adverseEvent': term,
            'evidenceQuote': term,
            'termCanonical': None,
            'dropReason': None,
            'cutCellJoined': True,
            **{c: False for c in ('contextOnly', 'quoteFromPage', 'quoteWidened') if c in indexed.columns},
            **rate,
        })
        removed |= {pair['_cut'], pair['_cutNext']}
    if not joined:
        return indexed.drop('_cut')
    updates = pl.DataFrame(joined, schema={c: indexed.schema[c] for c in joined[0]})
    return (
        indexed
        .update(updates, on='_cut', include_nulls=True)
        .filter(~pl.col('_cut').is_in(set(removed) - set(updates['_cut'])))
        .drop('_cut')
    )


_PRINTED_TABLE = re.compile(r'\btables?\s*(?:\d+[a-z]?|[a-z]\d+)\b')
"""A table number printed in a page's text."""


def _searchable(text: str | None) -> str:
    """Text in NFKC, lower case, without soft hyphens and with spaces collapsed, to find one text in another."""
    return ' '.join(unicodedata.normalize('NFKC', text or '').replace('\u00ad', '').lower().split())


_TABLE_START = re.compile(r'\b(?:tabulated|tables?)\b')
"""A word that starts an unnumbered table: its caption, "Tabulated list of adverse reactions"."""


def _printed_at(text: str, key: str) -> int:
    """Where a page's :py:func:`_searchable` text first prints the number of the table ``key``; -1 when it does not."""
    return next((found.start() for found in _PRINTED_TABLE.finditer(text) if table_key(found.group()) == key), -1)


def _table_starts(text: str) -> list[int]:
    """Where tables start in a page's :py:func:`_searchable` text.

    A table starts at a table word, or at the system organ class column of a band header (see
    :py:func:`band_header`); a header repeated over a continuation starts before its rows.
    """
    headers = [
        column.start()
        for found in _BAND_HEADER.finditer(text)
        if (column := _FIRST_COLUMN.search(text, max(0, found.start() - _FIRST_COLUMN_REACH), found.start()))
    ]
    return sorted([found.start() for found in _TABLE_START.finditer(text)] + headers)


_PAGE_SPAN = 10_000_000
"""Order key per page: a position on a page is below it."""


def caption_orders(grounded: pl.DataFrame) -> dict[tuple[str, str, str], int]:
    """Per product, SmPC and table key, where the table's caption is in page order: its first captioned page.

    On that page, where the page text first prints the table's number (see :py:func:`_printed_at`), else its top.
    ``grounded`` holds one row per run's context with ``tableNumber``, ``tableCaption`` and ``page_text``.
    """
    orders: dict[tuple[str, str, str], int] = {}
    captioned = grounded.filter(pl.col('tableCaption').is_not_null() & pl.col('tableNumber').is_not_null())
    rows = captioned.select('emaProductNumber', 'smpcId', 'page', 'tableNumber', 'page_text').unique()
    for product, smpc, page, number, text in rows.iter_rows():
        if (key := table_key(number)) is None:
            continue
        order = page * _PAGE_SPAN + max(_printed_at(_searchable(text), key), 0)
        orders[product, smpc, key] = min(order, orders.get((product, smpc, key), order))
    return orders


def nearest_caption(row: dict, orders: dict[tuple[str, str, str], int]) -> str | None:
    """Of the table numbers the runs give one context (``votes``), the one whose caption is nearest before it.

    The context is at its ``evidenceQuote`` in its ``page_text`` (the page's end when not found); a caption is placed
    by :py:func:`caption_orders`. None when no voted table has its caption before the context.
    """
    if row['page'] is None or len({table_key(number) for number in row['votes'] or []}) < 2:
        return None
    text = _searchable(row['page_text'])
    found = text.find(quote) if (quote := _searchable(row['evidenceQuote'])) else -1
    at = row['page'] * _PAGE_SPAN + (found if found >= 0 else len(text))
    placed = [
        (order, number)
        for number in row['votes']
        if (order := orders.get((row['emaProductNumber'], row['smpcId'], table_key(number) or ''))) is not None
        and order <= at
    ]
    return max(placed)[1] if placed else None


def carry_table_numbers(contexts: pl.DataFrame, units: pl.DataFrame) -> pl.DataFrame:
    """``contexts`` with the table number of a continuation page's table contexts filled from the page before.

    A table context (``tableLocation`` set) without a ``tableNumber`` on page p takes the table continued from page
    p - 1 of the same SmPC: the table opened last on p - 1, numbers carried onto p - 1 included. A table of an earlier
    page opens at the top of p - 1; a new one where p - 1 first prints its number, else at its first context's quote (a
    quote not found is at the top, so a footnote list after a table's end never reopens it). Revlimid Table 1 ends on
    p29 with its footnotes, and p29 prints Table 2: p30 continues Table 2. Capecitabine Medac p16 opens Table 5 below
    the end of Table 4 and later refers to Table 4: p17 continues Table 5. Only the top of page p continues it: a
    context's quote must be found before the first table number p prints. When p prints none, every table context
    continues it unless a table word or band header follows p's first found table context: that starts a second,
    unnumbered table, and only a quote found before it continues. Revlimid p30-32 continue Table 2 with no number of
    their own.
    """
    if contexts.is_empty():
        return contexts
    texts = {
        (smpc, page): _searchable(text)
        for smpc, page, text in units.select('smpc_id', 'page', 'page_text').unique(['smpc_id', 'page']).iter_rows()
    }
    numbers = contexts['tableNumber'].to_list()
    rows = contexts.select('smpcId', 'page', 'evidenceQuote', 'tableNumber', 'tableLocation').with_row_index('_row')
    for (smpc,), smpc_rows in rows.group_by('smpcId', maintain_order=True):
        last: dict[int, str] = {}  # page -> the number of its last numbered table context
        seen: set[str] = set()  # the table keys of earlier pages
        for page in sorted(set(smpc_rows['page'].to_list())):
            text = texts.get((smpc, page), '')
            on_page = [
                (row, text.find(quote) if (quote := _searchable(row['evidenceQuote'])) else -1)
                for row in smpc_rows.filter(pl.col('page') == page).iter_rows(named=True)
            ]
            printed = _PRINTED_TABLE.search(text)
            if printed is not None:
                top = printed.start()
            else:
                first = min((f for row, f in on_page if f >= 0 and row['tableLocation'] is not None), default=-1)
                top = next((start for start in _table_starts(text) if start > first), None)
            opened: dict[str, tuple[int, int, str]] = {}  # table key -> (where it opens, its first row, its number)
            for row, found in on_page:
                number = numbers[row['_row']]
                continues = top is None or 0 <= found < top
                if number is None and row['tableLocation'] is not None and page - 1 in last and continues:
                    number = numbers[row['_row']] = last[page - 1]
                if number is not None and (key := table_key(number)) is not None:
                    printed_at = -1 if key in seen else _printed_at(text, key)
                    at = printed_at if printed_at >= 0 or key in seen else found
                    before = opened.get(key)
                    if before is None or (at, row['_row']) < before[:2]:
                        opened[key] = (at, row['_row'], number)
            if opened:
                last[page] = max(opened.values())[2]
                seen |= set(opened)
    return contexts.with_columns(pl.Series('tableNumber', numbers, dtype=pl.String))


_INCLUDES = re.compile(r'\b(?:includes?|including)\b', re.IGNORECASE)
"""The word that opens a footnote clause's members: "X includes a, b and c", clauses split on ``;``."""
_LEAD_IN = re.compile(
    r'^\s*:?\s*(?:reports\s+of\s+)?(?:the\s+)?(?:following\s+)?(?:group(?:ed)?\s+(?:of\s+)?)?(?:meddra\s+)?'
    r'(?:preferred\s+)?(?:terms?|pts)\b\s*(?:\(pts\))?\s*(?:of\b)?\s*:?\s*|^\s*:?\s*(?:reports\s+of\s+)?',
    re.IGNORECASE,
)
"""What comes between "includes" and its first member: Revlimid "the following PTs:", 005493 "preferred terms of"."""
_PT = re.compile(r'^PTs?\s+(?=\S)')
"""A "PT" or "PTs" (MedDRA preferred term) before a member term."""
_COMBINED_TERM = re.compile(r'\b(?:combined\s+)?(?:ae\s+)?terms?\b|[\'"\u2018\u2019\u201c\u201d]', re.IGNORECASE)
_MEMBER_WORDS = 8
"""The most words a member term may have."""
_SEPARATOR = re.compile(r',|\s+(?:and/or|and|or)\s+|^\s*(?:and|or)\s+', re.IGNORECASE)
_NOT_A_TERM = re.compile(
    r'^(?:the|a|an|all|any|other|some|such|potentially|which|who|that|see|determined)\b'
    r'|\b(?:events?|patients?|cases?|reports?|reported|outcomes?|grades?|fatal|serious|terms?|preferred|pts|frequency'
    r'|investigators?)\b',
    re.IGNORECASE,
)
"""A member that is a phrase about events, not a term: "events with fatal outcome", "grade 3", "patients with …"."""
_RATE_COLUMNS = ('frequencyWord', 'frequencyPercent', 'frequencyPrefix', 'frequencyUnit', 'severity')


def _depths(text: str) -> list[int]:
    """The parenthesis depth at each character of ``text``."""
    depths, depth = [], 0
    for char in text:
        depth += char == '('
        depths.append(depth)
        depth -= char == ')'
    return depths


def _member_term(piece: str) -> str | None:
    """A members list piece as a term, or None when it is a phrase about events (see :py:data:`_NOT_A_TERM`).

    After "such as", the term is what follows: 004480 "haemorrhagic events such as gastrointestinal haemorrhage". A
    leading "PT" (preferred term) is no part of it: Revlimid "Leucopenia includes PT leucopenia" gives "leucopenia",
    which is the parent itself, so no member (see :py:func:`footnote_members`).
    """
    term = re.split(r'\bsuch\s+as\b', piece, flags=re.IGNORECASE)[-1]
    term = _LEAD_IN.sub('', term, count=1).strip(' .:')
    term = _PT.sub('', term, count=1)
    if not re.search(r'[^\W\d_]', term) or len(term.split()) > _MEMBER_WORDS or _NOT_A_TERM.search(term):
        return None
    return term


def _split_members(text: str) -> list[str]:
    """The terms of a members list: split on commas, ``and`` and ``or`` outside parentheses, up to a sentence end.

    A piece that is no term (see :py:func:`_member_term`) is left out.
    """
    text = re.split(r'\.\s+(?=[A-Z])', text, maxsplit=1)[0]
    depths = _depths(text)
    pieces, start = [], 0
    for found in _SEPARATOR.finditer(text):
        if depths[found.start()] == 0:
            pieces.append(text[start : found.start()])
            start = found.end()
    pieces.append(text[start:])
    return [term for piece in pieces if (term := _member_term(piece)) is not None]


def includes_clauses(text: str) -> list[tuple[str | None, list[str]]]:
    """Each "X includes a, b, c" clause of a footnote: the subject X (None when unnamed) and the member terms.

    Tecvayli "Sepsis includes bacteraemia, sepsis, and septic shock"; Revlimid "'Pneumonia' combined AE term includes
    the following PTs: Bronchopneumonia, …"; Invega "Insomnia includes: initial insomnia, middle insomnia; Convulsion
    includes: grand mal convulsion"; Tecentriq "Includes reports of proteinuria, protein urine present" (no subject).
    An "including" inside parentheses is part of a term: "sinusitis (including acute)".
    """
    clauses = []
    for clause in plain_text(text).split(';'):
        depths = _depths(clause)
        found = next((f for f in _INCLUDES.finditer(clause) if depths[f.start()] == 0), None)
        if found is None:
            continue
        subject = clause[: found.start()].rsplit(':', 1)[-1]
        subject = ' '.join(_COMBINED_TERM.sub(' ', subject).split()) or None
        members = _split_members(_LEAD_IN.sub('', clause[found.end() :], count=1))
        if members:
            clauses.append((subject, members))
    return clauses


def footnote_members(contexts: pl.DataFrame, footnotes: pl.DataFrame, units: pl.DataFrame) -> pl.DataFrame:
    """``contexts`` with a manifestation context for each member of an "X includes a, b, c" footnote.

    A footnote's clauses are :py:func:`includes_clauses`. A clause's parent is a context of the same SmPC: one whose
    ``rowFootnotes`` hold the footnote, else one on the footnote's page or up to :py:data:`FOOTNOTE_REACH` pages before
    it with a table key equal or null on either side; a named subject must be the parent's event (by
    :py:func:`.terms.event_key`). The nearest page wins, then the higher agreement. Each member that grounds in the
    footnote's text on its page and is not the parent itself, nor already a manifestation of it in the SmPC, becomes
    the parent's context with the member as its event, role ``manifestation``, the parent as ``parentEvent``, no rate
    or severity, the footnote's text as quote, page and unit keys, no marks, and the lower of the two agreements. v8
    lists such footnotes and leaves their terms out (Tecvayli, Yescarta, Tecentriq).
    """
    if contexts.is_empty() or footnotes.is_empty():
        return contexts
    pages = {
        (smpc, page): (text, alt, key)
        for key, smpc, page, text, alt in units
        .select('unit_key', 'smpc_id', 'page', 'page_text', 'page_text_alt')
        .unique(['smpc_id', 'page'], keep='first')
        .iter_rows()
    }
    rows = contexts.with_row_index('_row').to_dicts()
    by_smpc: dict[str, list[dict]] = {}
    for row in rows:
        by_smpc.setdefault(row['smpcId'], []).append(row)
    existing = {
        (row['smpcId'], event_key(row['parentEvent']), event_key(row['adverseEvent']))
        for row in rows
        if row['eventRole'] == 'manifestation' and row['parentEvent']
    }
    added = []
    for note in footnotes.iter_rows(named=True):
        page_text, alt_text, unit_key = pages.get((note['smpcId'], note['page']), ('', '', None))
        if unit_key is None or ground(note['text'], note['text'], page_text, alt_text=alt_text or '')[0] is not None:
            continue
        candidates = [r for r in by_smpc.get(note['smpcId'], []) if r['emaProductNumber'] == note['emaProductNumber']]
        for subject, members in includes_clauses(note['text']):
            parent = _member_parent(candidates, note, subject)
            if parent is None:
                continue
            parent_key = event_key(parent['adverseEvent'])
            for member in members:
                key = (note['smpcId'], parent_key, event_key(member))
                if key[2] == parent_key or key in existing:
                    continue
                if ground(member, note['text'], page_text, alt_text=alt_text or '')[0] is not None:
                    continue
                existing.add(key)
                added.append(_member_row(parent, member, note, unit_key))
    if not added:
        return contexts
    return pl.concat([contexts, pl.DataFrame(added, schema=contexts.schema, orient='row')])


def _member_parent(candidates: list[dict], note: dict, subject: str | None) -> dict | None:
    """The context a footnote clause's members belong to (see :py:func:`footnote_members`), or None."""
    linked = [
        r
        for r in candidates
        if any(f['text'] == note['text'] and f['page'] == note['page'] for f in r.get('rowFootnotes') or [])
    ]
    named = (
        [r for r in linked if subject is None or event_key(r['adverseEvent']) == event_key(subject)] if linked else []
    )
    if not named and subject is not None:
        named = [
            r
            for r in candidates
            if 0 <= note['page'] - r['page'] <= FOOTNOTE_REACH
            and event_key(r['adverseEvent']) == event_key(subject)
            and r['eventRole'] != 'manifestation'
            and (
                note['tableKey'] is None
                or table_key(r.get('tableNumber')) is None
                or table_key(r.get('tableNumber')) == note['tableKey']
            )
        ]
    if subject is None and len({event_key(r['adverseEvent']) for r in named}) != 1:
        return None
    return min(named, key=lambda r: (note['page'] - r['page'], -(r['agreement'] or 0), r['_row']), default=None)


def _member_row(parent: dict, member: str, note: dict, unit_key: str) -> dict:
    """The parent's context as a manifestation of ``member``, quoted from its footnote (:py:func:`footnote_members`)."""
    agreement = min(parent['agreement'] or 0, note['agreement'] or 0)
    overrides = {
        'page': note['page'],
        'adverseEvent': member,
        'termCanonical': None,
        'eventRole': 'manifestation',
        'parentEvent': parent['adverseEvent'],
        'evidenceQuote': note['text'],
        'agreement': agreement,
        'eventAgreement': agreement,
        'unitKeys': [unit_key],
        'rowMarks': [],
        'rowFootnotes': [],
        'unresolvedMarks': [],
        'termAsWritten': None,
        'cutCellJoined': False,
        'quoteFromPage': True,
        'quoteWidened': False,
        **dict.fromkeys(_RATE_COLUMNS),
    }
    row = {k: v for k, v in parent.items() if k != '_row'}
    return row | {k: v for k, v in overrides.items() if k in row}


_BAND_WORD = r'(very common|very rare|uncommon|common|rare|not known)'
_BAND_GAP = r'(?:\s*\([^()]{0,25}\))?[\s,;|/*†‡]*'
_BAND_HEADER = re.compile(rf'{_BAND_WORD}(?:{_BAND_GAP}{_BAND_WORD}){{2,}}')
"""Three or more frequency bands printed one after another: a table's band header."""
_FIRST_COLUMN = re.compile(r'organ class|\bsoc\b|system organ')
_FIRST_COLUMN_REACH = 120
"""How many characters before a band header its first column, the system organ class, may be printed."""
HEADER_REACH = 3
"""How many pages before a "column N" cell the band header it continues may be printed, in the same SmPC."""
_COLUMN = re.compile(r'\bcolumn\s*(\d+)\b', re.IGNORECASE)


def _band_headers(text: str) -> list[tuple[int, list[str]]]:
    """Each band header a page prints after its system organ class column (see :py:func:`band_header`).

    Each is where it starts in the page's :py:func:`_squashed` text, and its bands in column order.
    """
    plain = _searchable(text)
    return [
        (len(_squashed(plain[: found.start()])), re.findall(_BAND_WORD, found.group(0)))
        for found in _BAND_HEADER.finditer(plain)
        if _FIRST_COLUMN.search(plain[max(0, found.start() - _FIRST_COLUMN_REACH) : found.start()])
    ]


def band_header(text: str) -> list[str] | None:
    """The bands of the last band header a page prints after its system organ class column, in column order.

    Invega p9 "System Organ Class Adverse Drug Reaction Frequency Very common Common Uncommon Rare Not known". A run
    of bands not headed by a system organ class (the frequency definitions) is no header.
    """
    headers = _band_headers(text)
    return headers[-1][1] if headers else None


def column_bands(rows: pl.DataFrame, units: pl.DataFrame) -> pl.DataFrame:
    """``rows`` with the band of a "column N" table cell that states none, from the table's printed band header.

    A row with ``tableLocation`` naming "column N", no ``frequencyWord`` and no ``frequencyPercent`` takes the N-th
    column of the nearest :py:func:`band_header` printed before it: on its page, a header that starts before the
    row's ``evidenceQuote`` (a row whose quote is not found takes none from its page), else the last one up to
    :py:data:`HEADER_REACH` pages before it in the same SmPC (``page_text_alt``, else ``page_text``). The system
    organ class is column 1, the bands follow. v8 leaves the band out on a continuation page that does not print the
    header (Invega p10-11); a column of a percentage table is an arm, not a band.
    """
    wanted = rows.filter(
        pl.col('frequencyWord').is_null()
        & pl.col('frequencyPercent').is_null()
        & pl.col('tableLocation').str.contains(f'(?i){_COLUMN.pattern}')
    )
    if wanted.is_empty():
        return rows
    pages = {
        (smpc, page): (_squashed(_searchable(alt or text)), _band_headers(alt or text or ''))
        for smpc, page, text, alt in units
        .select('smpc_id', 'page', 'page_text', 'page_text_alt')
        .unique(['smpc_id', 'page'], keep='first')
        .iter_rows()
    }

    def band(row: dict) -> str | None:
        found = _COLUMN.search(row['tableLocation'] or '')
        if row['frequencyWord'] is not None or row['frequencyPercent'] is not None or found is None:
            return row['frequencyWord']
        text, headers = pages.get((row['smpcId'], row['page']), ('', []))
        quote = _squashed(row['evidenceQuote'] or '')
        cell = text.find(quote) if quote else -1
        header = next((bands for start, bands in reversed(headers) if 0 <= start < cell), None)
        for page in range(row['page'] - 1, row['page'] - HEADER_REACH - 1, -1):
            if header is not None:
                break
            before = pages.get((row['smpcId'], page), ('', []))[1]
            header = before[-1][1] if before else None
        index = int(found.group(1)) - 2
        return header[index] if header is not None and 0 <= index < len(header) else None

    return rows.with_columns(
        frequencyWord=pl.struct(
            'smpcId', 'page', 'tableLocation', 'frequencyWord', 'frequencyPercent', 'evidenceQuote'
        ).map_elements(band, return_dtype=pl.String, skip_nulls=False)
    )
