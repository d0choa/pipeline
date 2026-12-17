"""Score a full-run snapshot's summary rows for the 8 gold medicines in the run against the gold.

Each of ``full`` (every row) and ``default`` (``attribution = product``; a snapshot without ``attribution`` reads as
all product) as ``union`` and ``reactions only``, beside the gold run on the original PDFs (``PARITY``, a
``run_parity`` output directory).

Usage (from ``pts``): uv run --frozen python -I ../experiments/side_effects/fullrun/score_gold.py
       SNAP OUT PARITY [SAFETY2_ROOT]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'parity'))
sys.path.append(str(HERE))
import run_parity as rp  # noqa: E402
from arms import arm_frames  # noqa: E402

SAFETY2 = HERE.parents[2] / 'work' / 'side-effects' / 'raw' / 'safety2_archive' / 'safety2'
IDS = {
    'EMEA/H/C/000169': 'WC500032598',
    'EMEA/H/C/000746': 'WC500034925',
    'EMEA/H/C/000823': 'WC500037050',
    'EMEA/H/C/002148': 'WC500107728',
    'EMEA/H/C/002036': 'WC500108581',
    'EMEA/H/C/006624': 'palbociclib-viatris-epar-product-information_en',
    'EMEA/H/C/003876': 'vaxchora-epar-product-information_en',
    'EMEA/H/C/004237': 'xerava-epar-product-information_en',
}
"""The gold medicines still in the full run: product number to the gold document."""


def main() -> None:
    snap, out, parity = map(Path, sys.argv[1:4])
    root = Path(sys.argv[4]) if len(sys.argv) > 4 else SAFETY2
    gold8 = out / 'gold8'
    gold8.mkdir(parents=True, exist_ok=True)
    for doc in IDS.values():
        (gold8 / f'{doc}.csv').write_bytes((root / 'gold_standard' / 'all' / f'{doc}.csv').read_bytes())
    numbers = pl.Series(list(IDS)).implode()
    summary = pl.read_parquet(snap / 'summary' / 'data.parquet').filter(pl.col('emaProductNumber').is_in(numbers))
    contexts = (
        pl.scan_parquet(snap / 'contexts' / 'data.parquet').filter(pl.col('emaProductNumber').is_in(numbers)).collect()
    )
    arms = {}
    react = pl.col('eventRole') == 'reaction'
    for name, rows in zip(('full', 'default'), arm_frames(summary), strict=True):
        kept = contexts
        if 'attribution' in contexts.columns and name == 'default':
            kept = contexts.filter(pl.col('attribution') == 'product')
        rp.predictions(rows, kept, IDS, out / f'{name}_union', category='contexts')
        arms[f'{name} arm, union'] = out / f'{name}_union'
        rp.predictions(rows.filter(react), kept.filter(react), IDS, out / f'{name}_reactions', category='contexts')
        arms[f'{name} arm, reactions only'] = out / f'{name}_reactions'
    arms['gold run on original PDFs (2e), union'] = parity / 'predictions_contexts'
    arms['gold run on original PDFs (2e), reactions only'] = parity / 'predictions_union_reactions'
    result = {}
    for name, run in arms.items():
        per = rp.per_document(root / 'src', gold8, run)
        result[name] = {'pooled': rp.pooled(per), 'per_doc': per}
        sys.stdout.write(f'{name:<48}{ {k: [round(x, 3) for x in v] for k, v in rp.pooled(per).items()} }\n')
    (out / 'scores_gold.json').write_text(json.dumps(result, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
