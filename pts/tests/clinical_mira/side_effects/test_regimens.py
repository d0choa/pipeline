import itertools
import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import polars as pl
import pytest
from otter.config.model import Config

from pts.transformers.clinical_mira.side_effects import extract
from pts.transformers.clinical_mira.side_effects.regimens import (
    PARTNER_CLASSES,
    brand_names,
    canonical_partner,
    canonical_partners,
    component_alone,
    listed_regimens,
    names_a_component,
    read_main_regimens,
    regimen_candidate,
    regimen_texts,
    type_regimen,
    type_regimens,
)
from pts.transformers.clinical_mira.side_effects.schemas import load_prompt
from pts.transformers.clinical_mira.side_effects.terms import abbreviates
from pts.transformers.clinical_mira.side_effects.units import Unit


@pytest.mark.parametrize(
    ('text', 'expected'),
    [
        (None, ('unstated', [])),
        ('monotherapy', ('alone', [])),
        ('pembrolizumab monotherapy', ('alone', [])),
        ('in combination with axitinib', ('combination', ['axitinib'])),
        ('in combination with letrozole or fulvestrant', ('combination', ['fulvestrant', 'letrozole'])),
        ('with dexamethasone', ('combination', ['dexamethasone'])),
        ('placebo', ('comparator', [])),
        ('comparator: methotrexate alone', ('comparator', [])),
        ('pooled safety analysis', ('pooled', [])),
        # a procedure is no partner: no sequence (Task 12f; this case was a sequence before)
        ('followed by allogeneic HSCT', None),
        ('followed by docetaxel', ('sequence', [])),
        ('pembrolizumab use before and after allogeneic HSCT', ('alone', [])),
        (
            'nivolumab 240 mg every 2 weeks in combination with cabozantinib 40 mg once daily',
            ('combination', ['cabozantinib']),
        ),
        ('in combination with enfortumab vedotin', ('combination', ['enfortumab vedotin'])),
    ],
)
def test_type_regimen(text, expected):
    assert type_regimen(text, ['pembrolizumab']) == expected


def test_own_substance_is_not_a_partner():
    assert type_regimen('palbociclib plus letrozole', ['palbociclib']) == ('combination', ['letrozole'])


def test_own_substance_compared_case_insensitively():
    assert type_regimen('Palbociclib plus Letrozole', ['PALBOCICLIB']) == ('combination', ['letrozole'])


@pytest.mark.parametrize(
    'text',
    [
        'with chemotherapy, RT or CRT',
        'when added to metformin alone',
        'patients with imatinib-resistant or intolerant CML in chronic phase',
        'Polivy plus R-CHP arm',
    ],
)
def test_undecided_wording_returns_none(text):
    assert type_regimen(text, ['pembrolizumab']) is None


def test_canonical_partner():
    assert canonical_partner('Cabozantinib 40 mg once daily (N=12) arm') == 'cabozantinib'


def test_treated_with_own_substance_is_alone():
    assert type_regimen('patients treated with atazanavir', ['atazanavir']) == ('alone', [])


@pytest.mark.parametrize(
    ('text', 'substances', 'expected'),
    [
        ('patients receiving selpercatinib (N=1188)', ['selpercatinib'], ('alone', [])),
        ('patients receiving palbociclib', ['palbociclib'], ('alone', [])),
        ('Adult patients receiving palbociclib', ['palbociclib'], ('alone', [])),
        (
            'patients receiving talazoparib in combination with enzalutamide',
            ['talazoparib'],
            ('combination', ['enzalutamide']),
        ),
        ('patients receiving chemotherapy', ['palbociclib'], ('pooled', [])),
        ('patients receiving talazoparib in these clinical studies', ['talazoparib'], ('pooled', [])),
    ],
)
def test_patients_receiving_own_substance_is_alone(text, substances, expected):
    assert type_regimen(text, substances) == expected


