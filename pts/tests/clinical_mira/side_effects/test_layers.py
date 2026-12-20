import json
import math

import polars as pl
import pytest

from pts.transformers.clinical_mira.side_effects.layers import (
    contexts_frame,
    dropped_frame,
    units_frame,
)
from pts.transformers.clinical_mira.side_effects.structure import _quotes_the_rest, _starts_the_page
from pts.transformers.clinical_mira.side_effects.units import Unit
from tests.clinical_mira.side_effects.label_fixtures import ctx, frame, labelled, regimens, summary

PAGE = 'Nausea was reported as common (12.7%). Headache was uncommon. Dizziness occurred in animals.'
QUOTE_NAUSEA = 'Nausea was reported as common'
QUOTE_HEADACHE = 'Headache was uncommon'


def unit(smpc: int = 1, page: int = 3, text: str = PAGE, product: str = 'EMEA/H/C/001') -> Unit:
    return Unit(f'key-{smpc}-{page}', product, f'{product}#{smpc}', page, b'', text, False)


def event(name: str, quote: str | None, word: str | None = None, percent: str | None = None, **extra) -> dict:
    context = {'frequency_word': word, 'frequency_percent': percent, 'evidence_quote': quote, 'source': 'unspecified'}
    return {
        'adverse_event': name,
        'term_canonical': extra.pop('term_canonical', None),
        'assertion': extra.pop('assertion', 'observed'),
        'contexts': [context | extra],
    }


def row(unit_key: str, run: int, events: list[dict] | None, error: str | None = None) -> dict:
    output = None if events is None else json.dumps({'adverse_events': events})
    return {'unit_key': unit_key, 'run': run, 'output': output, 'error': error}


def extractions(rows: list[dict]) -> pl.DataFrame:
    return pl.DataFrame(rows, schema={'unit_key': pl.String, 'run': pl.Int64, 'output': pl.String, 'error': pl.String})


MANIFEST = pl.DataFrame({
    'emaProductNumber': ['EMEA/H/C/001'],
    'documentUrl': ['https://ema.example/a.pdf'],
    'documentDate': ['2026-01-02'],
})


def layers(rows: list[dict], units: list[Unit] | None = None):
    u, e = units_frame(units or [unit()]), extractions(rows)
    return contexts_frame(e, u, MANIFEST), dropped_frame(e, u, MANIFEST)


def test_units_frame_columns():
    frame = units_frame([unit()])
    assert frame.columns == [
        *('unit_key', 'ema_product_number', 'smpc_id', 'page', 'page_text', 'has_context'),
        *('page_text_alt', 'context_text', 'context_page'),
    ]
    assert frame['page'][0] == 3


def test_context_grounded_on_context_page_takes_that_page():
    second = Unit('key-1-4', 'EMEA/H/C/001', 'EMEA/H/C/001#1', 4, b'', 'Dizziness was rare.', True, '', PAGE, 3)
    contexts, dropped = layers(
        [row('key-1-4', 1, [event('Nausea', QUOTE_NAUSEA), event('Dizziness', 'Dizziness was rare')])], [second]
    )
    assert dropped.height == 0
    assert dict(zip(contexts['adverseEvent'], contexts['page'], strict=True)) == {'Nausea': 3, 'Dizziness': 4}
    assert 'context_text' not in contexts.columns


def test_contexts_carry_provenance_and_parsed_values():
    contexts, dropped = layers([
        row('key-1-3', r, [event('Nausea', QUOTE_NAUSEA, 'common', '12.7')]) for r in (1, 2, 3)
    ])
    assert dropped.height == 0
    r = contexts.row(0, named=True)
    assert contexts.height == 1
    assert (r['emaProductNumber'], r['smpcId'], r['page']) == ('EMEA/H/C/001', 'EMEA/H/C/001#1', 3)
    assert r['unitKeys'] == ['key-1-3']
    assert r['frequencyPercent'] == 12.7 and r['frequencyWord'] == 'common'
    assert r['evidenceQuote'] == QUOTE_NAUSEA and r['agreement'] == 1.0
    assert (r['documentUrl'], r['documentDate']) == ('https://ema.example/a.pdf', '2026-01-02')
    assert contexts.schema['frequencyPercent'] == pl.Float64 and contexts.schema['agreement'] == pl.Float64


def test_agreement_counts_runs_over_configured_runs():
    contexts, _ = layers([
        row('key-1-3', 1, [event('Nausea', QUOTE_NAUSEA, 'common')]),
        row('key-1-3', 2, [event('nausea ', QUOTE_NAUSEA, 'common')]),
        row('key-1-3', 3, None, error='boom'),
    ])
    assert contexts.height == 1 and contexts['agreement'][0] == pytest.approx(2 / 3)
    contexts, _ = layers([row('key-1-3', 1, [event('Nausea', QUOTE_NAUSEA, 'common')])])
    assert contexts['agreement'][0] == pytest.approx(1 / 3)
    e, u = extractions([row('key-1-3', 1, [event('Nausea', QUOTE_NAUSEA)])]), units_frame([unit()])
    assert contexts_frame(e, u, MANIFEST, runs=2)['agreement'][0] == 0.5


def test_layers_empty_unit():
    contexts, dropped = layers([row('key-1-3', 1, [])])
    assert contexts.height == 0 and dropped.height == 0
    assert 'evidenceQuote' in contexts.columns and 'dropReason' in dropped.columns
    assert summary(contexts).height == 0


def test_layers_no_extractions():
    contexts, dropped = layers([])
    assert contexts.height == 0 and dropped.height == 0


def test_ungrounded_context_dropped_with_reason():
    contexts, dropped = layers([
        row(
            'key-1-3',
            1,
            [
                event('Nausea', QUOTE_NAUSEA),
                event('Fever', 'Fever was very common'),
                event('Headache', None),
                event('Dizziness', QUOTE_HEADACHE),
            ],
        )
    ])
    assert contexts['adverseEvent'].to_list() == ['Nausea']
    reasons = dict(zip(dropped['adverseEvent'], dropped['dropReason'], strict=True))
    assert reasons == {'Fever': 'quote_not_on_page', 'Headache': 'no_quote', 'Dizziness': 'event_not_in_quote'}
    assert dropped.columns == [
        *('emaProductNumber', 'smpcId', 'page', 'run', 'adverseEvent', 'evidenceQuote', 'dropReason'),
        *('documentUrl', 'documentDate'),
    ]
    quotes = dict(zip(dropped['adverseEvent'], dropped['evidenceQuote'], strict=True))
    assert quotes == {'Fever': 'Fever was very common', 'Headache': None, 'Dizziness': QUOTE_HEADACHE}
    assert dropped['documentUrl'].to_list() == ['https://ema.example/a.pdf'] * 3
    assert dropped['documentDate'].to_list() == ['2026-01-02'] * 3


def test_event_without_contexts_is_dropped_for_no_quote():
    ev = {'adverse_event': 'Nausea', 'term_canonical': None, 'assertion': 'observed', 'contexts': []}
    contexts, dropped = layers([row('key-1-3', 1, [ev])])
    assert contexts.height == 0 and dropped['dropReason'].to_list() == ['no_quote']


def test_summary_highest_band_and_flag():
    row = summary(
        frame([ctx('1', frequencyWord='common'), ctx('2', frequencyWord='uncommon'), ctx('2', frequencyWord='rare')])
    ).row(0, named=True)
    assert row['frequencyCategory'] == 'common' and row['categoryVariesBySmpc'] is True
    assert row['smpcIds'] == ['P1#1', 'P1#2'] and row['pages'] == [1, 2]
    assert row['unitKeys'] == ['key-P1-1', 'key-P1-2']
    assert row['confidence'] is None


def test_summary_same_band_in_every_smpc_does_not_vary():
    row = summary([ctx('1', frequencyWord='common'), ctx('2', frequencyWord='common')]).row(0, named=True)
    assert row['categoryVariesBySmpc'] is False


def test_summary_category_from_main_population():
    row = summary(
        frame([
            ctx('1', frequencyWord='common', patientPopulation='paediatric patients'),
            ctx('2', frequencyWord='uncommon'),
        ])
    ).row(0, named=True)
    assert row['frequencyCategory'] == 'uncommon' and row['frequencyCategorySource'] == 'stated'
    assert row['categoryVariesByPopulation'] is True


def test_summary_not_known_is_not_a_population_band():
    row = summary(
        frame([ctx('1', frequencyWord='common'), ctx('1', frequencyWord='Not known', source='postmarketing')])
    ).row(0, named=True)
    assert row['frequencyCategory'] == 'common' and row['categoryVariesByPopulation'] is False


@pytest.mark.parametrize(
    ('percent', 'band'),
    [(12.0, 'very common'), (4.2, 'common'), (0.5, 'uncommon'), (0.05, 'rare'), (0.005, 'very rare')],
)
def test_summary_derived_category_from_percent(percent, band):
    row = summary([ctx('1', frequencyPercent=percent)]).row(0, named=True)
    assert row['frequencyCategory'] == band and row['frequencyCategorySource'] == 'derived'
    assert row['categoryVariesBySmpc'] is False and row['categoryVariesByPopulation'] is False


def test_summary_derived_category_ignores_comparator():
    contexts = [
        ctx('1', frequencyPercent=12.0, treatmentDescription='placebo'),
        ctx('1', treatmentDescription='Monotherapy', evidenceQuote='other quote'),
    ]
    row = summary(contexts).row(0, named=True)
    assert row['frequencyCategory'] is None and row['frequencyCategorySource'] is None


def test_comparator_arm_alone_gives_no_row():
    # a comparator arm is nobody's side effect: an event stated only for it is no row
    assert summary([ctx('1', frequencyPercent=12.0, treatmentDescription='placebo')]).height == 0


def test_summary_category_agreement_weighted():
    row = summary(
        frame([
            ctx('1', frequencyWord='common', agreement=0.67),
            ctx('2', frequencyWord='very common', agreement=0.33),
        ])
    ).row(0, named=True)
    assert row['frequencyCategory'] == 'common'


def test_summary_category_tie_takes_higher_band():
    row = summary(
        frame([
            ctx('1', frequencyWord='common', agreement=0.67),
            ctx('2', frequencyWord='uncommon', agreement=0.67),
        ])
    ).row(0, named=True)
    assert row['frequencyCategory'] == 'common'


def test_summary_not_known_does_not_outvote_a_stated_band():
    row = summary(
        frame([
            ctx('1', frequencyWord='rare', agreement=0.67),
            ctx('2', frequencyWord='not known', source='postmarketing', agreement=1.0),
        ])
    ).row(0, named=True)
    assert row['frequencyCategory'] == 'rare'
    # two different bands are two rates: each keeps an entry
    assert [e['frequencyCategory'] for e in row['frequencyByPopulation']] == ['not known', 'rare']
    only = summary([ctx('1', frequencyWord='not known', source='postmarketing')]).row(0, named=True)
    assert only['frequencyCategory'] == 'not known'


def test_summary_category_weighs_a_band_by_its_maximum_agreement():
    split = [ctx('1', frequencyWord='common', agreement=0.67)] + [
        ctx('1', frequencyWord='very common', evidenceQuote=f'split quote {i}', agreement=0.33) for i in (1, 2, 3)
    ]
    row = summary(split).row(0, named=True)
    assert row['frequencyCategory'] == 'common'
    assert [e['frequencyCategory'] for e in row['frequencyByPopulation']] == ['common', 'very common']


def test_summary_population_entry_weighs_bands_by_maximum_agreement():
    contexts = [ctx('1', frequencyWord='common', patientPopulation='adults', agreement=0.67)] + [
        ctx(
            '1',
            frequencyWord='very common',
            patientPopulation='adults',
            evidenceQuote=f'split quote {i}',
            agreement=0.33,
        )
        for i in (1, 2, 3)
    ]
    entries = summary(contexts).row(0, named=True)['frequencyByPopulation']
    assert [(e['patientPopulation'], e['frequencyCategory']) for e in entries] == [
        ('adults', 'common'),
        ('adults', 'very common'),
    ]


def test_summary_entry_carries_the_prefix_of_its_percent():
    contexts = [ctx('1', frequencyPercent=1.0, frequencyPrefix='<'), ctx('2', frequencyPercent=0.5)]
    entry = summary(contexts).row(0, named=True)['frequencyByPopulation'][0]
    assert (entry['frequencyPercent'], entry['frequencyPrefix'], entry['frequencyCategory']) == (1.0, '<', 'uncommon')


def test_summary_frequency_by_population():
    row = summary(
        frame([
            ctx('1', frequencyWord='uncommon'),
            ctx('2', frequencyWord='common', patientPopulation='paediatric patients', agreement=0.33),
            ctx('3', frequencyWord='very common', treatmentDescription='in combination with docetaxel'),
        ])
    ).row(0, named=True)
    assert row['frequencyCategory'] == 'uncommon'
    entries = row['frequencyByPopulation']
    fields = ('frequencyCategory', 'patientPopulation', 'treatmentDescription', 'agreement')
    assert [tuple(e[f] for f in fields) for e in entries] == [
        ('very common', None, 'in combination with docetaxel', 1.0),
        ('uncommon', None, None, 1.0),
        ('common', 'paediatric patients', None, 0.33),
    ]


def test_summary_frequency_by_population_excludes_comparator():
    row = summary(
        frame([ctx('1', frequencyWord='common'), ctx('2', frequencyWord='very common', treatmentDescription='Placebo')])
    ).row(0, named=True)
    assert [e['frequencyCategory'] for e in row['frequencyByPopulation']] == ['common']


def test_population_scopes_severity():
    row = summary(
        frame([
            ctx('1', frequencyPercent=5.0, severity='all grades'),
            ctx('2', frequencyPercent=40.0, severity='grade ≥3'),
        ])
    ).row(0, named=True)
    entries = [
        (e['frequencyCategory'], e['frequencyPercent'], e['severityScope']) for e in row['frequencyByPopulation']
    ]
    assert entries == [('very common', 40.0, 'grade ≥3'), ('common', 5.0, 'all')]
    assert row['frequencyCategory'] == 'common'


@pytest.mark.parametrize('severity', ['All grades', 'any grade'])
def test_population_keeps_all_grades(severity):
    row = summary([ctx('1', frequencyPercent=12.0, severity=severity)]).row(0, named=True)
    assert len(row['frequencyByPopulation']) == 1


def test_serious_only_rate_gives_a_scoped_entry_and_no_headline():
    row = summary([ctx('1', 'Arrhythmia', frequencyPercent=3.0, severity='serious')]).row(0, named=True)
    assert [(e['frequencyCategory'], e['severityScope']) for e in row['frequencyByPopulation']] == [
        ('common', 'serious')
    ]
    assert row['frequencyCategory'] is None


@pytest.mark.parametrize('treatment', ['SOCT', 'standard of care', 'comparator: chemotherapy alone'])
def test_population_excludes_comparator_arms(treatment):
    row = summary(
        frame([ctx('1', frequencyWord='common'), ctx('2', frequencyWord='very common', treatmentDescription=treatment)])
    ).row(0, named=True)
    assert [e['frequencyCategory'] for e in row['frequencyByPopulation']] == ['common']


def test_population_keeps_combination_arm():
    row = summary(frame([ctx('1', frequencyWord='common', treatmentDescription='Combination with chemotherapy')])).row(
        0, named=True
    )
    assert len(row['frequencyByPopulation']) == 1


