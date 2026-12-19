import pytest

from pts.transformers.clinical_mira.side_effects.terms import (
    display_term,
    event_key,
    label_key,
    population_key,
    severity_scope,
    study_of,
    treatment_key,
)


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


KEYTRUDA = ['pembrolizumab']
KAFTRIO = ['ivacaftor', 'tezacaftor', 'elexacaftor']


@pytest.mark.parametrize(
    ('a', 'b'),
    [
        ('MPT (n = 124)', 'MPT'),
        ('recurrent or metastatic HNSCC (n=909)', 'recurrent or metastatic HNSCC'),
        ('patients with recurrent or metastatic HNSCC (N=909)', 'recurrent or metastatic HNSCC'),
        ('patients treated with axitinib or lenvatinib (n=1 456)', 'patients treated with axitinib or lenvatinib'),
    ],
)
def test_population_key_strips_n(a, b):
    assert population_key(a) == population_key(b)
    assert treatment_key(a, []) == treatment_key(b, [])


def test_population_key_of_none_is_empty():
    assert population_key(None) == ''


def test_treatment_key_drops_own_drug_name():
    assert treatment_key('pembrolizumab in combination with axitinib or lenvatinib', KEYTRUDA) == treatment_key(
        'In combination with axitinib or lenvatinib', KEYTRUDA
    )
    assert treatment_key('pembrolizumab with axitinib', KEYTRUDA) != treatment_key('with lenvatinib', KEYTRUDA)
    assert treatment_key('with axitinib', KEYTRUDA) != treatment_key('with lenvatinib', KEYTRUDA)


def test_treatment_key_keeps_own_drug_name_mid_text():
    # only a leading run of own names drops: "per" abbreviates pembrolizumab but is not one here
    assert treatment_key('dosed per protocol', KEYTRUDA) == label_key('dosed per protocol')
    assert treatment_key('chemotherapy followed by pembrolizumab', KEYTRUDA) == label_key(
        'chemotherapy followed by pembrolizumab'
    )


def test_treatment_key_drops_own_abbreviations():
    assert treatment_key('IVA/TEZ/ELX-treated patients', KAFTRIO) == treatment_key('IVA/TEZ/ELX', KAFTRIO)
    assert treatment_key('IVA/TEZ/ELX', KAFTRIO) == treatment_key('ivacaftor/tezacaftor/elexacaftor', KAFTRIO)
    assert treatment_key('IVA/TEZ/ELX in combination with IVA', KAFTRIO) == treatment_key(
        'in combination with IVA', KAFTRIO
    )


def test_treatment_key_drug_name_only_is_not_unstated():
    assert treatment_key('IVA/TEZ/ELX', KAFTRIO) != treatment_key(None, KAFTRIO) == ''
    assert treatment_key('ivacaftor', KAFTRIO) != treatment_key('IVA/TEZ/ELX', KAFTRIO)


def test_study_of():
    quote = (
        'During study 445-111 in patients aged 2 to less than 6 years, 15 (20.0%) subjects had at least 1 rash event'
    )
    assert study_of(quote) == '445-111'
    assert study_of('an incidence of rash events (e.g., rash, rash pruritic) of 10.9% (study 445-102)') == '445-102'
    assert study_of('in study 445-102') == '445-102'
    assert study_of('15 (20.0%) subjects had at least 1 rash event, 4 (9.8%) females and 11 (32.4%) males.') is None
    assert study_of(None) is None


@pytest.mark.parametrize(
    ('a', 'b'),
    [
        ('Leucopenia', 'Leukopenia'),
        ('Leucopoenia', 'Leukopenia'),
        ('MDS', 'MDSs'),
        ('Myelodysplastic syndromes', 'MDS'),
        ('Tumour flare', 'Tumour flare reaction'),
        ('Rash (including rash maculopapular)', 'Rash'),
        ('Upper respiratory tract infection (including pharyngitis, rhinitis', 'Upper respiratory tract infection'),
    ],
)
def test_event_key_merges_r4_spelling_variants(a, b):
    # Revlimid writes leucopenia, leukopenia and MDSs; Keytruda and Opdivo bracket a composite's members
    assert event_key(a) == event_key(b)


@pytest.mark.parametrize(
    ('a', 'b'), [('Herpes', 'Herpe'), ('Leukocytosis', 'Leukopenia'), ('Rash', 'Rash maculopapular')]
)
def test_event_key_keeps_r4_distinct_terms(a, b):
    assert event_key(a) != event_key(b)