@pytest.mark.parametrize(
    ('text', 'expected'),
    [
        ('With dexamethasone', ('combination', ['dexamethasone'])),
        ('Combination with axitinib', ('combination', ['axitinib'])),
        ('Plus letrozole', ('combination', ['letrozole'])),
        ('patients receiving pembrolizumab in combination with axitinib', ('combination', ['axitinib'])),
        ('patients receiving pembrolizumab', ('alone', [])),
        ('tofacitinib 5 mg twice daily', ('alone', [])),
        ('ticagrelor', ('alone', [])),
    ],
)
def test_case_receiving_and_own_substance(text, expected):
    assert type_regimen(text, ['pembrolizumab', 'tofacitinib', 'ticagrelor']) == expected


@pytest.mark.parametrize('text', ['with food', 'With a meal', 'with alcohol', 'with low dose'])
def test_non_drug_partner_returns_none(text):
    assert type_regimen(text, ['pembrolizumab']) is None


class FakeBatches:
    """Message Batches stand-in answering each request with ``answer(request_text)``; ``None`` makes it fail."""

    def __init__(self, answer: Callable[[str], dict | None]) -> None:
        self.answer = answer
        self.created: list[list[dict]] = []

    def create(self, *, requests: list[dict]) -> SimpleNamespace:
        self.created.append(requests)
        return SimpleNamespace(id=f'batch_{len(self.created)}', processing_status='ended')

    def retrieve(self, batch_id: str) -> SimpleNamespace:
        return SimpleNamespace(id=batch_id, processing_status='ended', request_counts=SimpleNamespace(processing=0))

    def results(self, batch_id: str):
        for request in self.created[int(batch_id.split('_')[1]) - 1]:
            body = self.answer(request['params']['messages'][0]['content'][-1]['text'])
            if body is None:
                yield SimpleNamespace(custom_id=request['custom_id'], result=SimpleNamespace(type='expired'))
                continue
            message = SimpleNamespace(
                stop_reason='end_turn',
                content=[SimpleNamespace(type='text', text=json.dumps(body))],
                usage=SimpleNamespace(
                    input_tokens=10, output_tokens=5, cache_read_input_tokens=0, cache_creation_input_tokens=0
                ),
            )
            yield SimpleNamespace(
                custom_id=request['custom_id'], result=SimpleNamespace(type='succeeded', message=message)
            )

    @property
    def sent(self) -> list[str]:
        return [r['params']['messages'][0]['content'][-1]['text'] for batch in self.created for r in batch]


def _client(batches: FakeBatches) -> Any:
    return SimpleNamespace(messages=SimpleNamespace(batches=batches))


def _config(tmp_path: Path) -> Config:
    return Config(step='test', steps=['test'], work_path=tmp_path / 'work')


@pytest.fixture(autouse=True)
def _distinct_run_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    counter = itertools.count()
    monkeypatch.setattr(extract, 'new_run_id', lambda snapshot: f'{snapshot}-{next(counter)}')


def _unit(product: str, page: int, smpc: str = 'smpc-1') -> Unit:
    return Unit(
        unit_key=f'{smpc}-{page}',
        ema_product_number=product,
        smpc_id=smpc,
        page=page,
        pdf=b'',
        page_text=f'text of {product} page {page}',
        has_context=False,
    )


PRODUCTS = pl.DataFrame({
    'emaProductNumber': ['EMEA/H/C/000001', 'EMEA/H/C/000002'],
    'inn': ['palbociclib', 'pembrolizumab; lenvatinib'],
})


def _contexts(rows: list[tuple[str, int, str | None, str | None]]) -> pl.DataFrame:
    return pl.DataFrame(
        {
            'emaProductNumber': [r[0] for r in rows],
            'smpcId': ['smpc-1'] * len(rows),
            'page': [r[1] for r in rows],
            'treatmentDescription': [r[2] for r in rows],
            'tableLocation': [r[3] for r in rows],
        },
        schema={
            'emaProductNumber': pl.String,
            'smpcId': pl.String,
            'page': pl.Int64,
            'treatmentDescription': pl.String,
            'tableLocation': pl.String,
        },
    )


def _read(units, contexts, tmp_path, answer, products=PRODUCTS):
    batches = FakeBatches(answer)
    result = read_main_regimens(
        units,
        products,
        contexts,
        store_uri=str(tmp_path / 'store'),
        snapshot='snap',
        config=_config(tmp_path),
        client=_client(batches),
    )
    return result, batches


