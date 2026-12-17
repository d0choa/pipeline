import pytest

from pts.transformers.clinical_mira.side_effects.labels import active_substances
from pts.transformers.clinical_mira.side_effects.layers import regimen_scope
from tests.clinical_mira.side_effects.label_fixtures import ctx, labelled, regimens, summary

KEYTRUDA = 'pembrolizumab'
CHEMO = 'In combination with chemotherapy, radiation therapy or chemoradiotherapy'
CHEMO_TYPED = {CHEMO: ('combination', ['chemoradiotherapy', 'chemotherapy', 'radiation therapy'])}
CHEMO_SCOPE = 'with chemoradiotherapy or chemotherapy or radiation therapy'
ALONE_READ = regimens(alone=True, partners=[])
IBRANCE_MAIN = 'IBRANCE plus letrozole or fulvestrant'
IBRANCE_READ = regimens(
    alone=False, studied_with='with letrozole or fulvestrant', partners=['fulvestrant', 'letrozole']
)
MPT = 'thalidomide in combination with melphalan and prednisone'
DEX = 'thalidomide in combination with dexamethasone'
MPT_OR_DEX = 'thalidomide in combination with melphalan and prednisone or dexamethasone'
MPT_READ = regimens(alone=False, studied_with='with melphalan and prednisone', partners=['melphalan', 'prednisone'])
KYINSU = 'insulin icodec;semaglutide'
SEMAGLUTIDE_FOOTNOTE = 'Investigations; Common column; footnote 7 (monotherapy with subcutaneous semaglutide)'


def _row(summary_frame, event: str) -> dict:
    rows = {r['adverseEvent']: r for r in summary_frame.iter_rows(named=True)}
    return rows[event]


@pytest.mark.parametrize(
    ('inn', 'substances'),
    [
        ('insulin icodec;semaglutide', ['insulin icodec', 'semaglutide']),
        ('indacaterol / glycopyrronium', ['indacaterol', 'glycopyrronium']),
        ('Pembrolizumab', ['pembrolizumab']),
        (None, []),
        (' ; ', []),
    ],
)
def test_active_substances(inn, substances):
    assert active_substances(inn) == substances


def test_labelled_columns():
    contexts = labelled([ctx('1', treatmentDescription=CHEMO, severity='G3/4')], inn=KEYTRUDA)
    r = contexts.row(0, named=True)
    assert (r['regimenType'], r['regimenPartners'], r['isMainRegimen']) == ('unstated', [], False)
    assert (r['severityScope'], r['isSubset'], r['isComparator'], r['attribution']) == (
        'grade 3-4',
        False,
        False,
        'product',
    )
    assert (r['populationKey'], r['treatmentKey']) == ('', 'chemoradiotherapy chemotherapy combination or radiation')


def test_undecided_regimen_takes_the_typing_pass():
    r = labelled([ctx('1', treatmentDescription=CHEMO)], inn=KEYTRUDA, types=CHEMO_TYPED).row(0, named=True)
    assert (r['regimenType'], r['attribution']) == ('combination', 'combination')


@pytest.mark.parametrize('assertion', ['negated', 'hypothetical', 'placebo_only', 'animal'])
def test_non_side_effects_have_no_attribution_and_no_row(assertion):
    contexts = [ctx('1', 'Neutropenia', assertion=assertion, frequencyWord='common')]
    assert labelled(contexts)['attribution'].to_list() == [None]
    assert summary(contexts).height == 0


def test_keytruda_headline_from_alone_column():
    # as Keytruda's stored contexts: the monotherapy column outside "Table 2", the combination columns in it
    table = 'Table 2, Blood and lymphatic system disorders, Very common'
    contexts = [
        ctx('17', 'neutropenia', frequencyWord='common', treatmentDescription='Monotherapy', agreement=0.33),
        ctx(
            '17',
            'neutropenia',
            frequencyWord='very common',
            treatmentDescription=CHEMO,
            tableLocation=table,
            agreement=0.67,
        ),
        # the chemotherapy column read without its treatment: unstated, in a table of combination contexts only
        ctx('17', 'neutropenia', frequencyWord='very common', tableLocation=table, agreement=0.33),
    ]
    row = summary(contexts, inn=KEYTRUDA, read=ALONE_READ, types=CHEMO_TYPED).row(0, named=True)
    assert (row['frequencyCategory'], row['frequencyCategoryRegimen']) == ('common', None)
    assert row['attribution'] == 'product'
    entries = {(e['regimenType'], e['attribution']): e['frequencyCategory'] for e in row['frequencyByPopulation']}
    assert entries[('alone', 'product')] == 'common'
    assert entries[('combination', 'combination')] == 'very common'