def test_patients_who_had_another_reaction_are_a_subset_entry():
    row = summary([ctx('1', frequencyWord='common', patientPopulation='patients who experienced CRS')]).row(
        0, named=True
    )
    assert [(e['frequencyCategory'], e['isSubset']) for e in row['frequencyByPopulation']] == [('common', True)]
    assert row['frequencyCategory'] is None


def test_summary_frequency_by_population_derives_from_highest_percent():
    row = summary([ctx('1', frequencyPercent=12.0), ctx('2', frequencyPercent=0.5)]).row(0, named=True)
    assert [(e['frequencyCategory'], e['frequencyPercent']) for e in row['frequencyByPopulation']] == [
        ('very common', 12.0),
        ('uncommon', 0.5),
    ]
    assert row['frequencyCategory'] == 'very common'


@pytest.mark.parametrize(
    ('percent', 'prefix', 'band'),
    [
        (1.0, '<', 'uncommon'),
        (0.1, '<', 'rare'),
        (1.0, '\u2264', 'uncommon'),
        (1.0, '\u2265', 'common'),
        (1.0, None, 'common'),
    ],
)
def test_summary_derived_below_threshold(percent, prefix, band):
    row = summary([ctx('1', frequencyPercent=percent, frequencyPrefix=prefix)]).row(0, named=True)
    assert row['frequencyCategory'] == band and row['frequencyCategorySource'] == 'derived'


@pytest.mark.parametrize('word', ['Unknown', 'Not known', 'frequency cannot be estimated from the available data'])
def test_summary_unknown_word_is_not_known(word):
    row = summary([ctx('1', frequencyWord=word)]).row(0, named=True)
    assert row['frequencyCategory'] == 'not known' and row['frequencyCategorySource'] == 'stated'


def test_summary_postmarketing_without_frequency_is_not_known():
    row = summary([ctx('1', source='postmarketing')]).row(0, named=True)
    assert row['frequencyCategory'] == 'not known' and row['frequencyCategorySource'] == 'stated'


def test_summary_quote_from_the_category_context():
    row = summary(
        frame([
            ctx('1', frequencyWord='common', evidenceQuote='grade 3 or fatal', agreement=0.5),
            ctx('2', frequencyWord='very common', evidenceQuote='the main quote', agreement=1.0),
        ])
    ).row(0, named=True)
    assert row['frequencyCategory'] == 'very common' and row['evidenceQuote'] == 'the main quote'


def test_summary_postmarketing_with_null_source_is_not_stated():
    row = summary([ctx('1', source='postmarketing'), ctx('2', source=None)]).row(0, named=True)
    assert row['frequencyCategory'] is None and row['frequencyCategorySource'] is None
    row = summary([ctx('1', source=None)]).row(0, named=True)
    assert row['frequencyCategory'] is None


def test_summary_quote_from_main_context_when_category_is_main():
    row = summary(
        frame([
            ctx(
                '1', frequencyWord='common', patientPopulation='children', evidenceQuote='children quote', agreement=1.0
            ),
            ctx('2', frequencyWord='common', evidenceQuote='main quote', agreement=0.5),
        ])
    ).row(0, named=True)
    assert row['evidenceQuote'] == 'main quote'


def test_summary_table_context_flag():
    assert summary([ctx('1', tableLocation='Table 2')])['tableContext'][0] is True
    assert summary([ctx('1')])['tableContext'][0] is False


def test_summary_event_role_prefers_reaction():
    rows = summary(
        frame([
            ctx('1', 'Tremor', eventRole='manifestation', parentEvent='Parkinsonism'),
            ctx('2', 'Tremor', eventRole='reaction'),
            ctx('1', 'Infections', eventRole='grouping'),
            ctx('1', 'Ataxia', eventRole='manifestation', parentEvent='Neurotoxicity'),
            ctx('2', 'Ataxia', eventRole='manifestation', parentEvent='Neurotoxicity'),
            ctx('2', 'Ataxia', eventRole='manifestation', parentEvent='Neuropathy'),
        ])
    ).sort('adverseEvent')

    by_event = {r['adverseEvent']: r for r in rows.iter_rows(named=True)}
    assert by_event['Tremor']['eventRole'] == 'reaction'
    assert by_event['Tremor']['parentEvent'] is None  # no context calls Tremor a reaction with a parent
    assert by_event['Infections']['eventRole'] == 'grouping'
    assert by_event['Infections']['parentEvent'] is None
    assert by_event['Ataxia']['eventRole'] == 'manifestation'
    assert by_event['Ataxia']['parentEvent'] == 'Neurotoxicity'


def _role_of(rows: list[dict]) -> dict:
    return summary(rows).row(0, named=True)


def test_role_by_largest_agreement():
    manifestation = {'eventRole': 'manifestation', 'parentEvent': 'Bruising'}
    row = _role_of([
        ctx('1', 'Contusion', **manifestation),
        ctx('2', 'Contusion', **manifestation),
        ctx('3', 'Contusion', **manifestation, agreement=0.67, eventAgreement=0.67),
        ctx('4', 'Contusion', eventRole='reaction', agreement=0.67, eventAgreement=0.67),
    ])
    assert (row['eventRole'], row['parentEvent']) == ('manifestation', 'Bruising')


def test_role_table_reaction_not_outvoted_by_repeated_prose():
    manifestation = {'eventRole': 'manifestation', 'parentEvent': 'Cytokine release syndrome'}
    row = _role_of([
        ctx('1', 'Hypotension', eventRole='reaction'),
        ctx('2', 'Hypotension', **manifestation),
        ctx('3', 'Hypotension', **manifestation),
    ])
    assert (row['eventRole'], row['parentEvent']) == ('reaction', None)


def test_role_tie_keeps_reaction():
    tied = {'agreement': 0.67, 'eventAgreement': 0.67}
    row = _role_of([
        ctx('1', 'Contusion', eventRole='reaction', **tied),
        ctx('2', 'Contusion', eventRole='manifestation', parentEvent='Bruising', **tied),
    ])
    assert (row['eventRole'], row['parentEvent']) == ('reaction', None)


def test_role_majority_grouping():
    row = _role_of([
        *(ctx(str(i), 'infections', eventRole='grouping') for i in (1, 2, 3)),
        ctx('4', 'infections', eventRole='reaction', agreement=0.33, eventAgreement=0.33),
    ])
    assert row['eventRole'] == 'grouping'


def test_contexts_carry_role_and_default_to_reaction():
    quote = QUOTE_NAUSEA
    tagged = event('Nausea', quote, 'common') | {'role': 'manifestation', 'parent_event': 'Gastric upset'}
    plain = event('Headache', QUOTE_HEADACHE, 'uncommon')  # a v3 record: no role fields
    contexts, _ = layers([row('key-1-3', 0, [tagged, plain])])

    by_event = {r['adverseEvent']: r for r in contexts.iter_rows(named=True)}
    assert by_event['Nausea']['eventRole'] == 'manifestation'
    assert by_event['Nausea']['parentEvent'] == 'Gastric upset'
    assert by_event['Headache']['eventRole'] == 'reaction'
    assert by_event['Headache']['parentEvent'] is None


def test_contexts_take_role_and_parent_from_one_run():
    manifestation = event('Nausea', QUOTE_NAUSEA, 'common') | {'role': 'manifestation', 'parent_event': 'Gastric upset'}
    reaction = event('Nausea', QUOTE_NAUSEA, 'common') | {'role': 'reaction', 'parent_event': None}
    contexts, _ = layers([row('key-1-3', 1, [reaction]), row('key-1-3', 2, [manifestation])])

    pairs = set(zip(contexts['eventRole'], contexts['parentEvent'], strict=True))
    assert pairs <= {('reaction', None), ('manifestation', 'Gastric upset')}


def test_summary_tags_non_observed():
    contexts = frame([ctx('1', assertion='class_effect'), ctx('1', 'Headache')])
    result = summary(contexts)
    assert dict(zip(result['adverseEvent'], result['attribution'], strict=True)) == {
        'Headache': 'product',
        'Nausea': 'class',
    }


def test_summary_assertion_majority():
    minority = frame([
        ctx('1', 'Hyperthermia', frequencyWord='common', agreement=0.33),
        ctx('1', 'Hyperthermia', assertion='class_effect', frequencyWord='rare', agreement=0.67),
    ])
    assert summary(minority)['attribution'].to_list() == ['class']
    assert summary(minority)['frequencyCategory'].to_list() == [None]
    # the product's own rate keeps the row its own (without it, its only entry would make the row other_product)
    tied = frame([
        ctx('1', 'Hyperthermia', frequencyWord='common', agreement=0.5),
        ctx('1', 'Hyperthermia', assertion='other_product', frequencyWord='rare', agreement=0.5),
    ])
    assert summary(tied)['attribution'].to_list() == ['product']
    both = frame([
        ctx('1', 'Hyperthermia', frequencyWord='common', tableLocation='Table 1'),
        ctx('2', 'Hyperthermia', assertion='class_effect', frequencyWord='rare'),
    ])
    row = summary(both).row(0, named=True)
    assert row['pages'] == [1] and row['smpcIds'] == ['P1#1']
    assert row['frequencyCategory'] == 'common' and row['attribution'] == 'product'
    entries = [(e['frequencyCategory'], e['attribution']) for e in row['frequencyByPopulation']]
    assert entries == [('common', 'product'), ('rare', 'class')]


def test_summary_assertion_majority_weighs_a_page_by_maximum_agreement():
    spread = frame([
        ctx('1', 'Hyperthermia', frequencyWord='common', agreement=0.67),
        *(
            ctx('1', 'Hyperthermia', assertion='class_effect', frequencyWord='rare', severity=s, agreement=0.33)
            for s in ('1', '2', '3')
        ),
    ])
    assert summary(spread)['attribution'].to_list() == ['product']
    outvoted = frame([
        ctx('1', 'Hyperthermia', frequencyWord='common', agreement=0.33),
        *(
            ctx('1', 'Hyperthermia', assertion='class_effect', frequencyWord='rare', severity=s, agreement=0.67)
            for s in ('1', '2')
        ),
    ])
    assert summary(outvoted)['attribution'].to_list() == ['class']


def test_summary_losing_page_stays_out_of_the_category():
    contexts = frame([
        ctx('1', 'Hyperthermia', frequencyWord='common', agreement=1.0, page=1),
        ctx('2', 'Hyperthermia', frequencyWord='very common', agreement=0.33, page=2),
        ctx('2', 'Hyperthermia', assertion='class_effect', frequencyWord='rare', agreement=0.67, page=2),
    ])
    row = summary(contexts).row(0, named=True)
    assert row['frequencyCategory'] == 'common' and row['pages'] == [1]
    # page 2's class statement wins its vote; its outvoted observed rate is an entry of its own, apart from page 1's
    entries = [(e['frequencyCategory'], e['attribution']) for e in row['frequencyByPopulation']]
    assert entries == [('common', 'product'), ('rare', 'class'), ('very common', 'product')]

    contexts = frame([
        ctx('1', 'Hyperthermia', frequencyPercent=5.0, agreement=1.0, page=1),
        ctx('2', 'Hyperthermia', frequencyPercent=40.0, agreement=0.33, page=2),
        ctx('2', 'Hyperthermia', assertion='class_effect', frequencyWord='rare', agreement=0.67, page=2),
    ])
    row = summary(contexts).row(0, named=True)
    assert row['frequencyCategory'] == 'common'
    entries = [(e['frequencyCategory'], e['frequencyPercent'], e['attribution']) for e in row['frequencyByPopulation']]
    assert entries == [('common', 5.0, 'product'), ('rare', None, 'class'), ('very common', 40.0, 'product')]


def test_summary_assertion_majority_keys_on_canonical_of_any_assertion():
    contexts = frame([
        ctx('1', 'Pyrexia', frequencyWord='common'),
        ctx('1', 'pyrexia', assertion='class_effect', termCanonical='Fever', agreement=0.33),
    ])
    row = summary(contexts).row(0, named=True)
    assert row['eventKey'] == 'fever' and row['frequencyCategory'] == 'common'


def test_agreement_two_of_three_runs():
    contexts = frame([
        ctx('1', agreement=2 / 3, eventAgreement=2 / 3),
        ctx('2', agreement=1 / 3, eventAgreement=2 / 3),
    ])
    row = summary(contexts).row(0, named=True)
    assert row['agreement'] == pytest.approx(2 / 3) and row['evidenceQuote'] == 'quote 1'


def test_event_agreement_spans_different_contexts():
    contexts, _ = layers([
        row('key-1-3', 1, [event('Nausea', QUOTE_NAUSEA, 'common', '12.7')]),
        row('key-1-3', 2, [event('Nausea', QUOTE_NAUSEA, 'common')]),
        row('key-1-3', 3, []),
    ])
    assert contexts['agreement'].to_list() == pytest.approx([1 / 3, 1 / 3])
    assert contexts['eventAgreement'].to_list() == pytest.approx([2 / 3, 2 / 3])
    assert summary(contexts)['agreement'][0] == pytest.approx(2 / 3)


def test_assertion_and_source_are_part_of_the_merge_key():
    contexts, _ = layers([
        row('key-1-3', 0, [event('Nausea', QUOTE_NAUSEA, 'common', assertion='animal')]),
        row('key-1-3', 1, [event('Nausea', QUOTE_NAUSEA, 'common')]),
        row('key-1-3', 2, [event('Nausea', QUOTE_NAUSEA, 'common')]),
    ])
    assert sorted(contexts['assertion']) == ['animal', 'observed']
    assert summary(contexts)['adverseEvent'].to_list() == ['Nausea']
    contexts, _ = layers([
        row('key-1-3', 1, [event('Nausea', QUOTE_NAUSEA, 'common', source='clinical_trial')]),
        row('key-1-3', 2, [event('Nausea', QUOTE_NAUSEA, 'common', source='postmarketing')]),
    ])
    assert sorted(contexts['source']) == ['clinical_trial', 'postmarketing']


def test_summary_groups_spellings_and_picks_most_common():
    contexts = frame([ctx('1', 'Nausea'), ctx('2', 'nausea '), ctx('3', 'Nausea'), ctx('1', 'Rash')])
    result = summary(contexts).sort('adverseEvent')
    assert result['adverseEvent'].to_list() == ['Nausea', 'Rash']
    assert result['pages'][0].to_list() == [1, 2, 3]


def test_summary_merges_marker_variants_and_agreement_after_merge():
    quote = 'Abdominal pain was reported as common'
    page = f'{quote}. Headache was uncommon.'
    contexts, _ = layers(
        [
            row('key-1-3', 1, [event('Abdominal pain*', quote, 'common')]),
            row('key-1-3', 2, [event('Abdominal pain', quote, 'common')]),
            row('key-1-3', 3, [event('Abdominal pain', quote, 'common')]),
        ],
        [unit(text=page)],
    )
    result = summary(contexts)
    assert result.height == 1
    assert result['adverseEvent'][0] == 'Abdominal pain'
    assert result['agreement'][0] == 1.0


def test_summary_keys_on_term_canonical():
    contexts = frame([ctx('1', 'Pyrexia', termCanonical='Pyrexia'), ctx('2', 'Fever', termCanonical='Pyrexia')])
    assert summary(contexts).height == 1


def test_summary_missing_term_canonical_does_not_split_the_event():
    contexts = frame([
        ctx('1', 'Hepatocellular injury', termCanonical='Hepatotoxicity', eventAgreement=1 / 3),
        ctx('2', 'Hepatocellular injury', eventAgreement=2 / 3),
    ])
    result = summary(contexts)
    assert result.height == 1
    assert result['termCanonical'][0] == 'Hepatotoxicity'