def _alone(_text: str) -> dict:
    return {'has_drug_alone_data': True, 'main_regimen': 'ignored', 'partners': [], 'regimen_columns': []}


def test_main_regimen_read_only_for_products_with_treatments(tmp_path: Path) -> None:
    units = [_unit('EMEA/H/C/000001', 4), _unit('EMEA/H/C/000002', 4)]
    contexts = _contexts([
        ('EMEA/H/C/000001', 4, 'palbociclib plus letrozole', None),
        ('EMEA/H/C/000002', 4, None, None),
    ])

    result, batches = _read(units, contexts, tmp_path, _alone)

    assert result['emaProductNumber'].to_list() == ['EMEA/H/C/000001']
    assert len(batches.sent) == 1
    assert 'EMEA/H/C/000002' not in batches.sent[0]


def test_main_regimen_input_is_first_unit_and_table_units(tmp_path: Path) -> None:
    product = 'EMEA/H/C/000001'
    units = [_unit(product, page) for page in (7, 4, 5, 6, 8, 9, 10, 11, 12)]
    contexts = _contexts([
        (product, 4, 'palbociclib plus letrozole', None),
        (product, 5, None, None),
        *[(product, page, None, 'Table 4') for page in (6, 7, 8, 9, 10, 11, 12)],
    ])

    _, batches = _read(units, contexts, tmp_path, _alone)

    sent = batches.sent[0]
    for page in (4, 6, 7, 8, 9, 10):  # the first unit, then five table units in page order
        assert f'text of {product} page {page}' in sent
    for page in (5, 11, 12):
        assert f'text of {product} page {page}\n' not in sent + '\n'
    assert sent.index('page 4') < sent.index('page 6') < sent.index('page 10')


def test_studied_with_null_when_drug_alone_data(tmp_path: Path) -> None:
    units = [_unit('EMEA/H/C/000001', 4), _unit('EMEA/H/C/000002', 4)]
    contexts = _contexts([
        ('EMEA/H/C/000001', 4, 'palbociclib alone', None),
        ('EMEA/H/C/000002', 4, 'pembrolizumab plus lenvatinib', None),
    ])

    def answer(text: str) -> dict:
        if 'EMEA/H/C/000001' in text:
            return _alone(text)
        return {
            'has_drug_alone_data': False,
            'main_regimen': 'pembrolizumab in combination with lenvatinib',
            'partners': ['Lenvatinib'],
            'regimen_columns': ['KEYNOTE-775'],
        }

    result, _ = _read(units, contexts, tmp_path, answer)

    rows = {r['emaProductNumber']: r for r in result.to_dicts()}
    assert rows['EMEA/H/C/000001']['hasDrugAloneData'] is True
    assert rows['EMEA/H/C/000001']['studiedWith'] is None
    assert rows['EMEA/H/C/000002']['studiedWith'] == 'pembrolizumab in combination with lenvatinib'
    assert rows['EMEA/H/C/000002']['studiedWithPartners'] == ['lenvatinib']
    assert rows['EMEA/H/C/000002']['regimenColumns'] == ['KEYNOTE-775']
    assert all(r['regimenReadError'] is None for r in rows.values())


def test_failed_read_leaves_error_not_raise(tmp_path: Path) -> None:
    units = [_unit('EMEA/H/C/000001', 4)]
    contexts = _contexts([('EMEA/H/C/000001', 4, 'palbociclib plus letrozole', None)])

    result, _ = _read(units, contexts, tmp_path, lambda _text: None)

    row = result.to_dicts()[0]
    assert row['regimenReadError'] is not None
    assert row['hasDrugAloneData'] is None
    assert row['studiedWith'] is None
    assert row['studiedWithPartners'] is None
    assert row['regimenColumns'] is None


