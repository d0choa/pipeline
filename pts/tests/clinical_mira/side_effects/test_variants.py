from pts.transformers.clinical_mira.side_effects.terms import event_key
from pts.transformers.clinical_mira.side_effects.variants import GENERIC_LAB_FORMS, SPECIFIC_LAB_FORMS
from tests.clinical_mira.side_effects.label_fixtures import ctx, labelled, summary


def _terms(rows: list[dict]) -> list[str]:
    return sorted(summary(rows)['adverseEvent'].to_list())


def test_lab_forms_are_event_keys():
    assert {
        event_key('Aminotransferase increased'),
        event_key('Transaminase elevations'),
        event_key('Transaminases increased'),
    } <= GENERIC_LAB_FORMS
    assert event_key('Hepatic enzyme increased') not in GENERIC_LAB_FORMS
    assert {event_key('ALT increased'), event_key('AST increased')} == SPECIFIC_LAB_FORMS


def test_alt_word_order_variants_one_row():
    assert len(summary([ctx('1', 'ALT increased'), ctx('2', 'Increased ALT')])) == 1


def test_aminotransferase_folds_into_the_only_specific_test():
    rows = [ctx('1', 'ALT increased'), ctx('2', 'ALT increased'), ctx('3', 'Aminotransferase increased')]
    assert _terms(rows) == ['ALT increased']


def test_generic_form_with_two_specific_tests_stays_apart():
    """Kalydeco: ALT and AST each a row; the aminotransferase and transaminase forms one row of their own."""
    rows = [
        ctx('1', 'ALT increased'),
        ctx('2', 'AST increased'),
        ctx('3', 'Aminotransferase increased'),
        ctx('4', 'Transaminase elevations'),
        ctx('5', 'Transaminase elevations'),
    ]
    assert _terms(rows) == ['ALT increased', 'AST increased', 'Transaminase elevations']


def test_keytruda_immune_mediated_severe_skin_reactions_folds():
    rows = [
        ctx('1', 'severe skin reactions', frequencyPercent=1.4),
        ctx('2', 'Immune-mediated severe skin reactions', frequencyPercent=1.7),
    ]
    row = summary(rows).row(0, named=True)
    assert row['adverseEvent'] == 'severe skin reactions'
    assert {e['severityScope'] for e in row['frequencyByPopulation']} == {'all'}


def test_keytruda_immune_mediated_adverse_reactions_do_not_fold_into_adverse_reactions():
    """A qualified grouping does not fold into a generic one: the generic row is no event of its own."""
    rows = [ctx('1', 'adverse reactions', frequencyWord='very common'), ctx('2', 'immune-mediated adverse reactions')]
    assert _terms(rows) == ['adverse reactions', 'immune-mediated adverse reactions']


def test_keytruda_severe_infusion_reaction_is_a_scoped_entry():
    rows = [
        ctx('1', 'infusion-related reaction', frequencyPercent=3.4),
        ctx('2', 'severe infusion-related reactions', frequencyWord='uncommon', frequencyPercent=0.2),
    ]
    frame = summary(rows)
    assert frame['adverseEvent'].to_list() == ['infusion-related reaction']
    row = frame.row(0, named=True)
    scopes = {e['frequencyPercent']: e['severityScope'] for e in row['frequencyByPopulation']}
    assert scopes == {3.4: 'all', 0.2: 'severe'}
    assert row['frequencyCategory'] == 'common'


def test_prefix_kept_without_base_row():
    """Thalidomide BMS: no "cutaneous reactions" row, so "Severe cutaneous reactions" stays its own row."""
    rows = [ctx('1', 'Severe cutaneous reactions'), ctx('2', 'severe skin reactions')]
    assert _terms(rows) == ['Severe cutaneous reactions', 'severe skin reactions']
    contexts = labelled(rows)
    assert (contexts['variantKey'] == contexts['eventKey']).all()


def test_folds_stay_within_product():
    rows = [
        ctx('1', 'ALT increased'),
        ctx('2', 'Aminotransferase increased'),
        ctx('3', 'Aminotransferase increased', emaProductNumber='P2', smpcId='P2#3'),
    ]
    frame = summary(rows)
    assert sorted(frame.select('emaProductNumber', 'adverseEvent').iter_rows()) == [
        ('P1', 'ALT increased'),
        ('P2', 'Aminotransferase increased'),
    ]


def test_bilirubin_variants_one_row():
    """Keytruda: "bilirubin increased" and "blood bilirubin increased"."""
    assert len(summary([ctx('1', 'bilirubin increased'), ctx('2', 'blood bilirubin increased')])) == 1


