import pytest

from pts.transformers.clinical_mira.side_effects.terms import display_term, event_key, label_key, severity_scope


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
        ('Injection site: pain', 'Injection site pain'),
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
        ('Blood pressure increased', 'Blood pressure decreased'),
        ('Pain in extremity', 'Pain'),
        ('Leukaemia', 'Transformation to leukaemia'),
    ],
)
def test_event_key_keeps_distinct_events(a, b):
    assert event_key(a) != event_key(b)


@pytest.mark.parametrize(
    ('a', 'b'),
    [
        ('Extremity pain', 'Pain in extremity'),
        ('increase in blood urea', 'Blood urea increased'),
        ('increase in blood creatinine', 'Blood creatinine increased'),
        ('decreased bone density', 'Bone density decreased'),
        ('At the injection site: pain', 'Pain at the injection site'),
        ('elevated blood pressure', 'Blood pressure increased'),
    ],
)
def test_event_key_merges_paraphrases(a, b):
    assert event_key(a) == event_key(b)


def test_event_key_abbreviation_whole_token():
    assert event_key('Malt allergy') == 'allergy malt'
    assert event_key('AST increased') == 'aminotransferase aspartate increased'


def test_event_key_keeps_words_ending_in_s():
    assert event_key('Herpes') == 'herpes'
    assert event_key('Diabetes mellitus') == 'diabetes mellitus'
    assert event_key('Abscess') == 'abscess'


def test_display_term_strips_markers_keeps_case():
    assert display_term('Acute myeloid leukaemia1') == 'Acute myeloid leukaemia'
    assert display_term('Abdominal pain* (see section 4.4)') == 'Abdominal pain'
    assert display_term('Vitamin B12') == 'Vitamin B12'


@pytest.mark.parametrize(
    ('a', 'b'),
    [
        ('capecitabine in combination treatment', 'Capecitabine in combination therapy'),
        ('patients with follicular lymphoma', 'follicular lymphoma'),
        ('adults', 'Adults'),
        ('adults', 'adult patients'),
        ('adolescents aged 13-17', 'adolescent patients (aged 13-17 years)'),
    ],
)
def test_label_key_folds_wording(a, b):
    assert label_key(a) == label_key(b)


@pytest.mark.parametrize(
    ('a', 'b'),
    [
        ('paediatric patients', 'adults'),
        ('capecitabine monotherapy', 'capecitabine in combination therapy'),
        ('patients with mantle cell lymphoma', 'patients with mantle cell lymphoma treated with lenalidomide'),
        ('patients <65 years', 'patients >65 years'),
        ('patients ≥65 years', 'patients <65 years'),
        ('0.5 mg/kg', '5.0 mg/kg'),
        (
            'nivolumab 1 mg/kg in combination with ipilimumab 3 mg/kg',
            'nivolumab 3 mg/kg in combination with ipilimumab 1 mg/kg',
        ),
        ('patients with brain metastases', 'patients with treated brain metastases'),
    ],
)
def test_label_key_keeps_distinct_labels(a, b):
    assert label_key(a) != label_key(b)


def test_label_key_of_none_is_empty():
    assert label_key(None) == ''


def test_event_key_folds_apostrophes():
    assert event_key("Sjogren's syndrome") == event_key('Sjogren\u2019s syndrome')


def test_event_key_folds_lab_word_order_variants():
    assert event_key('ALT increased') == event_key('Increased ALT') == event_key('Alanine aminotransferase increased')


def test_variant_table_never_joins_two_tests():
    assert event_key('ALT increased') != event_key('AST increased')
    assert event_key('Neutropenia') != event_key('Neutrophil count decreased')


@pytest.mark.parametrize(
    ('raw', 'scope'),
    [
        (None, 'all'),
        ('all grades', 'all'),
        ('any grade', 'all'),
        ('G3/4', 'grade 3-4'),
        ('Grade 3-4', 'grade 3-4'),
        ('grade ≥ 3', 'grade ≥3'),
        ('Grade 3', 'grade 3'),
        ('serious', 'serious'),
        ('severe', 'severe'),
        ('fatal', 'fatal'),
        ('mild to moderate', 'other'),
    ],
)
def test_severity_scope(raw, scope):
    assert severity_scope(raw) == scope
