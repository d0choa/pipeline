"""The table structure of the extractions: table and marker keys, page footnotes and the footnote join across pages."""

import re
import unicodedata
from collections.abc import Sequence

import polars as pl

from pts.transformers.clinical_mira.side_effects.grounding import ground, normalise
from pts.transformers.clinical_mira.side_effects.regimens import component_alone, type_regimen
from pts.transformers.clinical_mira.side_effects.terms import display_term

FOOTNOTE_REACH = 2
"""How many pages from a marked row its footnote may be, in the same SmPC and table."""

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

    Each of a context's ``rowMarks`` takes the first footnote with its marker key in the same SmPC, trying:
    1. the context's page, where a table key equal on both sides or null on either side matches;
    2. the pages after, then the pages before, up to :py:data:`FOOTNOTE_REACH` away, nearest first, where both table
       keys must be equal and not null.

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
            ((offset == 0) & (pl.col('tableKey').is_null() | pl.col('footnoteTableKey').is_null() | same_table))
            | ((offset != 0) & (offset.abs() <= FOOTNOTE_REACH) & same_table)
        )
        .with_columns(
            reach=pl.when(offset >= 0).then(offset).otherwise(FOOTNOTE_REACH - offset),
            sameTable=same_table.fill_null(value=False),
        )
        .sort(
            '_mark',
            'reach',
            'sameTable',
            'agreement',
            'text',
            descending=[False, False, True, True, False],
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


def join_cut_cells(rows: pl.DataFrame, units: pl.DataFrame) -> pl.DataFrame:
    """Per-run rows with the cells a page break cut joined, and ``cutCellJoined`` true on the joined rows.

    ``rows`` are grounded per-run rows with ``eventIndex``, the event's position in its output. A fragment on page p
    and a continuation join when:
    1. the fragment is the run's last event of a table on page p, and the continuation the run's first event of the
       same table on page p + 1 of the same SmPC: the same non-null :py:func:`table_key` of ``tableNumber``; each
       event has one context;
    2. the fragment's term grounds nowhere on its own (``dropReason``), or is in the last :py:data:`CUT_REACH`
       characters of page p's normalised text;
    3. the continuation's first word is printed in lower case in page p + 1's first :py:data:`CUT_REACH` characters
       (a cell's second line: "reflux disease"; a row of its own starts with a capital);
    4. the joined term ``f'{a} {b}'`` grounds, as its own quote, on page p's last :py:data:`CUT_REACH` characters
       followed by page p + 1's first ones.

    The joined row is the fragment's, on page p, with the joined term as its event and quote, no canonical term and the
    rate fields (``frequencyWord``, ``frequencyPercent``, ``frequencyPrefix``, ``frequencyUnit``) of the part that
    states a band or a percentage, the continuation's when both do. The continuation's row is removed.
    """
    indexed = rows.with_row_index('_cut').with_columns(cutCellJoined=pl.lit(value=False))
    pairs = _cut_pairs(indexed)
    if pairs.is_empty():
        return indexed.drop('_cut')
    texts = {
        (smpc, page): text
        for smpc, page, text in units.select('smpc_id', 'page', 'page_text').unique(['smpc_id', 'page']).iter_rows()
    }
    joined, removed = [], set()
    for pair in pairs.iter_rows(named=True):
        if pair['_cut'] in removed or pair['_cutNext'] in removed:
            continue
        page_text = texts.get((pair['smpcId'], pair['page']), '')
        tail, head = page_text[-CUT_REACH:], texts.get((pair['smpcId'], pair['page'] + 1), '')[:CUT_REACH]
        fragment = pair['adverseEvent']
        near_end = _squashed(display_term(fragment)) in _squashed(normalise(page_text)[-CUT_REACH:])
        term = f'{fragment.strip()} {pair["adverseEventNext"].strip()}'
        if not (pair['dropReason'] is not None or near_end) or not _continues(pair['adverseEventNext'], head):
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
