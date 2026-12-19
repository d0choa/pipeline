import re

import polars as pl
import pytest

from pts.transformers.clinical_mira.side_effects.labels import (
    _main_is_own,
    active_substances,
    names_only_the_product,
    product_names,
)
from pts.transformers.clinical_mira.side_effects.layers import regimen_scope
from tests.clinical_mira.side_effects.label_fixtures import ctx, defaults, labelled, regimens, summary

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


def test_unnamed_combination_is_main_when_main_names_another_drug():
    # Task 12c (P1) reverses this test's earlier False: without drug-alone data an unnamed combination is the main one
    contexts = [ctx('9', 'Neutropenia', frequencyWord='very common', treatmentDescription=ENDOCRINE)]
    types = {ENDOCRINE: ('combination', [])}
    r = labelled(contexts, inn='palbociclib', read=IBRANCE_READ, types=types).row(0, named=True)
    assert (r['isMainRegimen'], r['attribution']) == (True, 'product')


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


def _precedence(contexts, **kw) -> list[tuple]:
    return labelled(contexts, **kw).select('regimenType', 'treatmentFrom', 'scopedTreatment').rows()


KEYTRUDA_MONOTHERAPY = 'Pembrolizumab monotherapy'


def test_precedence_nearest_first():
    contexts = [
        ctx(
            '17',
            'Hypothyroidism',
            frequencyWord='very common',
            columnText=AXITINIB_OR_LENVATINIB,
            sectionText=KEYTRUDA_MONOTHERAPY,
        ),
        ctx('17', 'Pruritus', frequencyWord='very common', sectionText=KEYTRUDA_MONOTHERAPY),
    ]
    assert _precedence(contexts, inn=KEYTRUDA, read=ALONE_READ) == [
        ('combination', 'column', AXITINIB_OR_LENVATINIB),
        ('alone', 'section', KEYTRUDA_MONOTHERAPY),
    ]
    r = labelled(contexts, inn=KEYTRUDA, read=ALONE_READ).row(0, named=True)
    assert (r['regimenPartners'], r['attribution'], r['treatmentKey']) == (
        ['axitinib', 'lenvatinib'],
        'combination',
        'axitinib combination lenvatinib or',
    )


RYBELSUS = 'semaglutide'
RYBELSUS_TABLE_1 = 'Table 1 Frequency of adverse reactions of oral semaglutide'
RYBELSUS_INSULIN = 'when used with insulin or sulfonylurea'


def test_row_text_beats_caption():
    contexts = [
        ctx(
            '9',
            'Hypoglycaemia',
            frequencyWord='very common',
            treatmentDescription=RYBELSUS_INSULIN,
            termAsWritten='Hypoglycaemia when used with insulin or sulfonylurea',
            captionText=RYBELSUS_TABLE_1,
        )
    ]
    types = {RYBELSUS_TABLE_1: ('alone', []), RYBELSUS_INSULIN: ('combination', ['insulin', 'sulfonylurea'])}
    assert _precedence(contexts, inn=RYBELSUS, read=ALONE_READ, types=types) == [
        ('combination', 'row', RYBELSUS_INSULIN)
    ]


CAPECITABINE = 'capecitabine'
CAPECITABINE_TABLE_5 = 'Table 5 Summary of related ADRs reported in patients treated with capecitabine monotherapy'
# the fixture's main regimen, for a label whose read finds no drug-alone data
CAPECITABINE_DOCETAXEL = 'in combination with docetaxel'
CAPECITABINE_READ = regimens(alone=False, studied_with=CAPECITABINE_DOCETAXEL, partners=['docetaxel'])


def test_default_never_overrides_stated():
    contexts = [
        ctx('13', 'Dehydration', frequencyWord='common', tableNumber='Table 5', captionText=CAPECITABINE_TABLE_5),
        ctx('13', 'Anorexia', frequencyWord='very common'),
    ]
    kw = {'inn': CAPECITABINE, 'read': CAPECITABINE_READ, 'label': defaults(main=CAPECITABINE_DOCETAXEL)}
    assert _precedence(contexts, **kw) == [
        ('alone', 'caption', CAPECITABINE_TABLE_5),
        ('combination', 'main_regimen', CAPECITABINE_DOCETAXEL),
    ]
    assert labelled(contexts, **kw)['isMainRegimen'].to_list() == [False, True]


def test_indication_default_last():
    contexts = [ctx('13', 'Anorexia', frequencyWord='very common')]
    assert _precedence(contexts, inn=CAPECITABINE, label=defaults(indication='monotherapy')) == [
        ('alone', 'indication', 'monotherapy')
    ]
    both = defaults(main=CAPECITABINE_DOCETAXEL, indication='monotherapy')
    assert _precedence(contexts, inn=CAPECITABINE, label=both) == [
        ('combination', 'main_regimen', CAPECITABINE_DOCETAXEL)
    ]


def test_nothing_stated_is_unstated():
    contexts = [
        ctx('13', 'Anorexia', frequencyWord='very common', columnText='Very common', treatmentDescription='N=909')
    ]
    assert _precedence(contexts, inn=CAPECITABINE, label=defaults()) == [('unstated', None, 'N=909')]


def test_row_repeating_caption_is_from_caption():
    """F7: v8 copies the caption's treatment into the row; provenance names the caption, which states it."""
    contexts = [
        ctx(
            '13',
            'Dehydration',
            frequencyWord='common',
            treatmentDescription='capecitabine monotherapy',
            captionText=CAPECITABINE_TABLE_5,
            headingText='Capecitabine monotherapy',
        ),
        ctx('13', 'Anorexia', frequencyWord='common', treatmentDescription='capecitabine monotherapy'),
    ]
    assert _precedence(contexts, inn=CAPECITABINE, read=ALONE_READ) == [
        ('alone', 'caption', 'capecitabine monotherapy'),
        ('alone', 'row', 'capecitabine monotherapy'),
    ]


TRASTUZUMAB_TABLE_1 = 'trastuzumab monotherapy or in combination with chemotherapy'


def test_row_repeating_a_level_that_types_otherwise_is_from_the_row():
    """T7 Minor 2: a row "monotherapy" under a caption pooling monotherapy and combination is the row's own type."""
    contexts = [
        ctx(
            '14',
            'Oedema',
            frequencyWord='common',
            treatmentDescription='trastuzumab monotherapy',
            tableNumber='Table 1',
            captionText=TRASTUZUMAB_TABLE_1,
        )
    ]
    assert _precedence(contexts, inn='trastuzumab', read=ALONE_READ) == [('alone', 'row', 'trastuzumab monotherapy')]


def _sources(contexts, **kw) -> list[tuple]:
    return labelled(contexts, **kw).select('source', 'sourceFrom').rows()


def test_source_precedence():
    contexts = [
        ctx('15', 'Skin rash', headingSource='postmarketing', sectionSource='clinical_trial'),
        ctx('15', 'Alopecia', source='clinical_trial', headingSource='postmarketing'),
        # F7: the row repeats the caption's source
        ctx('15', 'Myalgia', source='postmarketing', captionSource='postmarketing', sectionSource='clinical_trial'),
        # F15: a column read by the post-marketing and clinical patterns
        ctx('15', 'Arthralgia', columnText='Post-marketing', captionSource='clinical_trial'),
        ctx('15', 'Pruritus'),
    ]
    assert _sources(contexts, inn='dasatinib') == [
        ('postmarketing', 'heading'),
        ('clinical_trial', 'row'),
        ('postmarketing', 'caption'),
        ('postmarketing', 'column'),
        ('unspecified', None),
    ]


TECENTRIQ = 'atezolizumab'
TECENTRIQ_TABLE_3 = 'Table 3: Summary of adverse reactions occurring in patients treated with atezolizumab'
TECENTRIQ_COMBINED = 'Atezolizumab in combination therapy'


def test_tecentriq_column_header_types_alone():
    contexts = [
        ctx(
            '18',
            'Urinary tract infection',
            frequencyWord='very common',
            tableNumber='Table 3',
            columnText='Atezolizumab monotherapy',
            captionText=TECENTRIQ_TABLE_3,
        ),
        ctx(
            '18',
            'Lung infection',
            frequencyWord='very common',
            tableNumber='Table 3',
            columnText=TECENTRIQ_COMBINED,
            captionText=TECENTRIQ_TABLE_3,
        ),
    ]
    types = {TECENTRIQ_TABLE_3: ('pooled', []), TECENTRIQ_COMBINED: ('combination', [])}
    assert _precedence(contexts, inn=TECENTRIQ, read=ALONE_READ, types=types) == [
        ('alone', 'column', 'Atezolizumab monotherapy'),
        ('combination', 'column', TECENTRIQ_COMBINED),
    ]


def test_sprycel_section_sentence_types_alone():
    contexts = [
        ctx(
            '15',
            'Skin rash',
            frequencyWord='very common',
            tableNumber='Table 5',
            captionText='SPRYCEL used as single-agent therapy',
            sectionText='SPRYCEL as single-agent therapy',
        )
    ]
    assert _precedence(contexts, inn='dasatinib', read=ALONE_READ) == [
        ('alone', 'caption', 'SPRYCEL used as single-agent therapy')
    ]