def test_unstated_context_votes_on_a_page_with_alone_and_combination_contexts():
    # accepted behaviour: without table names, a page stating the drug alone and a combination is not a
    # combination block, so an unstated read of the combination column votes (here it ties and takes the higher band)
    contexts = [
        ctx('17', 'neutropenia', frequencyWord='common', treatmentDescription='Monotherapy', agreement=0.33),
        ctx('17', 'neutropenia', frequencyWord='very common', treatmentDescription=CHEMO, agreement=0.67),
        ctx('17', 'neutropenia', frequencyWord='very common', agreement=0.33),
    ]
    row = summary(contexts, inn=KEYTRUDA, read=ALONE_READ, types=CHEMO_TYPED).row(0, named=True)
    assert (row['attribution'], row['frequencyCategory'], row['frequencyCategoryRegimen']) == (
        'product',
        'very common',
        None,
    )


def test_combination_only_event_scoped():
    contexts = [ctx('17', 'febrile neutropenia', frequencyWord='common', treatmentDescription=CHEMO, agreement=0.67)]
    row = summary(contexts, inn=KEYTRUDA, read=ALONE_READ, types=CHEMO_TYPED).row(0, named=True)
    assert row['attribution'] == 'combination'
    assert (row['frequencyCategory'], row['frequencyCategoryRegimen']) == ('common', CHEMO_SCOPE)


def test_unstated_votes_only_without_combination():
    event = 'Immune-mediated severe skin reactions'
    contexts = [
        ctx('23', event, frequencyPercent=1.7),
        ctx('23', event, frequencyPercent=1.3, severity='Grade 3', agreement=0.33),
    ]
    row = summary(contexts, inn=KEYTRUDA, read=ALONE_READ).row(0, named=True)
    assert (row['frequencyCategory'], row['frequencyCategorySource'], row['attribution']) == (
        'common',
        'derived',
        'product',
    )


def test_outvoted_combination_context_leaves_unstated_voting():
    event = 'Immune-mediated severe skin reactions'
    contexts = [
        ctx('23', event, frequencyPercent=1.7),
        # page 24's class statement outvotes its combination rate
        ctx('24', event, frequencyWord='very common', treatmentDescription=CHEMO, agreement=0.33),
        ctx('24', event, assertion='class_effect', frequencyWord='rare', agreement=0.67),
    ]
    row = summary(contexts, inn=KEYTRUDA, read=ALONE_READ, types=CHEMO_TYPED).row(0, named=True)
    assert (row['attribution'], row['frequencyCategory']) == ('product', 'common')
    assert row['frequencyCategoryRegimen'] is None


def test_ibrance_main_regimen_counts_as_drug():
    contexts = [
        ctx(
            '11',
            'Neutrophils decreased',
            frequencyPercent=95.6,
            severity='all grades',
            treatmentDescription=IBRANCE_MAIN,
        ),
        ctx(
            '11',
            'Neutrophils decreased',
            frequencyPercent=17.0,
            severity='all grades',
            treatmentDescription='comparator: Comparator arms',
        ),
    ]
    r = labelled(contexts, inn='palbociclib', read=IBRANCE_READ).row(0, named=True)
    assert (r['regimenType'], r['regimenPartners'], r['isMainRegimen']) == (
        'combination',
        ['fulvestrant', 'letrozole'],
        True,
    )
    row = summary(contexts, inn='palbociclib', read=IBRANCE_READ).row(0, named=True)
    assert (row['frequencyCategory'], row['frequencyCategoryRegimen'], row['attribution']) == (
        'very common',
        None,
        'product',
    )
    assert [e['frequencyPercent'] for e in row['frequencyByPopulation']] == [95.6]


def test_ibrance_one_partner_of_the_main_regimen_is_main():
    contexts = [
        ctx(
            '11',
            'Neutropenia',
            frequencyWord='very common',
            treatmentDescription='IBRANCE in combination with fulvestrant',
        )
    ]
    assert labelled(contexts, inn='palbociclib', read=IBRANCE_READ)['isMainRegimen'].to_list() == [True]