def test_contexts_missing_term_canonical_does_not_split_the_event():
    quote = 'Hepatocellular injury was reported as common'
    contexts, _ = layers(
        [
            row('key-1-3', 1, [event('Hepatocellular injury', quote, 'common', term_canonical='Hepatitis')]),
            row('key-1-3', 2, [event('Hepatocellular injury', quote, 'common')]),
            row('key-1-3', 3, [event('Hepatocellular injury', quote, 'common')]),
        ],
        [unit(text=f'{quote}.')],
    )
    assert contexts.height == 1
    assert contexts['agreement'][0] == 1.0 and contexts['eventAgreement'][0] == 1.0
    assert summary(contexts).height == 1


def test_summary_carries_the_event_key():
    result = summary([ctx('1', 'Pyrexia', termCanonical='Pyrexia'), ctx('2', 'Rash')])
    assert result['eventKey'].n_unique() == result.height == 2


def test_summary_merges_prose_paraphrase():
    contexts = frame([
        ctx('1', 'Pain in extremity', frequencyWord='common', tableLocation='Table 1'),
        ctx('2', 'Extremity pain'),
    ])
    result = summary(contexts)
    assert result.height == 1
    assert result['adverseEvent'][0] == 'Pain in extremity'
    assert result['frequencyCategory'][0] == 'common'


def test_summary_term_canonical_first_stated():
    contexts = frame([ctx('1'), ctx('2', termCanonical='Nausea')])
    assert summary(contexts)['termCanonical'][0] == 'Nausea'


def _shuffled_layers(seed: int):
    page_a = PAGE
    page_b = 'Nausea was reported as common (12.7%). Nausea was reported as uncommon in children. Headache was rare.'
    units = [unit(1, 3, page_a), unit(2, 4, page_b)]
    rows = []
    for run in (1, 2, 3):
        rows.append(row('key-1-3', run, [event('Nausea', QUOTE_NAUSEA, 'common', '12.7'), event('Dizziness', 'x')]))
        rows.append(
            row(
                'key-2-4',
                run,
                [
                    event('Nausea' if run != 2 else 'nausea', 'Nausea was reported as uncommon', 'uncommon'),
                    event('Headache', 'Headache was rare', 'rare', term_canonical='head ache' if run == 3 else None),
                    event('Headache', 'Headache was rare', 'rare', term_canonical='cephalalgia'),
                ],
            )
        )
    u = units_frame(units)
    e = extractions(rows).sample(fraction=1, shuffle=True, seed=seed)
    u = u.sample(fraction=1, shuffle=True, seed=seed)
    contexts = contexts_frame(e, u, MANIFEST)
    return contexts, dropped_frame(e, u, MANIFEST), summary(contexts.sample(fraction=1, shuffle=True, seed=seed))


def test_layers_do_not_depend_on_the_order_of_the_inputs():
    first = _shuffled_layers(1)
    assert first[0].height and first[1].height and first[2].height
    for seed in (2, 3, 4):
        for a, b in zip(first, _shuffled_layers(seed), strict=True):
            assert a.equals(b)


FOOTNOTE_PAGE = (
    'Haemorrhages\nPetechiae, epistaxis\nª Haemorrhages includes contusion, haematoma,\n'
    'haemorrhage intracranial and purpura.'
)
FOOTNOTE_QUOTE = 'haemorrhage intracranial and purpura.'


def footnote(role: str, quote: str | None = None) -> dict:
    return event('Purpura', quote, 'common') | {'role': role, 'parent_event': 'Haemorrhages'}


def test_manifestation_without_quote_grounded_on_page():
    contexts, dropped = layers([row('key-1-3', 1, [footnote('manifestation')])], [unit(text=FOOTNOTE_PAGE)])
    assert dropped.height == 0
    r = contexts.row(0, named=True)
    assert r['evidenceQuote'] == FOOTNOTE_QUOTE and r['quoteFromPage'] is True


def test_reaction_without_quote_stays_dropped():
    contexts, dropped = layers([row('key-1-3', 1, [footnote('reaction')])], [unit(text=FOOTNOTE_PAGE)])
    assert contexts.height == 0 and dropped['dropReason'].to_list() == ['no_quote']


def test_quote_from_page_false_for_model_quotes():
    model = event('Nausea', QUOTE_NAUSEA, 'common')
    contexts, _ = layers([row('key-1-3', 1, [model])])
    assert contexts['quoteFromPage'].to_list() == [False]

    with_quote = footnote('manifestation', FOOTNOTE_QUOTE)
    contexts, _ = layers(
        [row('key-1-3', 1, [with_quote]), row('key-1-3', 2, [footnote('manifestation')])], [unit(text=FOOTNOTE_PAGE)]
    )
    assert contexts.height == 1 and contexts['quoteFromPage'].to_list() == [False]


def _entries(contexts):
    return summary(contexts).row(0, named=True)['frequencyByPopulation']


def test_population_labels_fold():
    entries = _entries([
        ctx('1', frequencyWord='common', treatmentDescription='capecitabine in combination treatment', agreement=0.33),
        ctx('2', frequencyWord='common', treatmentDescription='Capecitabine in combination therapy', agreement=0.67),
    ])
    assert [(e['treatmentDescription'], e['agreement']) for e in entries] == [
        ('Capecitabine in combination therapy', 0.67)
    ]


def test_population_main_entry_folded():
    entries = _entries([
        ctx('1', frequencyWord='very common', frequencyPercent=12.0, agreement=0.33),
        ctx(
            '2',
            frequencyWord='very common',
            frequencyPercent=12.0,
            treatmentDescription='capecitabine monotherapy',
            agreement=0.67,
        ),
    ])
    assert [(e['treatmentDescription'], e['agreement']) for e in entries] == [('capecitabine monotherapy', 0.67)]


def test_population_main_entry_kept_when_values_differ():
    entries = _entries([
        ctx('1', frequencyWord='common', frequencyPercent=5.0, agreement=0.33),
        ctx(
            '2',
            frequencyWord='very common',
            frequencyPercent=12.0,
            treatmentDescription='capecitabine monotherapy',
            agreement=0.67,
        ),
    ])
    assert len(entries) == 2


def test_population_separates_manifestation_among_patients_with_another_reaction():
    quote = 'Pyrexia occurred in 99% among patients with CRS.'
    entries = _entries([
        ctx('1', frequencyPercent=5.0),
        ctx('2', frequencyPercent=99.0, eventRole='manifestation', parentEvent='CRS', evidenceQuote=quote),
    ])
    assert [(e['frequencyPercent'], e['isSubset']) for e in entries] == [(99.0, True), (5.0, False)]


@pytest.mark.parametrize('treatment', ['sildenafil compared to placebo', 'Benlysta plus standard of care'])
def test_population_keeps_active_arm_against_placebo(treatment):
    assert len(_entries([ctx('1', frequencyWord='common', treatmentDescription=treatment)])) == 1


@pytest.mark.parametrize('treatment', ['comparator: chemotherapy alone', 'placebo', 'SOCT'])
def test_population_drops_comparator_arm_by_prefix(treatment):
    contexts = [
        ctx('1', frequencyWord='common', treatmentDescription=treatment),
        ctx('1', treatmentDescription='Monotherapy', evidenceQuote='other quote'),
    ]
    assert _entries(contexts) == []


@pytest.mark.parametrize(
    'population',
    [
        'newly diagnosed multiple myeloma patients who had undergone ASCT',
        'Sprycel-treated patients who had normal baseline levels',
    ],
)
def test_population_keeps_patients_who_had_undergone_something(population):
    assert len(_entries([ctx('1', frequencyWord='common', patientPopulation=population)])) == 1


@pytest.mark.parametrize('severity', ['mostly mild or moderate', 'any severity', 'Overall', 'generally mild'])
def test_population_keeps_overall_severity_wording(severity):
    assert len(_entries([ctx('1', frequencyPercent=12.0, severity=severity)])) == 1


def test_population_agreement_raised_by_folded_unlabelled_entry():
    entries = _entries([
        ctx('1', frequencyWord='very common', frequencyPercent=12.0, agreement=1.0),
        ctx(
            '2',
            frequencyWord='very common',
            frequencyPercent=12.0,
            treatmentDescription='capecitabine monotherapy',
            agreement=0.33,
        ),
    ])
    assert [(e['treatmentDescription'], e['agreement']) for e in entries] == [('capecitabine monotherapy', 1.0)]


def test_contexts_prefer_a_model_quote_to_a_page_quote():
    model = footnote('manifestation', 'Haemorrhages includes purpura (model quote).')
    page = (
        'Haemorrhages\nPetechiae\nª Haemorrhages includes contusion, haematoma,\n'
        'haemorrhage intracranial and purpura. Haemorrhages includes purpura (model quote).'
    )
    contexts, _ = layers(
        [row('key-1-3', 1, [footnote('manifestation')]), row('key-1-3', 2, [model])], [unit(text=page)]
    )
    assert contexts.height == 1
    assert contexts['evidenceQuote'].to_list() == ['Haemorrhages includes purpura (model quote).']
    assert contexts['quoteFromPage'].to_list() == [False]


def test_summary_quote_prefers_a_model_quote_at_equal_agreement():
    row = summary(
        frame([
            ctx('1', frequencyWord='common', evidenceQuote='a page quote', quoteFromPage=True),
            ctx('1', frequencyWord='common', evidenceQuote='z model quote', quoteFromPage=False),
        ])
    ).row(0, named=True)
    assert row['evidenceQuote'] == 'z model quote'


KEYTRUDA_PAGE = (
    'In patients with NSCLC, pneumonitis occurred in 230 (6.1%), including Grade 2, 3, 4 or 5 cases in\n'
    '103 (2.7%), 63 (1.7%), 17 (0.4%) and 10 (0.3%), respectively. In patients\n'
    'with cHL, the incidence of pneumonitis (all Grades) ranged from 5.2% to 10.8% for cHL patients in\n'
    'KEYNOTE-087 (n=210) and KEYNOTE-204 (n=148), respectively.'
)
CHL_QUOTE = 'ranged from 5.2% to 10.8% for cHL patients in KEYNOTE-087 (n=210) and KEYNOTE-204 (n=148)'
CHL_SENTENCE = (
    'In patients with cHL, the incidence of pneumonitis (all Grades) ranged from 5.2% to 10.8% for cHL patients in '
    'KEYNOTE-087 (n=210) and KEYNOTE-204 (n=148), respectively.'
)
CHL_MODEL_QUOTE = 'the incidence of pneumonitis (all Grades) ranged from 5.2% to 10.8%'


def test_event_not_in_quote_widened_is_kept():
    contexts, dropped = layers([row('key-1-3', 1, [event('Pneumonitis', CHL_QUOTE)])], [unit(text=KEYTRUDA_PAGE)])
    assert dropped.height == 0
    r = contexts.row(0, named=True)
    assert contexts.height == 1 and r['evidenceQuote'] == CHL_SENTENCE
    assert r['quoteWidened'] is True and r['quoteFromPage'] is False


def test_widened_context_merge_prefers_model_quote():
    runs = [
        row('key-1-3', 1, [event('Pneumonitis', CHL_MODEL_QUOTE)]),
        row('key-1-3', 2, [event('Pneumonitis', CHL_QUOTE)]),
        row('key-1-3', 3, [event('Pneumonitis', CHL_QUOTE)]),
    ]
    contexts, dropped = layers(runs, [unit(text=KEYTRUDA_PAGE)])
    assert dropped.height == 0 and contexts.height == 1
    assert contexts['evidenceQuote'].to_list() == [CHL_MODEL_QUOTE]
    assert contexts['quoteWidened'].to_list() == [False]


def test_summary_quote_widened_only_when_every_context_is():
    mixed = summary(
        frame([
            ctx('1', frequencyWord='common', quoteWidened=True),
            ctx('2', frequencyWord='common', quoteWidened=False),
        ])
    )
    assert mixed['quoteWidened'].to_list() == [False]
    widened = summary(frame([ctx('1', frequencyWord='common', quoteWidened=True), ctx('2', quoteWidened=True)]))
    assert widened['quoteWidened'].to_list() == [True]


def test_summary_of_contexts_without_quote_widened():
    assert summary(frame([ctx('1', frequencyWord='common')]))['quoteWidened'].to_list() == [False]


PARENT = 'Hypersensitivity or allergic reactions'


def _afstyla(parent_observed: float, parent_class: float) -> list[dict]:
    child = {'eventRole': 'manifestation', 'parentEvent': PARENT, 'agreement': 0.33, 'eventAgreement': 0.33}
    return [
        ctx('7', PARENT, agreement=parent_observed, eventAgreement=parent_observed, page=7),
        ctx('7', PARENT, assertion='class_effect', agreement=parent_class, page=7),
        ctx('7', 'Angioedema', **child),
        ctx('7', 'Angioedema', assertion='class_effect', agreement=0.33, page=7),
        ctx('7', 'Wheezing', **child),
        ctx('7', 'wheezing', assertion='class_effect', agreement=0.33, page=7),
    ]


def _attributions(rows) -> dict:
    return dict(zip(rows['adverseEvent'], rows['attribution'], strict=True))


def test_manifestation_takes_class_effect_parent_attribution():
    rows = summary(_afstyla(0.33, 0.67))
    assert _attributions(rows) == {'Angioedema': 'class', PARENT: 'class', 'Wheezing': 'class'}
    assert rows['frequencyCategory'].to_list() == [None, None, None]


def test_manifestation_kept_with_observed_parent():
    rows = summary(_afstyla(0.67, 0.33))
    by_event = {r['adverseEvent']: r for r in rows.iter_rows(named=True)}
    assert by_event['Angioedema']['eventRole'] == 'manifestation'
    assert by_event['Angioedema']['parentEvent'] == PARENT
    assert {e: r['attribution'] for e, r in by_event.items()} == dict.fromkeys(
        ['Angioedema', PARENT, 'Wheezing'], 'product'
    )


def test_manifestation_class_with_class_parent_whose_canonical_term_is_observed():
    # Afstyla: the parent's canonical term merges it with an observed Hypersensitivity on the same page
    hypersensitivity = {'termCanonical': 'Hypersensitivity'}
    rows = _afstyla(0.33, 0.67)
    rows[0] |= hypersensitivity
    rows[1] |= hypersensitivity
    rows.append(ctx('7', 'Hypersensitivity', termCanonical='Hypersensitivity'))
    by_event = _attributions(summary(rows))
    assert (by_event['Angioedema'], by_event['Wheezing']) == ('class', 'class')


def test_manifestation_class_with_parent_only_a_class_effect():
    rows = summary(_afstyla(0.33, 0.67)[1:])
    assert set(_attributions(rows).values()) == {'class'}


def test_manifestation_without_parent_on_page_kept():
    # the parent is named only on the previous page
    child = {'eventRole': 'manifestation', 'parentEvent': PARENT, 'agreement': 0.33, 'eventAgreement': 0.33}
    rows = summary(
        frame([
            ctx('6', PARENT, assertion='class_effect', agreement=0.67, page=6),
            ctx('7', 'Angioedema', **child),
            ctx('7', 'Angioedema', assertion='class_effect', agreement=0.33),
        ])
    )
    assert _attributions(rows) == {'Angioedema': 'product', PARENT: 'class'}


MODEL = {'intercept': -1.0, 'agreement': 2.0, 'tableContext': 0.5, 'quoteFromPage': 0.25, 'n_pages': 0.1}