def test_typing_pass_only_for_rule_misses(tmp_path: Path) -> None:
    contexts = _contexts([
        ('EMEA/H/C/000001', 4, 'palbociclib plus letrozole', None),  # rules decide: combination
        ('EMEA/H/C/000001', 4, 'palbociclib alone', None),  # rules decide: alone
        ('EMEA/H/C/000001', 5, 'Fulvestrant-based regimen', None),  # rules miss
        ('EMEA/H/C/000001', 5, None, None),  # no treatment: no row
    ])
    batches = FakeBatches(lambda _text: {'regimen_type': 'combination', 'partners': ['Fulvestrant']})

    result = type_regimens(
        regimen_texts(contexts),
        PRODUCTS,
        store_uri=str(tmp_path / 'store'),
        snapshot='snap',
        config=_config(tmp_path),
        client=_client(batches),
    )

    assert len(batches.sent) == 1
    assert 'Fulvestrant-based regimen' in batches.sent[0]
    rows = {r['text']: r for r in result.to_dicts()}
    assert set(rows) == {'palbociclib plus letrozole', 'palbociclib alone', 'Fulvestrant-based regimen'}
    assert rows['palbociclib plus letrozole']['regimenType'] == 'combination'
    assert rows['palbociclib alone']['regimenType'] == 'alone'
    assert rows['Fulvestrant-based regimen']['regimenType'] == 'combination'
    assert rows['Fulvestrant-based regimen']['regimenPartners'] == ['fulvestrant']


def test_single_substance_never_component(tmp_path: Path) -> None:
    contexts = _contexts([('EMEA/H/C/000001', 4, 'Fulvestrant-based regimen', None)])
    batches = FakeBatches(lambda _text: {'regimen_type': 'combination', 'partners': ['Palbociclib', 'Fulvestrant']})

    result = type_regimens(
        regimen_texts(contexts),
        PRODUCTS,
        store_uri=str(tmp_path / 'store'),
        snapshot='snap',
        config=_config(tmp_path),
        client=_client(batches),
    )

    assert result['regimenPartners'].to_list() == [['fulvestrant']]


def test_records_reused(tmp_path: Path) -> None:
    units = [_unit('EMEA/H/C/000001', 4)]
    contexts = _contexts([('EMEA/H/C/000001', 4, 'Fulvestrant-based regimen', None)])

    first, batches = _read(units, contexts, tmp_path, _alone)
    second, again = _read(units, contexts, tmp_path, _alone)
    typed = FakeBatches(lambda _text: {'regimen_type': 'combination', 'partners': []})
    kwargs = {'store_uri': str(tmp_path / 'store'), 'snapshot': 'snap', 'config': _config(tmp_path)}
    type_regimens(regimen_texts(contexts), PRODUCTS, client=_client(typed), **kwargs)
    type_regimens(regimen_texts(contexts), PRODUCTS, client=_client(again), **kwargs)

    assert len(batches.sent) == 1
    assert second.equals(first)
    assert typed.sent and len(again.sent) == 0


def test_changed_page_text_sends_a_new_request(tmp_path: Path) -> None:
    contexts = _contexts([('EMEA/H/C/000001', 4, 'palbociclib plus letrozole', None)])
    _, first = _read([_unit('EMEA/H/C/000001', 4)], contexts, tmp_path, _alone)
    updated = replace(_unit('EMEA/H/C/000001', 4), page_text='revised text')
    _, second = _read([updated], contexts, tmp_path, _alone)

    assert len(first.sent) == 1
    assert len(second.sent) == 1
    assert 'revised text' in second.sent[0]


def test_failed_typing_leaves_error(tmp_path: Path) -> None:
    contexts = _contexts([('EMEA/H/C/000001', 4, 'Fulvestrant-based regimen', None)])

    result = type_regimens(
        regimen_texts(contexts),
        PRODUCTS,
        store_uri=str(tmp_path / 'store'),
        snapshot='snap',
        config=_config(tmp_path),
        client=_client(FakeBatches(lambda _text: None)),
    )

    row = result.to_dicts()[0]
    assert row['regimenType'] is None
    assert row['regimenTypeError'] is not None


def test_main_regimen_prompt_asks_for_the_short_form() -> None:
    prompt = load_prompt('main_regimen')
    assert '"with melphalan and prednisone"' in prompt
    assert '"with letrozole or fulvestrant"' in prompt