def test_thalidomide_dexamethasone_scoped():
    contexts = [
        ctx('12', 'Fatigue', frequencyWord='very common', treatmentDescription=DEX, agreement=0.67),
        ctx('12', 'Syncope', frequencyWord='common', treatmentDescription=DEX, agreement=0.67),
        ctx('12', 'Syncope', frequencyWord='common', treatmentDescription=DEX, agreement=0.33, evidenceQuote='q'),
        ctx('12', 'Syncope', treatmentDescription=MPT_OR_DEX),
        ctx('12', 'Constipation', frequencyWord='very common', treatmentDescription=MPT),
        ctx('12', 'Constipation', frequencyWord='very common', treatmentDescription=DEX),
    ]
    result = summary(contexts, inn='thalidomide', read=MPT_READ)
    fatigue, syncope = _row(result, 'Fatigue'), _row(result, 'Syncope')
    assert (fatigue['attribution'], fatigue['frequencyCategory'], fatigue['frequencyCategoryRegimen']) == (
        'combination',
        'very common',
        'with dexamethasone',
    )
    # the main regimen names syncope without a band: the dexamethasone band, scoped (R12)
    assert (syncope['attribution'], syncope['frequencyCategory'], syncope['frequencyCategoryRegimen']) == (
        'product',
        'common',
        'with dexamethasone',
    )
    assert [(e['frequencyCategory'], e['attribution']) for e in syncope['frequencyByPopulation']] == [
        ('common', 'combination')
    ]
    constipation = _row(result, 'Constipation')
    assert (constipation['frequencyCategory'], constipation['frequencyCategoryRegimen']) == ('very common', None)


@pytest.mark.parametrize('read', [None, regimens(error='failed')])
def test_headline_without_main_regimen_read(read):
    contexts = [
        ctx(
            '11',
            'Neutropenia',
            frequencyWord='very common',
            treatmentDescription='IBRANCE regardless of the combination',
        ),
        ctx('11', 'Neutropenia', frequencyWord='common', treatmentDescription=IBRANCE_MAIN),
        ctx('11', 'Anaemia', frequencyWord='common'),
        ctx('11', 'Stomatitis', frequencyWord='common', treatmentDescription=IBRANCE_MAIN),
    ]
    labels = labelled(contexts, inn='palbociclib', read=read)
    assert not labels['isMainRegimen'].any()
    result = summary(contexts, inn='palbociclib', read=read)
    neutropenia = _row(result, 'Neutropenia')
    assert (neutropenia['frequencyCategory'], neutropenia['frequencyCategoryRegimen']) == ('very common', None)
    assert _row(result, 'Anaemia')['frequencyCategory'] == 'common'
    stomatitis = _row(result, 'Stomatitis')
    assert (stomatitis['attribution'], stomatitis['frequencyCategory'], stomatitis['frequencyCategoryRegimen']) == (
        'combination',
        'common',
        'with fulvestrant or letrozole',
    )


def test_kyinsu_component():
    contexts = [
        ctx(
            '11',
            'Increased lipase',
            assertion='other_product',
            frequencyWord='common',
            tableLocation=SEMAGLUTIDE_FOOTNOTE,
            agreement=0.67,
            evidenceQuote='Increased lipase',
        ),
        ctx(
            '11',
            'Increased lipase',
            assertion='other_product',
            frequencyWord='common',
            treatmentDescription='monotherapy with subcutaneous semaglutide',
            agreement=0.33,
        ),
        ctx('11', 'Hypoglycaemia', frequencyWord='very common', tableLocation='Metabolism and nutrition disorders'),
    ]
    assert labelled(contexts, inn=KYINSU)['attribution'].to_list()[:2] == ['component', 'component']
    lipase = _row(summary(contexts, inn=KYINSU), 'Increased lipase')
    assert (lipase['attribution'], lipase['frequencyCategory']) == ('component', None)
    assert [(e['attribution'], e['frequencyCategory']) for e in lipase['frequencyByPopulation']] == [
        ('component', 'common')
    ]


def test_kyinsu_both_substances_named_is_not_component():
    contexts = [
        ctx('11', 'Hypoglycaemia', assertion='other_product', evidenceQuote='with insulin icodec and semaglutide')
    ]
    assert labelled(contexts, inn=KYINSU)['attribution'].to_list() == ['other_product']


def test_single_substance_never_component():
    contexts = [
        ctx(
            '11',
            'Increased lipase',
            assertion='other_product',
            frequencyWord='common',
            treatmentDescription='monotherapy with subcutaneous semaglutide',
            tableLocation=SEMAGLUTIDE_FOOTNOTE,
        ),
    ]
    assert labelled(contexts, inn='semaglutide')['attribution'].to_list() == ['other_product']
    assert summary(contexts, inn='semaglutide')['attribution'].to_list() == ['other_product']


