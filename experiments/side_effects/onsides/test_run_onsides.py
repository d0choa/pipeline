"""Tests for the OnSIDES run's arm scoring."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parents[1] / 'parity'))

from run_onsides import score_arm
from score_onsides import annotated_events

NAN = float('nan')
VOCAB = {'rash': {2}, 'fatigue': {3}, 'weight loss': {7}}
ROWS = [
    {
        'label': 'a',
        'emaProductNumber': 'A',
        'adverse_events': [['rash', 'rash', 2.0, NAN, NAN, 1, 4], ['fatigue', 'fatigue', 3.0, NAN, NAN, 9, 7]],
    },
    {'label': 'b', 'emaProductNumber': 'B', 'adverse_events': [['rash', 'rash', 2.0, NAN, NAN, 1, 4]]},
]


def test_oracle_scores_one_and_counts_roles() -> None:
    ours = {r['emaProductNumber']: {e.key for e in annotated_events(r['adverse_events'])} for r in ROWS}
    arm = score_arm(ROWS, ours, {}, VOCAB)
    for measure in ('string', 'concept'):
        assert arm['pooled'][measure]['recall'] == 1.0
        assert arm['pooled'][measure]['precision'] == 1.0
    assert arm['missed_total'] == 0
    assert arm['no_4_8'] == []


def test_missed_by_role_and_extra_terms() -> None:
    ours = {'A': {'rash', 'nausea'}, 'B': {'rash'}}
    roles = {'A': {'reaction': {'rash', 'nausea'}, 'manifestation': {'fatigue'}}}
    arm = score_arm(ROWS, ours, roles, VOCAB)
    assert arm['missed_total'] == 1
    assert arm['missed_by_our_role'] == {'manifestation': 1}
    assert arm['top_missed'] == [('fatigue', 1)]
    assert arm['top_extra'] == [('nausea', 1)]


def test_product_without_4_8_is_left_out_not_scored_zero() -> None:
    arm = score_arm(ROWS, {'B': {'rash'}}, {}, VOCAB, no_section={'A'})
    assert arm['no_4_8'] == ['a']
    assert arm['pooled']['string']['labels'] == 1
    assert arm['pooled']['string']['recall'] == 1.0
    assert arm['missed_total'] == 0


def test_product_with_failed_extraction_still_scores_zero() -> None:
    arm = score_arm(ROWS, {'B': {'rash'}}, {}, VOCAB)  # A has a 4.8 but no contexts
    assert arm['no_4_8'] == []
    assert arm['pooled']['string']['recall'] == 1 / 3