def test_confidence_null_without_a_model():
    assert summary([ctx('1')])['confidence'].is_null().all()


def test_confidence_in_unit_interval():
    rows = summary(
        frame([
            ctx('1', 'Nausea', tableLocation='Table 2'),
            ctx('2', 'Nausea', agreement=0.33, eventAgreement=0.33),
            ctx('1', 'Tremor', eventRole='manifestation', parentEvent='Parkinsonism', eventAgreement=0.33),
        ]),
        confidence_model={**MODEL, 'intercept': -50.0, 'n_pages': 50.0},
    )
    assert rows['confidence'].is_not_null().all()
    assert rows['confidence'].is_between(0.0, 1.0).all()


def test_higher_agreement_raises_confidence():
    rows = summary(
        frame([ctx('1', 'Nausea'), ctx('1', 'Headache', agreement=0.33, eventAgreement=0.33)]),
        confidence_model=MODEL,
    )
    by_event = dict(rows.select('adverseEvent', 'confidence').iter_rows())
    assert by_event['Nausea'] > by_event['Headache']


def test_confidence_counts_the_folded_contexts():
    """A page quote of "Aminotransferase increased", folded into the ALT row, counts for that row."""
    model = {'intercept': 0.0, 'quoteFromPage': 1.0}
    rows = summary(
        [ctx('1', 'ALT increased', quoteFromPage=False), ctx('2', 'Aminotransferase increased', quoteFromPage=True)],
        confidence_model=model,
    )
    assert rows['adverseEvent'].to_list() == ['ALT increased']
    assert rows['confidence'][0] == pytest.approx(1 / (1 + math.exp(-1.0)))


TALZENNA_POOLED = 'patients receiving talazoparib in these clinical studies'
TALZENNA_ENZALUTAMIDE = 'patients receiving talazoparib in combination with enzalutamide'


def _talzenna(contexts: list[dict], **kw) -> dict:
    return summary(contexts, inn='talazoparib', read=regimens(alone=True, partners=[]), **kw).row(0, named=True)


def test_pooled_only_event_on_a_drug_alone_label_takes_the_pooled_band():
    row = _talzenna([
        ctx('6', 'anaemia', frequencyPercent=55.6, treatmentDescription=TALZENNA_POOLED),
        ctx('6', 'anaemia', frequencyPercent=39.2, severity='Grade ≥ 3', treatmentDescription=TALZENNA_POOLED),
    ])
    assert (row['attribution'], row['frequencyCategory'], row['frequencyCategoryRegimen']) == (
        'product',
        'very common',
        'pooled',
    )
    assert row['frequencyCategorySource'] == 'derived'


def test_pooled_fallback_names_the_typed_partners():
    # Capecitabine Medac; the rules leave the wording to the typing pass
    medac = 'capecitabine monotherapy and capecitabine plus docetaxel combination therapy'
    row = summary(
        [ctx('17', 'Pyrexia', frequencyWord='very common', treatmentDescription=medac)],
        inn='capecitabine',
        read=regimens(alone=True, partners=[]),
        types={medac: ('pooled', ['docetaxel'])},
    ).row(0, named=True)
    assert (row['attribution'], row['frequencyCategory'], row['frequencyCategoryRegimen']) == (
        'product',
        'very common',
        'with docetaxel',
    )


def test_pooled_fallback_never_takes_a_combination_band():
    row = _talzenna([
        ctx('6', 'anaemia', frequencyWord='common', treatmentDescription=TALZENNA_POOLED),
        ctx('6', 'anaemia', frequencyWord='very common', treatmentDescription=TALZENNA_ENZALUTAMIDE, agreement=0.33),
    ])
    # R4 (S3): a drug-alone label's product row never takes a combination band; its own pooled one fills it
    assert (row['attribution'], row['frequencyCategory'], row['frequencyCategoryRegimen']) == (
        'product',
        'common',
        'pooled',
    )


def test_pooled_band_unused_when_the_event_has_an_alone_context():
    row = _talzenna([
        ctx('6', 'anaemia', frequencyPercent=55.6, treatmentDescription=TALZENNA_POOLED),
        ctx('7', 'anaemia', treatmentDescription='monotherapy'),
    ])
    assert (row['attribution'], row['frequencyCategory'], row['frequencyCategoryRegimen']) == ('product', None, None)


CAPECITABINE_TABLE_5 = 'Table 5, Common (All grades), Blood and lymphatic system disorders'
CAPECITABINE_TABLE_6 = 'Table 6, Blood and lymphatic system disorders, Very Common All grades'
CAPECITABINE_COMBINATION = 'capecitabine in combination treatment'


def _capecitabine(page: int, event_name: str = 'Anaemia', **kw) -> dict:
    return ctx('1', event_name, smpcId='P1#1', page=page, **kw)


def _capecitabine_row(contexts: list[dict], event_name: str = 'Anaemia') -> dict:
    rows = summary(
        contexts,
        inn='capecitabine',
        read=regimens(alone=True, partners=[]),
        types={CAPECITABINE_COMBINATION: ('combination', [])},
    )
    return rows.filter(pl.col('adverseEvent') == event_name).row(0, named=True)


def _headline(row: dict) -> tuple:
    return row['attribution'], row['frequencyCategory'], row['frequencyCategoryRegimen']


def test_unstated_monotherapy_table_votes_beside_a_combination_table():
    # Capecitabine Accord: Table 5 (pages 13-15) states the drug alone without treatment text, Table 6 the combination
    row = _capecitabine_row([
        _capecitabine(13, frequencyWord='common', tableLocation=CAPECITABINE_TABLE_5),
        _capecitabine(
            16,
            frequencyWord='very common',
            tableLocation=CAPECITABINE_TABLE_6,
            treatmentDescription=CAPECITABINE_COMBINATION,
            agreement=0.67,
        ),
    ])
    assert _headline(row) == ('product', 'common', None)


def test_unstated_page_votes_beside_a_combination_page():
    row = _capecitabine_row([
        _capecitabine(13, frequencyWord='common'),
        _capecitabine(16, frequencyWord='very common', treatmentDescription=CAPECITABINE_COMBINATION, agreement=0.67),
    ])
    assert _headline(row) == ('product', 'common', None)


def test_unstated_context_in_a_combination_table_does_not_vote():
    # Table 6 is the combination's: an event it states without treatment text is not the drug alone's
    row = _capecitabine_row(
        [
            _capecitabine(
                16,
                frequencyWord='very common',
                tableLocation=CAPECITABINE_TABLE_6,
                treatmentDescription=CAPECITABINE_COMBINATION,
            ),
            _capecitabine(16, 'Constipation', frequencyWord='very common', tableLocation='Table 6, Gastrointestinal'),
        ],
        'Constipation',
    )
    assert _headline(row) == ('product', None, None)


def _two_column_table(combination_event: str) -> list[dict]:
    table = 'Table 2, Blood and lymphatic system disorders'
    return [
        _capecitabine(13, 'Neutropenia', frequencyWord='common', tableLocation=table),
        _capecitabine(
            13,
            combination_event,
            frequencyWord='very common',
            tableLocation=table,
            treatmentDescription=CAPECITABINE_COMBINATION,
            agreement=0.33,
        ),
        _capecitabine(13, frequencyWord='common', tableLocation=table, treatmentDescription='capecitabine monotherapy'),
    ]


def test_unstated_context_votes_in_a_table_with_alone_and_combination_columns():
    row = _capecitabine_row(_two_column_table('Anaemia'), 'Neutropenia')
    assert _headline(row) == ('product', 'common', None)


def test_unstated_context_beside_its_event_s_combination_column_does_not_vote():
    # the same event in a regimen-typed column of the table: the unstated cell is that column read without its treatment
    # (as agreed as the column, so it is shadowed)
    unstated, *columns = _two_column_table('Neutropenia')
    row = _capecitabine_row([unstated | {'agreement': 0.33}, *columns], 'Neutropenia')
    assert _headline(row) == ('combination', 'very common', CAPECITABINE_COMBINATION)


def test_bandless_unstated_context_beside_only_combination_bands_leaves_the_row_combination():
    # R4 (S2 case 2): every banded context of the row is the combination's, so the context stating nothing does not
    # make it the product's (it used to, taking the combination band as the product's headline)
    row = _capecitabine_row([
        _capecitabine(13, tableLocation=CAPECITABINE_TABLE_5),
        _capecitabine(
            16,
            frequencyWord='very common',
            tableLocation=CAPECITABINE_TABLE_6,
            treatmentDescription=CAPECITABINE_COMBINATION,
            agreement=0.67,
        ),
    ])
    assert _headline(row) == ('combination', 'very common', CAPECITABINE_COMBINATION)


CAPECITABINE_TABLE_6_GI = 'Table 6, Gastrointestinal disorders, Very Common All grades'


@pytest.mark.parametrize(
    ('location', 'smpc', 'votes'),
    [
        # the same table, whatever its case and spacing, across pages
        ('TABLE  6, Gastrointestinal disorders, Very Common', 'P1#1', False),
        # a lettered table is another table
        ('Table 6a, Gastrointestinal disorders, Very Common', 'P1#1', True),
        # the same table number on another SmPC is another table
        (CAPECITABINE_TABLE_6_GI, 'P1#2', True),
    ],
)
def test_block_is_the_named_table_on_its_smpc(location, smpc, votes):
    row = _capecitabine_row(
        [
            _capecitabine(
                16,
                frequencyWord='very common',
                tableLocation=CAPECITABINE_TABLE_6,
                treatmentDescription=CAPECITABINE_COMBINATION,
            ),
            ctx('1', 'Constipation', smpcId=smpc, page=17, frequencyWord='very common', tableLocation=location),
        ],
        'Constipation',
    )
    assert row['frequencyCategory'] == ('very common' if votes else None)


@pytest.mark.parametrize(
    'combination_location',
    [
        CAPECITABINE_TABLE_6,
        # a page holding a combination is no table: only a table key makes one (F8)
        'Blood and lymphatic system disorders, Very Common All grades',
    ],
)
def test_table_named_mid_string_is_no_table(combination_location):
    row = _capecitabine_row(
        [
            _capecitabine(
                16,
                frequencyWord='very common',
                tableLocation=combination_location,
                treatmentDescription=CAPECITABINE_COMBINATION,
            ),
            _capecitabine(
                16,
                'Constipation',
                frequencyWord='very common',
                tableLocation='Adverse reactions, Table 6, Gastrointestinal disorders',
            ),
        ],
        'Constipation',
    )
    assert row['frequencyCategory'] == 'very common'


def test_rybelsus_p9_unnamed_table_votes_beside_prose_combination():
    # Rybelsus p9: a table without a number is in no table block; the prose combination under it does not stop it
    row = summary(
        [
            ctx(
                '9',
                'Flatulence',
                frequencyWord='common',
                tableLocation='Gastrointestinal disorders row; Common column',
                evidenceQuote='Flatulence',
            ),
            ctx(
                '9',
                'Hypoglycaemia',
                frequencyPercent=0.1,
                severity='severe',
                treatmentDescription='with sulfonylurea',
                evidenceQuote='Severe hypoglycaemia was primarily observed when semaglutide was used with a',
            ),
        ],
        inn='semaglutide',
        read=regimens(alone=True, partners=[]),
        types={'with sulfonylurea': ('combination', ['sulfonylurea'])},
    )
    flatulence = rows_by_event(row)['Flatulence']
    assert _headline(flatulence) == ('product', 'common', None)


KALYDECO_TABLE_4 = 'Table 4, Nervous system disorders'
KALYDECO_COMBINATION = 'ivacaftor in combination with ivacaftor/tezacaftor/elexacaftor'


def _kalydeco(contexts: list[dict]) -> dict:
    """Kalydeco p13-14: Table 4 holds rows marked as seen with the combination (Flatulence on p14)."""
    marked = ctx(
        '14',
        'Flatulence',
        smpcId='P1#1',
        frequencyWord='common',
        treatmentDescription=KALYDECO_COMBINATION,
        tableLocation='Table 4, Gastrointestinal disorders',
        evidenceQuote='Flatulence common',
    )
    return rows_by_event(
        summary(
            [marked, *contexts],
            inn='ivacaftor',
            read=regimens(alone=True, partners=[]),
            types={
                KALYDECO_COMBINATION: ('combination', ['ivacaftor', 'tezacaftor', 'elexacaftor']),
                'ivacaftor monotherapy': ('alone', []),
            },
        )
    )


def _kalydeco_dizziness() -> list[dict]:
    return [
        ctx(
            '13',
            'Dizziness',
            smpcId='P1#1',
            frequencyPercent=9.2,
            treatmentDescription='ivacaftor monotherapy',
            evidenceQuote='dizziness (9.2%)',
        ),
        ctx(
            '13',
            'Dizziness',
            smpcId='P1#1',
            frequencyWord='very common',
            tableLocation=KALYDECO_TABLE_4,
            evidenceQuote='Dizziness very common',
        ),
    ]


def test_kalydeco_dizziness_without_caption_follows_its_combination_table():
    # a v7 record: Table 4's typed rows are all the combination's, so its unstated band does not vote (safety net)
    row = _kalydeco(_kalydeco_dizziness())['Dizziness']
    assert _headline(row) == ('product', 'common', None)
    assert row['frequencyCategorySource'] == 'derived'
    assert row['evidenceQuote'] == 'dizziness (9.2%)'


def test_kalydeco_dizziness_beside_its_combination_row_derives_its_band():
    combination = ctx(
        '14',
        'Dizziness',
        smpcId='P1#1',
        frequencyWord='common',
        treatmentDescription=KALYDECO_COMBINATION,
        tableLocation=KALYDECO_TABLE_4,
        evidenceQuote='Dizziness common',
    )
    row = _kalydeco([*_kalydeco_dizziness(), combination])['Dizziness']
    assert _headline(row) == ('product', 'common', None)
    assert row['frequencyCategorySource'] == 'derived'


KALYDECO_CAPTION = (
    'Table 4 reflects the adverse reactions observed with ivacaftor monotherapy in clinical trials (placebo-'
    'controlled and uncontrolled studies)'
)
KALYDECO_DAGGER = (
    'Adverse reaction and frequency reported from clinical studies with ivacaftor in combination with '
    'ivacaftor/tezacaftor/elexacaftor.'
)
KALYDECO_V8_TYPES = {
    KALYDECO_CAPTION: ('alone', []),
    KALYDECO_DAGGER: ('combination', ['ivacaftor', 'tezacaftor', 'elexacaftor']),
    'ivacaftor monotherapy': ('alone', []),
}


def _kalydeco_cell(page: str, name: str, word: str, *, dagger: bool = False, **kw) -> dict:
    """A v8 Table 4 cell: numbered, captioned for ivacaftor alone; a dagger marks the combination's rows."""
    notes = [{'marker': '†', 'text': KALYDECO_DAGGER, 'page': 14}] if dagger else []
    return ctx(
        page,
        name,
        smpcId='P1#1',
        frequencyWord=word,
        tableNumber='Table 4',
        captionText=KALYDECO_CAPTION,
        rowFootnotes=notes,
        footnoteText=KALYDECO_DAGGER if dagger else None,
        evidenceQuote=f'{name}{"†" if dagger else ""} {word}',
        **kw,
    )


def _kalydeco_v8(contexts: list[dict]) -> dict:
    flatulence = _kalydeco_cell('14', 'Flatulence', 'common', dagger=True)
    rows = summary(
        [flatulence, *contexts], inn='ivacaftor', read=regimens(alone=True, partners=[]), types=KALYDECO_V8_TYPES
    )
    return rows_by_event(rows)


