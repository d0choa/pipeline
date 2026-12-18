"""The local rebuild labels a stored snapshot as the step labelled it."""

from __future__ import annotations

import importlib.util
import itertools
from pathlib import Path

import polars as pl
import pytest
from polars.testing import assert_frame_equal
from pts.transformers.clinical_mira.record_store import ComputeAborted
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


REBUILD = _load('partB_rebuild_local', Path(__file__).parent / 'rebuild_local.py')
NUMBER = 'EMEA/H/C/000001'
XELOX_FOOTNOTE = 'Observed in the XELOX arm'
"""A footnote the rules do not type; only the typing pass makes it a combination."""


@pytest.fixture(autouse=True)
def _distinct_run_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    counter = itertools.count()
    monkeypatch.setattr(extract, 'new_run_id', lambda snapshot: f'{snapshot}-{next(counter)}')


@pytest.fixture(scope='module')
def step():
    return _load('step_tests', STEP_TESTS)


def _with_nausea(extraction: dict, **context: object) -> dict:
    """``extraction`` plus nausea, whose row text "capecitabine monotherapy" types by the rules."""
    row = {
        **extraction['adverse_events'][0]['contexts'][0],
        'treatment_description': 'capecitabine monotherapy',
        'evidence_quote': 'nausea/vomiting (17.9%)',
        'frequency_word': 'very common',
        **context,
    }
    nausea = {'adverse_event': 'nausea', 'term_canonical': None, 'assertion': 'observed', 'contexts': [row]}
    return {**extraction, 'adverse_events': [*extraction['adverse_events'], nausea]}


def _assert_rebuilt(snap: Path, labelled: pl.DataFrame, summary: pl.DataFrame) -> pl.DataFrame:
    """The rebuild equals the snapshot: contexts column for column, summary on every shared column."""
    stored = pl.read_parquet(snap / 'contexts' / 'data.parquet')
    assert labelled.drop('contextId', strict=False).columns == stored.columns
    assert_frame_equal(labelled.drop('contextId', strict=False), stored)
    published = pl.read_parquet(snap / 'summary' / 'data.parquet')
    shared = [c for c in summary.columns if c in published.columns]
    assert {'treatmentFrom', 'sourceFrom', 'frequencyCategory', 'attribution'} <= set(shared)
    assert_frame_equal(summary.select(shared), published.select(shared))
    return stored


def _stage_combination_default(
    step, tmp_path: Path, extraction: dict | None = None, regtype: dict | None = None
) -> Path:
    """The Capecitabine Accord step whose main-regimen read finds no drug-alone data.

    The typing pass answers ``regtype`` when given.
    """
    combination = {
        'has_drug_alone_data': False,
        'main_regimen': 'in combination with oxaliplatin',
        'partners': ['oxaliplatin'],
        'regimen_columns': [],
    }
    answers = {'regimen': combination, **({'regtype': regtype} if regtype else {})}

    class Batches(step.RegimenBatches):
        """The label default fills the unstated contexts."""

        def results(self, batch_id: str):
            number = int(batch_id.split('_')[1])
            if (kind := self.kinds()[number - 1]) in answers:
                yield from step._answered(self.created[number - 1], answers[kind])
            else:
                yield from super().results(batch_id)

    stats = step._stage_capecitabine(tmp_path, Batches(extraction or _with_nausea(step.CAPECITABINE)))
    return tmp_path / 'side_effects' / stats['tag']


@pytest.mark.parametrize('from_stored', [False, True], ids=['store', 'stored-typing'])
def test_rules_only_relabels_a_snapshot_as_the_step_did(step, tmp_path: Path, from_stored: bool) -> None:
    snap = _stage_combination_default(step, tmp_path)

    labelled, summary = REBUILD.rules_only(
        snap, tmp_path / 'out', from_stored=from_stored, store_uri=str(tmp_path / 'store')
    )

    stored = _assert_rebuilt(snap, labelled, summary)
    assert {'caption', 'main_regimen'} <= set(stored['treatmentFrom'].drop_nulls())


def test_rules_only_types_texts_that_did_not_win(step, tmp_path: Path) -> None:
    extraction = _with_nausea(step.CAPECITABINE, row_marks=['*'])
    # only nausea, whose own text wins, carries the footnote's mark
    headache, vomiting, nausea = extraction['adverse_events']
    vomiting = {**vomiting, 'contexts': [{**vomiting['contexts'][0], 'row_marks': ['†']}]}
    extraction['adverse_events'] = [headache, vomiting, nausea]
    extraction['footnotes'] = [{'marker': '*', 'text': XELOX_FOOTNOTE, 'table_number': 'Table 5'}]
    combination = {'regimen_type': 'combination', 'partners': ['oxaliplatin']}
    snap = _stage_combination_default(step, tmp_path, extraction, regtype=combination)

    labelled, summary = REBUILD.rules_only(snap, tmp_path / 'out', store_uri=str(tmp_path / 'store'))

    stored = _assert_rebuilt(snap, labelled, summary)
    # the row repeats the caption's "capecitabine monotherapy"; its combination_only footnote replaces that reading
    # (Task 12f: before, nausea kept the caption's text and was a combination); the label's main regimen is that
    # combination with oxaliplatin, so the row is the product's
    nausea = stored.filter(pl.col('adverseEvent') == 'nausea')
    assert nausea.select('treatmentFrom', 'scopedTreatment', 'footnoteSays', 'isMainRegimen', 'attribution').rows() == [
        ('footnote', XELOX_FOOTNOTE, 'combination_only', True, 'product')
    ]


def test_rules_only_never_requests_a_missing_typing(step, tmp_path: Path) -> None:
    snap = _stage_combination_default(step, tmp_path)

    with pytest.raises(ComputeAborted):
        REBUILD.rules_only(snap, tmp_path / 'out', store_uri=str(tmp_path / 'empty_store'))


def test_products_regrounds_as_the_step_did(step, tmp_path: Path) -> None:
    snap = _stage_combination_default(step, tmp_path)

    labelled, summary = REBUILD.named_products(
        snap,
        tmp_path / 'out',
        [NUMBER],
        source={'manifest': str(tmp_path / 'input' / 'ema' / 'manifest.jsonl'), 'pdf_dir': str(step.FIXTURES)},
        store_uri=str(tmp_path / 'store'),
    )

    _assert_rebuilt(snap, labelled, summary)
    assert (tmp_path / 'out' / 'dropped.parquet').exists()


def test_snapshot_products_rebuilds_every_product_without_the_cap(
    step, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    snap = _stage_combination_default(step, tmp_path)
    monkeypatch.setattr(REBUILD, 'MAX_PRODUCTS', 0)
    source = {'manifest': str(tmp_path / 'input' / 'ema' / 'manifest.jsonl'), 'pdf_dir': str(step.FIXTURES)}

    with pytest.raises(SystemExit):
        REBUILD.named_products(snap, tmp_path / 'capped', [NUMBER], source=source, store_uri=str(tmp_path / 'store'))
    labelled, summary = REBUILD.snapshot_products(
        snap, tmp_path / 'out', source=source, store_uri=str(tmp_path / 'store')
    )

    _assert_rebuilt(snap, labelled, summary)


def test_intakes_name_the_part_c_sample() -> None:
    assert REBUILD.INTAKES['2026-12-10'] == REBUILD.INPUT
    assert REBUILD.INTAKES['2026-12-18'] == {
        'manifest': 'gs://side_effects_staging/ema/2026-12-18/input/ema/sample-c.jsonl',
        'pdf_dir': 'gs://side_effects_staging/ema/2026-12-18/input/ema/pdf',
    }