@pytest.mark.parametrize(
    ('text', 'substances'),
    [
        ('Raltegravir (alone or in combination with other ART)', ['raltegravir']),
        ('nivolumab as monotherapy or in combination with ipilimumab', ['nivolumab']),
        ('trametinib as monotherapy and in combination with dabrafenib', ['trametinib']),
        ('ramucirumab as a single agent or in combination with cytotoxic chemotherapy', ['ramucirumab']),
        ('tenofovir disoproxil alone or in combination with other antiretrovirals', ['tenofovir disoproxil']),
        ('with or without dexamethasone', ['thalidomide']),
        ('atazanavir, with or without ritonavir', ['atazanavir']),
        ('raltegravir alone or with other ART', ['raltegravir']),
    ],
)
def test_alone_or_in_combination_is_pooled(text, substances):
    assert type_regimen(text, substances) == ('pooled', [])


@pytest.mark.parametrize(
    ('text', 'substances'),
    [
        # a definite partner beside the alternative
        ('Combination with ipilimumab (with or without chemotherapy)', ['nivolumab']),
        ('Calquence in combination with venetoclax with or without obinutuzumab', ['acalabrutinib']),
        # another drug that is not the product's
        ('insulin (with or without metformin)', ['lixisenatide']),
    ],
)
def test_alternative_beside_another_drug_is_left_to_the_typing_pass(text, substances):
    assert type_regimen(text, substances) is None


def test_alone_and_combination_cues_alone_are_unchanged():
    assert type_regimen('monotherapy', ['nivolumab']) == ('alone', [])
    assert type_regimen('in combination with ipilimumab', ['nivolumab']) == ('combination', ['ipilimumab'])


KAFTRIO = ['ivacaftor', 'tezacaftor', 'elexacaftor']


def test_iva_is_ivacaftor():
    assert canonical_partners(['iva'], KAFTRIO, ['ivacaftor']) == ['ivacaftor']


@pytest.mark.parametrize(
    ('token', 'substance', 'expected'),
    [
        ('iva', 'ivacaftor', True),
        ('IVA', 'ivacaftor', True),
        ('elx', 'elexacaftor', True),
        ('tez', 'tezacaftor', True),
        # the first letter must be the substance's
        ('tez', 'ivacaftor', False),
        # the letters in the name's order
        ('avi', 'ivacaftor', False),
        # 2-4 letters only
        ('i', 'ivacaftor', False),
        ('ivacaf', 'ivacaftor', False),
        ('i-a', 'ivacaftor', False),
    ],
)
def test_abbreviates(token, substance, expected):
    assert abbreviates(token, substance) is expected


def test_abbreviation_only_of_own_substances():
    assert canonical_partners(['tez'], ['ivacaftor'], None) == ['tez']


def test_partners_keep_other_names_sorted_and_unique():
    assert canonical_partners(['tez', 'elx', 'elexacaftor', 'dexamethasone'], KAFTRIO, None) == [
        'dexamethasone',
        'elexacaftor',
        'tezacaftor',
    ]


@pytest.mark.parametrize('word', ['endocrine', 'endocrine therapy', 'hormonal therapy'])
def test_class_word_becomes_the_main_regimen_s_members(word):
    assert canonical_partners([word], ['palbociclib'], ['fulvestrant', 'letrozole']) == ['fulvestrant', 'letrozole']


def test_aromatase_inhibitors_are_not_fulvestrant():
    main = ['anastrozole', 'fulvestrant', 'letrozole']
    assert canonical_partners(['aromatase inhibitors', 'fulvestrant'], ['abemaciclib'], main) == main
    assert canonical_partners(['aromatase inhibitor'], ['ribociclib'], ['fulvestrant']) == ['aromatase inhibitor']


@pytest.mark.parametrize('main', [None, [], ['dexamethasone']])
def test_class_word_sharing_no_member_with_the_main_regimen_stays(main):
    assert canonical_partners(['endocrine'], ['palbociclib'], main) == ['endocrine']


def test_partner_classes_hold_the_aromatase_inhibitors():
    assert PARTNER_CLASSES['aromatase inhibitors'] == frozenset({'letrozole', 'anastrozole', 'exemestane'})
    assert PARTNER_CLASSES['endocrine therapy'] >= {'fulvestrant', 'tamoxifen', 'letrozole'}