KAFTRIO_EAR = 'Ear pain, Ear discomfort, Tinnitus, Tympanic membrane hyperaemia, Vestibular disorder common'


def test_kaftrio_ivacaftor_monotherapy_footnote_is_component():
    """Kaftrio's Table 4 holds IVA monotherapy rows beside its own; a row read as "IVA monotherapy" is ivacaftor,
    one of its three substances, given alone. Kaftrio has no footnote saying so (its asterisk marks its own rows):
    the footnote path is Orkambi's, below."""
    contexts = [
        ctx('12', 'Ear pain', frequencyWord='common', treatmentDescription='IVA monotherapy', evidenceQuote=KAFTRIO_EAR)
    ]
    r = labelled(contexts, inn=KAFTRIO, read=KAFTRIO_READ).row(0, named=True)
    assert (r['regimenType'], r['treatmentFrom'], r['attribution'], r['isMainRegimen']) == (
        'alone',
        'row',
        'component',
        False,
    )


ORKAMBI_STAR = 'Adverse reactions and frequencies observed in patients in clinical studies with ivacaftor monotherapy.'


def test_orkambi_ivacaftor_monotherapy_footnote_is_component():
    star = [{'marker': '*', 'text': ORKAMBI_STAR, 'page': 13}]
    contexts = [
        ctx(
            '13',
            'Bacteria in sputum',
            frequencyWord='very common',
            rowFootnotes=star,
            footnoteText=ORKAMBI_STAR,
            evidenceQuote='very common Bacteria in sputum*',
        ),
        ctx(
            '13',
            'Blood pressure increased',
            frequencyWord='uncommon',
            evidenceQuote='uncommon Blood pressure increased',
        ),
    ]
    labels = labelled(contexts, inn='lumacaftor;ivacaftor', read=ALONE_READ)
    assert labels.select('footnoteSays', 'attribution').rows() == [('component_alone', 'component'), (None, 'product')]


AKYNZEO = 'netupitant;palonosetron'
AKYNZEO_SEROTONIN = 'Cases of serotonin syndrome have reported with palonosetron alone.'


def test_akynzeo_palonosetron_alone_is_component():
    contexts = [
        ctx(
            '25',
            'Serotonin syndrome',
            treatmentDescription='palonosetron alone',
            evidenceQuote=AKYNZEO_SEROTONIN,
            agreement=0.67,
        ),
        ctx('25', 'Serotonin syndrome', frequencyWord='rare', captionText='palonosetron alone', agreement=0.67),
    ]
    labels = labelled(contexts, inn=AKYNZEO, read=ALONE_READ)
    assert labels.select('regimenType', 'treatmentFrom', 'attribution', 'isMainRegimen').rows() == [
        ('alone', 'row', 'component', False),
        ('alone', 'caption', 'component', False),
    ]
    row = summary(contexts, inn=AKYNZEO, read=ALONE_READ).row(0, named=True)
    assert (row['attribution'], row['frequencyCategory']) == ('component', None)


ULTIBRO = 'indacaterol / glycopyrronium'
ULTIBRO_1 = 'Adverse reaction observed with Ultibro Breezhaler, but not with the individual components.'
ULTIBRO_2 = (
    'Reports received from post-marketing experience; frequencies calculated, however, on the basis of clinical '
    'trial data.'
)


def _ultibro(event: str, word: str, marker: str, text: str) -> dict:
    marks = [{'marker': marker, 'text': text, 'page': 7}]
    return ctx(
        '7',
        event,
        frequencyWord=word,
        tableNumber='Table 1',
        rowFootnotes=marks,
        footnoteText=text,
        evidenceQuote=f'{event}{marker} {word}',
    )


def test_ultibro_footnote_1_not_components():
    contexts = [_ultibro('Glaucoma', 'Uncommon', '1', ULTIBRO_1), _ultibro('Pyrexia', 'Common', '1', ULTIBRO_1)]
    # whatever the footnote types to, it states the product, not a regimen (T7 Minor 3): the row is the product's
    types = {ULTIBRO_1: ('combination', [])}
    labels = labelled(contexts, inn=ULTIBRO, read=ALONE_READ, types=types)
    assert labels.select('footnoteSays', 'regimenType', 'treatmentFrom', 'attribution').rows() == [
        ('not_components', 'unstated', None, 'product'),
        ('not_components', 'unstated', None, 'product'),
    ]


def test_postmarketing_footnote_states_no_regimen():
    # T7 Minor 3: a footnote typed by the typing pass but saying post-marketing gives the source only
    contexts = [_ultibro('Dysphonia', 'Uncommon', '2', ULTIBRO_2)]
    labels = labelled(contexts, inn=ULTIBRO, read=ALONE_READ, types={ULTIBRO_2: ('alone', [])})
    assert labels.select('footnoteSays', 'regimenType', 'treatmentFrom', 'source', 'sourceFrom').rows() == [
        ('postmarketing', 'unstated', None, 'postmarketing', 'footnote')
    ]


def test_ultibro_footnote_2_postmarketing():
    contexts = [_ultibro('Dysphonia', 'Uncommon', '2', ULTIBRO_2), _ultibro('Angioedema', 'Uncommon', '2', ULTIBRO_2)]
    labels = labelled(contexts, inn=ULTIBRO, read=ALONE_READ)
    assert labels.select('footnoteSays', 'source', 'sourceFrom', 'attribution').rows() == [
        ('postmarketing', 'postmarketing', 'footnote', 'product'),
        ('postmarketing', 'postmarketing', 'footnote', 'product'),
    ]


@pytest.mark.parametrize(
    ('own', 'names'),
    [
        (['insulin icodec', 'semaglutide'], {'kyinsu', 'insulin icodec', 'semaglutide'}),
        (
            ['formoterol', 'glycopyrronium bromide', 'budesonide'],
            {'trixeo', 'formoterol', 'glycopyrronium bromide', 'glycopyrronium', 'budesonide'},
        ),
        (['methylphenidate hydrochloride'], {'trixeo', 'methylphenidate hydrochloride', 'methylphenidate'}),
        (['human coagulation factor x'], {'trixeo', 'human coagulation factor x'}),
    ],
)
def test_product_names_take_a_first_word_only_for_a_salt(own, names):
    brand = 'kyinsu' if own[0] == 'insulin icodec' else 'trixeo'
    assert product_names(own, [brand]) == names


def test_a_class_word_of_a_substance_does_not_name_the_product():
    # Kyinsu: "insulin" is insulin icodec's first word, and the insulin arm is not the product
    caption = 'Adverse reactions in patients treated with insulin'
    own = ['insulin icodec', 'semaglutide']
    assert not names_only_the_product(caption, ('combination', ['insulin']), own, ['kyinsu'])
    contexts = [ctx('6', 'Hypoglycaemia', frequencyWord='very common', tableLocation='Table 2', captionText=caption)]
    types = {caption: ('combination', ['insulin'])}
    r = labelled(contexts, inn=KYINSU, read=ALONE_READ, types=types, name='Kyinsu').row(0, named=True)
    assert (r['regimenType'], r['treatmentFrom']) == ('combination', 'caption')


def test_a_salt_s_first_word_names_the_product():
    # Trixeo prints "glycopyrronium" for glycopyrronium bromide
    own = ['formoterol', 'glycopyrronium bromide', 'budesonide']
    assert names_only_the_product('glycopyrronium', ('alone', []), own, ['trixeo aerosphere'])


KALYDECO_DAGGER = (
    'Adverse reaction and frequency reported from clinical studies with ivacaftor in combination with '
    'ivacaftor/tezacaftor/elexacaftor.'
)
KALYDECO_TABLE_4 = (
    'Table 4 reflects the adverse reactions observed with ivacaftor monotherapy in clinical trials (placebo-'
    'controlled and uncontrolled studies)'
)


def test_kalydeco_combination_only_footnote():
    dagger = [{'marker': '†', 'text': KALYDECO_DAGGER, 'page': 14}]
    contexts = [
        ctx(
            '13',
            'Influenza',
            frequencyWord='common',
            tableNumber='Table 4',
            rowFootnotes=dagger,
            footnoteText=KALYDECO_DAGGER,
            captionText=KALYDECO_TABLE_4,
            evidenceQuote='Influenza† common',
        ),
        ctx(
            '13',
            'Rhinitis',
            frequencyWord='common',
            tableNumber='Table 4',
            captionText=KALYDECO_TABLE_4,
            evidenceQuote='Rhinitis common',
        ),
    ]
    types = {KALYDECO_DAGGER: ('combination', ['elexacaftor', 'tezacaftor']), KALYDECO_TABLE_4: ('alone', [])}
    labels = labelled(contexts, inn='ivacaftor', read=ALONE_READ, types=types)
    assert labels.select('regimenType', 'treatmentFrom', 'footnoteSays', 'attribution').rows() == [
        ('combination', 'footnote', 'combination_only', 'combination'),
        ('alone', 'caption', None, 'product'),
    ]