def test_class_only_event_kept_without_headline():
    quote = 'may in some cases progress to severe anaphylaxis (including shock)'
    contexts = [
        ctx('7', 'anaphylaxis', assertion='class_effect', frequencyWord='rare', agreement=0.33, evidenceQuote=quote),
        ctx('7', 'anaphylaxis', assertion='class_effect', agreement=0.33, evidenceQuote=quote),
    ]
    row = summary(contexts, inn='lonoctocog alfa').row(0, named=True)
    assert (row['attribution'], row['frequencyCategory'], row['frequencyCategoryRegimen']) == ('class', None, None)
    assert [(e['attribution'], e['frequencyCategory']) for e in row['frequencyByPopulation']] == [('class', 'rare')]


def test_severity_only_rates_give_no_headline():
    combination = 'pembrolizumab in combination with chemotherapy, RT or CRT'
    contexts = [
        ctx(
            '24',
            'Lymphocytes decreased',
            frequencyPercent=9.9,
            severity='Grade 3 or 4',
            treatmentDescription='pembrolizumab monotherapy',
            agreement=0.67,
        ),
        ctx(
            '24',
            'Lymphocytes decreased',
            frequencyPercent=31.7,
            severity='Grade 3 or 4',
            treatmentDescription=combination,
            agreement=0.67,
        ),
    ]
    types = {combination: ('combination', ['chemotherapy', 'crt', 'rt'])}
    row = summary(contexts, inn=KEYTRUDA, read=ALONE_READ, types=types).row(0, named=True)
    assert (row['frequencyCategory'], row['frequencyCategoryRegimen'], row['attribution']) == (None, None, 'product')
    entries = sorted(
        (e['frequencyPercent'], e['severityScope'], e['regimenType']) for e in row['frequencyByPopulation']
    )
    assert entries == [(9.9, 'grade 3-4', 'alone'), (31.7, 'grade 3-4', 'combination')]


def test_manifestation_takes_parent_attribution():
    parent = 'Hypersensitivity or allergic reactions'
    child = {'eventRole': 'manifestation', 'parentEvent': parent, 'agreement': 0.33}
    contexts = [
        ctx('7', parent, agreement=0.33),
        ctx('7', parent, assertion='class_effect', agreement=0.67),
        ctx('7', 'Angioedema', **child),
        ctx('8', 'Wheezing', **child),  # the parent is not on page 8
    ]
    by_event = dict(zip(*labelled(contexts)[['adverseEvent', 'attribution']], strict=True))
    assert by_event == {parent: 'class', 'Angioedema': 'class', 'Wheezing': 'product'}
    # labelled() keeps every context; the parent's observed one keeps its own attribution
    assert labelled(contexts).filter(assertion='observed', adverseEvent=parent)['attribution'].to_list() == ['product']


def test_product_wins_row_attribution():
    contexts = [
        ctx('1', 'Pancreatitis', frequencyWord='uncommon'),
        ctx('2', 'Pancreatitis', assertion='other_product', frequencyWord='common'),
        ctx('3', 'Pancreatitis', assertion='other_product', frequencyWord='common'),
    ]
    row = summary(contexts).row(0, named=True)
    assert (row['attribution'], row['frequencyCategory'], row['pages']) == ('product', 'uncommon', [1])
    assert sorted(e['attribution'] for e in row['frequencyByPopulation']) == ['other_product', 'product']


def test_row_attribution_most_pages():
    contexts = [
        ctx('1', 'Pancreatitis', assertion='class_effect'),
        ctx('2', 'Pancreatitis', assertion='other_product'),
        ctx('3', 'Pancreatitis', assertion='other_product'),
    ]
    row = summary(contexts).row(0, named=True)
    assert (row['attribution'], row['pages']) == ('other_product', [2, 3])


def test_onbrez_dose_only_band_not_headline():
    quote = 'An additional adverse reaction was tremor (common).'
    table = 'Table 1, Frequency category column'
    contexts = [
        ctx('7', 'Tremor', frequencyWord='common', dose='600', doseUnit='microgram once daily', evidenceQuote=quote),
        ctx('7', 'Cough', frequencyWord='common', tableLocation=table),
        ctx('7', 'Headache', frequencyWord='common', tableLocation=table),
    ]
    row = _row(summary(contexts, inn='indacaterol'), 'Tremor')
    assert (row['frequencyCategory'], row['attribution']) == (None, 'product')
    entry = row['frequencyByPopulation'][0]
    assert (entry['frequencyCategory'], entry['dose'], entry['doseUnit']) == ('common', '600', 'microgram once daily')