@pytest.mark.parametrize(
    'text',
    [
        'Very common',
        'not known',
        'Frequency',
        'Frequency category',
        'Grade 3-4',
        'All grades',
        'N=909',
        '(n = 2,900)',
        '12.7%',
        'MedDRA System Organ Class',
        'Adverse reactions',
        'Adverse reaction',
        None,
    ],
)
def test_regimen_candidate_skips_bands_and_grades(text):
    assert regimen_candidate(text) is False


@pytest.mark.parametrize(
    'text',
    [
        'Atezolizumab monotherapy',
        'capecitabine monotherapy',
        'SPRYCEL used as single-agent therapy',
        'Table 5 Summary of related ADRs reported in patients treated with capecitabine monotherapy',
        # Kalydeco's dagger footnote
        (
            'Adverse reaction and frequency reported from clinical studies with ivacaftor in combination with '
            'ivacaftor/tezacaftor/elexacaftor.'
        ),
    ],
)
def test_regimen_candidate_keeps_treatments(text):
    assert regimen_candidate(text) is True


@pytest.mark.parametrize(
    ('text', 'substances', 'expected'),
    [
        # Akynzeo: one of its two substances given alone
        ('Cases of serotonin syndrome have reported with palonosetron alone.', ['netupitant', 'palonosetron'], True),
        # Orkambi's footnote, ivacaftor without lumacaftor
        (
            'Adverse reactions and frequencies observed in patients in clinical studies with ivacaftor monotherapy.',
            ['lumacaftor', 'ivacaftor'],
            True,
        ),
        # Kaftrio's caption names IVA monotherapy beside its own regimens: a component by its abbreviation
        ('IVA monotherapy', KAFTRIO, True),
        (
            (
                'Table 4 reflects adverse reactions observed with IVA/TEZ/ELX in combination with IVA, TEZ/IVA in '
                'combination with IVA, and IVA monotherapy.'
            ),
            KAFTRIO,
            False,
        ),
        # Kyinsu's footnote: monotherapy with one substance
        (
            'Investigations; Common column; footnote 7 (monotherapy with subcutaneous semaglutide)',
            ['insulin icodec', 'semaglutide'],
            True,
        ),
        # the rules-only rebuild of the v10 snapshot: monotherapy of the product beside its comparator (Inaqovi), and
        # every regimen of a table, whose IVA is no substance of the product (Alyftrek)
        (
            'AML monotherapy (N=80), AML combination therapy (N=189) or IV decitabine',
            ['cedazuridine', 'decitabine'],
            False,
        ),
        (
            'D-IVA/TEZ/VNZ, TEZ/IVA in combination with IVA, and IVA monotherapy',
            ['deutivacaftor', 'tezacaftor', 'vanzacaftor'],
            False,
        ),
        # a lower-case word is not an abbreviation ("per" has palonosetron's letters in order)
        ('per protocol monotherapy', ['netupitant', 'palonosetron'], False),
        # no alone, monotherapy or single-agent
        ('ivacaftor in combination with tezacaftor/ivacaftor', KAFTRIO, False),
        # a product with one substance has no component
        ('ivacaftor monotherapy', ['ivacaftor'], False),
    ],
)
def test_component_alone(text, substances, expected):
    assert component_alone(text, substances) is expected


TEXTS = {'emaProductNumber': pl.String, 'text': pl.String}


