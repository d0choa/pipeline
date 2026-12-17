"""Tests for the full-run scorers' arms."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import polars as pl

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / 'onsides'))
sys.path.insert(0, str(HERE.parent / 'parity'))
sys.path.append(str(HERE))  # after the onsides directory: its score_onsides is not this directory's

from arms import arm_frames, default_arm  # noqa: E402

spec = importlib.util.spec_from_file_location('fullrun_score_onsides', HERE / 'score_onsides.py')
fullrun = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fullrun)

NAN = float('nan')
VOCAB = {'rash': {2}, 'fatigue': {3}, 'nausea': {4}}
ROWS = [
    {'label': 'a', 'emaProductNumber': 'A', 'adverse_events': [['rash', 'rash', 2.0, NAN, NAN, 1, 4]]},
    {'label': 'iasibon', 'emaProductNumber': 'I', 'adverse_events': [['fatigue', 'fatigue', 3.0, NAN, NAN, 1, 7]]},
]


def _summary(**extra: list) -> pl.DataFrame:
    return pl.DataFrame({
        'emaProductNumber': ['A', 'A', 'I'],
        'adverseEvent': ['Rash', 'Nausea', 'Rash'],
        'smpcIds': [['A#1'], ['A#1'], ['I#1']],
        'eventRole': ['reaction'] * 3,
        'agreement': [1.0, 1.0, 1.0],
        **extra,
    })


def test_default_filter_applies_to_summary() -> None:
    summary = _summary(attribution=['product', 'combination', 'product'])
    full, default = arm_frames(summary)
    assert full['adverseEvent'].to_list() == ['Rash', 'Nausea', 'Rash']
    assert default['adverseEvent'].to_list() == ['Rash', 'Rash']
    assert default_arm(summary).height == 2


def test_snapshot_without_attribution_reads_as_product() -> None:
    full, default = arm_frames(_summary())
    assert full.height == default.height == 3


def test_changed_label_scored_apart() -> None:
    summary = _summary(attribution=['product', 'combination', 'product'])
    result = fullrun.score(summary, ROWS, VOCAB, no_section=set(), changed={'iasibon': 'film-coated tablets SmPC only'})
    default = result['default']['union']
    assert default['pooled']['string']['labels'] == 1  # iasibon is not pooled
    assert default['pooled']['string']['recall'] == 1.0
    assert default['pooled']['string']['precision'] == 1.0  # the combination row (nausea) is out of the default arm
    assert result['apart']['default']['union']['iasibon']['reason'] == 'film-coated tablets SmPC only'
    assert result['apart']['default']['union']['iasibon']['score']['string']['found'] == 0
    full = result['full']['union']
    assert full['pooled']['string']['precision'] == 0.5
