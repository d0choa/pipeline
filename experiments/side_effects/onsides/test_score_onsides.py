"""Tests for the OnSIDES-ANNOT EU scorer."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from score_onsides import annotated_events, load_vocabulary, missed_events, normalise, pool, score_label

NAN = float('nan')
VOCAB = {
    'stomatitis': {1},
    'mouth inflammation': {1},  # an LLT of the same PT carries a different id in practice; here shared for the test
    'rash': {2},
    'fatigue': {3},
    'infection nos': {4},
    'infection': {5},
}
ANNOTATIONS = [
    ['stomatitis', 'stomatitis', 1.0, 'stomatitis', 1.0, 10, 10],
    ['Stomatitis', 'stomatitis', 1.0, 'stomatitis', 1.0, 90, 10],
    ['rash', 'rash', 2.0, NAN, NAN, 20, 4],
    ['fatigue', 'fatigue', 3.0, 'fatigue', 3.0, 30, 7],
    ['infections', 'Infection NOS', 4.0, NAN, NAN, 40, 10],
]


def test_normalise() -> None:
    assert normalise('Stomatitis,  (oral)') == 'stomatitis oral'
    assert normalise(None) == ''


def test_load_vocabulary(tmp_path: Path) -> None:
    path = tmp_path / 'v.csv'
    path.write_text('meddra_id,meddra_name,meddra_term_type\n10000050,"Abdominal adhesions",PT\n', encoding='utf-8')
    assert load_vocabulary(path) == {'abdominal adhesions': {10000050}}


def test_distinct_events_merge_mentions() -> None:
    assert [e.key for e in annotated_events(ANNOTATIONS)] == ['stomatitis', 'rash', 'fatigue', 'infection nos']


def test_string_and_concept_matching() -> None:
    # 'infection' has no string match for 'infection nos' / 'infections' but a different id: no concept match either
    ours = {'stomatitis', 'rash', 'infection', 'nausea'}
    score = score_label(ANNOTATIONS, ours, VOCAB)
    assert score['string'] == {'annotated': 4, 'found': 2, 'ours': 4, 'ours_matched': 2}
    assert score['concept'] == {'annotated': 4, 'found': 2, 'ours': 4, 'ours_matched': 2}


def test_concept_match_beats_string_synonym() -> None:
    score = score_label(ANNOTATIONS, {'mouth inflammation'}, VOCAB)
    assert score['string']['found'] == 0
    assert score['concept']['found'] == 1
    assert score['concept']['ours_matched'] == 1


def test_label_without_annotations_is_left_out_of_pooling() -> None:
    assert score_label([], {'rash'}, VOCAB) is None
    per_label = {'a': score_label(ANNOTATIONS, {'rash', 'fatigue'}, VOCAB), 'none': score_label([], {'x'}, VOCAB)}
    pooled = pool(per_label)
    assert pooled['string']['labels'] == 1
    assert pooled['string']['recall'] == 0.5
    assert pooled['string']['precision'] == 1.0


def test_missed_events() -> None:
    assert [e.key for e in missed_events(ANNOTATIONS, {'rash', 'mouth inflammation'}, VOCAB)] == [
        'fatigue',
        'infection nos',
    ]


def test_concept_recall_is_a_superset_of_string_recall() -> None:
    # 'infection nos' is not in the vocabulary: concept must still count the string match
    ours = {e.key for e in annotated_events(ANNOTATIONS)}
    score = score_label(ANNOTATIONS, ours, VOCAB)
    assert score['concept'] == {'annotated': 4, 'found': 4, 'ours': 4, 'ours_matched': 4}
    assert missed_events(ANNOTATIONS, ours, VOCAB) == []