def test_regimen_texts_are_every_level_s_candidate_texts_once():
    contexts = pl.DataFrame(
        [
            {
                'emaProductNumber': 'EMEA/H/C/000001',
                'treatmentDescription': 'palbociclib plus letrozole',
                'footnoteText': None,
                'columnText': 'Grade 3-4',
                'captionText': 'IBRANCE plus letrozole or fulvestrant',
                'headingText': None,
                'sectionText': 'palbociclib plus letrozole',
                'rowFootnotes': [{'marker': '*', 'text': 'Fulvestrant-based regimen', 'page': 4}],
            },
            {
                'emaProductNumber': 'EMEA/H/C/000001',
                'treatmentDescription': None,
                'footnoteText': None,
                'columnText': 'Very common',
                'captionText': 'IBRANCE plus letrozole or fulvestrant',
                'headingText': None,
                'sectionText': None,
                'rowFootnotes': [],
            },
        ],
        schema_overrides={'footnoteText': pl.String, 'headingText': pl.String},
    )
    defaults = pl.DataFrame(
        {'emaProductNumber': ['EMEA/H/C/000001'], 'mainRegimenText': ['with letrozole'], 'indicationText': [None]},
        schema={'emaProductNumber': pl.String, 'mainRegimenText': pl.String, 'indicationText': pl.String},
    )

    texts = regimen_texts(contexts, defaults)

    assert texts.schema == pl.Schema(TEXTS)
    assert texts['text'].to_list() == [
        'palbociclib plus letrozole',
        'Fulvestrant-based regimen',
        'IBRANCE plus letrozole or fulvestrant',
        'with letrozole',
    ]
    assert regimen_texts(_contexts([]))['text'].to_list() == []


def test_stored_typings_reused(tmp_path: Path) -> None:
    """A text typed as a context's treatment is not sent again when a caption states it: the record text is the
    treatment's."""
    contexts = _contexts([('EMEA/H/C/000001', 4, 'Fulvestrant-based regimen', None)])
    kwargs = {'store_uri': str(tmp_path / 'store'), 'snapshot': 'snap', 'config': _config(tmp_path)}
    first = FakeBatches(lambda _text: {'regimen_type': 'combination', 'partners': ['Fulvestrant']})
    type_regimens(regimen_texts(contexts), PRODUCTS, client=_client(first), **kwargs)
    caption = contexts.with_columns(
        treatmentDescription=pl.lit(None, dtype=pl.String), captionText=pl.lit('Fulvestrant-based regimen')
    )
    again = FakeBatches(lambda _text: None)

    result = type_regimens(regimen_texts(caption), PRODUCTS, client=_client(again), **kwargs)

    assert len(first.sent) == 1
    assert again.sent == []
    assert result.select('text', 'regimenType', 'regimenPartners').rows() == [
        ('Fulvestrant-based regimen', 'combination', ['fulvestrant'])
    ]


SUSTIVA_MAIN = ['nucleoside reverse transcriptase inhibitors', 'protease inhibitors']


def test_acronym_of_a_main_regimen_partner_is_that_partner():
    # Sustiva p22 "efavirenz in combination with PIs and/or NRTIs" against the spelled-out main regimen
    assert type_regimen('efavirenz in combination with PIs and/or NRTIs', ['efavirenz']) == (
        'combination',
        ['nrtis', 'pis'],
    )
    assert canonical_partners(['nrtis', 'pis'], ['efavirenz'], SUSTIVA_MAIN) == SUSTIVA_MAIN


@pytest.mark.parametrize('token', ['nrti', 'NRTIs', 'pi'])
def test_acronym_needs_a_main_regimen_partner_of_several_words(token):
    assert canonical_partners([token], ['efavirenz'], ['nucleoside', 'protease']) == [token]


def test_acronym_of_no_main_regimen_partner_stays():
    assert canonical_partners(['nnrtis'], ['efavirenz'], SUSTIVA_MAIN) == ['nnrtis']


@pytest.mark.parametrize(
    ('text', 'substances', 'brands'),
    [
        ('Adverse drug reactions identified with Tecartus', ['brexucabtagene autoleucel'], ['Tecartus']),
        ('Table 4: Adverse reactions with Paxlovid', ['nirmatrelvir', 'ritonavir'], ['Paxlovid']),
        (
            'Adverse reactions with Trixeo',
            ['formoterol', 'glycopyrronium bromide', 'budesonide'],
            ['Trixeo Aerosphere'],
        ),
    ],
)
def test_brand_named_as_the_only_partner_states_no_regimen(text, substances, brands):
    # the addendum's I2 replaces P3's 'alone': naming the product is not a drug-alone statement
    unnamed = type_regimen(text, substances)
    assert unnamed is not None
    assert unnamed[0] == 'combination'
    assert type_regimen(text, substances, brands) == ('unstated', [])


def test_brand_beside_another_partner_is_not_dropped():
    assert type_regimen('Tecartus in combination with rituximab', ['brexucabtagene autoleucel'], ['Tecartus']) == (
        'combination',
        ['rituximab'],
    )


