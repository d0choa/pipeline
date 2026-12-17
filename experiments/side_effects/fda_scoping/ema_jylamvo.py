"""EMA summary rows for one product and the products table schema.

Usage: python -I ema_jylamvo.py SNAPSHOT_DIR NAME
"""

import sys

import polars as pl


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


d = sys.argv[1]
p = pl.read_parquet(f'{d}/products.parquet')
s = pl.read_parquet(f'{d}/summary.parquet')
say('products', p.shape, p.columns)
say('summary', s.shape, s.columns)
name = sys.argv[2].lower()
key = [c for c in p.columns if 'name' in c.lower()]
say('name-like product columns', key)
hit = p.filter(pl.any_horizontal(pl.col(c).cast(pl.Utf8).str.to_lowercase().str.contains(name) for c in key))
say(hit)
skey = [c for c in s.columns if c in p.columns]
say('join columns', skey)
rows = s.join(hit.select(skey), on=skey) if skey else s.head(0)
cols = [
    c for c in ['adverseEvent', 'attribution', 'frequencyCategory', 'frequency', 'source', 'role'] if c in s.columns
]
with pl.Config(tbl_rows=80, fmt_str_lengths=50):
    say(rows.select(cols).sort(cols[0]))
