"""The table structure of the extractions: table and marker keys, page footnotes and the footnote join across pages."""

import re
import unicodedata

import polars as pl

FOOTNOTE_REACH = 2
"""How many pages from a marked row its footnote may be, in the same SmPC and table."""

POSTMARKETING = re.compile(
    r'post-?marketing|spontaneous(?:ly)? report|since (?:the )?(?:market|authori)', re.IGNORECASE
)
"""A text that says its data come from post-marketing experience."""
CLINICAL = re.compile(r'clinical (?:trial|stud)', re.IGNORECASE)
"""A text that says its data come from clinical trials."""

# 'Table 2', 'TABLE 2.', 'Table 3 (continued)' or a bare '2a'; not a number inside other text ('in ≥ 5% of patients')
_TABLE_NUMBER = r'^\s*(?:table\s*)?(\d+[a-z]?)(?:$|[^\w%])'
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


def table_key(table_number: str | None) -> str | None:
    """``table2`` for ``Table 2``, ``TABLE 2.``, ``table 2`` or ``2``; None for other text."""
    found = re.search(_TABLE_NUMBER, (table_number or '').lower())
    return f'table{found.group(1)}' if found else None


def table_key_expr(table_number: pl.Expr) -> pl.Expr:
    """:py:func:`table_key` over a column."""
    return pl.lit('table') + table_number.str.to_lowercase().str.extract(_TABLE_NUMBER)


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