def test_brand_reaches_the_typing_rules(tmp_path: Path) -> None:
    products = pl.DataFrame({
        'emaProductNumber': ['P1'],
        'inn': ['brexucabtagene autoleucel'],
        'medicineName': ['Tecartus'],
    })
    pairs = pl.DataFrame({'emaProductNumber': ['P1'], 'text': ['Adverse drug reactions identified with Tecartus']})
    config = Config(step='t', steps=['t'], work_path=tmp_path)
    typed = type_regimens(pairs, products, store_uri=str(tmp_path / 'store'), snapshot='s', config=config)
    assert typed.select('regimenType', 'regimenPartners').row(0) == ('unstated', [])


@pytest.mark.parametrize(
    ('name', 'brands'),
    [
        ('Myocet liposomal (previously Myocet)', ['myocet liposomal', 'myocet']),
        ('Trixeo Aerosphere', ['trixeo aerosphere', 'trixeo']),
        (None, []),
    ],
)
def test_brand_names(name, brands):
    assert brand_names(name) == brands


AKYNZEO = ['netupitant', 'palonosetron']


@pytest.mark.parametrize(
    ('text', 'expected'),
    [
        # Akynzeo's "Description of selected adverse reactions": a sub-heading and sentences on one substance
        ('Palonosetron:', True),
        ('oral palonosetron', True),
        ('intravenous palonosetron', True),
        ('palonosetron 0.75 mg', True),
        # the product itself
        ('Netupitant and palonosetron combinate capsule', False),
        ('Akynzeo', False),
        ('netupitant/palonosetron', False),
    ],
)
def test_names_a_component(text, expected):
    assert names_a_component(text, AKYNZEO, ['Akynzeo']) is expected


def test_names_a_component_needs_a_fixed_combination():
    assert names_a_component('oral palonosetron', ['palonosetron'], []) is False


@pytest.mark.parametrize(
    ('text', 'own', 'expected'),
    [
        # Revlimid Table 2 footnote ◊: each regimen repeats its cue
        (
            (
                'Adverse reactions reported as serious in clinical trials in patients with multiple myeloma treated '
                'with lenalidomide in combination with dexamethasone, or with melphalan and prednisone'
            ),
            ['lenalidomide'],
            ('combination', ['dexamethasone', 'melphalan', 'prednisone']),
        ),
        # Kalydeco p15 Table 4: the arm of the product's own combination
        (
            'ivacaftor/tezacaftor/elexacaftor-treated patients',
            ['ivacaftor'],
            ('combination', ['elexacaftor', 'tezacaftor']),
        ),
        ('lenalidomide/rituximab treated patients', ['lenalidomide'], ('combination', ['rituximab'])),
        # the product alone is left to the typing pass
        ('lenalidomide-treated patients', ['lenalidomide'], None),
    ],
)
def test_regimens_named_in_a_footnote_or_an_arm(text, own, expected):
    assert type_regimen(text, own) == expected


@pytest.mark.parametrize(
    ('text', 'substances', 'expected'),
    [
        (
            (
                'Table 4 reflects adverse reactions observed with IVA/TEZ/ELX in combination with IVA, TEZ/IVA in '
                'combination with IVA, and IVA monotherapy.'
            ),
            ['ivacaftor', 'tezacaftor', 'elexacaftor'],
            [
                'Table 4 reflects adverse reactions observed with IVA/TEZ/ELX in combination with IVA',
                'TEZ/IVA in combination with IVA',
                'IVA monotherapy',
            ],
        ),
        # one regimen with two partners
        ('lenalidomide in combination with melphalan and prednisone', ['lenalidomide'], []),
        # Capecitabine Table 6: a table of combination reactions, compared to monotherapy
        (
            (
                'Summary of related ADRs reported in patients treated with capecitabine in combination treatment in '
                'addition to those seen with capecitabine monotherapy or seen at a higher frequency grouping compared '
                'to capecitabine monotherapy'
            ),
            ['capecitabine'],
            [],
        ),
    ],
)
def test_listed_regimens(text, substances, expected):
    assert listed_regimens(text, substances) == expected