def test_single_dose_label_keeps_its_headline():
    # Keytruda states its rates at 200 mg every 3 weeks only: that dose is the label's usual one
    contexts = [
        ctx('17', 'Pruritus', frequencyWord='very common', dose='200', doseUnit='mg every 3 weeks'),
        ctx('17', 'Rash', frequencyWord='very common', dose='200', doseUnit='mg every 3 weeks'),
    ]
    assert summary(contexts, inn=KEYTRUDA)['frequencyCategory'].to_list() == ['very common', 'very common']


def test_undosed_band_keeps_its_headline_in_a_label_of_dosed_rates():
    # Keytruda's rates at 200 mg every 3 weeks are the usual dose; an event stated without a dose is not at another
    contexts = [
        ctx('17', 'Pruritus', frequencyWord='very common', dose='200', doseUnit='mg every 3 weeks'),
        ctx('17', 'Rash', frequencyWord='very common', dose='200', doseUnit='mg every 3 weeks'),
        ctx('17', 'Myalgia', frequencyWord='common'),
    ]
    result = summary(contexts, inn=KEYTRUDA)
    assert _row(result, 'Myalgia')['frequencyCategory'] == 'common'


def test_dosed_band_counts_beside_an_undosed_one():
    contexts = [
        ctx('7', 'Tremor', frequencyWord='common', dose='600', doseUnit='microgram once daily'),
        ctx('7', 'Tremor', frequencyWord='uncommon'),
    ]
    assert summary(contexts, inn='indacaterol')['frequencyCategory'].to_list() == ['common']


def test_compound_term_becomes_grouping():
    table = 'Table 1, Metabolism and nutrition disorders'
    contexts = [
        ctx('7', 'Hyperglycaemia and diabetes mellitus', frequencyWord='Common', tableLocation=table, agreement=0.67),
        ctx('7', 'Hyperglycaemia', frequencyWord='common', tableLocation=table, agreement=0.67),
        ctx(
            '7',
            'Diabetes mellitus',
            tableLocation=table,
            eventRole='manifestation',
            parentEvent='Hyperglycaemia and diabetes mellitus',
            agreement=0.67,
        ),
    ]
    roles = labelled(contexts, inn='indacaterol')
    by_event = {
        r['adverseEvent']: (r['eventRole'], r['parentEvent'], r['frequencyWord']) for r in roles.iter_rows(named=True)
    }
    assert by_event == {
        'Hyperglycaemia and diabetes mellitus': ('grouping', None, 'Common'),
        'Hyperglycaemia': ('reaction', None, 'common'),
        'Diabetes mellitus': ('reaction', None, 'Common'),
    }
    result = summary(contexts, inn='indacaterol')
    assert result.height == 3
    assert _row(result, 'Diabetes mellitus')['frequencyCategory'] == 'common'


def test_compound_term_with_a_part_missing_stays():
    table = 'Table 1, Frequency category column'
    contexts = [
        ctx('7', 'Oropharyngeal pain including throat irritation', frequencyWord='Common', tableLocation=table),
        ctx('7', 'Oropharyngeal pain', frequencyWord='Common', tableLocation=table),
    ]
    roles = labelled(contexts, inn='indacaterol')
    assert roles['eventRole'].to_list() == ['reaction', 'reaction']


def test_stray_unstated_context_does_not_make_a_combination_page_the_product_s():
    contexts = [
        ctx('17', 'febrile neutropenia', frequencyWord='common', treatmentDescription=CHEMO),
        ctx('17', 'febrile neutropenia', frequencyWord='common', agreement=0.33),
    ]
    row = summary(contexts, inn=KEYTRUDA, read=ALONE_READ, types=CHEMO_TYPED).row(0, named=True)
    assert (row['attribution'], row['frequencyCategory'], row['frequencyCategoryRegimen']) == (
        'combination',
        'common',
        CHEMO_SCOPE,
    )


