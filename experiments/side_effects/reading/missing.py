"""First-pass unit extractions the record store lacks at the current revision, per product. No Claude calls.

Builds the products' units with the code on the path (``_product_units``, the step's pool) and counts, as the step's
``max_compute`` check does (``_pending``: distinct record texts), the unit-runs without an ``ok`` record at the
revision of the settings of ``STEP`` in ``config.yaml``. The store is read once.

Usage (from ``pts``):
    uv run --frozen python -I ../experiments/side_effects/reading/missing.py MANIFEST PDF_DIR [--step side_effects_ema]
"""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

import polars as pl
import yaml
from otter.config.model import Config
from pts.transformers.clinical_mira import side_effects_ema as step
from pts.transformers.clinical_mira.record_store import read_records
from pts.transformers.clinical_mira.side_effects.extract import EXTRACT_MODEL, record_text
from pts.transformers.clinical_mira.side_effects_ema import SideEffectsEmaSettings
from pts.transformers.clinical_mira.staged_outputs import SIDE_EFFECTS_EMA


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('manifest')
    parser.add_argument('pdf_dir')
    parser.add_argument('--step', default='side_effects_ema')
    args = parser.parse_args()

    (task,) = yaml.safe_load(Path('config.yaml').read_text())['steps'][args.step]
    settings = SideEffectsEmaSettings.model_validate({**task['settings'], 'snapshot': 'missing-count'})
    metadata = SIDE_EFFECTS_EMA.metadata(
        settings.params(), settings.max_products, settings.extract_effort, settings.extract_prompt
    )
    revision = metadata['model_revisions'][SIDE_EFFECTS_EMA.model]
    with tempfile.TemporaryDirectory() as work:
        config = Config(step='missing', steps=['missing'], work_path=Path(work))
        manifest = step.read_manifest(args.manifest, config).filter(pl.col('status') == 'downloaded')
        units, errors = step._product_units(manifest, args.pdf_dir, config)
        print(f'revision {revision}; {manifest.height} products, {len(units)} units, {len(errors)} unreadable')  # noqa: T201
        records = read_records(f'{settings.store_uri.rstrip("/")}/{EXTRACT_MODEL}', config, pl.String())
        done = set(
            records.filter((pl.col('status') == 'ok') & (pl.col('model_revision') == revision))['text'].to_list()
        )
        everything = {record_text(u, run) for u in units for run in range(1, settings.runs + 1)}
        total = len(everything - done)
        assert total == step._pending(units, settings.runs, settings.store_uri, revision, config)
        for number, name in manifest.select('emaProductNumber', 'medicineName').iter_rows():
            own = {
                record_text(u, run)
                for u in units
                if u.ema_product_number == number
                for run in range(1, settings.runs + 1)
            }
            if own - done:
                print(f'{number} {name}: {len(own) // settings.runs} units, {len(own - done)} unit-runs missing')  # noqa: T201
        print(f'unit-runs missing: {total}')  # noqa: T201


if __name__ == '__main__':
    main()