def test_combination_only_footnote_on_the_main_regimen_stays_the_product_s():
    dagger = [{'marker': '†', 'text': KALYDECO_DAGGER, 'page': 14}]
    contexts = [ctx('13', 'Influenza', frequencyWord='common', rowFootnotes=dagger, footnoteText=KALYDECO_DAGGER)]
    types = {KALYDECO_DAGGER: ('combination', ['elexacaftor', 'tezacaftor'])}
    read = regimens(alone=False, studied_with='with tezacaftor and elexacaftor', partners=['elexacaftor', 'tezacaftor'])
    r = labelled(contexts, inn='ivacaftor', read=read, types=types).row(0, named=True)
    assert (r['footnoteSays'], r['isMainRegimen'], r['attribution']) == ('combination_only', True, 'product')


def test_shared_rate_from_term_as_written():
    contexts = [
        ctx(
            '20',
            'Nausea',
            frequencyWord='very common',
            termAsWritten='nausea/vomiting',
            evidenceQuote='nausea/vomiting',
        ),
        ctx(
            '20',
            'Vomiting',
            frequencyWord='very common',
            termAsWritten='nausea/vomiting',
            evidenceQuote='nausea/vomiting',
        ),
        ctx('20', 'Headache', frequencyWord='common'),
        # a condition moved out of the term gives one event: no shared rate (Task 3 ruling)
        ctx(
            '9',
            'Hypoglycaemia',
            frequencyWord='very common',
            treatmentDescription=RYBELSUS_INSULIN,
            termAsWritten='Hypoglycaemia when used with insulin or sulfonylurea',
        ),
    ]
    assert labelled(contexts, inn=RYBELSUS)['sharedRate'].to_list() == [True, True, False, False]
    rows = {r['adverseEvent']: r for r in summary(contexts, inn=RYBELSUS).iter_rows(named=True)}
    nausea = rows['Nausea']['frequencyByPopulation'][0]
    assert (nausea['sharedRate'], nausea['termAsWritten']) == (True, 'nausea/vomiting')
    assert rows['Headache']['frequencyByPopulation'][0]['sharedRate'] is False


def test_entries_merge_provenance():
    """F21: contexts of one entry give it the nearest treatmentFrom, any sharedRate, the first termAsWritten and
    their footnotes."""
    star = [{'marker': '*', 'text': ORKAMBI_STAR, 'page': 13}]
    contexts = [
        ctx('13', 'Nausea', frequencyWord='common', captionText='ivacaftor monotherapy', agreement=0.67),
        ctx(
            '13',
            'Nausea',
            frequencyWord='common',
            treatmentDescription='ivacaftor monotherapy',
            rowFootnotes=star,
            termAsWritten='nausea/vomiting',
            agreement=0.33,
            evidenceQuote='nausea/vomiting',
        ),
        ctx('13', 'Vomiting', frequencyWord='common', termAsWritten='nausea/vomiting', evidenceQuote='nausea/vomiting'),
    ]
    rows = {r['adverseEvent']: r for r in summary(contexts, inn='ivacaftor', read=ALONE_READ).iter_rows(named=True)}
    entries = rows['Nausea']['frequencyByPopulation']
    assert len(entries) == 1
    assert (entries[0]['treatmentFrom'], entries[0]['sharedRate'], entries[0]['termAsWritten']) == (
        'row',
        True,
        'nausea/vomiting',
    )
    assert entries[0]['footnotes'] == [ORKAMBI_STAR]


def test_section_scoped_alone_context_shadows_nothing():
    """F4: only a cell its own row or column types shadows; a scope reaching the whole section does not."""
    contexts = [
        ctx(
            '15',
            'Skin rash',
            frequencyWord='very common',
            tableLocation='Skin and subcutaneous tissue disorders; Very common',
            sectionText='SPRYCEL as single-agent therapy',
            agreement=0.67,
        ),
        ctx('15', 'Skin rash', frequencyWord='common', tableLocation='Skin disorders', agreement=0.33),
    ]
    labels = labelled(contexts, inn='dasatinib', read=ALONE_READ)
    assert labels.select('treatmentFrom', 'isShadowed').rows() == [('section', False), (None, False)]


IBRANCE_COLUMN = 'IBRANCE plus letrozole or fulvestrant'


def test_ibrance_shadow_only_within_one_table():
    """Table 5's column-typed cells do not shadow Table 4's unstated grade cells on the same page."""
    creatinine = 'Blood creatinine increased'
    contexts = [
        ctx(
            '11',
            creatinine,
            frequencyPercent=0.3,
            severity='Grade 3',
            tableNumber='Table 4',
            tableLocation='Table 4, Investigations, Common, Grade 3 n (%)',
            evidenceQuote='Blood creatinine increased 57 (6.5) 3 (0.3) 2 (0.2)',
        ),
        ctx(
            '11',
            creatinine,
            frequencyPercent=1.6,
            severity='Grade 3',
            treatmentDescription=IBRANCE_COLUMN,
            tableNumber='Table 5',
            tableLocation='Table 5 IBRANCE plus letrozole or fulvestrant, Grade 3',
            evidenceQuote='Blood creatinine increased 95.5 1.6 0.3 86.8 0.0 0.0',
        ),
        # the same Table 5 cell read without its column: shadowed
        ctx(
            '11',
            creatinine,
            frequencyPercent=1.6,
            severity='Grade 3',
            tableNumber='Table 5',
            tableLocation='Table 5, Grade 3',
            evidenceQuote='Blood creatinine increased 95.5 1.6 0.3 86.8 0.0 0.0',
            agreement=0.33,
        ),
    ]
    labels = labelled(contexts, inn='palbociclib', read=IBRANCE_READ)
    assert labels.select('regimenType', 'isShadowed').rows() == [
        ('unstated', False),
        ('combination', False),
        ('unstated', True),
    ]


def test_column_typed_combination_band_named_by_its_column():
    contexts = [
        ctx(
            '18',
            'Lung infection',
            frequencyWord='very common',
            tableNumber='Table 3',
            columnText=TECENTRIQ_COMBINED,
            captionText=TECENTRIQ_TABLE_3,
        )
    ]
    types = {TECENTRIQ_TABLE_3: ('pooled', []), TECENTRIQ_COMBINED: ('combination', [])}
    row = summary(contexts, inn=TECENTRIQ, read=ALONE_READ, types=types).row(0, named=True)
    assert (row['attribution'], row['frequencyCategory'], row['frequencyCategoryRegimen']) == (
        'combination',
        'very common',
        TECENTRIQ_COMBINED,
    )
    assert row['frequencyByPopulation'][0]['treatmentDescription'] == TECENTRIQ_COMBINED
    assert row['frequencyByPopulation'][0]['treatmentFrom'] == 'column'


# Task 12c: the rule fixes from the Part C sample diagnosis

TRIXEO = 'formoterol;glycopyrronium bromide;budesonide'
TRIXEO_READ = regimens(
    alone=False,
    studied_with='with formoterol and glycopyrronium or budesonide',
    partners=['glycopyrronium', 'budesonide'],
)
SUSTIVA_READ = regimens(
    alone=False,
    studied_with='with protease inhibitors and/or nucleoside reverse transcriptase inhibitors',
    partners=['protease inhibitors', 'nucleoside reverse transcriptase inhibitors'],
)
FUZEON_READ = regimens(
    alone=False, studied_with='with optimised background', partners=['optimised background antiretroviral']
)


@pytest.mark.parametrize(
    ('inn', 'read', 'text'),
    [
        ('efavirenz', SUSTIVA_READ, 'efavirenz at the recommended dose in combination therapy'),
        ('enfuvirtide', FUZEON_READ, 'with optimised background'),
    ],
)
def test_unnamed_combination_without_drug_alone_data_is_the_main_regimen(inn, read, text):
    # Sustiva p23-25, Fuzeon: the typing pass names no partner (Trixeo's "the combination" names the product, see
    # test_the_combination_on_a_fixed_combination_states_no_regimen)
    contexts = [ctx('8', 'Dysphonia', frequencyWord='common', tableLocation='Table 2', headingText=text)]
    r = labelled(contexts, inn=inn, read=read, types={text: ('combination', [])}).row(0, named=True)
    assert (r['regimenType'], r['isMainRegimen'], r['attribution']) == ('combination', True, 'product')


def test_unnamed_combination_on_a_drug_alone_label_stays_a_combination():
    contexts = [ctx('8', 'Dysphonia', frequencyWord='common', headingText='the combination')]
    r = labelled(contexts, inn='budesonide', read=ALONE_READ, types={'the combination': ('combination', [])}).row(
        0, named=True
    )
    assert (r['isMainRegimen'], r['attribution']) == (False, 'combination')


def test_salt_name_is_an_own_substance_of_the_main_regimen():
    # Trixeo: studiedWithPartners glycopyrronium and budesonide, the INN glycopyrronium bromide
    reads = pl.DataFrame({
        'emaProductNumber': ['P1', 'P1'],
        'studiedWithPartners': [['glycopyrronium', 'budesonide'], ['aclidinium']],
    })
    own = reads.select(_main_is_own({'P1': active_substances(TRIXEO)}))
    assert own.to_series().to_list() == [True, False]


