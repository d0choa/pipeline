"""Judge a fresh draw of the rebuilt summary's ``sample`` group and rescore the weighted judge precision.

The rerun (``max_judge`` 0) judged only the sample rows with a stored verdict. This re-draws the pipeline's selection
(``select_for_judging``, seed and shares of ``side_effects_ema``) on the snapshot's summary and rejected rows, takes a
seeded draw of the sample rows with no ``ok`` verdict at the judge revision, and judges them with the pipeline's
``judge`` (same model, prompt, page units, batches and record store), so later runs reuse the verdicts.

Usage (from ``pts``):
    uv run --frozen python -I ../experiments/side_effects/partA/judge_fresh_sample.py select <snap> <out>
    uv run --frozen python -I ../experiments/side_effects/partA/judge_fresh_sample.py judge <snap> <out> --pdf-dir DIR
    uv run --frozen python -I ../experiments/side_effects/partA/judge_fresh_sample.py score <snap> <out>
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import polars as pl
from otter.config.model import Config
from pts.transformers.clinical_mira.record_store import read_records
from pts.transformers.clinical_mira.side_effects.judge import (
    JUDGE_MODEL,
    _record_text,
    judge,
    judge_revision,
    pending_judgements,
    select_for_judging,
)
from pts.transformers.clinical_mira.side_effects.schemas import load_prompt
from pts.transformers.clinical_mira.side_effects.units import Unit
from pts.transformers.clinical_mira.side_effects_ema import (
    JUDGE_SEED,
    JUDGED_ATTRIBUTIONS,
    SIDE_EFFECTS_EMA,
    _product_units,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'sample'))
from evaluate import weighted_precision
from recall_judge import client as make_client

STORE_URI = 'gs://side_effects_staging/store'
MODEL = SIDE_EFFECTS_EMA.params['judge_model']
DRAW_SEED = 20261217
N_DRAW = 350
MAX_REQUESTS = 400
KEY = ['emaProductNumber', 'adverseEvent', 'unitKeyList']
JUDGE_COLUMNS = ['judgeReason', 'judgeVerdict', 'judgeRationale', 'judgeError']


def say(*args: object) -> None:
    print(*args)  # noqa: T201


def full_summary(snap: Path) -> pl.DataFrame:
    """Summary and rejected rows in the order ``summary_frame`` gave them, before the judge split them."""
    frames = [pl.read_parquet(snap / table / 'data.parquet') for table in ('summary', 'rejected')]
    return (
        pl
        .concat(frames)
        .sort('emaProductNumber', 'adverseEvent', maintain_order=True)
        .with_columns(unitKeyList=pl.col('unitKeys').list.join(','))
    )


def selection(full: pl.DataFrame) -> pl.DataFrame:
    """The pipeline's judge selection of the rebuilt summary."""
    return select_for_judging(
        full.filter(pl.col('attribution').is_in(JUDGED_ATTRIBUTIONS)).drop(JUDGE_COLUMNS),  # unitKeyList kept
        SIDE_EFFECTS_EMA.params['judge_sample_share'],
        seed=JUDGE_SEED,
        prose_share=SIDE_EFFECTS_EMA.params['judge_prose_share'],
    )


def _config(out: Path) -> Config:
    return Config(step='judge_fresh_sample', steps=['judge_fresh_sample'], work_path=out / 'work')


def _done_texts(config: Config) -> set[str]:
    revision = judge_revision(MODEL, load_prompt('judge'))
    records = read_records(f'{STORE_URI}/{JUDGE_MODEL}', config, pl.String())
    return set(records.filter((pl.col('status') == 'ok') & (pl.col('model_revision') == revision))['text'].to_list())