def test_kalydeco_ear_pain_gets_headline():
    # plan B's "monotherapy row without primary stays null", turned around: Table 4's caption types it alone
    row = _kalydeco_v8([_kalydeco_cell('14', 'Ear pain', 'common')])['Ear pain']
    assert _headline(row) == ('product', 'common', None)
    assert row['frequencyCategorySource'] == 'stated'


def test_stated_table_band_wins_over_prose_band():
    # Kalydeco dizziness: very common in Table 4 for ivacaftor alone, 9.2% (common) in the prose
    prose = ctx(
        '13',
        'Dizziness',
        smpcId='P1#1',
        frequencyPercent=9.2,
        treatmentDescription='ivacaftor monotherapy',
        evidenceQuote='dizziness (9.2%)',
    )
    row = _kalydeco_v8([prose, _kalydeco_cell('13', 'Dizziness', 'very common')])['Dizziness']
    assert _headline(row) == ('product', 'very common', None)
    assert row['frequencyCategorySource'] == 'stated'
    assert row['evidenceQuote'] == 'Dizziness very common'


KALYDECO_COMBINATION_SCOPE = 'with elexacaftor and ivacaftor and tezacaftor'


def test_kalydeco_dagger_row_does_not_vote():
    row = _kalydeco_v8([])['Flatulence']
    assert _headline(row) == ('combination', 'common', KALYDECO_COMBINATION_SCOPE)


ISENTRESS_DARUNAVIR = 'regimens containing raltegravir and darunavir'


def test_unstated_in_unnamed_page_with_combination_votes():
    # Isentress p13: rash with darunavir and osteonecrosis in prose; no table number, so no table block
    contexts = [
        ctx(
            '13',
            'Rash',
            treatmentDescription=ISENTRESS_DARUNAVIR,
            agreement=0.67,
            evidenceQuote='rash, irrespective of causality, was more commonly observed with regimens containing '
            'raltegravir and darunavir',
        ),
        ctx(
            '13',
            'Osteonecrosis',
            frequencyWord='not known',
            evidenceQuote='Cases of osteonecrosis have been reported',
        ),
    ]
    rows = summary(
        contexts,
        inn='raltegravir',
        read=regimens(alone=True, partners=[]),
        types={ISENTRESS_DARUNAVIR: ('combination', ['darunavir'])},
    )
    assert _headline(rows_by_event(rows)['Osteonecrosis']) == ('product', 'not known', None)


REVLIMID_COMBINATION = (
    'Lenalidomide in combination with bortezomib and dexamethasone, dexamethasone, or melphalan and prednisone'
)


def _revlimid_cell(name: str, word: str, location: str, **kw) -> dict:
    return ctx('29', name, frequencyWord=word, tableNumber='Table 2', tableLocation=location, **kw)


def _revlimid(contexts: list[dict], name: str) -> dict:
    rows = summary(
        contexts,
        inn='lenalidomide',
        read=regimens(alone=True, partners=[]),
        types={'lenalidomide maintenance therapy': ('alone', [])},
    )
    return rows_by_event(rows)[name]


REVLIMID_TABLE_2 = [
    _revlimid_cell(
        'Pneumonia',
        'very common',
        'Infections and Infestations, All ADRs/Frequency',
        treatmentDescription=REVLIMID_COMBINATION,
    ),
    _revlimid_cell(
        'Sepsis', 'common', 'Infections and Infestations, All ADRs/Frequency', treatmentDescription=REVLIMID_COMBINATION
    ),
    _revlimid_cell('Pharyngitis', 'very common', 'Infections and Infestations, All ADRs/Frequency'),
]


def test_unstated_in_all_combination_table_does_not_vote():
    # Revlimid Table 2 states the combinations: its unstated pharyngitis follows the table
    assert _headline(_revlimid(REVLIMID_TABLE_2, 'Pharyngitis')) == ('product', None, None)


def test_placebo_column_does_not_let_unstated_vote_in_a_combination_table():
    # a comparator arm is not a regimen of the drug: the table stays all combination
    placebo = _revlimid_cell(
        'Pneumonia', 'common', 'Infections and Infestations, All ADRs/Frequency', treatmentDescription='placebo'
    )
    assert _headline(_revlimid([*REVLIMID_TABLE_2, placebo], 'Pharyngitis')) == ('product', None, None)


def test_unstated_in_mixed_table_votes():
    # Revlimid Table 1 states lenalidomide maintenance therapy beside the table's combination rows
    alone = _revlimid_cell(
        'Bronchitis',
        'very common',
        'Infections and Infestations, All ADRs/Frequency',
        treatmentDescription='lenalidomide maintenance therapy',
    )
    assert _headline(_revlimid([*REVLIMID_TABLE_2, alone], 'Pharyngitis')) == ('product', 'very common', None)


AKYNZEO = 'netupitant;palonosetron'


@pytest.mark.parametrize(
    ('inn', 'other'),
    [
        # a combination column, better agreed than the drug-alone one
        ('ivacaftor', {'treatmentDescription': KALYDECO_COMBINATION}),
        # one of the product's substances alone (Akynzeo): a component, on the unstated cell's page
        (AKYNZEO, {'treatmentDescription': 'palonosetron alone'}),
    ],
)
def test_combination_and_component_never_vote(inn, other):
    contexts = [
        ctx('13', 'Headache', frequencyWord='common', agreement=0.67),
        ctx('14', 'Headache', frequencyWord='very common', **other),
    ]
    rows = summary(
        contexts,
        inn=inn,
        read=regimens(alone=True, partners=[]),
        types={KALYDECO_COMBINATION: ('combination', ['ivacaftor', 'tezacaftor', 'elexacaftor'])},
    )
    row = rows_by_event(rows)['Headache']
    assert (row['attribution'], row['frequencyCategory']) == ('product', 'common')


def test_no_drug_alone_rule_unchanged():
    # Ibrance: no drug-alone data; a table of the main regimen's rows lets its unstated rows vote
    read = regimens(alone=False, studied_with='with letrozole or fulvestrant', partners=['fulvestrant', 'letrozole'])
    contexts = [
        ctx(
            '11',
            'Neutropenia',
            frequencyWord='very common',
            tableNumber='Table 4',
            treatmentDescription='IBRANCE plus letrozole or fulvestrant',
        ),
        ctx('11', 'Anaemia', frequencyWord='very common', tableNumber='Table 4'),
    ]
    rows = rows_by_event(summary(contexts, inn='palbociclib', read=read))
    assert _headline(rows['Anaemia']) == ('product', 'very common', None)
    assert _headline(rows['Neutropenia']) == ('product', 'very common', None)


CABOMETYX_TABLE_3 = 'Adverse reactions with cabozantinib in combination with nivolumab'


def test_continuation_page_joins_its_table_block():
    # Cabometyx Table 3 (caption p13) ends on p15, whose cells carry the table number but no caption
    contexts = [
        ctx(
            '13',
            'Diarrhoea',
            smpcId='P1#1',
            frequencyWord='very common',
            tableNumber='Table 3',
            captionText=CABOMETYX_TABLE_3,
            tableLocation='Gastrointestinal disorders, Very common',
        ),
        ctx(
            '15',
            'Leucopenia',
            smpcId='P1#1',
            frequencyWord='very common',
            tableNumber='Table 3',
            tableLocation='Investigations, Very common',
        ),
    ]
    rows = summary(
        contexts,
        inn='cabozantinib',
        read=regimens(alone=True, partners=[]),
        types={CABOMETYX_TABLE_3: ('combination', ['nivolumab'])},
    )
    assert _headline(rows_by_event(rows)['Leucopenia']) == ('product', None, None)


LIBTAYO_MONOTHERAPY = 'Cemiplimab Monotherapy'
LIBTAYO_COMBINATION = 'Cemiplimab in Combination with Chemotherapy'


def test_libtayo_column_group_is_combination():
    """Libtayo p14 Table 2: the group header carried to each cell types the combination group's cells combination."""
    quote = 'Arthritis Uncommon 0.9 0.2 Common 1.0 0'
    cells = [
        ('Uncommon', 0.9, LIBTAYO_MONOTHERAPY),
        ('Uncommon', 0.2, LIBTAYO_MONOTHERAPY),
        ('Common', 1.0, LIBTAYO_COMBINATION),
        ('Common', 0.0, LIBTAYO_COMBINATION),
    ]
    contexts = [
        ctx(
            '14',
            'Arthritis',
            frequencyWord=word,
            frequencyPercent=percent,
            tableNumber='Table 2',
            columnText=header,
            agreement=0.67,
            evidenceQuote=quote,
        )
        for word, percent, header in cells
    ]
    rows = summary(
        contexts,
        inn='cemiplimab',
        read=regimens(alone=True, partners=[]),
        types={LIBTAYO_COMBINATION: ('combination', ['chemotherapy'])},
    )
    row = rows_by_event(rows)['Arthritis']
    assert _headline(row) == ('product', 'uncommon', None)


def test_combination_not_observed_does_not_make_table_all_combination():
    """Libtayo: a combination context stating "was not observed" has no rate, so it types nothing."""
    contexts = [
        ctx('14', 'Arthritis', frequencyWord='common', tableNumber='Table 2', agreement=0.67),
        ctx(
            '14',
            'Pancreatitis',
            assertion='not observed',
            tableNumber='Table 2',
            columnText=LIBTAYO_COMBINATION,
            evidenceQuote='Pancreatitis was not observed in the combination group',
        ),
    ]
    rows = summary(
        contexts,
        inn='cemiplimab',
        read=regimens(alone=True, partners=[]),
        types={LIBTAYO_COMBINATION: ('combination', ['chemotherapy'])},
    )
    assert _headline(rows_by_event(rows)['Arthritis']) == ('product', 'common', None)


IBRANCE_TABLE_4 = 'Table 4, Investigations, Very common'


def _ibrance_alt(grade_4_percent: float) -> list[tuple]:
    rows = summary(
        [
            ctx(
                '11',
                'ALT increased',
                frequencyWord='very common',
                frequencyPercent=10.6,
                severity='all grades',
                tableLocation=IBRANCE_TABLE_4,
            ),
            ctx(
                '11',
                'ALT increased',
                frequencyWord='very common',
                frequencyPercent=grade_4_percent,
                severity='grade 4',
                tableLocation=IBRANCE_TABLE_4,
                agreement=0.67,
            ),
        ],
        inn='palbociclib',
    )
    row = rows.row(0, named=True)
    assert row['frequencyCategory'] == 'very common'
    return [(e['severityScope'], e['frequencyCategory'], e['frequencyPercent']) for e in row['frequencyByPopulation']]


def test_ibrance_grade4_entry_band_from_own_percent():
    # Ibrance Table 4: "ALT increased 92 (10.6) 18 (2.1) 1 (0.1)" under the very common heading
    assert _ibrance_alt(0.1) == [('all', 'very common', 10.6), ('grade 4', 'uncommon', 0.1)]
    # a stated 0% gives no band, and the entry keeps its rate
    assert _ibrance_alt(0.0) == [('all', 'very common', 10.6), ('grade 4', None, 0.0)]


def test_scoped_entry_without_percent_is_dropped():
    row = summary([
        ctx('11', 'ALT increased', frequencyWord='very common', frequencyPercent=10.6),
        ctx('11', 'ALT increased', frequencyWord='very common', severity='grade 4', agreement=0.67),
    ]).row(0, named=True)
    assert [e['severityScope'] for e in row['frequencyByPopulation']] == ['all']


AFSTYLA_QUOTE = 'may in some cases progress to severe anaphylaxis (including shock)'


def test_afstyla_anaphylaxis_is_class():
    row = summary([
        ctx('7', 'Anaphylaxis', agreement=0.33, evidenceQuote=AFSTYLA_QUOTE),
        ctx(
            '7',
            'anaphylaxis',
            assertion='class_effect',
            frequencyWord='rare',
            agreement=0.33,
            evidenceQuote=AFSTYLA_QUOTE,
        ),
    ]).row(0, named=True)
    assert [e['attribution'] for e in row['frequencyByPopulation']] == ['class']
    assert _headline(row) == ('class', None, None)
    assert row['frequencyCategorySource'] is None


def test_afstyla_severe_anaphylaxis_is_class():
    # the stored Afstyla p7 contexts: every one severe, so the class "rare" rate gives no entry of its own
    row = summary([
        ctx('7', 'Anaphylaxis', severity='severe', agreement=0.33, evidenceQuote=AFSTYLA_QUOTE),
        ctx(
            '7',
            'anaphylaxis',
            assertion='class_effect',
            frequencyWord='rare',
            severity='severe',
            agreement=0.33,
            evidenceQuote=AFSTYLA_QUOTE,
        ),
        ctx(
            '7', 'anaphylaxis', assertion='class_effect', severity='severe', agreement=0.33, evidenceQuote=AFSTYLA_QUOTE
        ),
    ]).row(0, named=True)
    assert row['frequencyByPopulation'] == []
    assert _headline(row) == ('class', None, None)
    assert row['frequencyCategorySource'] is None


def test_row_with_an_own_rate_stays_product():
    # an own severe rate keeps the row the product's, though only the class rate states a band
    row = summary([
        ctx('7', 'Anaphylaxis', severity='severe', frequencyPercent=0.5, agreement=0.33, evidenceQuote=AFSTYLA_QUOTE),
        ctx('7', 'anaphylaxis', assertion='class_effect', frequencyWord='rare', agreement=0.33),
    ]).row(0, named=True)
    assert row['attribution'] == 'product'


def test_row_without_entries_keeps_its_attribution():
    row = summary([ctx('7', 'Anaphylaxis', evidenceQuote=AFSTYLA_QUOTE)]).row(0, named=True)
    assert row['frequencyByPopulation'] == []
    assert row['attribution'] == 'product'


def rows_by_event(rows: pl.DataFrame) -> dict[str, dict]:
    return {r['adverseEvent']: r for r in rows.iter_rows(named=True)}


KALYDECO_IVA_TEZ_ELX = 'ivacaftor/tezacaftor/elexacaftor in combination with ivacaftor'
KALYDECO_TYPES = {
    'ivacaftor': ('alone', []),
    'patients who received ivacaftor': ('alone', []),
    KALYDECO_IVA_TEZ_ELX: ('combination', ['tezacaftor', 'elexacaftor']),
}
STUDY_445_111 = (
    'During study 445-111 in patients aged 2 to less than 6 years, 15 (20.0%) subjects had at least 1 rash event, '
    '4 (9.8%) females and 11 (32.4%) males.'
)


def _rash_entries(contexts: list[dict], *, inn: str = 'ivacaftor', **kw) -> list[dict]:
    rows = summary(contexts, inn=inn, read=kw.pop('read', regimens(alone=True, partners=[])), **kw)
    return rows_by_event(rows)['Rash']['frequencyByPopulation']


def test_kalydeco_males_two_studies_stay_apart():
    contexts = [
        ctx('17', 'Rash', smpcId='P1#1', frequencyPercent=32.4, patientPopulation='males', evidenceQuote=STUDY_445_111),
        ctx(
            '15',
            'Rash',
            smpcId='P1#1',
            frequencyPercent=5.8,
            patientPopulation='males',
            evidenceQuote='The incidence of rash events by patient sex was 5.8% in males (study 445-102)',
        ),
    ]
    entries = _rash_entries(contexts, types=KALYDECO_TYPES)
    assert sorted((e['frequencyPercent'], e['study']) for e in entries) == [(5.8, '445-102'), (32.4, '445-111')]