def test_acronym_partners_are_the_main_regimen():
    # Sustiva p22 "efavirenz in combination with PIs and/or NRTIs"
    text = 'efavirenz in combination with PIs and/or NRTIs'
    contexts = [ctx('22', 'Rash', frequencyWord='common', tableLocation='Table 1', captionText=text)]
    r = labelled(contexts, inn='efavirenz', read=SUSTIVA_READ).row(0, named=True)
    assert r['regimenPartners'] == ['nucleoside reverse transcriptase inhibitors', 'protease inhibitors']
    assert (r['isMainRegimen'], r['attribution']) == (True, 'product')


@pytest.mark.parametrize(
    ('inn', 'name', 'caption'),
    [
        ('brexucabtagene autoleucel', 'Tecartus', 'Adverse drug reactions identified with Tecartus'),
        ('nirmatrelvir;ritonavir', 'Paxlovid', 'Table 4: Adverse reactions with Paxlovid'),
    ],
)
def test_brand_caption_takes_the_main_regimen(inn, name, caption):
    # I2 as R4 refines it: the caption names the product, not a regimen of its own; nothing else states one, so it
    # takes the label's main regimen at its own level, the drug alone on a drug-alone label
    contexts = [ctx('14', 'Encephalopathy', frequencyWord='very common', tableLocation='Table 3', captionText=caption)]
    r = labelled(contexts, inn=inn, read=ALONE_READ, name=name).row(0, named=True)
    assert (r['regimenType'], r['treatmentFrom'], r['attribution']) == ('alone', 'caption', 'product')
    unnamed = labelled(contexts, inn=inn, read=ALONE_READ).row(0, named=True)
    assert (unnamed['regimenType'], unnamed['attribution']) == ('combination', 'combination')


MYOCET = 'Myocet liposomal (previously Myocet)'
MYOCET_HEADING = (
    'The following adverse reactions have been reported with Myocet liposomal during clinical studies and post '
    'marketing experience'
)


@pytest.mark.parametrize('heading', ['Myocet liposomal', MYOCET_HEADING, 'doxorubicin'])
def test_scope_naming_only_the_product_takes_the_main_regimen(heading):
    # Myocet: the heading, typed alone by the typing pass, names the product and no regimen; it takes the read's main
    # regimen at the heading (R4), never raising a drug-alone read itself (see test_indications)
    contexts = [ctx('6', 'Neutropenia', frequencyWord='very common', headingText=heading)]
    r = labelled(contexts, inn='doxorubicin', read=ALONE_READ, name=MYOCET, types={heading: ('alone', [])}).row(
        0, named=True
    )
    assert (r['regimenType'], r['treatmentFrom'], r['attribution']) == ('alone', 'heading', 'product')
    assert r['productOnly']


def test_row_copying_a_product_only_heading_states_no_regimen():
    # Myocet: v8 copies the heading "Myocet liposomal" into 141 rows' treatment
    contexts = [
        ctx(
            '6',
            'Neutropenia',
            frequencyWord='very common',
            headingText='Myocet liposomal',
            treatmentDescription='Myocet liposomal',
        )
    ]
    types = {'Myocet liposomal': ('alone', [])}
    r = labelled(contexts, inn='doxorubicin', read=ALONE_READ, name=MYOCET, types=types).row(0, named=True)
    assert (r['regimenType'], r['treatmentFrom'], r['productOnly']) == ('alone', 'heading', True)


@pytest.mark.parametrize(
    ('heading', 'kind'),
    [
        ('Myocet liposomal in combination with cyclophosphamide', 'combination'),
        ('Myocet liposomal monotherapy', 'alone'),
        ('Myocet liposomal as a single agent', 'alone'),
        ('Adverse reactions with Myocet liposomal and cyclophosphamide', 'combination'),
    ],
)
def test_scope_naming_a_regimen_beside_the_product_still_states_it(heading, kind):
    contexts = [ctx('6', 'Neutropenia', frequencyWord='very common', headingText=heading)]
    types = {heading: (kind, ['cyclophosphamide'] if kind == 'combination' else [])}
    r = labelled(contexts, inn='doxorubicin', read=ALONE_READ, name=MYOCET, types=types).row(0, named=True)
    assert (r['regimenType'], r['treatmentFrom']) == (kind, 'heading')


def test_the_combination_on_a_fixed_combination_states_no_regimen():
    # Trixeo "the combination" is the product itself, so its rows stay product
    contexts = [ctx('8', 'Dysphonia', frequencyWord='common', tableLocation='Table 2', headingText='the combination')]
    types = {'the combination': ('combination', [])}
    r = labelled(contexts, inn=TRIXEO, read=TRIXEO_READ, types=types, name='Trixeo Aerosphere').row(0, named=True)
    # it takes the main regimen at the heading (R4): the fixed combination's own substances
    assert (r['regimenType'], r['treatmentFrom'], r['attribution']) == ('combination', 'heading', 'product')
    assert r['isMainRegimen']
    single = labelled(contexts, inn='budesonide', read=ALONE_READ, types=types).row(0, named=True)
    assert single['regimenType'] == 'combination'


KALYDECO_DAGGER = (
    'Adverse reaction and frequency reported from clinical studies with ivacaftor in combination with '
    'ivacaftor/tezacaftor/elexacaftor'
)


@pytest.mark.parametrize('event', ['Influenza', 'Hypoglycaemia'])
def test_combination_footnote_beats_a_row_read_as_the_drug_alone(event):
    # Kalydeco Influenza† and Hypoglycaemia†: v8 writes "ivacaftor monotherapy" as every row's treatment
    contexts = [
        ctx(
            '9',
            event,
            frequencyWord='common',
            tableLocation='Table 3, Common',
            treatmentDescription='ivacaftor monotherapy',
            rowFootnotes=[{'marker': '†', 'text': KALYDECO_DAGGER, 'page': 9}],
        )
    ]
    types = {KALYDECO_DAGGER: ('combination', ['elexacaftor', 'tezacaftor'])}
    r = labelled(contexts, inn='ivacaftor', read=ALONE_READ, types=types).row(0, named=True)
    assert (r['regimenType'], r['footnoteSays'], r['attribution']) == ('combination', 'combination_only', 'combination')
    assert (r['scopedTreatment'], r['treatmentFrom']) == (KALYDECO_DAGGER, 'footnote')
    row = summary(contexts, inn='ivacaftor', read=ALONE_READ, types=types).row(0, named=True)
    assert (row['attribution'], row['frequencyCategory']) == ('combination', 'common')
    assert row['frequencyCategoryRegimen'] == 'with elexacaftor and tezacaftor'


def test_combination_footnote_beats_a_caption_read_as_the_drug_alone():
    # Kalydeco p13: the row repeats the Table 4 lead-in's "ivacaftor monotherapy", so it is the caption's; the
    # dagger marks the combination
    contexts = [
        ctx(
            '13',
            'Influenza',
            frequencyWord='common',
            tableNumber='Table 4',
            treatmentDescription='ivacaftor monotherapy',
            captionText=KALYDECO_TABLE_4,
            rowFootnotes=[{'marker': '†', 'text': KALYDECO_DAGGER, 'page': 13}],
            footnoteText=KALYDECO_DAGGER,
        )
    ]
    types = {KALYDECO_DAGGER: ('combination', ['elexacaftor', 'tezacaftor'])}
    r = labelled(contexts, inn='ivacaftor', read=ALONE_READ, types=types).row(0, named=True)
    assert (r['regimenType'], r['treatmentFrom'], r['attribution']) == ('combination', 'footnote', 'combination')


KALYDECO_CPK = (
    'Increased creatine phosphokinase In study 445-102, the incidence of maximum creatine phosphokinase > 5 x the '
    'ULN was 10.4% in ivacaftor/tezacaftor/elexacaftor-treated patients and 5.0% in placebo-treated patients.'
)


def test_a_comparator_arm_never_votes_on_the_row():
    # Kalydeco p45: the placebo arm's 5.0% read as the product's tied the combination's 10.4% on the page
    contexts = [
        ctx(
            '45',
            'Increased creatine phosphokinase',
            frequencyPercent=5.0,
            treatmentDescription='comparator: placebo',
            evidenceQuote=KALYDECO_CPK,
            agreement=1 / 3,
        ),
        ctx(
            '45',
            'Increased creatine phosphokinase',
            frequencyPercent=10.4,
            treatmentDescription='ivacaftor/tezacaftor/elexacaftor',
            evidenceQuote=KALYDECO_CPK,
            agreement=1 / 3,
        ),
    ]
    types = {'ivacaftor/tezacaftor/elexacaftor': ('combination', ['elexacaftor', 'tezacaftor'])}
    labels = labelled(contexts, inn='ivacaftor', read=ALONE_READ, types=types)
    assert labels['isComparator'].to_list() == [True, False]
    assert labels['attribution'].to_list() == [None, 'combination']
    row = summary(contexts, inn='ivacaftor', read=ALONE_READ, types=types).row(0, named=True)
    assert row['attribution'] == 'combination'
    assert [e['frequencyPercent'] for e in row['frequencyByPopulation']] == [10.4]