def select(snap: Path, out: Path) -> None:
    full = full_summary(snap)
    selected = selection(full)
    stored = full.filter(pl.col('judgeReason').is_not_null()).select(*KEY, 'judgeReason')
    check = stored.join(selected.select(*KEY, pl.col('judgeReason').alias('drawn')), on=KEY, how='left')
    mismatched = check.filter(pl.col('drawn').is_null() | (pl.col('drawn') != pl.col('judgeReason'))).height
    say(f'selected {selected.height}; groups {dict(selected["judgeReason"].value_counts().rows())}')
    say(f'snapshot judged rows {stored.height}, not re-drawn with the same group: {mismatched}')
    if mismatched:
        raise SystemExit('the re-drawn selection does not match the run')
    revision = judge_revision(MODEL, load_prompt('judge'))
    done = _done_texts(_config(out))
    sample = selected.filter(pl.col('judgeReason') == 'sample')
    # every unit of a row exists (checked again in `judge`), so its record text is built from its unitKeys
    texts = [
        _record_text(row, [Unit(k, '', '', 0, b'', '', False) for k in row['unitKeys']], revision)
        for row in sample.to_dicts()
    ]
    sample = sample.with_columns(pl.Series('stored', [t in done for t in texts]))
    pending = sample.filter(~pl.col('stored'))
    say(f'sample group {sample.height}: stored ok {sample.height - pending.height}, pending {pending.height}')
    draw = pending.sample(n=min(N_DRAW, pending.height), seed=DRAW_SEED).drop('stored')
    out.mkdir(parents=True, exist_ok=True)
    draw.write_parquet(out / 'draw.parquet')
    (out / 'products.txt').write_text('\n'.join(sorted(set(draw['emaProductNumber']))) + '\n')
    say(f'drew {draw.height} (seed {DRAW_SEED}) over {draw["emaProductNumber"].n_unique()} products')


class CappedClient:
    """The batch client, refusing a batch that would take the requests sent past ``cap``."""

    def __init__(self, inner: Any, cap: int) -> None:
        self._inner, self.cap, self.sent = inner, cap, 0
        self.messages = self
        self.batches = self

    def create(self, requests: list[dict]) -> Any:
        if self.sent + len(requests) > self.cap:
            msg = f'{self.sent} + {len(requests)} requests would pass the cap {self.cap}'
            raise RuntimeError(msg)
        self.sent += len(requests)
        return self._inner.messages.batches.create(requests=requests)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner.messages.batches, name)


def run_judge(snap: Path, out: Path, pdf_dir: str) -> None:
    draw = pl.read_parquet(out / 'draw.parquet')
    config = _config(out)
    manifest = pl.read_ndjson(f'{pdf_dir.rstrip("/")}/../manifest.jsonl').filter(
        pl.col('emaProductNumber').is_in(draw['emaProductNumber'].unique().to_list())
    )
    units, errors = _product_units(manifest, pdf_dir, config)
    keys = {unit.unit_key for unit in units}
    missing = draw.explode('unitKeys').filter(~pl.col('unitKeys').is_in(list(keys))).height
    say(f'{manifest.height} products, {len(units)} units, {len(errors)} unreadable, row unit keys missing {missing}')
    if missing or errors:
        raise SystemExit('units differ from the run')
    pending = pending_judgements(draw, units, store_uri=STORE_URI, config=config, model=MODEL)
    say(f'{pending} judge requests to send')
    if pending > MAX_REQUESTS:
        raise SystemExit(f'more than {MAX_REQUESTS} requests')
    client = CappedClient(make_client(), MAX_REQUESTS)
    judged = judge(
        draw,
        units,
        store_uri=STORE_URI,
        snapshot='efc671f659fa-p922902c3-fresh-sample',
        config=config,
        client=client,
        model=MODEL,
    )
    judged.write_parquet(out / 'judged.parquet')
    say(f'requests sent {client.sent}; verdicts {dict(judged["judgeVerdict"].value_counts().rows())}')
    say(f'errors {dict(judged["judgeError"].value_counts().rows())}')