def test_product_row_takes_no_other_regimen_s_band():
    combination = 'pembrolizumab in combination with chemotherapy, RT or CRT'
    contexts = [
        ctx(
            '24',
            'Lymphocytes decreased',
            frequencyPercent=5.0,
            severity='Grade 3 or 4',
            treatmentDescription='pembrolizumab monotherapy',
        ),
        ctx('24', 'Lymphocytes decreased', frequencyWord='very common', treatmentDescription=combination),
    ]
    types = {combination: ('combination', ['chemotherapy', 'crt', 'rt'])}
    row = summary(contexts, inn=KEYTRUDA, read=ALONE_READ, types=types).row(0, named=True)
    assert (row['attribution'], row['frequencyCategory'], row['frequencyCategoryRegimen']) == ('product', None, None)


def test_compound_part_of_another_table_is_not_retagged():
    whole = 'Table 1, Metabolism and nutrition disorders'
    contexts = [
        ctx('7', 'Hyperglycaemia and diabetes mellitus', frequencyWord='Common', tableLocation=whole),
        ctx('7', 'Hyperglycaemia', frequencyWord='common', tableLocation=whole),
        ctx('7', 'Diabetes mellitus', tableLocation='Table 2', eventRole='manifestation', parentEvent='Hyperglycaemia'),
    ]
    roles = {r['adverseEvent']: r['eventRole'] for r in labelled(contexts, inn='indacaterol').iter_rows(named=True)}
    assert roles == {
        'Hyperglycaemia and diabetes mellitus': 'reaction',
        'Hyperglycaemia': 'reaction',
        'Diabetes mellitus': 'manifestation',
    }


def test_outvoted_contexts_still_give_entries():
    contexts = [
        ctx('7', 'Hyperthermia', assertion='class_effect', frequencyWord='rare', agreement=0.67),
        ctx('7', 'Hyperthermia', frequencyWord='common', agreement=0.33),
    ]
    row = summary(contexts).row(0, named=True)
    assert (row['attribution'], row['frequencyCategory']) == ('class', None)
    entries = [(e['frequencyCategory'], e['attribution']) for e in row['frequencyByPopulation']]
    assert entries == [('rare', 'class'), ('common', 'product')]


@pytest.mark.parametrize(
    ('partners', 'treatment', 'scope'),
    [
        (['axitinib', 'lenvatinib'], 'In combination with axitinib or lenvatinib', 'with axitinib or lenvatinib'),
        (['melphalan', 'prednisone'], MPT, 'with melphalan and prednisone'),
        (['dexamethasone'], DEX, 'with dexamethasone'),
        ([], CHEMO, CHEMO),
    ],
)
def test_regimen_scope_keeps_the_label_s_or(partners, treatment, scope):
    assert regimen_scope(partners, treatment) == scope


def test_keytruda_either_or_column_scoped_with_or():
    column = 'In combination with axitinib or lenvatinib'
    contexts = [ctx('17', 'Proteinuria', frequencyWord='very common', treatmentDescription=column)]
    row = summary(contexts, inn=KEYTRUDA, read=ALONE_READ).row(0, named=True)
    assert (row['attribution'], row['frequencyCategoryRegimen']) == ('combination', 'with axitinib or lenvatinib')


KAFTRIO = 'ivacaftor;tezacaftor;elexacaftor'
KAFTRIO_READ = regimens(alone=False, studied_with='with ivacaftor', partners=['ivacaftor'])
KAFTRIO_COMBINATION = 'IVA/TEZ/ELX in combination with IVA'


def test_kaftrio_main_regimen_with_iva_is_product():
    contexts = [
        ctx(
            '9',
            'Headache',
            frequencyWord='very common',
            treatmentDescription=KAFTRIO_COMBINATION,
            tableLocation='Table 3, Nervous system disorders',
        )
    ]
    types = {KAFTRIO_COMBINATION: ('combination', ['iva'])}
    r = labelled(contexts, inn=KAFTRIO, read=KAFTRIO_READ, types=types).row(0, named=True)
    assert (r['regimenPartners'], r['isMainRegimen'], r['attribution']) == (['ivacaftor'], True, 'product')


def test_kaftrio_combination_with_own_substance_only_is_main_regimen():
    """The typing pass strips own substances: "IVA/TEZ/ELX in combination with IVA" types as a combination of none."""
    contexts = [ctx('9', 'Headache', frequencyWord='very common', treatmentDescription=KAFTRIO_COMBINATION)]
    types = {KAFTRIO_COMBINATION: ('combination', [])}
    r = labelled(contexts, inn=KAFTRIO, read=KAFTRIO_READ, types=types).row(0, named=True)
    assert (r['regimenPartners'], r['isMainRegimen'], r['attribution']) == ([], True, 'product')