KAFTRIO = 'ivacaftor;tezacaftor;elexacaftor'
KAFTRIO_TREATED = 'IVA/TEZ/ELX-treated patients'
KAFTRIO_FEMALES = (
    'The incidence of rash events by patient sex was 5.8% in males and 16.3% in females in IVA/TEZ/ELX-treated'
)


def _kaftrio_rash(unstated_percent: float) -> list[dict]:
    """Kaftrio p13: rash events in females, read once with its treatment and once without."""
    common = {'smpcId': 'P1#1', 'termCanonical': 'Rash', 'patientPopulation': 'females'}
    return [
        ctx(
            '13',
            'Rash events',
            frequencyPercent=16.3,
            treatmentDescription=KAFTRIO_TREATED,
            agreement=0.67,
            evidenceQuote=KAFTRIO_FEMALES,
            **common,
        ),
        ctx('13', 'Rash', frequencyPercent=unstated_percent, agreement=0.33, evidenceQuote=KAFTRIO_FEMALES, **common),
    ]


def _kaftrio_entries(contexts: list[dict]) -> list[dict]:
    return _rash_entries(
        contexts,
        inn=KAFTRIO,
        read=regimens(alone=False, partners=['ivacaftor']),
        types={KAFTRIO_TREATED: ('alone', [])},
    )


def test_unstated_entry_folds_into_alone_same_rate():
    entries = _kaftrio_entries(_kaftrio_rash(16.3))
    assert [(e['frequencyPercent'], e['regimenType'], e['treatmentDescription'], e['agreement']) for e in entries] == [
        (16.3, 'alone', KAFTRIO_TREATED, 0.67)
    ]


def test_unstated_entry_with_other_rate_kept():
    entries = _kaftrio_entries(_kaftrio_rash(13.6))
    assert sorted((e['frequencyPercent'], e['regimenType']) for e in entries) == [
        (13.6, 'unstated'),
        (16.3, 'alone'),
    ]


def test_outvoted_entry_flagged():
    contexts = frame([
        ctx('1', 'Hyperthermia', frequencyWord='common', agreement=1.0, page=1),
        ctx('2', 'Hyperthermia', frequencyWord='very common', agreement=0.33, page=2),
        ctx('2', 'Hyperthermia', assertion='class_effect', frequencyWord='rare', agreement=0.67, page=2),
    ])
    entries = summary(contexts).row(0, named=True)['frequencyByPopulation']
    assert [(e['frequencyCategory'], e['attribution'], e['outvoted']) for e in entries] == [
        ('common', 'product', False),
        ('rare', 'class', False),
        ('very common', 'product', True),
    ]


def _kalydeco_rash() -> list[dict]:
    """Kalydeco rash on pages 13-17: the drug alone read with and without its treatment, and the combination."""
    rash = {'smpcId': 'P1#1', 'termCanonical': 'Rash'}
    young, older = 'patients aged 2 to less than 6 years', 'patients aged 6 years and older'
    return [
        ctx('13', 'Rash', frequencyPercent=11.8, patientPopulation=young, evidenceQuote='rash (11.8%)', **rash),
        ctx(
            '13',
            'Rash',
            frequencyPercent=11.8,
            patientPopulation=young,
            treatmentDescription='ivacaftor',
            agreement=0.67,
            evidenceQuote='rash (11.8%)',
            **rash,
        ),
        ctx('13', 'Rash', frequencyPercent=12.8, patientPopulation=older, evidenceQuote='rash (12.8%)', **rash),
        ctx(
            '13',
            'Rash',
            frequencyPercent=12.8,
            patientPopulation=older,
            treatmentDescription='patients who received ivacaftor',
            agreement=0.33,
            evidenceQuote='rash (12.8%)',
            **rash,
        ),
        ctx(
            '14',
            'Rash',
            frequencyWord='very common',
            tableLocation='Table 4, Skin and subcutaneous tissue disorders',
            evidenceQuote='Rash very common',
            **rash,
        ),
        ctx(
            '15',
            'Rash events',
            frequencyPercent=5.8,
            patientPopulation='males',
            treatmentDescription='ivacaftor/tezacaftor/elexacaftor-treated patients',
            agreement=0.67,
            evidenceQuote='The incidence of rash events by patient sex was 5.8% in males and 16.3% in females',
            **rash,
        ),
        ctx(
            '17',
            'rash',
            frequencyPercent=32.4,
            patientPopulation='males aged 2 to less than 6 years',
            treatmentDescription=KALYDECO_IVA_TEZ_ELX,
            agreement=0.67,
            evidenceQuote=STUDY_445_111,
            **rash,
        ),
        ctx(
            '17',
            'rash',
            frequencyPercent=32.4,
            patientPopulation='males aged 2 to less than 6 years',
            agreement=0.33,
            evidenceQuote='15 (20.0%) subjects had at least 1 rash event, 4 (9.8%) females and 11 (32.4%) males.',
            **rash,
        ),
    ]


def test_merging_loses_no_rate():
    entries = _rash_entries(_kalydeco_rash(), types=KALYDECO_TYPES)
    rates = {(e['frequencyPercent'], e['frequencyCategory'], e['severityScope']) for e in entries}
    assert rates == {
        (11.8, 'very common', 'all'),
        (12.8, 'very common', 'all'),
        (None, 'very common', 'all'),
        (5.8, 'common', 'all'),
        (32.4, 'very common', 'all'),
    }
    assert len(entries) < 8  # Part A gave one entry per context


RYBREVANT_LAZERTINIB = 'Rybrevant in combination with lazertinib'
RYBREVANT_EITHER_FORM = 'Rybrevant (either intravenous or subcutaneous form) in combination with lazertinib'


def test_two_rates_under_one_merged_key_stay_two_entries():
    """Rybrevant rash: 89% and 87% with lazertinib, whose wordings share one entry key, keep both rates."""
    contexts = [
        ctx('12', 'Rash', frequencyPercent=89.0, treatmentDescription=RYBREVANT_LAZERTINIB, evidenceQuote='rash 89%'),
        ctx('37', 'Rash', frequencyPercent=87.0, treatmentDescription=RYBREVANT_EITHER_FORM, evidenceQuote='rash 87%'),
    ]
    entries = _rash_entries(
        contexts,
        inn='amivantamab',
        types={
            RYBREVANT_LAZERTINIB: ('combination', ['lazertinib']),
            RYBREVANT_EITHER_FORM: ('combination', ['lazertinib']),
        },
    )
    assert sorted(e['frequencyPercent'] for e in entries) == [87.0, 89.0]


def test_word_only_entry_folds_into_same_band_percent():
    contexts = [
        ctx('1', frequencyPercent=25.0, patientPopulation='adults', agreement=0.67),
        ctx('2', frequencyWord='very common', patientPopulation='adults', agreement=1.0),
    ]
    entries = summary(contexts).row(0, named=True)['frequencyByPopulation']
    assert [(e['frequencyPercent'], e['frequencyCategory'], e['agreement']) for e in entries] == [
        (25.0, 'very common', 1.0)
    ]


def test_libtayo_arthritis_two_column_groups_keep_the_part_a_headline():
    """Libtayo p14 Table 2: monotherapy group "Uncommon 0.9 0.2", combination with chemotherapy group "Common 1.0 0".

    The groups read without their treatment vote as the drug's own and tie; the higher band wins, as in Part A. The
    column-group header that would part them is plan C's.
    """
    quote = 'Arthritis Uncommon 0.9 0.2 Common 1.0 0'
    cells = [
        ('Uncommon', 0.9, 'group 1, first numeric column'),
        ('Uncommon', 0.2, 'group 1, second numeric column'),
        ('Common', 1.0, 'group 2, first numeric column'),
        ('Common', 0.0, 'group 2, second numeric column'),
    ]
    contexts = [
        ctx(
            '1',
            'Arthritis',
            page=14,
            frequencyWord=word,
            frequencyPercent=percent,
            tableLocation=location,
            agreement=0.67,
            evidenceQuote=quote,
        )
        for word, percent, location in cells
    ]
    row = summary(contexts, inn='cemiplimab', read=regimens(alone=True, partners=[])).row(0, named=True)
    assert _headline(row) == ('product', 'common', None)
    assert row['frequencyCategorySource'] == 'stated'


# v8 structure columns

KALYDECO_PAGE = 'Table 4: Adverse reactions\nInfluenza† common\nRhinitis common\nHeadache very common\n'


def _structured(quote: str, **structure) -> dict:
    return event(structure.pop('name', 'Influenza'), quote, 'common', **structure)


def test_v7_contexts_have_null_structure():
    contexts, dropped = layers([row('key-1-3', r, [event('Nausea', QUOTE_NAUSEA, 'common')]) for r in (1, 2, 3)])
    assert dropped.height == 0 and contexts.height == 1
    r = contexts.row(0, named=True)
    assert (r['tableNumber'], r['tableCaption'], r['columnHeader'], r['termAsWritten']) == (None, None, None, None)
    assert r['rowMarks'] == []
    assert contexts.schema['rowMarks'] == pl.List(pl.String)


def test_structure_mode_over_runs():
    structure = {
        'table_caption': 'Table 4: Adverse reactions',
        'column_header': 'Frequency',
        'term_as_written': 'Influenza',
    }
    contexts, _ = layers(
        [
            row('key-1-3', 1, [_structured('Influenza† common', table_number='Table 2', row_marks=['†'], **structure)]),
            row(
                'key-1-3',
                2,
                [_structured('Influenza† common', table_number='Table 2', row_marks=[' † ', ' '], **structure)],
            ),
            row('key-1-3', 3, [_structured('Influenza† common', table_number='Table 2.', row_marks=[], **structure)]),
        ],
        [unit(text=KALYDECO_PAGE)],
    )
    assert contexts.height == 1, 'the structure columns are not in the merge key'
    r = contexts.row(0, named=True)
    assert r['tableNumber'] == 'Table 2' and r['agreement'] == 1.0
    assert (r['tableCaption'], r['columnHeader'], r['termAsWritten']) == tuple(structure.values())
    assert r['rowMarks'] == ['†']


def test_structure_tie_takes_the_sorted_first():
    contexts, _ = layers(
        [
            row('key-1-3', 1, [_structured('Influenza† common', table_number='Table 4', row_marks=['¹', 'a'])]),
            row('key-1-3', 2, [_structured('Influenza† common', table_number='Table 3', row_marks=['A'])]),
        ],
        [unit(text=KALYDECO_PAGE)],
    )
    r = contexts.row(0, named=True)
    assert r['tableNumber'] == 'Table 3'
    assert r['rowMarks'] == ['1', 'a']


# Rybelsus Table 1 across the page break, in pdfium's text (U+FFFE marks the PDF's soft hyphen)
RYBELSUS_P8 = (
    'Table 1 Frequency of adverse reactions of oral semaglutide \r\nMedDRA \r\nsystem organ \r\nclass\r\n'
    'Gastrointesti\r\nnal disorders \r\nNausea\r\nDiarrhoea \r\nVomiting\r\nAbdominal \r\npain \r\nAbdominal \r\n'
    'distension \r\nConstipation \r\nDyspepsia \r\nGastritis\r\nGastro\ufffeoesophageal \r\nEructation\r\nDelayed \r\n'
    'gastric \r\nemptying \r\nAcute \r\npancreatiti\r\ns \r\nIntestinal \r\nobstructio\r\nnd,f '
)
RYBELSUS_P9 = (
    '9 \r\nMedDRA \r\nsystem organ \r\nclass\r\nVery \r\ncommon \r\nCommon Uncommon Rare Very \r\nRare\r\nNot \r\n'
    'known\r\nreflux \r\ndisease\r\nFlatulence\r\nHepatobiliar\r\ny disorders \r\nCholelithiasis\r\nGeneral \r\n'
    'disorders \r\nand \r\nadministrati\r\non site \r\nconditions \r\nFatigue \r\nInvestigation\r\ns \r\nIncreased \r\n'
    'lipase\r\nIncreased \r\namylase\r\nWeight \r\ndecreased\r\n'
)
# Kyinsu Table 1 across the page break
KYINSU_P10 = (
    'Table 1 Adverse reactions\r\nMedDRA \r\nsystem organ \r\nclass\r\nEye disorders Diabetic \r\nretinopathy \r\n'
    'complications2\r\nNon\ufffearteritic \r\nanterior \r\nischaemic '
)
KYINSU_P11 = (
    '11\r\nMedDRA \r\nsystem organ \r\nclass\r\nVery \r\ncommon \r\nCommon Uncommon Rare Very \r\nRare\r\nNot known\r\n'
    'optic \r\nneuropath\r\ny \r\n(NAION)\r\nCardiac \r\ndisorders\r\nHeart rate \r\nincreased3\r\n'
)


def _cut(pages: tuple[str, str], first: list[dict], second: list[dict]):
    units = [unit(page=8, text=pages[0]), unit(page=9, text=pages[1])]
    rows = [row(u.unit_key, r, events) for r in (1, 2, 3) for u, events in zip(units, (first, second), strict=True)]
    return layers(rows, units)


def _cell(name: str, word: str | None = None, table: str = 'Table 1') -> dict:
    return event(name, name, word, table_number=table)


def test_rybelsus_gastro_oesophageal_joined():
    contexts, dropped = _cut(
        (RYBELSUS_P8, RYBELSUS_P9),
        [_cell('Gastritis', 'common'), _cell('Gastro-oesophageal', 'common')],
        [_cell('reflux disease'), _cell('Flatulence', 'common')],
    )
    assert dropped.height == 0
    rows = {r['adverseEvent']: r for r in contexts.iter_rows(named=True)}
    assert set(rows) == {'Gastritis', 'Gastro-oesophageal reflux disease', 'Flatulence'}
    joined = rows['Gastro-oesophageal reflux disease']
    assert (joined['page'], joined['frequencyWord'], joined['agreement'], joined['cutCellJoined']) == (
        8,
        'common',
        1.0,
        True,
    )
    assert rows['Gastritis']['cutCellJoined'] is False


def test_cut_cell_takes_the_continuation_s_rate_when_both_have_one():
    contexts, _ = _cut(
        (RYBELSUS_P8, RYBELSUS_P9),
        [_cell('Gastro-oesophageal', 'very common')],
        [_cell('reflux disease', 'common')],
    )
    assert contexts.select('adverseEvent', 'page', 'frequencyWord').rows() == [
        ('Gastro-oesophageal reflux disease', 8, 'common')
    ]


def test_kyinsu_naion_joined():
    contexts, dropped = _cut(
        (KYINSU_P10, KYINSU_P11),
        [_cell('Diabetic retinopathy complications', 'common'), _cell('Non-arteritic anterior ischaemic')],
        [_cell('optic neuropathy'), _cell('Heart rate increased', 'common')],
    )
    assert dropped.height == 0
    assert set(contexts['adverseEvent']) == {
        'Diabetic retinopathy complications',
        'Non-arteritic anterior ischaemic optic neuropathy',
        'Heart rate increased',
    }


def test_no_join_across_different_tables():
    contexts, _ = _cut(
        (RYBELSUS_P8, RYBELSUS_P9),
        [_cell('Gastro-oesophageal', 'common')],
        [_cell('reflux disease', table='Table 2')],
    )
    assert set(contexts['adverseEvent']) == {'Gastro-oesophageal', 'reflux disease'}
    assert not contexts['cutCellJoined'].any()