def test_variant_key_defaults_to_event_key():
    contexts = labelled([ctx('1', 'Nausea'), ctx('2', 'Vomiting')])
    assert contexts['variantKey'].to_list() == contexts['eventKey'].to_list()


def test_folded_row_keeps_the_base_canonical_term():
    rows = [
        ctx('1', 'infusion-related reaction', termCanonical='infusion-related reaction', agreement=0.6),
        ctx('2', 'severe infusion-related reactions', termCanonical='severe infusion-related reactions'),
    ]
    frame = summary(rows)
    assert frame.select('adverseEvent', 'termCanonical').rows() == [
        ('infusion-related reaction', 'infusion-related reaction')
    ]


def _entries(row: dict) -> set[tuple]:
    return {(e['frequencyCategory'], e['frequencyPercent'], e['severityScope']) for e in row['frequencyByPopulation']}


def test_serious_fold_keeps_the_variants_stated_bands():
    """Truxima: "serious viral infection" (rare, not known) folds into "viral infections" as serious entries."""
    rows = [
        ctx('16', 'viral infections', frequencyWord='very common'),
        ctx('23', 'serious viral infection', frequencyWord='rare'),
        ctx('29', 'serious viral infection', frequencyWord='not known', source='postmarketing'),
    ]
    frame = summary(rows)
    assert frame['adverseEvent'].to_list() == ['viral infections']
    row = frame.row(0, named=True)
    assert _entries(row) == {('very common', None, 'all'), ('rare', None, 'serious'), ('not known', None, 'serious')}
    assert row['frequencyCategory'] == 'very common'


def test_severity_restricted_word_without_a_prefix_fold_stays_dropped():
    """Ibrance: a stated word beside a grade 4 restriction is not the restricted rate's band (D41)."""
    rows = [
        ctx('1', 'Neutropenia', frequencyWord='very common', frequencyPercent=80.6),
        ctx('2', 'Neutropenia', frequencyWord='very common', severity='grade 4'),
    ]
    row = summary(rows).row(0, named=True)
    assert _entries(row) == {('very common', 80.6, 'all')}


def test_folds_stay_within_attribution():
    """Jemperli: combination "Myocarditis" and the product's "immune-mediated myocarditis" stay two rows."""
    rows = [
        ctx(
            '12',
            'Myocarditis',
            frequencyWord='uncommon',
            treatmentDescription='dostarlimab in combination with chemotherapy',
            tableLocation='Cardiac disorders; Uncommon; Dostarlimab in combination with chemotherapy column',
        ),
        ctx('13', 'immune-mediated myocarditis', tableLocation='footnote h'),
    ]
    types = {'dostarlimab in combination with chemotherapy': ('combination', ['chemotherapy'])}
    frame = summary(rows, inn='dostarlimab', types=types)
    assert sorted(frame.select('adverseEvent', 'attribution').rows()) == [
        ('Myocarditis', 'combination'),
        ('immune-mediated myocarditis', 'product'),
    ]
    contexts = labelled(rows, inn='dostarlimab', types=types)
    assert (contexts['variantKey'] == contexts['eventKey']).all()


def test_product_variant_keeps_its_band_beside_a_combination_base():
    """Rixathon: the product's "severe late onset neutropenia" (rare) is not R-FC "late onset neutropenia" 25%."""
    rows = [
        ctx(
            '20',
            'late onset neutropenia',
            frequencyPercent=25.0,
            treatmentDescription='rituximab plus FC',
            patientPopulation='previously untreated and relapsed/refractory CLL',
        ),
        ctx('26', 'severe late onset neutropenia', frequencyWord='rare', source='postmarketing'),
    ]
    types = {'rituximab plus FC': ('combination', ['cyclophosphamide', 'fludarabine'])}
    frame = summary(rows, inn='rituximab', types=types).sort('adverseEvent')
    assert frame.select('adverseEvent', 'attribution').rows() == [
        ('late onset neutropenia', 'combination'),
        ('severe late onset neutropenia', 'product'),
    ]
    assert _entries(frame.row(1, named=True)) == {('rare', None, 'all')}


def test_folded_row_without_a_base_canonical_takes_none_from_the_variant():
    """Iscover: "Neutropenia" has no canonical term; the folded "Severe neutropenia" does not lend it its own."""
    rows = [
        ctx('11', 'Neutropenia', frequencyWord='rare'),
        ctx('12', 'Severe neutropenia', termCanonical='Severe neutropenia', frequencyWord='rare', agreement=0.6),
    ]
    frame = summary(rows)
    assert frame.select('adverseEvent', 'termCanonical').rows() == [('Neutropenia', None)]