REVLIMID_TABLE_2 = 'lenalidomide in combination with bortezomib and dexamethasone'


def test_manifestation_takes_its_parent_vote_within_its_table():
    # Revlimid p29: Table 1 (maintenance) ends and Table 2 (combination) starts; footnote a's "Pneumonia"
    # members belong to Table 1, whose Pneumonia the better-agreed Table 2 Pneumonia outvoted page-wide
    contexts = [
        ctx('29', 'Pneumonia', frequencyWord='very common', tableNumber='Table 1', agreement=0.67),
        ctx(
            '29',
            'Pneumonia',
            frequencyWord='very common',
            tableNumber='Table 2',
            treatmentDescription=REVLIMID_TABLE_2,
            agreement=1.0,
        ),
        ctx(
            '29',
            'Bronchopneumonia',
            tableNumber='Table 1',
            eventRole='manifestation',
            parentEvent='Pneumonia',
            agreement=0.67,
        ),
    ]
    labels = labelled(contexts, inn='lenalidomide', read=ALONE_READ)
    assert labels['attribution'].to_list() == ['product', 'combination', 'product']


def test_manifestation_in_the_combination_table_takes_its_parent_vote():
    contexts = [
        ctx(
            '29',
            'Pneumonia',
            frequencyWord='very common',
            tableNumber='Table 2',
            treatmentDescription=REVLIMID_TABLE_2,
        ),
        ctx('29', 'Bronchopneumonia', tableNumber='Table 2', eventRole='manifestation', parentEvent='Pneumonia'),
    ]
    assert labelled(contexts, inn='lenalidomide', read=ALONE_READ)['attribution'].to_list() == [
        'combination',
        'combination',
    ]


INVEGA_PROLACTIN = (
    'Adverse reactions that may suggest increase in prolactin levels (e.g., amenorrhoea, galactorrhoea, '
    'gynaecomastia, menstrual disturbances) were reported in 2.0% of subjects'
)


def test_grouping_rate_copied_onto_its_manifestations_is_dropped():
    # Invega: one run gives the grouping's 2.0% to each of its e.g. manifestations
    group = 'Adverse reactions that may suggest increase in prolactin levels'
    contexts = [
        ctx('12', group, frequencyPercent=2.0, eventRole='grouping', evidenceQuote=INVEGA_PROLACTIN),
        ctx(
            '12',
            'amenorrhoea',
            frequencyPercent=2.0,
            eventRole='manifestation',
            parentEvent=group,
            evidenceQuote=INVEGA_PROLACTIN,
        ),
        ctx(
            '12',
            'galactorrhoea',
            frequencyPercent=0.5,
            eventRole='manifestation',
            parentEvent=group,
            evidenceQuote=INVEGA_PROLACTIN,
        ),
        ctx('12', 'gynaecomastia', frequencyPercent=2.0, eventRole='manifestation', parentEvent=group),
    ]
    assert labelled(contexts, inn='paliperidone')['frequencyPercent'].to_list() == [2.0, None, 0.5, 2.0]


def test_grouping_rate_is_dropped_only_from_its_own_manifestations():
    # the grouping must be the manifestation's parent when the quote has one: another parent's manifestation from the
    # same quote keeps its rate
    group = 'Adverse reactions that may suggest increase in prolactin levels'
    other = 'Hyperprolactinaemia'
    contexts = [
        ctx('12', group, frequencyPercent=2.0, eventRole='grouping', evidenceQuote=INVEGA_PROLACTIN),
        ctx('12', other, frequencyPercent=0.5, eventRole='grouping', evidenceQuote=INVEGA_PROLACTIN),
        ctx(
            '12',
            'amenorrhoea',
            frequencyPercent=2.0,
            eventRole='manifestation',
            parentEvent=group.lower(),
            evidenceQuote=INVEGA_PROLACTIN,
        ),
        ctx(
            '12',
            'galactorrhoea',
            frequencyPercent=2.0,
            eventRole='manifestation',
            parentEvent=other,
            evidenceQuote=INVEGA_PROLACTIN,
        ),
        ctx(
            '12',
            'gynaecomastia',
            frequencyPercent=2.0,
            eventRole='manifestation',
            parentEvent='increases in serum prolactin',
            evidenceQuote=INVEGA_PROLACTIN,
        ),
    ]
    # gynaecomastia's parent is no grouping of the quote, and the quote has two: neither is taken
    assert labelled(contexts, inn='paliperidone')['frequencyPercent'].to_list() == [2.0, 0.5, None, 2.0, 2.0]


def test_grouping_rate_of_the_quote_s_one_grouping_is_dropped_under_another_parent_name():
    # Invega: v8 names the grouping's manifestations' parent "increases in serum prolactin"
    group = 'Adverse reactions that may suggest increase in prolactin levels'
    contexts = [
        ctx('12', group, frequencyPercent=2.0, eventRole='grouping', evidenceQuote=INVEGA_PROLACTIN),
        ctx(
            '12',
            'amenorrhoea',
            frequencyPercent=2.0,
            eventRole='manifestation',
            parentEvent='increases in serum prolactin',
            evidenceQuote=INVEGA_PROLACTIN,
        ),
    ]
    assert labelled(contexts, inn='paliperidone')['frequencyPercent'].to_list() == [2.0, None]


def test_a_grouping_of_the_manifestation_s_own_term_is_not_its_parent():
    # 005178: one run reads the arrhythmias as a grouping, another as a manifestation of cardiac events; 1.1% is theirs
    quote = 'of which 1.1% had grade ≥3 cardiac arrhythmias'
    contexts = [
        ctx('11', 'Cardiac arrhythmias', frequencyPercent=1.1, eventRole='grouping', evidenceQuote=quote),
        ctx(
            '11',
            'Cardiac arrhythmias',
            frequencyPercent=1.1,
            eventRole='manifestation',
            parentEvent='Cardiac events',
            evidenceQuote=quote,
        ),
    ]
    assert labelled(contexts, inn='cabazitaxel')['frequencyPercent'].to_list() == [1.1, 1.1]


@pytest.mark.parametrize(
    'caption',
    [
        'Frequency of adverse reactions (MedDRA) in placebo-controlled Phase 3 studies',
        'Summary of potentially Tasmar-related adverse reactions in placebo-controlled studies',
    ],
)
def test_comparator_typed_caption_not_naming_a_comparator_states_no_regimen(caption):
    # Ongentys, Tasmar: the typing pass reads a placebo-controlled studies caption as a comparator
    contexts = [ctx('6', 'Dyskinesia', frequencyWord='very common', tableLocation='Table 1', captionText=caption)]
    r = labelled(contexts, inn='opicapone', read=ALONE_READ, types={caption: ('comparator', [])}).row(0, named=True)
    assert (r['regimenType'], r['treatmentFrom'], r['isComparator'], r['attribution']) == (
        'unstated',
        None,
        False,
        'product',
    )


def test_comparator_caption_naming_a_comparator_stays():
    contexts = [ctx('6', 'Dyskinesia', frequencyWord='common', tableLocation='Table 1', captionText='Placebo (N=257)')]
    r = labelled(contexts, inn='opicapone', read=ALONE_READ, types={'Placebo (N=257)': ('comparator', [])}).row(
        0, named=True
    )
    assert (r['regimenType'], r['treatmentFrom'], r['isComparator']) == ('comparator', 'caption', True)


def _indication_read(partners: list[str], *, combination_only: bool = True) -> pl.DataFrame:
    """A drug-alone main-regimen read beside a 4.1 read (Trecondi: combination-only, with fludarabine)."""
    return ALONE_READ.with_columns(
        indicationCombinationOnly=pl.lit(combination_only),
        indicationPartners=pl.lit(partners, dtype=pl.List(pl.String)),
    )


TRECONDI = 'treosulfan combined with fludarabine'


def test_typed_combination_with_the_indication_s_partners_is_the_main_regimen():
    # Trecondi: 4.1 combination-only with fludarabine, while the 4.8 read saw drug-alone data (D54)
    contexts = [ctx('9', 'Mucositis', frequencyWord='very common', tableLocation='Table 2', headingText=TRECONDI)]
    r = labelled(contexts, inn='treosulfan', read=_indication_read(['fludarabine'])).row(0, named=True)
    assert (r['regimenType'], r['isMainRegimen'], r['attribution']) == ('combination', True, 'product')


@pytest.mark.parametrize(
    'read',
    [
        _indication_read(['busulfan']),
        _indication_read(['fludarabine'], combination_only=False),
        ALONE_READ,
    ],
)
def test_combination_beside_another_indication_read_stays(read):
    contexts = [ctx('9', 'Mucositis', frequencyWord='very common', tableLocation='Table 2', headingText=TRECONDI)]
    r = labelled(contexts, inn='treosulfan', read=read).row(0, named=True)
    assert (r['isMainRegimen'], r['attribution']) == (False, 'combination')