def test_no_join_without_a_table_number():
    contexts, _ = _cut(
        (RYBELSUS_P8, RYBELSUS_P9),
        [event('Gastro-oesophageal', 'Gastro-oesophageal', 'common')],
        [event('reflux disease', 'reflux disease')],
    )
    assert set(contexts['adverseEvent']) == {'Gastro-oesophageal', 'reflux disease'}


def test_no_join_when_joined_term_not_on_pages():
    # Weight decreased is the first event of the table on the next page, but its words are past that page's head
    contexts, _ = _cut(
        (RYBELSUS_P8, RYBELSUS_P9),
        [_cell('Gastro-oesophageal', 'common')],
        [_cell('Weight decreased', 'common')],
    )
    assert set(contexts['adverseEvent']) == {'Gastro-oesophageal', 'Weight decreased'}


def test_no_join_when_the_fragment_is_not_the_last_event():
    # the run's last event of the table on the page is Nausea, which grounds and is far from the page's end
    contexts, _ = _cut(
        (RYBELSUS_P8, RYBELSUS_P9),
        [_cell('Gastro-oesophageal', 'common'), _cell('Nausea', 'very common')],
        [_cell('reflux disease')],
    )
    assert set(contexts['adverseEvent']) == {'Gastro-oesophageal', 'Nausea', 'reflux disease'}


def test_no_join_when_the_next_page_starts_a_row():
    # Kalydeco: Hypoglycaemia ends page 13 and Nausea is a row of its own on page 14 (a capital), not a cell's tail
    p13 = 'Table 4: Adverse reactions\nMetabolism and nutrition disorders\nHypoglycaemia† common\n'
    p14 = 'System organ class Adverse reactions Frequency\nGastrointestinal disorders\nNausea* common\n'
    contexts, _ = _cut(
        (p13, p14),
        [event('Hypoglycaemia', 'Hypoglycaemia† common', 'common', table_number='Table 4')],
        [event('Nausea', 'Nausea* common', 'common', table_number='Table 4')],
    )
    assert set(contexts['adverseEvent']) == {'Hypoglycaemia', 'Nausea'}


def test_rybelsus_fragment_of_a_term_already_joined_on_the_next_page_is_dropped():
    # v8: page 8's events go by band column (the last is Intestinal obstruction), and every run writes the whole
    # "Gastro-oesophageal reflux disease" on page 9, quoting "reflux disease"
    contexts, dropped = _cut(
        (RYBELSUS_P8, RYBELSUS_P9),
        [_cell('Gastritis', 'common'), _cell('Gastro-oesophageal', 'common'), _cell('Intestinal obstruction', 'rare')],
        [event('Gastro-oesophageal reflux disease', 'reflux disease', None), _cell('Flatulence', 'common')],
    )
    assert dropped.height == 0
    rows = {r['adverseEvent']: r for r in contexts.iter_rows(named=True)}
    assert set(rows) == {'Gastritis', 'Intestinal obstruction', 'Gastro-oesophageal reflux disease', 'Flatulence'}
    joined = rows['Gastro-oesophageal reflux disease']
    assert (joined['frequencyWord'], joined['agreement'], joined['cutCellJoined']) == ('common', 1.0, True)


def test_term_grounding_on_its_own_page_is_not_a_fragment():
    # "Gastritis" is printed well before page 8's end: a term of its own, kept beside a longer term on page 9
    contexts, _ = _cut(
        (RYBELSUS_P8, RYBELSUS_P9 + 'Gastritis erosive\r\n'),
        [_cell('Gastritis', 'common')],
        [_cell('Gastritis erosive', 'rare')],
    )
    assert set(contexts['adverseEvent']) == {'Gastritis', 'Gastritis erosive'}
    assert not contexts['cutCellJoined'].any()


def test_reaction_keeps_the_parents_its_manifestation_contexts_name():
    # Amversio p4: vomiting is a table reaction and, in the text, a symptom of cerebral oedema
    oedema = 'Symptoms of cerebral oedema include morning headaches with vomiting and/or visual changes.'
    rows = summary(
        frame([
            ctx('4', 'vomiting', frequencyWord='uncommon', tableLocation='Gastrointestinal disorders, Uncommon'),
            ctx(
                '4',
                'vomiting',
                eventRole='manifestation',
                parentEvent='brain oedema',
                evidenceQuote=oedema,
                agreement=0.67,
                eventAgreement=0.67,
            ),
            ctx('4', 'headache', eventRole='manifestation', parentEvent='Cerebral oedema', evidenceQuote=oedema),
            ctx('5', 'headache', eventRole='manifestation', parentEvent='brain oedema', evidenceQuote=oedema),
            ctx('4', 'nausea', frequencyWord='common'),
        ])
    )
    by_event = {r['adverseEvent']: r for r in rows.iter_rows(named=True)}
    assert (by_event['vomiting']['eventRole'], by_event['vomiting']['parentEvent']) == ('reaction', None)
    assert by_event['vomiting']['manifestationOf'] == ['brain oedema']
    assert by_event['headache']['manifestationOf'] == ['Cerebral oedema', 'brain oedema']
    assert by_event['nausea']['manifestationOf'] == []
    assert rows.columns[rows.columns.index('parentEvent') + 1] == 'manifestationOf'


# Capecitabine Accord Table 5 across pages 13-14: page 14 repeats the table's header before the cell's rest
CAPECITABINE_P13 = (
    'Blood and - Neutropenia, Febrile neutropenia, lymphatic system Anaemia Pancytopenia, disorders Granulocytopenia, '
    'Thrombocytopenia, Leukopenia, Haemolytic anaemia, International Normalised Ratio (INR) 13'
)
CAPECITABINE_P14 = (
    'Body System Very Common Common Uncommon Rare/Very Rare All grades All grades Severe and/or Life- (Post-Marketing '
    'threatening (grade 3-4) Experience) or considered medically relevant increased/Prothrombin time prolonged Immune '
    'system - - Hypersensitivity Angioedema (rare) disorders'
)


def test_capecitabine_cell_whose_rest_is_quoted_on_the_next_page_is_joined():
    inr = 'International Normalised Ratio (INR)'
    rest = 'increased/Prothrombin time prolonged'
    contexts, dropped = _cut(
        (CAPECITABINE_P13, CAPECITABINE_P14),
        [
            event('Haemolytic anaemia', 'Haemolytic anaemia', 'uncommon', table_number='Table 5'),
            event(inr, inr, 'uncommon', table_number='Table 5'),
        ],
        [
            event(f'{inr} increased', rest, 'uncommon', table_number='Table 5'),
            event('Prothrombin time prolonged', rest, 'uncommon', table_number='Table 5'),
        ],
    )
    assert dropped.height == 0
    rows = {r['adverseEvent']: r for r in contexts.iter_rows(named=True)}
    assert set(rows) == {'Haemolytic anaemia', f'{inr} increased', 'Prothrombin time prolonged'}
    assert (rows[f'{inr} increased']['frequencyWord'], rows[f'{inr} increased']['cutCellJoined']) == ('uncommon', True)


@pytest.mark.parametrize(
    ('event_name', 'quote', 'reason', 'joins'),
    [
        (
            'International Normalised Ratio (INR) increased',
            'increased/Prothrombin time prolonged',
            'event_not_in_quote',
            True,
        ),
        ('International Normalised Ratio (INR) increased', 'Hypersensitivity', 'event_not_in_quote', False),
        ('International Normalised Ratio (INR) increased', 'increased/Prothrombin time prolonged', None, False),
        ('Prothrombin time prolonged', 'increased/Prothrombin time prolonged', 'event_not_in_quote', False),
    ],
)
def test_quotes_the_rest(event_name, quote, reason, joins):
    row = {'adverseEvent': event_name, 'evidenceQuote': quote, 'dropReason': reason}
    assert _quotes_the_rest('International Normalised Ratio (INR)', row) is joins


# Page ends and next-page heads where a run's last event and the next page's first are two whole terms
WHOLE_TERM_CUTS = [
    # Opdivo p164-165: "Rare vasculitis" ends a page, the next starts a row "Very common dyspnoea"
    (
        (
            'Uncommon myocarditisa, pericardial disordersh, arrhythmia (including ventricular arrhythmia) '
            'Vascular disorders Common hypertension Rare vasculitis 164'
        ),
        (
            'Nivolumab monotherapy Respiratory, thoracic and mediastinal disorders Very common dyspnoeaa, '
            'cough Common pneumonitisa, pleural effusion'
        ),
        'vasculitis',
        'dyspnoea',
    ),
    # Opdivo p26-27
    (
        (
            'thyroiditis Uncommon adrenal insufficiencyj, hypopituitarism, hypophysitis, diabetes mellitus '
            'Rare diabetic ketoacidosis, hypoparathyroidism 26'
        ),
        (
            'Nivolumab monotherapy Metabolism and nutrition disorders Very common decreased appetite, '
            'hyperglycaemiab Common dehydration'
        ),
        'hypoparathyroidism',
        'decreased appetite',
    ),
    # 004452 p28-29
    (
        (
            'Gastrointestinal disorders very common: diarrhoea Skin and subcutaneous tissue disorders very '
            'common: skin rashf common: pruritus, alopecia 28'
        ),
        ('uncommon: lichenoid eruption not known: drug reaction with eosinophilia and systemic symptoms (DRESS)e'),
        'alopecia',
        'lichenoid eruption',
    ),
    # 000709 p13-14
    (
        (
            'lism and nutrition disorders Common appetite disturbancesa, hyperuricaemia Uncommon tumour '
            'lysis syndrome, dehydration, hypoalbuminemia, hypercholesterolemia 13'
        ),
        'Rare diabetes mellitus Psychiatric disorders Common depression, insomnia',
        'hypercholesterolemia',
        'diabetes mellitus',
    ),
    # 004186 p11-12
    (
        (
            'Common myalgia, back pain Renal and urinary disorders Uncommon haematuria Reproductive system '
            'and breast disorders 11'
        ),
        (
            'MedDRA system organ class (V.14.0) Adverse reaction Uncommon penile haemorrhage, '
            'haematospermia, gynaecomastia'
        ),
        'haematuria',
        'penile haemorrhage',
    ),
    # Ganfort p6-7: the next page's text is a parenthetical "including signs or symptoms of allergic dermatitis"
    (
        (
            'all GANFORT formulations (multi-dose and single-dose) System Organ Class Frequency Adverse '
            'reaction Immune system disorders Not known Hypersensitivity reactions'
        ),
        ('7 including signs or symptoms of allergic dermatitis, angioedema, eye allergy Psychiatric disorders'),
        'Hypersensitivity reactions',
        'allergic dermatitis',
    ),
    # 000481 p13-14: the page ends inside "urinary tract infections (including pyelonephritis)"
    (
        (
            'oral herpes and tooth infections), reproductive tract infections (including vulvovaginal '
            'mycotic infection), urinary tract infections (including'
        ),
        ('14 System Organ Class Frequency Adverse Reaction pyelonephritis), fungal infections, joint infections'),
        'urinary tract infections',
        'pyelonephritis',
    ),
]


@pytest.mark.parametrize(('page', 'following', 'last', 'first'), WHOLE_TERM_CUTS)
def test_two_whole_terms_across_a_page_break_are_not_joined(page, following, last, first):
    contexts, _ = _cut((page, following), [_cell(last, 'rare')], [_cell(first, 'common')])
    assert set(contexts['adverseEvent']) == {last, first}
    assert not contexts['cutCellJoined'].any()


@pytest.mark.parametrize(
    ('continuation', 'head', 'starts'),
    [
        ('reflux disease', RYBELSUS_P9, True),
        ('optic neuropathy', KYINSU_P11, True),
        ('penile haemorrhage', 'MedDRA system organ class (V.14.0) Adverse reaction penile haemorrhage', True),
        (
            'penile haemorrhage',
            'MedDRA system organ class (V.14.0) Adverse reaction Uncommon penile haemorrhage',
            False,
        ),
        ('diabetes mellitus', 'Rare diabetes mellitus Psychiatric disorders', False),
        ('allergic dermatitis', '7 including signs or symptoms of allergic dermatitis', False),
    ],
)
def test_starts_the_page(continuation, head, starts):
    assert _starts_the_page(continuation, head) is starts


REVLIMID_P28 = (
    'Table 1. ADRs reported in clinical trials in patients with multiple myeloma treated with lenalidomide '
    'maintenance therapy Gastrointestinal disorders Very common Diarrhoea'
)
REVLIMID_P29 = (
    'Musculoskeletal and connective tissue disorders Very common Muscle spasms '
    'Table 2. ADRs reported in clinical studies in patients with multiple myeloma treated with lenalidomide in '
    'combination with bortezomib and dexamethasone, dexamethasone, or melphalan and prednisone '
    'Infections and infestations Very common Pneumonia◊, ◊◊, Upper respiratory tract infection◊'
)
REVLIMID_P28_CAPTION = REVLIMID_P28.split(' Gastrointestinal', maxsplit=1)[0]
REVLIMID_P29_CAPTION = REVLIMID_P29[REVLIMID_P29.index('Table 2') : REVLIMID_P29.index(' Infections')]


def test_runs_disagreeing_on_the_table_take_the_caption_nearest_before_the_context():
    # Revlimid p29: one run files Pneumonia under Table 1, another under Table 2, whose caption p29 prints above it
    revlimid = 'EMEA/H/C/001'
    units = [unit(page=28, text=REVLIMID_P28, product=revlimid), unit(page=29, text=REVLIMID_P29, product=revlimid)]
    table_1 = {'table_location': 'Gastrointestinal disorders', 'table_number': 'Table 1'}
    rows = [
        row(
            'key-1-28',
            1,
            [event('Diarrhoea', 'Diarrhoea', 'very common', table_caption=REVLIMID_P28_CAPTION, **table_1)],
        ),
        row('key-1-29', 1, [event('Pneumonia', 'Pneumonia◊, ◊◊', 'very common', **table_1)]),
        row(
            'key-1-29',
            2,
            [
                event(
                    'Pneumonia',
                    'Pneumonia◊, ◊◊',
                    'very common',
                    table_location='Infections and infestations',
                    table_number='Table 2',
                    table_caption=REVLIMID_P29_CAPTION,
                )
            ],
        ),
    ]
    contexts, _ = layers(rows, units)
    numbers = dict(zip(contexts['adverseEvent'], contexts['tableNumber'], strict=True))
    assert numbers == {'Diarrhoea': 'Table 1', 'Pneumonia': 'Table 2'}


# R4 (Task 12h): S2 and S3
REVLIMID_TABLE_2_CAPTION = (
    'Table 2. ADRs reported in clinical studies in patients with multiple myeloma treated with lenalidomide in '
    'combination with bortezomib and dexamethasone, dexamethasone, or melphalan and prednisone'
)
REVLIMID_TYPES = {REVLIMID_TABLE_2_CAPTION: ('combination', ['bortezomib', 'dexamethasone', 'melphalan', 'prednisone'])}


def test_a_cell_read_without_its_caption_does_not_outvote_the_caption_s_combination():
    # Revlimid p30: one run reads Arrhythmia in Table 2 with its caption, another without any treatment
    table = {'tableLocation': 'Cardiac disorders', 'tableNumber': 'Table 2'}
    contexts = [
        ctx(
            '30', 'Arrhythmia', frequencyWord='uncommon', captionText=REVLIMID_TABLE_2_CAPTION, agreement=0.67, **table
        ),
        ctx('30', 'Arrhythmia', frequencyWord='uncommon', agreement=1.0, **table),
    ]
    row = summary(contexts, inn='lenalidomide', read=regimens(alone=True, partners=[]), types=REVLIMID_TYPES).row(
        0, named=True
    )
    assert row['attribution'] == 'combination'