def test_own_substance_only_combination_not_main_when_main_names_another_drug():
    contexts = [ctx('9', 'Neutropenia', frequencyWord='very common', treatmentDescription=ENDOCRINE)]
    types = {ENDOCRINE: ('combination', [])}
    r = labelled(contexts, inn='palbociclib', read=IBRANCE_READ, types=types).row(0, named=True)
    assert (r['isMainRegimen'], r['attribution']) == (False, 'combination')


ENDOCRINE = 'palbociclib in combination with endocrine therapy'


@pytest.mark.parametrize('partner', ['endocrine', 'endocrine therapy'])
def test_endocrine_therapy_covers_letrozole_and_fulvestrant(partner):
    contexts = [ctx('9', 'Neutropenia', frequencyPercent=80.6, treatmentDescription=ENDOCRINE)]
    types = {ENDOCRINE: ('combination', [partner])}
    r = labelled(contexts, inn='palbociclib', read=IBRANCE_READ, types=types).row(0, named=True)
    assert (r['regimenPartners'], r['isMainRegimen'], r['attribution']) == (
        ['fulvestrant', 'letrozole'],
        True,
        'product',
    )
    row = summary(contexts, inn='palbociclib', read=IBRANCE_READ, types=types).row(0, named=True)
    assert (row['attribution'], row['frequencyCategory'], row['frequencyCategoryRegimen']) == (
        'product',
        'very common',
        None,
    )


def test_class_word_without_main_partners_kept():
    contexts = [ctx('9', 'Neutropenia', frequencyPercent=80.6, treatmentDescription=ENDOCRINE)]
    types = {ENDOCRINE: ('combination', ['endocrine therapy'])}
    r = labelled(contexts, inn='palbociclib', read=ALONE_READ, types=types).row(0, named=True)
    assert (r['regimenType'], r['regimenPartners'], r['attribution']) == (
        'combination',
        ['endocrine therapy'],
        'combination',
    )


AXITINIB_OR_LENVATINIB = 'In combination with axitinib or lenvatinib'


def _keytruda_181(**kw) -> dict:
    return ctx('2', 'urinary tract infection', smpcId='P1#2', page=181, frequencyWord='very common', **kw)


def test_keytruda_repeated_smpc_unstated_does_not_vote():
    # Keytruda's second SmPC, page 181: the axitinib or lenvatinib column, and the same cell read without its treatment
    contexts = [
        _keytruda_181(
            treatmentDescription=AXITINIB_OR_LENVATINIB,
            tableLocation='Table 2, axitinib or lenvatinib column, Very common row',
            agreement=0.33,
        ),
        _keytruda_181(
            tableLocation=f'Table 2 | Infections and infestations | Very common | {AXITINIB_OR_LENVATINIB}',
            agreement=0.33,
        ),
    ]
    shadowed = labelled(contexts, inn=KEYTRUDA, read=ALONE_READ)['isShadowed'].to_list()
    assert shadowed == [False, True]
    row = summary(contexts, inn=KEYTRUDA, read=ALONE_READ).row(0, named=True)
    assert (row['attribution'], row['frequencyCategory'], row['frequencyCategoryRegimen']) == (
        'combination',
        'very common',
        'with axitinib or lenvatinib',
    )
    entries = {(e['regimenType'], e['attribution']) for e in row['frequencyByPopulation']}
    assert ('unstated', 'product') not in entries


def test_kalydeco_marked_row_is_combination():
    # Kalydeco page 14: "Flatulence† common", the dagger marking a reaction seen with ivacaftor/tezacaftor/elexacaftor
    table = 'Table 4, Gastrointestinal disorders'
    contexts = [
        ctx(
            '14',
            'Flatulence',
            frequencyWord='common',
            treatmentDescription='ivacaftor in combination with ivacaftor/tezacaftor/elexacaftor',
            tableLocation=table,
            agreement=0.33,
            evidenceQuote='Flatulence† common',
        ),
        ctx(
            '14',
            'Flatulence',
            frequencyWord='common',
            tableLocation=table,
            agreement=0.33,
            evidenceQuote='Flatulence† common',
        ),
    ]
    assert labelled(contexts, inn='ivacaftor', read=ALONE_READ)['isShadowed'].to_list() == [False, True]
    row = summary(contexts, inn='ivacaftor', read=ALONE_READ).row(0, named=True)
    assert row['attribution'] == 'combination'


