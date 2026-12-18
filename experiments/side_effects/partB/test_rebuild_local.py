"""The local rebuild labels a stored snapshot as the step labelled it."""

from __future__ import annotations

import importlib.util
import itertools
from pathlib import Path

import polars as pl
import pytest
from polars.testing import assert_frame_equal
from pts.transformers.clinical_mira.side_effects import extract

STEP_TESTS = (
    Path(__file__).resolve().parents[3]
    / 'pts'
    / 'tests'
    / 'clinical_mira'
    / 'side_effects'
    / 'test_side_effects_ema.py'
)


def _load(name: str, path: Path):
    """The module at ``path``, by path: ``rebuild_local`` is also partA's module name."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rules_only = _load('partB_rebuild_local', Path(__file__).parent / 'rebuild_local.py').rules_only


@pytest.fixture(autouse=True)
def _distinct_run_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    counter = itertools.count()
    monkeypatch.setattr(extract, 'new_run_id', lambda snapshot: f'{snapshot}-{next(counter)}')


def test_rules_only_relabels_a_snapshot_as_the_step_did(tmp_path: Path) -> None:
    step = _load('step_tests', STEP_TESTS)
    extraction = step.CAPECITABINE
    # a row text that types by itself, beside the caption
    row = {**extraction['adverse_events'][0]['contexts'][0], 'treatment_description': 'capecitabine monotherapy'}
    nausea = {
        'adverse_event': 'nausea',
        'term_canonical': None,
        'assertion': 'observed',
        'contexts': [{**row, 'evidence_quote': 'nausea/vomiting (17.9%)', 'frequency_word': 'very common'}],
    }
    extraction = {**extraction, 'adverse_events': [*extraction['adverse_events'], nausea]}
    combination = {
        'has_drug_alone_data': False,
        'main_regimen': 'in combination with oxaliplatin',
        'partners': ['oxaliplatin'],
        'regimen_columns': [],
    }

    class Batches(step.RegimenBatches):
        """The main-regimen read finds no drug-alone data, so the label default fills the unstated contexts."""

        def results(self, batch_id: str):
            number = int(batch_id.split('_')[1])
            if self.kinds()[number - 1] == 'regimen':
                yield from step._answered(self.created[number - 1], combination)
            else:
                yield from super().results(batch_id)

    stats = step._stage_capecitabine(tmp_path, Batches(extraction))
    snap = tmp_path / 'side_effects' / stats['tag']

    labelled, summary = rules_only(snap, tmp_path / 'out')

    stored = pl.read_parquet(snap / 'contexts' / 'data.parquet')
    assert labelled.drop('contextId').columns == stored.columns
    assert_frame_equal(labelled.drop('contextId'), stored)
    published = pl.read_parquet(snap / 'summary' / 'data.parquet')
    shared = [c for c in summary.columns if c in published.columns]
    assert {'treatmentFrom', 'sourceFrom', 'frequencyCategory', 'attribution'} <= set(shared)
    assert_frame_equal(summary.select(shared), published.select(shared))
    assert {'caption', 'main_regimen'} <= set(stored['treatmentFrom'].drop_nulls())
