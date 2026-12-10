"""Tests for the recall judge."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import polars as pl
import pytest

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
        'unitKeys': [['u1', 'u2'], ['u2'], ['u2'], ['u2']],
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
    frame = missed_events(PARITY, PDFS, tmp_path, n_units=5)
    assert len(seen) == 5
    assert frame.columns == ['emaProductNumber', 'smpcId', 'page', 'unitKey', 'adverseEvent', 'evidenceQuote']
    assert frame.height == 5
    assert pl.read_parquet(tmp_path / 'units_checked.parquet').height == 5
    assert pl.read_parquet(tmp_path / 'missed.parquet').equals(frame)


@needs_data
def test_missed_events_stops_over_budget(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recall_judge, 'REQUEST_COST', 100.0)
    with pytest.raises(BudgetExceededError):
        missed_events(PARITY, PDFS, tmp_path, n_units=3)
