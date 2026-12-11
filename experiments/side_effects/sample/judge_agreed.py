"""Judge the seeded sample of agreed summary rows that ``max_judge`` left unjudged.

The staging step's judge cap fills with disagreement rows first, so a capped run can judge no agreed row and leaves
the precision of agreed rows (most of the summary) unmeasured. This judges the ``sample`` rows of the step's own
selection (same share and seed) through the same judge and record store, and writes a copy of the snapshot whose
summary carries those verdicts too, for ``evaluate.py``.

Usage (from ``pts``): uv run --frozen --extra llm python -I ../experiments/side_effects/sample/judge_agreed.py
       <snapshot_dir> <pdf_dir> <out_snapshot_dir> --store-uri URI [--share 0.1]
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

import polars as pl
from otter.config.model import Config
from otter.storage.synchronous.handle import StorageHandle
from pts.transformers.clinical_mira.side_effects.judge import judge, select_for_judging
from pts.transformers.clinical_mira.side_effects_ema import JUDGE_COLUMNS, JUDGE_SEED

sys.path.insert(0, str(Path(__file__).resolve().parent))
from recall_judge import _read, _units, _write, client

REQUEST_COST = 0.006
BUDGET = 5.0
TABLES = ('contexts', 'dropped', 'products')


def agreed_sample(summary: pl.DataFrame, share: float) -> pl.DataFrame:
    """The ``sample`` rows the step selected (``select_for_judging`` with its seed), without judge columns."""
    bare = summary.drop([c for c in JUDGE_COLUMNS if c in summary.columns])
    selected = select_for_judging(bare, share, seed=JUDGE_SEED)
    return selected.filter(pl.col('judgeReason') == 'sample')


def merge(summary: pl.DataFrame, judged: pl.DataFrame) -> pl.DataFrame:
    """``summary`` with the judge columns of ``judged`` filled in on its rows (keyed by product and event)."""
    columns = JUDGE_COLUMNS
    patch = judged.select('emaProductNumber', 'adverseEvent', *columns)
    joined = summary.join(
        patch, on=['emaProductNumber', 'adverseEvent'], how='left', suffix='_s', maintain_order='left'
    )
    return joined.with_columns(pl.coalesce(f'{c}_s', c).alias(c) for c in columns).drop(f'{c}_s' for c in columns)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot_dir')
    parser.add_argument('pdf_dir')
    parser.add_argument('out_snapshot_dir')
    parser.add_argument('--store-uri', required=True)
    parser.add_argument('--share', type=float, default=0.1)
    args = parser.parse_args()
    config = Config(
        step='side_effects_judge_agreed',
        steps=['side_effects_judge_agreed'],
        work_path=Path(tempfile.mkdtemp(prefix='judge-agreed-')),
    )
    summary = _read(args.snapshot_dir, 'summary', config)
    sample = agreed_sample(summary, args.share)
    if sample.height * REQUEST_COST > BUDGET:
        msg = f'{sample.height} rows would cost about ${sample.height * REQUEST_COST:.2f}, over ${BUDGET:.2f}'
        raise RuntimeError(msg)
    products = _read(args.snapshot_dir, 'products', config)
    products = products.filter(pl.col('emaProductNumber').is_in(sample['emaProductNumber'].unique().to_list()))
    units = _units(products, args.pdf_dir, config)
    judged = judge(
        sample,
        units,
        store_uri=args.store_uri,
        snapshot='2026-12-10-agreed',
        config=config,
        client=client(),
    )
    out = args.out_snapshot_dir.rstrip('/')
    _write(merge(summary, judged), f'{out}/summary/data.parquet', config)
    for table in TABLES:
        _write(_read(args.snapshot_dir, table, config), f'{out}/{table}/data.parquet', config)
    metadata, _ = StorageHandle(f'{args.snapshot_dir.rstrip("/")}/summary/metadata.json', config=config).read()
    with StorageHandle(f'{out}/summary/metadata.json', config=config).open('wb') as handle:
        handle.write(metadata)
    counts = judged.group_by('judgeVerdict').len().sort('judgeVerdict').rows()
    print(f'judged {judged.height} agreed rows: {counts}')  # noqa: T201


if __name__ == '__main__':
    main()