def test_combination_naming_no_partner_beside_a_combination_only_indication_stays():
    # D54: Thiotepa Riemser's conditioning combination names no partner; 4.1 changes nothing on its own
    contexts = [ctx('10', 'Abdominal pain', frequencyWord='very common', treatmentDescription=THIOTEPA_CONDITIONING)]
    types = {THIOTEPA_CONDITIONING: ('combination', [])}
    r = labelled(contexts, inn='thiotepa', read=_indication_read(['cyclophosphamide']), types=types).row(0, named=True)
    assert (r['isMainRegimen'], r['attribution']) == (False, 'combination')


TECENTRIQ = 'atezolizumab'
TECENTRIQ_MONO = 'Atezolizumab monotherapy'
TECENTRIQ_COMBINED = 'Atezolizumab in combination therapy'
TECENTRIQ_RASH = 'Includes reports of rash, rash erythematous, rash generalised, rash macular, rash maculo-papular'


def test_footnote_members_take_every_column_of_their_parent():
    # Tecentriq Table 3: rash is very common in both columns; footnote z lists its members, with no rate
    cell = {'tableNumber': 'Table 3', 'frequencyWord': 'very common'}
    member = {
        'tableNumber': 'Table 3',
        'eventRole': 'manifestation',
        'parentEvent': 'Rash',
        'evidenceQuote': TECENTRIQ_RASH,
        'rowFootnotes': [{'marker': 'z', 'text': TECENTRIQ_RASH, 'page': 23}],
        'footnoteText': TECENTRIQ_RASH,
        'smpcId': 'P1#21',
    }
    contexts = [
        ctx('21', 'Rash', columnText=TECENTRIQ_MONO, **cell),
        ctx('21', 'Rash', columnText=TECENTRIQ_COMBINED, **cell),
        ctx('23', 'Rash maculo-papular', **member),
    ]
    types = {TECENTRIQ_COMBINED: ('combination', ['chemotherapy'])}
    labels = labelled(contexts, inn=TECENTRIQ, read=ALONE_READ, types=types)
    members = labels.filter(adverseEvent='Rash maculo-papular')
    assert sorted(members.select('regimenType', 'treatmentFrom', 'attribution').rows()) == [
        ('alone', 'column', 'product'),
        ('combination', 'column', 'combination'),
    ]
    row = _row(summary(contexts, inn=TECENTRIQ, read=ALONE_READ, types=types), 'Rash maculo-papular')
    assert row['attribution'] == 'product'


def test_footnote_member_without_parent_cells_keeps_its_own():
    member = {'tableNumber': 'Table 3', 'eventRole': 'manifestation', 'parentEvent': 'Rash'}
    labels = labelled([ctx('23', 'Rash maculo-papular', **member)], inn=TECENTRIQ, read=ALONE_READ)
    assert labels.height == 1


AKYNZEO_HEADING = 'Palonosetron:'
AKYNZEO_ORAL = (
    'In addition, eye swelling, dyspnoea and myalgia as adverse reactions have been reported with oral palonosetron '
    'but not observed during the development of this medicinal product.'
)
AKYNZEO_CAPSULE = 'Netupitant and palonosetron combinate capsule'


def test_akynzeo_one_substance_heading_or_text_is_component():
    contexts = [
        ctx('9', 'Myalgia', frequencyWord='uncommon', headingText=AKYNZEO_HEADING, evidenceQuote=AKYNZEO_ORAL),
        ctx(
            '9',
            'Eye swelling',
            frequencyWord='uncommon',
            treatmentDescription='oral palonosetron',
            headingText=AKYNZEO_HEADING,
            evidenceQuote=AKYNZEO_ORAL,
        ),
        ctx('9', 'Hives', headingText=AKYNZEO_CAPSULE),
    ]
    # the label-level default never overrides the nearer sub-heading
    labels = labelled(contexts, inn=AKYNZEO, read=ALONE_READ, label=defaults(indication='monotherapy'))
    assert labels.select('adverseEvent', 'treatmentFrom', 'attribution').rows() == [
        ('Myalgia', 'heading', 'component'),
        ('Eye swelling', 'row', 'component'),
        ('Hives', 'indication', 'product'),
    ]


KAFTRIO_LEAD_IN = (
    'Table 4 reflects adverse reactions observed with IVA/TEZ/ELX in combination with IVA, TEZ/IVA in combination '
    'with IVA, and IVA monotherapy.'
)
KAFTRIO_STAR = 'Adverse reactions observed during clinical studies with IVA/TEZ/ELX in combination with IVA.'


def test_kaftrio_table_of_several_regimens_leaves_unmarked_rows_ambiguous():
    table = {'tableNumber': 'Table 4', 'captionText': KAFTRIO_LEAD_IN, 'columnText': 'Frequency'}
    contexts = [
        ctx(
            '12',
            'Rash',
            frequencyWord='very common',
            treatmentDescription=KAFTRIO_COMBINATION,
            evidenceQuote='Rash* very common',
            rowFootnotes=[{'marker': '*', 'text': KAFTRIO_STAR, 'page': 12}],
            footnoteText=KAFTRIO_STAR,
            **table,
        ),
        ctx(
            '12',
            'Breast mass',
            frequencyWord='common',
            treatmentDescription=KAFTRIO_COMBINATION,
            evidenceQuote='Breast mass common',
            **table,
        ),
        ctx('12', 'Ear pain', frequencyWord='common', evidenceQuote='Ear pain common', **table),
    ]
    types = {KAFTRIO_COMBINATION: ('combination', []), KAFTRIO_STAR: ('combination', [])}
    labels = labelled(contexts, inn=KAFTRIO, read=KAFTRIO_READ, types=types)
    assert labels.select('adverseEvent', 'treatmentFrom', 'regimenType', 'regimenAmbiguous', 'attribution').rows() == [
        ('Rash', 'footnote', 'combination', False, 'product'),
        ('Breast mass', 'caption', 'pooled', True, 'component'),
        ('Ear pain', 'caption', 'pooled', True, 'component'),
    ]
    rows = summary(contexts, inn=KAFTRIO, read=KAFTRIO_READ, types=types)
    assert rows.select('adverseEvent', 'attribution', 'frequencyCategory').sort('adverseEvent').rows() == [
        ('Breast mass', 'component', None),
        ('Ear pain', 'component', None),
        ('Rash', 'product', 'very common'),
    ]


def test_regimen_columns_decide_over_a_listing_caption():
    # Opdivo Table 21: the caption lists every regimen, each column is one of them
    caption = (
        'Immune-related adverse reactions by dosing regimen (nivolumab monotherapy, nivolumab in combination with '
        'ipilimumab)'
    )
    contexts = [
        ctx(
            '40',
            'Pneumonitis',
            frequencyPercent=1.4,
            tableNumber='Table 21',
            captionText=caption,
            columnText='Nivolumab monotherapy %',
        )
    ]
    labels = labelled(contexts, inn='nivolumab', read=ALONE_READ)
    assert labels.select('regimenAmbiguous', 'treatmentFrom', 'attribution').rows() == [(False, 'column', 'product')]


OPDIVO_TABLE_21 = (
    'Immune-related adverse reactions leading to permanent discontinuation or requiring high-dose corticosteroids by '
    'dosing regimen (nivolumab monotherapy, nivolumab in combination with ipilimumab (with or without chemotherapy), '
    'nivolumab in combination with other therapeutic agents)'
)


def test_listing_with_another_drug_is_a_combination_without_headline():
    # Opdivo Table 21's caption lists nivolumab alone and with partners; a row no column places is nobody's headline
    contexts = [
        ctx(
            '40',
            'Pneumonitis',
            frequencyWord='common',
            evidenceQuote='Pneumonitis common',
            tableNumber='Table 21',
            captionText=OPDIVO_TABLE_21,
        )
    ]
    labels = labelled(contexts, inn='nivolumab', read=ALONE_READ)
    assert labels.select('regimenAmbiguous', 'attribution').rows() == [(True, 'combination')]
    assert summary(contexts, inn='nivolumab', read=ALONE_READ)['frequencyCategory'].to_list() == [None]


SYMKEVI = 'tezacaftor;ivacaftor'
SYMKEVI_LEAD_IN = 'Symkevi in combination with ivacaftor and with ivacaftor monotherapy'


