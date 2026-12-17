"""Grep EMA summary terms for one product.

Usage: python -I ema_terms.py SNAPSHOT_DIR PRODUCT_NUMBER REGEX
"""

import sys

import polars as pl


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


s = pl.read_parquet(f'{sys.argv[1]}/summary.parquet')
r = s.filter(pl.col('emaProductNumber') == sys.argv[2])
say('rows', r.height, 'columns', s.columns)
hit = r.filter(pl.col('adverseEvent').str.to_lowercase().str.contains(sys.argv[3]))
with pl.Config(tbl_rows=40, fmt_str_lengths=60):
    say(hit.select([c for c in ['adverseEvent', 'attribution', 'frequencyCategory', 'source'] if c in s.columns]))
