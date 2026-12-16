"""Tests for the recall judge."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import polars as pl
import pytest
from otter.config.model import Config

sys.path.insert(0, str(Path(__file__).parent))

import recall_judge
from pts.transformers.clinical_mira.side_effects.units import Unit
from recall_judge import (
    BudgetExceededError,
    _content,
    drop_extracted,
    extracted_events,
    load_prompt,
    missed_events,
    sample_products,
    sample_unit_keys,
)


def _unit(key: str = 'u2', page: int = 7) -> Unit:
    return Unit(key, 'EMEA/H/C/1', 'EMEA/H/C/1#1', page, b'%PDF', 'text', True)


def test_recall_prompt_mentions_synonyms() -> None:
    prompt = load_prompt().lower()
    assert 'synonym' in prompt
    assert 'spelling variant' in prompt
    assert 'broader' in prompt
    assert 'narrower' in prompt
    assert 'missed' in prompt


def test_recall_request_targets_last_page() -> None:
    contexts = pl.DataFrame({
        'emaProductNumber': ['EMEA/H/C/1'] * 4,
        'smpcId': ['EMEA/H/C/1#1'] * 4,
        'page': [6, 7, 7, 7],
        'adverseEvent': ['Nausea', 'Rash', 'Headache', 'Rash'],
        'unitKeys': [['u1', 'u2'], ['u2'], ['u3'], ['u9']],  # Headache: grounded via the next unit's context page
    })
    unit = _unit()
    events = extracted_events(contexts, unit)
    assert events == ['Headache', 'Rash']
    content = _content(unit, events)
    assert content[0]['type'] == 'document'
    assert '- Headache' in content[1]['text']
    assert 'Nausea' not in content[1]['text']


def test_missed_excludes_extracted_case_insensitive() -> None:
    missed = [
        {'adverse_event': '  head   ACHE ', 'evidence_quote': 'q1'},
        {'adverse_event': 'Dizziness', 'evidence_quote': 'q2'},
    ]
    kept = drop_extracted(missed, ['Head ache', 'Rash'])
    assert [m['adverse_event'] for m in kept] == ['Dizziness']


def test_units_sampled_seeded() -> None:
    keys = [f'k{i:04d}' for i in range(1000)]
    first = sample_unit_keys(keys, 300, 20261210)
    assert first == sample_unit_keys(keys[::-1], 300, 20261210)
    assert len(set(first)) == 300
    assert first != sample_unit_keys(keys, 300, 1)


def test_products_sampled_seeded_among_those_with_units() -> None:
    products = pl.DataFrame({'emaProductNumber': [f'p{i:03d}' for i in range(100)], 'units': [0, *[3] * 99]})
    first = sample_products(products, 10, 20261210)
    assert first.height == 10
    assert 'p000' not in first['emaProductNumber'].to_list()
    assert first.equals(sample_products(products.reverse(), 10, 20261210))
    assert not first.equals(sample_products(products, 10, 1))
    assert sample_products(products, 500, 1).height == 99


PARITY = next(
    iter(sorted((Path(__file__).parents[3] / 'work/side-effects/parity/2026-12-10-r8a/side_effects').glob('*/'))), None
)
PDFS = Path(__file__).parents[3] / 'work/side-effects/raw/safety2_archive/safety2/documents/gold_12docs'
needs_data = pytest.mark.skipif(PARITY is None or not PDFS.is_dir(), reason='parity snapshot not available')


@needs_data
def test_missed_events_end_to_end_with_fake_runner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, list[dict]] = {}

    def fake_run_records(contents: dict[str, list[dict]], **kwargs: object) -> tuple[dict[str, str], dict[str, str]]:
        assert kwargs['record_model'] == 'side_effects_recall'
        assert kwargs['model'] == 'claude-sonnet-5-5'
        assert kwargs['max_tokens'] == 8000
        seen.update(contents)
        answer = json.dumps({'missed': [{'adverse_event': 'Zzz new event', 'evidence_quote': 'q'}]})
        return dict.fromkeys(contents, answer), {}

    monkeypatch.setattr(recall_judge, 'run_records', fake_run_records)
    frame = missed_events(PARITY, PDFS, tmp_path, n_units=5, n_products=2)
    assert len(seen) == 5
    assert frame.columns == ['emaProductNumber', 'smpcId', 'page', 'unitKey', 'adverseEvent', 'evidenceQuote']
    assert frame.height == 5
    checked = pl.read_parquet(tmp_path / 'units_checked.parquet')
    assert checked.columns == ['unitKey', 'emaProductNumber', 'smpcId', 'page']
    assert checked.height == 5
    assert pl.read_parquet(tmp_path / 'missed.parquet').equals(frame)


@needs_data
def test_missed_events_stops_over_budget(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recall_judge, 'REQUEST_COST', 100.0)
    with pytest.raises(BudgetExceededError):
        missed_events(PARITY, PDFS, tmp_path, n_units=3, n_products=2)


class _FakeHandle:
    """A StorageHandle whose ``gs://bucket/...`` locations live under a local directory."""

    root: Path

    def __init__(self, location: str | Path, config: object = None) -> None:
        self.path = self.root / str(location).removeprefix('gs://')

    def read(self) -> tuple[bytes, None]:
        return self.path.read_bytes(), None

    def open(self, mode: str) -> object:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        return self.path.open(mode)