def _wilson(yes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p = yes / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return centre - half, centre + half


def _interval(scores: dict[str, float], groups: tuple[str, ...]) -> tuple[float, float]:
    """95% normal interval of the stratified estimate: variance sum of w^2 p (1 - p) / n over the groups."""
    variance = sum(
        scores[f'{g}_weight'] ** 2 * scores[f'{g}_precision'] * (1 - scores[f'{g}_precision']) / scores[f'{g}_n_judged']
        for g in groups
    )
    half = 1.96 * math.sqrt(variance)
    return scores['precision'] - half, min(1.0, scores['precision'] + half)


def score(snap: Path, out: Path) -> None:
    full = full_summary(snap)
    judged = pl.read_parquet(out / 'judged.parquet').select(*KEY, *JUDGE_COLUMNS)
    merged = (
        full
        .join(judged.rename({c: f'{c}_fresh' for c in JUDGE_COLUMNS}), on=KEY, how='left')
        .with_columns(**{c: pl.coalesce(f'{c}_fresh', c) for c in JUDGE_COLUMNS})
        .drop([f'{c}_fresh' for c in JUDGE_COLUMNS])
    )
    groups = ('sample', 'prose_only', 'disagreement')
    lines = []
    views = {
        'all rows': merged,
        'product+combination': merged.filter(pl.col('attribution').is_in(JUDGED_ATTRIBUTIONS)),
        'product (default view)': merged.filter(pl.col('attribution') == 'product'),
    }
    for name, frame in views.items():
        scores = weighted_precision(frame)
        low, high = _interval(scores, groups)
        lines.append(f'{name} {json.dumps({k: round(v, 4) for k, v in scores.items()})} 95% [{low:.4f}, {high:.4f}]')
    lines.append('per group (all rows):')
    for group in groups:
        rows = merged.filter(
            (pl.col('judgeReason') == group) & pl.col('judgeVerdict').is_not_null() & pl.col('judgeError').is_null()
        )
        counts = dict(rows['judgeVerdict'].value_counts().rows())
        yes = counts.get('yes', 0)
        low, high = _wilson(yes, rows.height)
        lines.append(
            f'  {group}: n {rows.height} {counts} precision {yes / rows.height:.4f} Wilson [{low:.3f}, {high:.3f}]'
        )
    fresh_rows = judged.filter(pl.col('judgeVerdict').is_not_null())
    lines.append(f'fresh: judged {judged.height}, verdicts {dict(fresh_rows["judgeVerdict"].value_counts().rows())}')
    lines.append(f'fresh errors: {dict(judged["judgeError"].value_counts().rows())}')
    names = (
        pl.read_ndjson(out / 'manifest.jsonl').select('emaProductNumber', 'medicineName')
        if (out / 'manifest.jsonl').exists()
        else None
    )
    no = merged.filter((pl.col('judgeReason') == 'sample') & (pl.col('judgeVerdict') != 'yes'))
    if names is not None:
        no = no.join(names, on='emaProductNumber', how='left')
    lines.append('sample rows not yes:')
    for row in no.to_dicts():
        fresh_flag = (
            'fresh'
            if judged.filter(
                (pl.col('emaProductNumber') == row['emaProductNumber'])
                & (pl.col('adverseEvent') == row['adverseEvent'])
            ).height
            else 'stored'
        )
        lines.append(
            f'  {row["emaProductNumber"]} {row.get("medicineName")} | {row["adverseEvent"]} | {row["attribution"]} | '
            f'{row["judgeVerdict"]} ({fresh_flag}) | {row["judgeRationale"]}'
        )
    text = '\n'.join(lines)
    (out / 'judge_fresh.txt').write_text(text + '\n')
    say(text)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=['select', 'judge', 'score'])
    parser.add_argument('snapshot_dir', type=Path)
    parser.add_argument('out_dir', type=Path)
    parser.add_argument('--pdf-dir')
    args = parser.parse_args()
    if args.command == 'select':
        select(args.snapshot_dir, args.out_dir)
    elif args.command == 'judge':
        run_judge(args.snapshot_dir, args.out_dir, args.pdf_dir)
    else:
        score(args.snapshot_dir, args.out_dir)


if __name__ == '__main__':
    main()