def test_a_list_stating_nothing_does_not_make_an_all_combination_row_the_product_s():
    # Revlimid p40 "Haemorrhagic disorders … rectal haemorrhage": its banded rows are all Table 2's
    contexts = [
        ctx(
            '31',
            'Rectal haemorrhage',
            frequencyWord='common',
            tableLocation='Gastrointestinal disorders',
            tableNumber='Table 2',
            captionText=REVLIMID_TABLE_2_CAPTION,
        ),
        ctx('40', 'Rectal haemorrhage', evidenceQuote='haemorrhagic disorders (e.g. epistaxis, rectal haemorrhage)'),
    ]
    rows = summary(contexts, inn='lenalidomide', read=regimens(alone=True, partners=[]), types=REVLIMID_TYPES)
    assert rows.select('attribution', 'frequencyCategory').row(0) == ('combination', 'common')


def test_a_row_with_its_own_context_never_takes_a_combination_band_on_a_drug_alone_label():
    # Opdivo: a monotherapy prose mention without a band, very common only in a combination table
    combination = 'Nivolumab in combination with ipilimumab'
    contexts = [
        ctx('20', 'Hypothyroidism', treatmentDescription='nivolumab monotherapy'),
        ctx(
            '30',
            'Hypothyroidism',
            frequencyWord='very common',
            tableLocation='Table 19',
            tableNumber='Table 19',
            captionText=combination,
        ),
    ]
    row = summary(
        contexts,
        inn='nivolumab',
        read=regimens(alone=True, partners=[]),
        types={combination: ('combination', ['ipilimumab'])},
    ).row(0, named=True)
    assert (row['attribution'], row['frequencyCategory']) == ('product', None)


def test_a_footnote_member_takes_its_parent_cell_s_band():
    # Sprycel Table 5 footnote "a includes decreased appetite": common there, very common in Table 7's combination
    combination = 'dasatinib in combination with chemotherapy'
    contexts = [
        ctx(
            '10',
            'Appetite disturbances',
            frequencyWord='common',
            tableLocation='Table 5',
            tableNumber='Table 5',
            treatmentDescription='dasatinib monotherapy',
            smpcId='P1#1',
        ),
        ctx(
            '11',
            'Decreased appetite',
            eventRole='manifestation',
            parentEvent='Appetite disturbances',
            tableLocation='Table 5',
            tableNumber='Table 5',
            evidenceQuote='a Includes decreased appetite',
            smpcId='P1#1',
        ),
        ctx(
            '14',
            'Decreased appetite',
            frequencyWord='very common',
            tableLocation='Table 7',
            tableNumber='Table 7',
            captionText=combination,
            smpcId='P1#1',
        ),
    ]
    rows = summary(
        contexts,
        inn='dasatinib',
        read=regimens(alone=True, partners=[]),
        types={combination: ('combination', ['chemotherapy'])},
    )
    row = rows.filter(pl.col('adverseEvent') == 'Decreased appetite').row(0, named=True)
    assert (row['attribution'], row['frequencyCategory']) == ('product', 'common')


IBRANCE_POOLED_CAPTION = (
    'Adverse reactions based on pooled dataset from 3 randomised studies (N=872) and during post-marketing experience'
)


def test_one_cell_read_with_two_wordings_of_its_caption_s_regimen_is_one_entry():
    # Ibrance Table 4 neutropenia: runs word the pooled caption differently; neither caption text is a treatment
    cell = {
        'frequencyWord': 'very common',
        'frequencyPercent': 80.6,
        'tableLocation': 'Table 4',
        'tableNumber': 'Table 4',
    }
    contexts = [
        ctx('9', 'Neutropenia', captionText=IBRANCE_POOLED_CAPTION, agreement=0.67, **cell),
        ctx(
            '9',
            'Neutropenia',
            captionText='Adverse reactions based on pooled dataset from 3 randomised studies',
            agreement=0.33,
            **cell,
        ),
    ]
    types = {
        IBRANCE_POOLED_CAPTION: ('pooled', []),
        'Adverse reactions based on pooled dataset from 3 randomised studies': ('pooled', []),
    }
    entries = summary(contexts, inn='palbociclib', read=regimens(alone=False, partners=['letrozole']), types=types).row(
        0, named=True
    )['frequencyByPopulation']
    assert [(e['regimenType'], e['treatmentDescription'], e['agreement']) for e in entries] == [('pooled', None, 0.67)]


def test_a_member_s_own_band_beats_its_parent_s_and_its_context_states_none():
    # Xerava: "Infusion site reactions" common; its member "infusion site thrombosis" is uncommon in its own row
    contexts = [
        ctx(
            '5',
            'Infusion site reactions',
            frequencyWord='common',
            tableLocation='Table 1',
            tableNumber='Table 1',
            smpcId='P1#1',
        ),
        ctx(
            '5',
            'Infusion site thrombosis',
            eventRole='manifestation',
            parentEvent='Infusion site reactions',
            tableLocation='Table 1',
            tableNumber='Table 1',
            smpcId='P1#1',
            evidenceQuote='includes infusion site thrombosis',
        ),
        ctx(
            '5',
            'Infusion site thrombosis',
            frequencyWord='uncommon',
            tableLocation='Table 1',
            tableNumber='Table 1',
            smpcId='P1#1',
        ),
        ctx(
            '5',
            'Infusion site phlebitis',
            eventRole='manifestation',
            parentEvent='Infusion site reactions',
            tableLocation='Table 1',
            tableNumber='Table 1',
            smpcId='P1#1',
            evidenceQuote='includes infusion site phlebitis',
        ),
    ]
    labelled_contexts = labelled(contexts, inn='eravacycline', read=regimens(alone=True, partners=[]))
    member = labelled_contexts.filter(pl.col('adverseEvent') == 'Infusion site phlebitis').row(0, named=True)
    assert (member['frequencyWord'], member['parentBand']) == (None, 'common')
    rows = summary(contexts, inn='eravacycline', read=regimens(alone=True, partners=[]))
    bands = dict(zip(rows['adverseEvent'], rows['frequencyCategory'], strict=True))
    assert bands['Infusion site thrombosis'] == 'uncommon' and bands['Infusion site phlebitis'] == 'common'


def test_a_member_s_own_percentage_beats_its_parent_s_band():
    # Sprycel: Table 5 footnote "a includes decreased appetite" (common) and decreased appetite's own 15%
    contexts = [
        ctx(
            '10',
            'Appetite disturbances',
            frequencyWord='common',
            tableLocation='Table 5',
            tableNumber='Table 5',
            treatmentDescription='dasatinib monotherapy',
            smpcId='P1#1',
        ),
        ctx(
            '11',
            'Decreased appetite',
            eventRole='manifestation',
            parentEvent='Appetite disturbances',
            tableLocation='Table 5',
            tableNumber='Table 5',
            evidenceQuote='a Includes decreased appetite',
            smpcId='P1#1',
        ),
        ctx(
            '12',
            'Decreased appetite',
            frequencyPercent=15.0,
            treatmentDescription='dasatinib monotherapy',
            evidenceQuote='decreased appetite was reported in 15% of patients',
            smpcId='P1#1',
        ),
    ]
    rows = summary(contexts, inn='dasatinib', read=regimens(alone=True, partners=[]))
    row = rows.filter(pl.col('adverseEvent') == 'Decreased appetite').row(0, named=True)
    assert (row['attribution'], row['frequencyCategory']) == ('product', 'very common')


def test_a_member_s_own_word_naming_no_band_leaves_its_parent_s_band():
    # Humira: "injection site reactions (erythema, …)" very common; a passage calls erythema "most commonly reported"
    contexts = [
        ctx(
            '18',
            'Injection site reactions',
            frequencyWord='very common',
            tableLocation='Table 7',
            tableNumber='Table 7',
            treatmentDescription='adalimumab',
            smpcId='P1#1',
        ),
        ctx(
            '18',
            'Erythema',
            eventRole='manifestation',
            parentEvent='Injection site reactions',
            tableLocation='Table 7',
            tableNumber='Table 7',
            evidenceQuote='injection site reactions (erythema and/or itching, haemorrhage, pain or swelling)',
            smpcId='P1#1',
        ),
        ctx(
            '60',
            'Erythema',
            frequencyWord='most commonly reported',
            treatmentDescription='adalimumab',
            evidenceQuote='injection site reactions (erythema, itching, haemorrhage, pain or swelling) were the most '
            'commonly reported',
            smpcId='P1#1',
        ),
    ]
    rows = summary(contexts, inn='adalimumab', read=regimens(alone=True, partners=[]))
    row = rows.filter(pl.col('adverseEvent') == 'Erythema').row(0, named=True)
    assert (row['attribution'], row['frequencyCategory']) == ('product', 'very common')


def test_a_member_s_own_graded_percentage_leaves_its_parent_s_band():
    # Sprycel: anaemia is a member of a very common parent; its own rates are grade 3/4 only, which head no row
    contexts = [
        ctx(
            '10',
            'Myelosuppression',
            frequencyWord='very common',
            tableLocation='Table 5',
            tableNumber='Table 5',
            treatmentDescription='dasatinib monotherapy',
            smpcId='P1#1',
        ),
        ctx(
            '11',
            'Anaemia',
            eventRole='manifestation',
            parentEvent='Myelosuppression',
            tableLocation='Table 5',
            tableNumber='Table 5',
            evidenceQuote='a Includes anaemia',
            smpcId='P1#1',
        ),
        ctx(
            '19',
            'Anaemia',
            frequencyPercent=13.0,
            severity='CTC grade 3/4',
            tableLocation='Table 8',
            tableNumber='Table 8',
            treatmentDescription='dasatinib monotherapy',
            smpcId='P1#1',
        ),
    ]
    rows = summary(contexts, inn='dasatinib', read=regimens(alone=True, partners=[]))
    row = rows.filter(pl.col('adverseEvent') == 'Anaemia').row(0, named=True)
    assert (row['attribution'], row['frequencyCategory']) == ('product', 'very common')


def test_a_member_s_own_pooled_rate_leaves_its_parent_s_band():
    # Tecvayli: confusional state is a member of encephalopathy (common); its own 1.2% is a pooled rate
    pooled = 'monotherapy and combination therapy'
    contexts = [
        ctx(
            '18',
            'Encephalopathy',
            frequencyWord='common',
            tableLocation='Table 3',
            tableNumber='Table 3',
            treatmentDescription='teclistamab',
            smpcId='P1#1',
        ),
        ctx(
            '18',
            'Confusional state',
            eventRole='manifestation',
            parentEvent='Encephalopathy',
            tableLocation='Table 3',
            tableNumber='Table 3',
            evidenceQuote='Encephalopathy includes confusional state',
            smpcId='P1#1',
        ),
        ctx(
            '19',
            'Confusional state',
            frequencyPercent=1.2,
            eventRole='manifestation',
            parentEvent='ICANS',
            treatmentDescription=pooled,
            smpcId='P1#1',
            evidenceQuote='The most frequent clinical manifestations of ICANS were confusional state (1.2%)',
        ),
    ]
    rows = summary(contexts, inn='teclistamab', read=regimens(alone=True, partners=[]), types={pooled: ('pooled', [])})
    row = rows.filter(pl.col('adverseEvent') == 'Confusional state').row(0, named=True)
    assert (row['attribution'], row['frequencyCategory'], row['frequencyCategoryRegimen']) == (
        'product',
        'common',
        None,
    )


def test_a_member_with_only_post_marketing_contexts_takes_its_parent_s_band():
    # Degevma: coma is a member of hypocalcaemia (very common); no context of its own states a band
    contexts = [
        ctx(
            '8',
            'Hypocalcaemia',
            frequencyWord='very common',
            tableLocation='Table 1',
            tableNumber='Table 1',
            treatmentDescription='denosumab',
            smpcId='P1#1',
            source='postmarketing',
        ),
        ctx(
            '8',
            'Coma',
            eventRole='manifestation',
            parentEvent='Hypocalcaemia',
            tableLocation='Table 1',
            tableNumber='Table 1',
            evidenceQuote='hypocalcaemia (including coma)',
            smpcId='P1#1',
            source='postmarketing',
        ),
    ]
    rows = summary(contexts, inn='denosumab', read=regimens(alone=True, partners=[]))
    row = rows.filter(pl.col('adverseEvent') == 'Coma').row(0, named=True)
    assert (row['attribution'], row['frequencyCategory']) == ('product', 'very common')


def test_a_member_s_own_band_in_a_pooled_table_beats_its_parent_s_band():
    # Bonviva: dysphagia is uncommon in its own row and a member of oesophagitis (common), both in a pooled table
    pooled = 'Bonviva 150 mg once monthly or ibandronic acid 2.5 mg daily'
    contexts = [
        ctx(
            '7',
            'Oesophagitis',
            frequencyWord='common',
            tableLocation='Table 1',
            tableNumber='Table 1',
            treatmentDescription=pooled,
            smpcId='P1#1',
        ),
        ctx(
            '7',
            'Dysphagia',
            eventRole='manifestation',
            parentEvent='Oesophagitis',
            tableLocation='Table 1',
            tableNumber='Table 1',
            evidenceQuote='oesophagitis including dysphagia',
            treatmentDescription=pooled,
            smpcId='P1#1',
        ),
        ctx(
            '7',
            'Dysphagia',
            frequencyWord='uncommon',
            tableLocation='Table 1',
            tableNumber='Table 1',
            treatmentDescription=pooled,
            smpcId='P1#1',
        ),
    ]
    rows = summary(
        contexts, inn='ibandronic acid', read=regimens(alone=True, partners=[]), types={pooled: ('pooled', [])}
    )
    row = rows.filter(pl.col('adverseEvent') == 'Dysphagia').row(0, named=True)
    assert (row['attribution'], row['frequencyCategory']) == ('product', 'uncommon')


def test_a_grade_3_4_band_never_sets_the_headline():
    # Revlimid: herpes zoster is common only in Table 1's grade 3-4 column; Table 6 lists it, not known, in a member
    # of "Viral infections, including …"; a severity-restricted band never heads the row (D41)
    viral = 'Viral infections, including herpes zoster and hepatitis B virus reactivation'
    contexts = [
        ctx(
            '28',
            'Herpes zoster',
            frequencyWord='common',
            severity='Grade 3-4',
            source='clinical_trial',
            tableLocation='Table 1',
            tableNumber='Table 1',
            treatmentDescription='lenalidomide maintenance therapy',
            evidenceQuote='Herpes zoster◊',
        ),
        ctx(
            '37',
            'Herpes zoster',
            frequencyWord='not known',
            eventRole='manifestation',
            parentEvent='Viral infections',
            source='postmarketing',
            tableLocation='Table 6',
            tableNumber='Table 6',
            treatmentDescription='patients treated with lenalidomide',
            evidenceQuote=viral,
        ),
    ]
    rows = summary(contexts, inn='lenalidomide', read=regimens(alone=True, partners=[]))
    row = rows.filter(pl.col('adverseEvent') == 'Herpes zoster').row(0, named=True)
    assert row['attribution'] == 'product'
    assert row['frequencyCategory'] != 'common'
    assert row['frequencyCategory'] == 'not known'