def test_missed_events_reads_and_writes_gs_uris(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _FakeHandle.root = tmp_path / 'bucket'
    monkeypatch.setattr(recall_judge, 'StorageHandle', _FakeHandle)
    snapshot = _FakeHandle.root / 'b/snap'
    for table, frame in {
        'products': pl.DataFrame({'emaProductNumber': ['EMEA/H/C/1'], 'pdfPath': ['pdf/a.pdf'], 'units': [2]}),
        'contexts': pl.DataFrame({
            'emaProductNumber': ['EMEA/H/C/1'],
            'smpcId': ['EMEA/H/C/1#1'],
            'page': [3],
            'adverseEvent': ['Rash'],
            'unitKeys': [['k1']],
        }),
    }.items():
        (snapshot / table).mkdir(parents=True)
        frame.write_parquet(snapshot / table / 'data.parquet')
    (_FakeHandle.root / 'b/pdf').mkdir()
    (_FakeHandle.root / 'b/pdf/a.pdf').write_bytes(b'%PDF')
    units = [Unit(f'k{i}', 'EMEA/H/C/1', 'EMEA/H/C/1#1', 2 + i, b'%PDF', 't', True) for i in (1, 2)]
    monkeypatch.setattr(recall_judge, 'build_units', lambda content, number: units if content == b'%PDF' else [])
    seen: dict[str, list[dict]] = {}

    def fake_run_records(contents: dict[str, list[dict]], **kwargs: object) -> tuple[dict[str, str], dict[str, str]]:
        seen.update(contents)
        answer = json.dumps({
            'missed': [
                {'adverse_event': 'rash', 'evidence_quote': 'q'},
                {'adverse_event': 'Itch', 'evidence_quote': 'q'},
            ]
        })
        return dict.fromkeys(contents, answer), {}

    monkeypatch.setattr(recall_judge, 'run_records', fake_run_records)
    config = Config(step='t', steps=['t'], work_path=tmp_path / 'work')
    frame = missed_events(
        'gs://b/snap/', 'gs://b/pdf', 'gs://b/out', n_units=2, store_uri=str(tmp_path / 'store'), config=config
    )
    assert len(seen) == 2
    # unit k1 is on page 3 with Rash extracted, so only Itch is missed there; unit k2 (page 4) misses both
    assert sorted(zip(frame['unitKey'], frame['adverseEvent'], strict=True)) == [
        ('k1', 'Itch'),
        ('k2', 'Itch'),
        ('k2', 'rash'),
    ]
    assert pl.read_parquet(_FakeHandle.root / 'b/out/missed.parquet').equals(frame)
    checked = pl.read_parquet(_FakeHandle.root / 'b/out/units_checked.parquet')
    assert checked.rows() == [
        ('k1', 'EMEA/H/C/1', 'EMEA/H/C/1#1', 3),
        ('k2', 'EMEA/H/C/1', 'EMEA/H/C/1#1', 4),
    ]
