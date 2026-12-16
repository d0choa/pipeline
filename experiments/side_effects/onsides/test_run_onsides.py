"""Tests for the OnSIDES run's arm scoring."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parents[1] / 'parity'))

from run_onsides import clean_rows, forms_by_product, majority_events, roles_by_product, score_arm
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


def test_per_run_contexts_skips_products_that_could_not_be_cut(monkeypatch, capsys) -> None:
    import run_onsides

    class Unit:
        unit_key = 'u1'

    seen = {}
    monkeypatch.setattr(run_onsides, 'read_manifest', lambda *_: 'manifest')
    monkeypatch.setattr(
        run_onsides, '_product_units', lambda *_: ([Unit(), Unit()], {'EMEA/H/C/004697': 'PdfminerException: x'})
    )
    monkeypatch.setattr(run_onsides, 'units_frame', lambda units: 'frame')

    def fake_extract(distinct, **kwargs):
        seen['distinct'] = len(distinct)
        return kwargs['run']

    monkeypatch.setattr(run_onsides, 'extract_units', fake_extract)
    monkeypatch.setattr(run_onsides, 'contexts_frame', lambda extractions, frame, manifest, runs: extractions)
    settings = type(
        'S', (), {'runs': 2, 'store_uri': 's', 'snapshot': 'n', 'extract_effort': 'medium', 'extract_prompt': 'p'}
    )()
    result = run_onsides.per_run_contexts(None, None, Path('/nonexistent'), settings)
    assert result == [1, 2]
    assert seen['distinct'] == 1  # the two units share a key
    assert 'skipping EMEA/H/C/004697' in capsys.readouterr().err


def test_roles_by_product_and_missed_found_by_role() -> None:
    import polars as pl

    contexts = pl.DataFrame({
        'emaProductNumber': ['A', 'A', 'A', 'B'],
        'smpcId': ['A#1', 'A#1', 'A#2', 'B#1'],
        'adverseEvent': ['Rash', 'Fatigue', 'Weight Loss', 'Rash'],
        'eventRole': ['reaction', 'manifestation', 'reaction', None],
    })
    roles = roles_by_product(contexts)
    assert roles == {'A': {'reaction': {'rash'}, 'manifestation': {'fatigue'}}, 'B': {'reaction': {'rash'}}}
    union = score_arm(ROWS, {'A': {'rash', 'fatigue'}, 'B': {'rash'}}, roles, VOCAB)
    assert union['missed_total'] == 0
    assert union['found_only_by_our_role'] == {'manifestation': 1}
    reactions = score_arm(ROWS, {'A': {'rash'}, 'B': {'rash'}}, roles, VOCAB)
    assert reactions['missed_by_our_role'] == {'manifestation': 1}


def test_clean_rows_counts_dropped_and_keeps_other_fields() -> None:
    rows = [
        {
            'label': 'a',
            'section_text': 'adverse reaction rash',
            'adverse_events': [
                ['adverse reaction', 'adverse reaction', NAN, NAN, NAN, 0, 16],
                ['rash', 'rash', 2.0, NAN, NAN, 17, 4],
            ],
        }
    ]
    cleaned, dropped = clean_rows(rows)
    assert [a[0] for a in cleaned[0]['adverse_events']] == ['rash']
    assert cleaned[0]['label'] == 'a'
    assert dict(dropped) == {'generic_or_heading': 1}


def test_forms_by_product_keeps_raw_texts_for_the_concept_lookup() -> None:
    import polars as pl

    dress = 'Drug reaction with eosinophilia and systemic symptoms (DRESS)'
    contexts = pl.DataFrame({
        'emaProductNumber': ['A', 'A', 'A'],
        'smpcId': ['A#1', 'A#1', 'A#2'],
        'adverseEvent': [dress, 'DRESS', 'Rash'],
    })
    forms = forms_by_product(contexts)
    assert forms == {'A': {'drug reaction with eosinophilia and systemic symptoms dress': {dress}, 'dress': {'DRESS'}}}
    rows = [{'label': 'a', 'emaProductNumber': 'A', 'adverse_events': [['DRESS syndrome', 'x', 12.0, NAN, NAN, 0, 14]]}]
    vocab = {'drug reaction with eosinophilia and systemic symptoms': {12}}
    ours = {'A': {'drug reaction with eosinophilia and systemic symptoms dress'}}
    assert score_arm(rows, ours, {}, vocab)['pooled']['concept']['recall'] == 0.0
    assert score_arm(rows, ours, {}, vocab, forms=forms)['pooled']['concept']['recall'] == 1.0


def test_majority_uses_event_agreement() -> None:
    import polars as pl

    # Sylvant rash: three runs word the population differently, so each context is at 1/3 but the event is at 1
    contexts = pl.DataFrame({
        'emaProductNumber': ['A', 'A', 'A', 'A'],
        'smpcId': ['A#1'] * 4,
        'adverseEvent': ['Rash', 'Rash', 'Rash', 'Fatigue'],
        'eventRole': ['reaction'] * 4,
        'agreement': [1 / 3, 1 / 3, 1 / 3, 1 / 3],
        'eventAgreement': [1.0, 1.0, 1.0, 1 / 3],
    })
    assert majority_events(contexts, runs=3) == {'A': {'rash'}}


def test_garbled_annotation_dropped() -> None:
    text = 'abscess diarrhoea congestive heart failure'
    annotations = [
        ['disordersdiarrhoea', 'diarrhoea', 1.0, NAN, NAN, 0, 18],
        ['abscess', 'abscess', 2.0, NAN, NAN, 0, 7],
    ]
    rows = [{'label': 'zirabev', 'section_text': None, 'label_text': text, 'adverse_events': annotations}]
    cleaned, dropped = clean_rows(rows)
    assert [a[0] for a in cleaned[0]['adverse_events']] == ['abscess']
    assert dict(dropped) == {'not_in_text': 1}
    kept, _ = clean_rows([{**rows[0], 'label_text': None}])  # no label text: nothing to check against
    assert len(kept[0]['adverse_events']) == 2