@pytest.mark.parametrize(
    ('inn', 'lead_in', 'typing'),
    [
        (KAFTRIO, KAFTRIO_LEAD_IN, ('pooled', [])),
        (KAFTRIO, KAFTRIO_LEAD_IN, ('combination', ['ivacaftor', 'tezacaftor'])),
        (SYMKEVI, SYMKEVI_LEAD_IN, ('pooled', [])),
        (SYMKEVI, SYMKEVI_LEAD_IN, ('combination', ['ivacaftor'])),
    ],
)
def test_a_typed_listing_caption_still_leaves_unmarked_rows_ambiguous(inn, lead_in, typing):
    # the run types the lead-in: the caption wins as a level, and is still the listing
    table = {'tableNumber': 'Table 4', 'captionText': lead_in, 'columnText': 'Frequency'}
    contexts = [ctx('12', 'Ear pain', frequencyWord='common', evidenceQuote='Ear pain common', **table)]
    types = {lead_in: typing}
    name = 'Symkevi' if inn == SYMKEVI else 'Kaftrio'
    labels = labelled(contexts, inn=inn, read=KAFTRIO_READ, types=types, name=name)
    assert labels.select('treatmentFrom', 'regimenType', 'regimenAmbiguous', 'attribution').rows() == [
        ('caption', 'pooled', True, 'component')
    ]
    row = summary(contexts, inn=inn, read=KAFTRIO_READ, types=types, name=name).row(0, named=True)
    assert (row['attribution'], row['frequencyCategory']) == ('component', None)


RYBELSUS_SOUL = (
    'In phase 3b cardiovascular outcomes trial SOUL, the frequency of acute pancreatitis confirmed by adjudication was '
    '0.4% for semaglutide and 0.4% for placebo.'
)


def test_placebo_only_naming_the_product_is_the_drug_s_own():
    contexts = [
        ctx(
            '10',
            'Acute pancreatitis',
            assertion='placebo_only',
            frequencyPercent=0.4,
            treatmentDescription='semaglutide',
            evidenceQuote=RYBELSUS_SOUL,
        ),
        ctx(
            '10',
            'Acute pancreatitis',
            assertion='placebo_only',
            frequencyPercent=0.4,
            treatmentDescription='comparator: placebo',
            evidenceQuote=RYBELSUS_SOUL,
        ),
    ]
    labels = labelled(contexts, inn=RYBELSUS, read=ALONE_READ)
    assert labels.select('assertion', 'attribution').rows() == [('observed', 'product'), ('placebo_only', None)]


EPKINLY_PNEUMONIA = 'Pneumonia includes atypical pneumonia'


def test_footnote_member_without_a_table_number_takes_its_parent_s_cells_on_its_page():
    # Epcoritamab: Table 9's footnote members on p18 come without a table number; the heading before the table no
    # longer reaches them, the parent's combination cell on p17 does
    combined = 'epcoritamab in combination with lenalidomide and rituximab'
    contexts = [
        # the cell is on p17, its footnote on p18
        ctx('17', 'Pneumonia', frequencyWord='common', tableNumber='Table 9', captionText=combined, smpcId='P1#18'),
        ctx(
            '18',
            'Atypical pneumonia',
            eventRole='manifestation',
            parentEvent='Pneumonia',
            evidenceQuote=EPKINLY_PNEUMONIA,
        ),
    ]
    types = {combined: ('combination', ['lenalidomide', 'rituximab'])}
    labels = labelled(contexts, inn='epcoritamab', read=ALONE_READ, types=types)
    member = labels.filter(adverseEvent='Atypical pneumonia')
    assert member.select('regimenType', 'treatmentFrom', 'attribution').rows() == [
        ('combination', 'caption', 'combination')
    ]


TWINRIX_ARM = 'Twinrix or GlaxoSmithKline monovalent hepatitis A or B vaccines'


def test_a_comparator_typing_naming_the_product_still_votes():
    # Twinrix p6: the typing pass reads the post-marketing table's treatment as a comparator; it names the product
    contexts = [ctx('6', 'Anaphylaxis', treatmentDescription=TWINRIX_ARM)]
    types = {TWINRIX_ARM: ('comparator', [])}
    labels = labelled(
        contexts, inn='hepatitis A vaccine;hepatitis B vaccine', read=ALONE_READ, types=types, name='Twinrix'
    )
    assert labels.select('isComparator', 'attribution').rows() == [(True, 'product')]
    assert summary(contexts, inn='x', read=ALONE_READ, types=types, name='Twinrix').height == 1


# R4 (Task 12h): S4 and S6
KYINSU_CAPTION = 'Adverse reactions associated with insulin icodec/semaglutide'
KYINSU_FN9 = (
    'Frequency was very common in patients previously treated with OADs and common in patients previously treated '
    'with basal insulin'
)
KYINSU_FN2 = 'Grouped term covering adverse events related to hypoglycaemia'
ONBREZ_FN1 = (
    'Reports of hypersensitivity have been received from post-approval marketing experience in association with the '
    'use of Onbrez Breezhaler. These were reported voluntarily from a population of uncertain size'
)


def test_a_caption_naming_every_substance_takes_the_main_regimen():
    # Kyinsu: the caption names the product by its substances; on a drug-alone label it is the product alone
    contexts = [
        ctx('7', 'Hypoglycaemia', frequencyWord='very common', tableLocation='Table 2', captionText=KYINSU_CAPTION)
    ]
    types = {KYINSU_CAPTION: ('combination', ['semaglutide'])}
    r = labelled(contexts, inn=KYINSU, read=ALONE_READ, types=types, name='Kyinsu').row(0, named=True)
    assert (r['regimenType'], r['treatmentFrom'], r['attribution']) == ('alone', 'caption', 'product')
    assert r['productOnly']


def test_a_row_naming_only_the_product_takes_the_drug_alone():
    # Kalydeco: "who received ivacaftor" on a drug-alone label
    text = 'patients aged 6 years and older who received ivacaftor'
    contexts = [ctx('8', 'Headache', frequencyWord='very common', treatmentDescription=text)]
    r = labelled(contexts, inn='ivacaftor', read=ALONE_READ).row(0, named=True)
    assert (r['regimenType'], r['treatmentFrom'], r['attribution']) == ('alone', 'row', 'product')


def test_a_caption_naming_only_the_product_outranks_the_section():
    # Revlimid Table 1 "lenalidomide maintenance therapy" under a 4.8 opening on every regimen: the caption is nearer
    caption = (
        'Table 1. ADRs reported in clinical trials in patients with multiple myeloma treated with lenalidomide '
        'maintenance therapy'
    )
    section = 'lenalidomide in combination with dexamethasone, bortezomib, melphalan and prednisone or alone'
    contexts = [
        ctx(
            '28',
            'Bronchitis',
            frequencyWord='very common',
            tableLocation='Table 1',
            captionText=caption,
            sectionText=section,
        )
    ]
    types = {section: ('pooled', []), caption: ('alone', [])}
    r = labelled(contexts, inn='lenalidomide', read=ALONE_READ, types=types).row(0, named=True)
    assert (r['regimenType'], r['treatmentFrom'], r['productOnly']) == ('alone', 'caption', True)
    unread = labelled(contexts, inn='lenalidomide', types=types).row(0, named=True)
    assert (unread['regimenType'], unread['treatmentFrom']) == ('pooled', 'section')


def test_main_regimen_without_drug_alone_data_is_the_combination():
    # Myocet: the heading names only the product; the read's main regimen is with cyclophosphamide
    read = regimens(alone=False, studied_with='with cyclophosphamide', partners=['cyclophosphamide'])
    contexts = [ctx('6', 'Neutropenia', frequencyWord='very common', headingText='Myocet liposomal')]
    types = {'Myocet liposomal': ('alone', [])}
    r = labelled(contexts, inn='doxorubicin', read=read, name=MYOCET, types=types).row(0, named=True)
    assert (r['regimenType'], r['regimenPartners'], r['treatmentFrom']) == (
        'combination',
        ['cyclophosphamide'],
        'heading',
    )
    assert r['isMainRegimen']


@pytest.mark.parametrize(
    ('footnote', 'kind'),
    [(KYINSU_FN9, ('alone', [])), (KYINSU_FN2, ('pooled', [])), (ONBREZ_FN1, ('alone', []))],
)
def test_a_footnote_stating_no_regimen_leaves_the_treatment_to_the_caption(footnote, kind):
    caption = 'Adverse reactions in phase 3a clinical studies with insulin icodec/semaglutide in combination with OADs'
    contexts = [
        ctx(
            '7',
            'Hypoglycaemia',
            frequencyWord='very common',
            tableLocation='Table 2',
            captionText=caption,
            footnoteText=footnote,
        )
    ]
    types = {footnote: kind, caption: ('combination', ['oral antidiabetics'])}
    r = labelled(contexts, inn=KYINSU, read=ALONE_READ, types=types).row(0, named=True)
    assert (r['regimenType'], r['treatmentFrom']) == ('combination', 'caption')


def test_a_footnote_with_a_regimen_word_still_wins():
    footnote = 'Reported in clinical studies with ivacaftor monotherapy'
    contexts = [
        ctx(
            '9',
            'Rash',
            frequencyWord='common',
            tableLocation='Table 3',
            captionText=KALYDECO_DAGGER,
            footnoteText=footnote,
        )
    ]
    types = {footnote: ('alone', []), KALYDECO_DAGGER: ('combination', ['elexacaftor', 'tezacaftor'])}
    r = labelled(contexts, inn='ivacaftor', read=ALONE_READ, types=types).row(0, named=True)
    assert (r['regimenType'], r['treatmentFrom']) == ('alone', 'footnote')


