import pytest

from pts.transformers.clinical_mira.side_effects.terms import display_term, event_key


@pytest.mark.parametrize(
    ('a', 'b'),
    [
        ('Abdominal pain*', 'Abdominal pain'),
        ('Scleritis****', 'Scleritis'),
        ('Acute myeloid leukaemia1', 'Acute myeloid leukaemia'),
        ('Hypersensitivity†', 'hypersensitivity'),
        ('Neutropenia (see section 4.4)', 'Neutropenia'),
        ('Pure red cell aplasia (PRCA)', 'Pure red cell aplasia'),
        ('Diarrhea', 'Diarrhoea'),
        ('Paresthesia', 'Paraesthesia'),
        ('Hypomagnesemia', 'Hypomagnesaemia'),
        ('Edema peripheral', 'Oedema peripheral'),
        ('Gastroesophageal reflux disease', 'Gastro-oesophageal reflux disease'),
        ('Hemorrhage', 'Haemorrhage'),
        ('Anemia', 'Anaemia'),
        ('CRS', 'Cytokine release syndrome'),
        ('ALT increased', 'Alanine aminotransferase increased'),
        ('Pain at the injection site', 'Injection site pain'),
        ('Redness at the injection site', 'Injection site redness'),
        ('Bacterial infection(s)', 'Bacterial infection'),
        ('Anaphylactic reactions', 'Anaphylactic reaction'),
        ('pain in the extremity', 'Pain in extremity'),
    ],
)
def test_event_key_merges_variants(a, b):
    assert event_key(a) == event_key(b)


@pytest.mark.parametrize(
    ('a', 'b'),
    [
        ('Type 1 diabetes mellitus', 'Diabetes mellitus'),
        ('Hepatitis B', 'Hepatitis'),
        ('Neutropenia', 'Febrile neutropenia'),
        ('Grade 3 neutropenia', 'Neutropenia'),
    ],
)
def test_event_key_keeps_distinct_events(a, b):
    assert event_key(a) != event_key(b)


def test_event_key_abbreviation_whole_token():
    assert event_key('Malt allergy') == 'malt allergy'
    assert event_key('AST increased') == 'aspartate aminotransferase increased'


def test_event_key_keeps_words_ending_in_s():
    assert event_key('Herpes') == 'herpes'
    assert event_key('Diabetes mellitus') == 'diabetes mellitus'
    assert event_key('Abscess') == 'abscess'


def test_display_term_strips_markers_keeps_case():
    assert display_term('Acute myeloid leukaemia1') == 'Acute myeloid leukaemia'
    assert display_term('Abdominal pain* (see section 4.4)') == 'Abdominal pain'
    assert display_term('Vitamin B12') == 'Vitamin B12'