def test_better_agreed_typed_context_shadows():
    contexts = [
        _keytruda_181(
            treatmentDescription=AXITINIB_OR_LENVATINIB,
            tableLocation='Table 2, axitinib or lenvatinib column, Very common row',
            agreement=0.67,
        ),
        _keytruda_181(
            tableLocation=f'Table 2 | Infections and infestations | Very common | {AXITINIB_OR_LENVATINIB}',
            agreement=0.33,
        ),
    ]
    assert labelled(contexts, inn=KEYTRUDA, read=ALONE_READ)['isShadowed'].to_list() == [False, True]


THIOTEPA_CONDITIONING = 'conditioning treatment including thiotepa'


def test_thiotepa_riemser_less_agreed_typed_cell_shadows_nothing():
    # Thiotepa Riemser page 10: one run reads the cell as the conditioning combination, two runs as unstated
    contexts = [
        ctx(
            '10',
            'Abdominal pain',
            frequencyWord='very common',
            treatmentDescription=THIOTEPA_CONDITIONING,
            tableLocation='Gastrointestinal disorders; Very common column',
            agreement=0.33,
        ),
        ctx(
            '10',
            'Abdominal pain',
            frequencyWord='very common',
            tableLocation='Gastrointestinal disorders / Very common',
            agreement=0.67,
        ),
    ]
    types = {THIOTEPA_CONDITIONING: ('combination', [])}
    labels = labelled(contexts, inn='thiotepa', read=ALONE_READ, types=types)
    assert labels.select('regimenType', 'isShadowed').rows() == [('combination', False), ('unstated', False)]
    assert summary(contexts, inn='thiotepa', read=ALONE_READ, types=types)['attribution'].to_list() == ['product']


def test_unstated_beside_prose_regimen_still_votes():
    contexts = [
        _keytruda_181(treatmentDescription=AXITINIB_OR_LENVATINIB, agreement=0.33),
        _keytruda_181(tableLocation='Table 2 | Infections and infestations | Very common', agreement=0.33),
    ]
    assert labelled(contexts, inn=KEYTRUDA, read=ALONE_READ)['isShadowed'].to_list() == [False, False]
    row = summary(contexts, inn=KEYTRUDA, read=ALONE_READ).row(0, named=True)
    assert (row['attribution'], row['frequencyCategory']) == ('product', 'very common')


LIBTAYO_POOL = 'monotherapy pool (n=1281)'
LIBTAYO_FOOTNOTE = (
    'Pancreatitis (acute pancreatitis and immune-mediated pancreatitis) was not observed in the studies included in '
    'the monotherapy pool'
)


def _libtayo_15() -> list[dict]:
    """Libtayo page 15: footnote t read as negated, with and without its pool, and as observed without a rate."""
    common = {'smpcId': 'P1#1', 'page': 15, 'agreement': 0.33}
    return [
        ctx(
            '1',
            'Pancreatitis',
            assertion='negated',
            treatmentDescription=LIBTAYO_POOL,
            tableLocation='footnote t',
            evidenceQuote=f'{LIBTAYO_FOOTNOTE} (n=1281)',
            **common,
        ),
        ctx(
            '1',
            'Pancreatitis',
            assertion='negated',
            tableLocation='footnote t',
            evidenceQuote=LIBTAYO_FOOTNOTE,
            **common,
        ),
        ctx('1', 'Pancreatitis', evidenceQuote=f't. {LIBTAYO_FOOTNOTE}', **common),
        ctx(
            '1',
            'immune-mediated pancreatitis',
            eventRole='manifestation',
            parentEvent='Pancreatitis',
            evidenceQuote='Pancreatitis (acute pancreatitis and immune-mediated pancreatitis)',
            **common,
        ),
    ]


def test_typed_context_without_a_rate_shadows_nothing():
    types = {LIBTAYO_POOL: ('alone', [])}
    contexts = labelled(_libtayo_15(), inn='cemiplimab', read=ALONE_READ, types=types)
    assert contexts['isShadowed'].to_list() == [False, False, False, False]
    rows = summary(_libtayo_15(), inn='cemiplimab', read=ALONE_READ, types=types)
    # immune-mediated pancreatitis folds into the pancreatitis row, which stays
    assert rows.select('eventKey', 'attribution').rows() == [('pancreatitis', 'product')]


def test_negated_typed_context_with_a_rate_shadows_nothing():
    rated = [c | {'frequencyWord': 'uncommon'} if c['assertion'] == 'negated' else c for c in _libtayo_15()]
    contexts = labelled(rated, inn='cemiplimab', read=ALONE_READ, types={LIBTAYO_POOL: ('alone', [])})
    assert not contexts['isShadowed'].any()
