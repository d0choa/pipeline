"""Tests for the OnSIDES-ANNOT EU scorer."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from score_onsides import (
    annotated_events,
    clean_annotations,
    load_vocabulary,
    missed_events,
    normalise,
    pool,
    score_label,
    term_ids,
    variants,
)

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
    # 'infection' has no string match, but the mention 'infections' singularises to a vocabulary name sharing its id
    ours = {'stomatitis', 'rash', 'infection', 'nausea'}
    score = score_label(ANNOTATIONS, ours, VOCAB)
    assert score['string'] == {'annotated': 4, 'found': 2, 'ours': 4, 'ours_matched': 2}
    assert score['concept'] == {'annotated': 4, 'found': 3, 'ours': 4, 'ours_matched': 3}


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


def _ann(mention: str, name: str, offset: int) -> list:
    return [mention, name, 1.0, NAN, NAN, offset, len(mention)]


def test_clean_drops_partial_words_partial_names_and_generic_terms() -> None:
    text = 'suspected rash and fatal outcome; adverse reaction; Eye disorders: cough'
    annotations = [
        _ann('spect', 'Spect', text.index('spect')),  # inside "suspected"
        _ann('rash', 'rash', text.index('rash')),
        _ann('fatal', 'Fatal familial insomnia', text.index('fatal')),
        _ann('adverse reaction', 'adverse reaction', text.index('adverse')),
        _ann('Eye disorders', 'eye disorder', text.index('Eye')),
        _ann('cough', 'cough', text.index('cough')),
    ]
    kept, dropped = clean_annotations(annotations, text)
    assert [k[0] for k in kept] == ['rash', 'cough']
    assert dict(dropped) == {'not_whole_word': 1, 'part_of_longer_name': 1, 'generic_or_heading': 2}


def test_clean_generic_forms_with_nos_and_reordering() -> None:
    kept, dropped = clean_annotations([
        _ann('cardiac disorders', 'Disorder cardiac (NOS)', 0),
        _ann('investigations', 'Investigation', 0),
        _ann('nausea', 'nausea', 0),
    ])
    assert [k[0] for k in kept] == ['nausea']
    assert dropped['generic_or_heading'] == 2


VARIANT_VOCAB = {
    'hypersensitivity reaction': {10},
    'infection': {11},
    'drug reaction with eosinophilia and systemic symptoms': {12},
}


def test_variants_singularise_and_drop_trailing_abbreviation() -> None:
    assert term_ids('hypersensitivity reactions', VARIANT_VOCAB) == {10}
    assert term_ids('infections', VARIANT_VOCAB) == {11}
    assert term_ids('drug reaction with eosinophilia and systemic symptoms (DRESS)', VARIANT_VOCAB) == {12}
    assert 'infection' in variants('Infections', VARIANT_VOCAB)
    assert term_ids('status', VARIANT_VOCAB) == set()


ABBREVIATION_VOCAB = {**VARIANT_VOCAB, 'blood pressure': {20}, 'blood pressure increased': {21}}


def test_variants_drop_only_a_trailing_parenthetical_or_abbreviation() -> None:
    assert term_ids('blood pressure increased', ABBREVIATION_VOCAB) == {21}
    assert term_ids('Blood pressure increased', ABBREVIATION_VOCAB) == {21}
    assert term_ids('BLOOD PRESSURE INCREASED', ABBREVIATION_VOCAB) == {21}
    assert term_ids('BLOOD PRESSURE HIGH', ABBREVIATION_VOCAB) == set()  # all capitals: "HIGH" is a word
    assert term_ids('drug reaction with eosinophilia and systemic symptoms DRESS', ABBREVIATION_VOCAB) == {12}
    # normalised text has lost the parentheses: only its raw forms can drop them
    dress = 'drug reaction with eosinophilia and systemic symptoms (DRESS)'
    assert term_ids('drug reaction with eosinophilia and systemic symptoms dress', ABBREVIATION_VOCAB) == set()
    assert term_ids(normalise(dress), ABBREVIATION_VOCAB, {normalise(dress): {dress}}) == {12}


def test_concept_match_through_raw_forms_of_our_events() -> None:
    dress = 'drug reaction with eosinophilia and systemic symptoms (DRESS)'
    annotations = [[dress, 'Drug reaction with eosinophilia and systemic symptoms', 12.0, NAN, NAN, 0, len(dress)]]
    ours = {normalise(dress)}
    assert score_label(annotations, ours, ABBREVIATION_VOCAB)['string']['found'] == 1  # mention matches as string
    other = [['DRESS syndrome', 'Drug reaction with eosinophilia and systemic symptoms', 12.0, NAN, NAN, 0, 14]]
    assert score_label(other, ours, ABBREVIATION_VOCAB)['concept']['found'] == 0
    score = score_label(other, ours, ABBREVIATION_VOCAB, {normalise(dress): {dress}})
    assert score['concept'] == {'annotated': 1, 'found': 1, 'ours': 1, 'ours_matched': 1}


def test_concept_match_through_variants_on_both_sides() -> None:
    annotations = [['infections', 'infections', NAN, NAN, NAN, 0, 10]]
    score = score_label(annotations, {'infection'}, VARIANT_VOCAB)
    assert score['string']['found'] == 0
    assert score['concept'] == {'annotated': 1, 'found': 1, 'ours': 1, 'ours_matched': 1}


def test_clean_keeps_a_mention_that_is_its_name_without_nos() -> None:
    kept, dropped = clean_annotations([_ann('abdominal pain', 'Abdominal pain NOS', 0)], 'abdominal pain')
    assert len(kept) == 1
    assert not dropped


def _at(text: str, mention: str, name: str, anchor: str) -> list:
    return [mention, name, 1.0, NAN, NAN, text.index(anchor), len(mention)]


def test_whole_word_keeps_plurals_verb_endings_and_footnote_markers() -> None:
    # section texts from Afinitor and Actraphane
    text = (
        'pneumonia, alanine aminotransferase (alt) increased, aspartate\n'
        'haemorrhage b, hypertension , lymphoedemag \n'
        'common  dry skin, nail disorders, mild alopecia\n'
        'generalised hypersensitivity reactions (including\n'
        'reporting of suspected adverse reactions'
    )
    annotations = [
        _at(text, 'alanine aminotransferase (alt) increase', 'alanine aminotransferase increased', 'alanine'),
        _at(text, 'lymphoedema', 'lymphoedema', 'lymphoedema'),
        _at(text, 'nail disorder', 'Nail disorder', 'nail'),
        _at(text, 'hypersensitivity reaction', 'Hypersensitivity reaction', 'hypersensitivity'),
        _at(text, 'spect', 'SPECT', 'spect'),  # inside "suspected"
    ]
    kept, dropped = clean_annotations(annotations, text)
    assert [k[0] for k in kept] == [
        'alanine aminotransferase (alt) increase',
        'lymphoedema',
        'nail disorder',
        'hypersensitivity reaction',
    ]
    assert dict(dropped) == {'not_whole_word': 1}


def test_whole_word_drops_a_longer_word_on_the_right() -> None:
    text = 'rashes, rashness, rashing'
    kept, dropped = clean_annotations([_at(text, 'rash', 'rash', 'rashn'), _at(text, 'rash', 'rash', 'rashi')], text)
    assert not kept
    assert dict(dropped) == {'not_whole_word': 2}
    assert clean_annotations([_at(text, 'rash', 'rash', 'rashes')], text)[0]


def test_shifted_mentions_are_read_as_their_name() -> None:
    # Zirabev: OnSIDES stores slices shifted left of the word
    text = 'table 2 also includes adverse reactions which are\nproteinuria (see section 4.4)'
    offset = text.index('proteinuria') + 2
    shifted = ['oteinuria (', 'proteinuria', 1.0, NAN, NAN, offset, 11]
    no_name = ['verse reactions ', NAN, NAN, NAN, NAN, text.index('verse'), 16]
    kept, counts = clean_annotations([shifted, no_name], text)
    assert [k[0] for k in kept] == ['proteinuria']
    assert dict(counts) == {'shifted_mention': 1, 'generic_or_heading': 1}  # "adverse reactions" once widened
    assert [e.key for e in annotated_events(kept)] == ['proteinuria']