def test_a_pool_naming_partners_is_a_combination():
    # Revlimid: MM-009 and MM-010 were both lenalidomide with dexamethasone
    text = 'lenalidomide and dexamethasone (pooled MM-009 and MM-010)'
    contexts = [ctx('31', 'Neutropenia', frequencyWord='very common', tableLocation='Table 3', captionText=text)]
    r = labelled(contexts, inn='lenalidomide', read=ALONE_READ, types={text: ('pooled', [])}).row(0, named=True)
    assert (r['regimenType'], r['regimenPartners'], r['attribution']) == (
        'combination',
        ['dexamethasone'],
        'combination',
    )
    alone_or_with = 'semaglutide alone or in combination with other glucose-lowering medicinal products (pooled)'
    contexts = [ctx('9', 'Nausea', frequencyWord='very common', sectionText=alone_or_with)]
    r = labelled(contexts, inn='semaglutide', read=ALONE_READ, types={alone_or_with: ('pooled', [])}).row(0, named=True)
    assert r['regimenType'] == 'pooled'


IBRANCE_CAPTION = 'Adverse reactions based on pooled dataset from 3 randomised studies (N=872)'
IBRANCE_SECTION = 'palbociclib in combination with endocrine therapy'


def test_a_caption_outranks_the_opening_a_row_copies():
    # Ibrance Table 4: v8 copies the 4.8 opening into the row; the caption is nearer
    contexts = [
        ctx(
            '9',
            'Neutropenia',
            frequencyWord='very common',
            tableLocation='Table 4',
            tableNumber='Table 4',
            captionText=IBRANCE_CAPTION,
            sectionText=IBRANCE_SECTION,
            treatmentDescription=IBRANCE_SECTION,
        )
    ]
    types = {IBRANCE_CAPTION: ('pooled', []), IBRANCE_SECTION: ('combination', ['endocrine therapy'])}
    r = labelled(contexts, inn='palbociclib', read=IBRANCE_READ, types=types).row(0, named=True)
    assert (r['regimenType'], r['treatmentFrom']) == ('pooled', 'caption')


KIVEXA = 'abacavir;lamivudine'
KIVEXA_HSR = (
    'Many of the adverse reactions listed in the table below occur commonly (nausea, vomiting, diarrhoea, fever, '
    'lethargy, rash) in patients with abacavir hypersensitivity'
)
KIVEXA_SJS = (
    'Very rarely cases of erythema multiforme, Stevens-Johnson syndrome or toxic epidermal necrolysis have been '
    'reported where abacavir hypersensitivity could not be ruled out'
)


@pytest.mark.parametrize(('event', 'quote'), [('Nausea', KIVEXA_HSR), ('Stevens-Johnson syndrome', KIVEXA_SJS)])
def test_a_sentence_naming_one_substance_of_a_fixed_combination_is_that_substance(event, quote):
    contexts = [
        ctx(
            '11',
            event,
            frequencyWord='common',
            evidenceQuote=quote,
            sectionText='Kivexa',
            treatmentDescription='Kivexa',
        ),
        # another run's quote stops before the setting
        ctx('11', event, frequencyWord='common', evidenceQuote=re.split(r' in patients| where', quote)[0]),
    ]
    r = labelled(contexts, inn=KIVEXA, read=ALONE_READ, name='Kivexa', types={'Kivexa': ('alone', [])})
    assert r['attribution'].to_list() == ['component', 'component']
    assert set(r['scopedTreatment']) == {'abacavir'}


def test_a_sentence_naming_every_substance_stays_the_product():
    quote = 'Kivexa contains abacavir and lamivudine; nausea was reported'
    contexts = [ctx('11', 'Nausea', frequencyWord='common', evidenceQuote=quote)]
    r = labelled(contexts, inn=KIVEXA, read=ALONE_READ, name='Kivexa').row(0, named=True)
    assert r['attribution'] == 'product'


def test_an_observed_twin_of_an_other_product_context_is_the_other_product():
    # Rybelsus p10: two runs assert other_product, one observed, for "subcutaneous semaglutide"
    quote = 'diabetic retinopathy complications occurred in more patients treated with subcutaneous semaglutide'
    contexts = [
        ctx(
            '10',
            'Diabetic retinopathy complications',
            evidenceQuote=quote,
            assertion=assertion,
            treatmentDescription='subcutaneous semaglutide',
            agreement=0.33,
        )
        for assertion in ('observed', 'other_product', 'other_product')
    ] + [ctx('10', 'Nausea', frequencyWord='very common', treatmentDescription='semaglutide')]
    r = labelled(contexts, inn='semaglutide', read=ALONE_READ, name='Rybelsus')
    assert r['attribution'].to_list() == ['other_product', 'other_product', 'other_product', 'product']


def test_a_minority_other_product_reading_leaves_the_observed_one():
    # Rivastigmine Actavis: two runs of three read the transdermal patches' delirium as observed
    contexts = [
        ctx(
            '8',
            'Delirium',
            assertion='observed',
            treatmentDescription='rivastigmine transdermal patches',
            agreement=0.67,
        ),
        ctx(
            '8',
            'Delirium',
            assertion='other_product',
            treatmentDescription='rivastigmine transdermal patches',
            agreement=0.33,
        ),
    ]
    r = labelled(contexts, inn='rivastigmine', read=ALONE_READ, name='Rivastigmine Actavis')
    assert r['attribution'].to_list() == ['product', 'other_product']


REVLIMID_TABLE_2_CAPTION = (
    'Table 2. ADRs reported in clinical studies in patients with multiple myeloma treated with lenalidomide in '
    'combination with bortezomib and dexamethasone, dexamethasone, or melphalan and prednisone'
)


@pytest.mark.parametrize('row_text', ['lenalidomide', 'patients treated with lenalidomide'])
def test_a_row_naming_only_the_product_yields_to_a_caption_stating_a_regimen(row_text):
    # Revlimid Table 2: v8 writes the drug's name as the row's treatment; the caption states the combination
    contexts = [
        ctx(
            '30',
            'Arrhythmia',
            frequencyWord='uncommon',
            tableLocation='Cardiac disorders',
            tableNumber='Table 2',
            captionText=REVLIMID_TABLE_2_CAPTION,
            treatmentDescription=row_text,
        )
    ]
    types = {REVLIMID_TABLE_2_CAPTION: ('combination', ['bortezomib', 'dexamethasone', 'melphalan', 'prednisone'])}
    r = labelled(contexts, inn='lenalidomide', read=ALONE_READ, types=types).row(0, named=True)
    assert (r['regimenType'], r['treatmentFrom'], r['attribution']) == ('combination', 'caption', 'combination')


def test_a_row_naming_only_the_product_yields_to_a_column_stating_a_regimen():
    # Opdivo Table 19: the row names nivolumab, the column the combination with ipilimumab
    column = 'nivolumab in combination with ipilimumab'
    contexts = [
        ctx(
            '30',
            'Colitis',
            frequencyWord='common',
            tableLocation='Table 19',
            tableNumber='Table 19',
            columnText=column,
            treatmentDescription='nivolumab',
        )
    ]
    r = labelled(contexts, inn='nivolumab', read=ALONE_READ, types={column: ('combination', ['ipilimumab'])}).row(
        0, named=True
    )
    assert (r['regimenType'], r['treatmentFrom'], r['attribution']) == ('combination', 'column', 'combination')


def test_a_row_naming_only_the_product_still_takes_the_main_regimen_under_a_product_caption():
    # Revlimid Table 1 rows "lenalidomide" under "… treated with lenalidomide maintenance therapy"
    caption = (
        'Table 1. ADRs reported in clinical trials in patients with MM treated with lenalidomide maintenance therapy'
    )
    contexts = [
        ctx(
            '28',
            'Bronchitis',
            frequencyWord='very common',
            tableLocation='Table 1',
            tableNumber='Table 1',
            captionText=caption,
            treatmentDescription='lenalidomide',
        )
    ]
    r = labelled(contexts, inn='lenalidomide', read=ALONE_READ, types={caption: ('alone', [])}).row(0, named=True)
    # the row repeats the product-only caption, so the caption is its level
    assert (r['regimenType'], r['treatmentFrom'], r['productOnly']) == ('alone', 'caption', True)


def test_a_row_naming_only_the_product_keeps_the_main_regimen_under_a_pooled_caption():
    # Darzalex Table 9 rows "intravenous daratumumab or subcutaneous daratumumab" under a monotherapy and
    # combination caption: the caption pools, it states no combination for the row
    caption = (
        'Table 9: Adverse reactions in multiple myeloma patients treated with daratumumab monotherapy or combination'
    )
    contexts = [
        ctx(
            '44',
            'Anaemia',
            frequencyWord='very common',
            tableLocation='Table 9',
            tableNumber='Table 9',
            captionText=caption,
            treatmentDescription='intravenous daratumumab or subcutaneous daratumumab',
        )
    ]
    r = labelled(contexts, inn='daratumumab', read=ALONE_READ, types={caption: ('pooled', [])}).row(0, named=True)
    assert (r['regimenType'], r['treatmentFrom'], r['productOnly']) == ('alone', 'row', True)
