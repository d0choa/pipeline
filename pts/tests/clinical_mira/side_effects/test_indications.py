from pathlib import Path

import polars as pl

from pts.transformers.clinical_mira.side_effects import indications
from pts.transformers.clinical_mira.side_effects.indications import (
    indication_revision,
    merge_indications,
    read_indications,
    unbacked_drug_alone,
)
from tests.clinical_mira.side_effects.test_regimens import FakeBatches, _client, _config, _distinct_run_ids  # noqa: F401

MYOCET = 'EMEA/H/C/000297'
KEYTRUDA = 'EMEA/H/C/003820'
THALIDOMIDE = 'EMEA/H/C/000823'
THIOTEPA_RIEMSER = 'EMEA/H/C/005434'
PRODUCTS = pl.DataFrame({
    'emaProductNumber': [MYOCET, KEYTRUDA, THALIDOMIDE, THIOTEPA_RIEMSER],
    'inn': ['doxorubicin hydrochloride', 'pembrolizumab', 'thalidomide', 'thiotepa'],
})
MYOCET_TEXT = (
    '4.1 Therapeutic indications Myocet liposomal, in combination with cyclophosphamide, is indicated for the first '
    'line treatment of metastatic breast cancer in adult women.'
)
KEYTRUDA_TEXT = (
    '4.1 Therapeutic indications Melanoma KEYTRUDA as monotherapy is indicated for the treatment of adults and '
    'adolescents aged 12 years and older with advanced (unresectable or metastatic) melanoma.'
)
REGIMEN_SCHEMA = {
    'emaProductNumber': pl.String,
    'hasDrugAloneData': pl.Boolean,
    'studiedWith': pl.String,
    'studiedWithPartners': pl.List(pl.String),
    'regimenColumns': pl.List(pl.String),
    'regimenReadError': pl.String,
}


def _cyclophosphamide(_text: str) -> dict:
    return {'combination_only': True, 'regimen': 'with cyclophosphamide', 'partners': ['cyclophosphamide']}


def _monotherapy(_text: str) -> dict:
    return {'combination_only': False, 'regimen': None, 'partners': []}


def _read(texts, tmp_path, answer):
    batches = FakeBatches(answer)
    result = read_indications(
        texts,
        PRODUCTS,
        store_uri=str(tmp_path / 'store'),
        snapshot='snap',
        config=_config(tmp_path),
        client=_client(batches),
    )
    return result, batches


def _regimens(rows: list[dict]) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=REGIMEN_SCHEMA)


KEYTRUDA_READ = {
    'emaProductNumber': KEYTRUDA,
    'hasDrugAloneData': True,
    'studiedWith': None,
    'studiedWithPartners': [],
    'regimenColumns': [],
    'regimenReadError': None,
}


def test_no_indication_sends_nothing(tmp_path: Path) -> None:
    result, batches = _read({MYOCET: None}, tmp_path, _cyclophosphamide)
    assert batches.sent == []
    assert result.is_empty()
    assert result.columns == [
        'emaProductNumber',
        'indicationCombinationOnly',
        'indicationMonotherapyOnly',
        'indicationRegimen',
        'indicationPartners',
        'indicationReadError',
    ]


def test_request_holds_the_substances_and_the_section(tmp_path: Path) -> None:
    _, batches = _read({MYOCET: MYOCET_TEXT}, tmp_path, _cyclophosphamide)
    assert len(batches.sent) == 1
    assert 'Active substances: doxorubicin hydrochloride' in batches.sent[0]
    assert MYOCET_TEXT in batches.sent[0]


def test_myocet_adds_studied_with(tmp_path: Path) -> None:
    indications, _ = _read({MYOCET: MYOCET_TEXT}, tmp_path, _cyclophosphamide)
    merged = merge_indications(_regimens([KEYTRUDA_READ]), indications)
    myocet = merged.filter(pl.col('emaProductNumber') == MYOCET).to_dicts()[0]
    assert myocet['studiedWith'] == 'with cyclophosphamide'
    assert myocet['studiedWithPartners'] == ['cyclophosphamide']
    assert myocet['hasDrugAloneData'] is False
    assert merged.filter(pl.col('emaProductNumber') == KEYTRUDA).select(*REGIMEN_SCHEMA).to_dicts() == [KEYTRUDA_READ]


def test_not_combination_only_changes_nothing(tmp_path: Path) -> None:
    unread = {**KEYTRUDA_READ, 'emaProductNumber': MYOCET, 'hasDrugAloneData': None, 'studiedWithPartners': None}
    regimens = _regimens([KEYTRUDA_READ, unread])
    indications, _ = _read({KEYTRUDA: KEYTRUDA_TEXT, MYOCET: MYOCET_TEXT}, tmp_path, _monotherapy)
    assert indications.sort('emaProductNumber')['indicationCombinationOnly'].to_list() == [False, False]
    merged = merge_indications(regimens, indications)
    assert (
        merged.select(*REGIMEN_SCHEMA).sort('emaProductNumber').to_dicts()
        == regimens.sort('emaProductNumber').to_dicts()
    )


def test_combination_only_keeps_the_regimen_read(tmp_path: Path) -> None:
    # Thalidomide BMS: its 4.8 rates are for melphalan and prednisone; its 4.1 names bortezomib and dexamethasone too
    read = {
        'emaProductNumber': THALIDOMIDE,
        'hasDrugAloneData': False,
        'studiedWith': 'with melphalan and prednisone',
        'studiedWithPartners': ['melphalan', 'prednisone'],
        'regimenColumns': [],
        'regimenReadError': None,
    }
    indications, _ = _read(
        {THALIDOMIDE: '4.1 Therapeutic indications Thalidomide BMS in combination with melphalan and prednisone'},
        tmp_path,
        lambda _text: {
            'combination_only': True,
            'regimen': 'with melphalan and prednisone or with bortezomib and dexamethasone',
            'partners': ['melphalan', 'prednisone', 'bortezomib', 'dexamethasone'],
        },
    )
    merged = merge_indications(_regimens([read]), indications).to_dicts()[0]
    assert merged['studiedWith'] == 'with melphalan and prednisone'
    assert merged['studiedWithPartners'] == ['bortezomib', 'dexamethasone', 'melphalan', 'prednisone']
    assert merged['hasDrugAloneData'] is False


def test_drug_alone_data_takes_nothing_from_the_indication(tmp_path: Path) -> None:
    indications, _ = _read({MYOCET: MYOCET_TEXT}, tmp_path, _cyclophosphamide)
    alone = {**KEYTRUDA_READ, 'emaProductNumber': MYOCET}
    merged = merge_indications(_regimens([alone]), indications).select(*REGIMEN_SCHEMA).to_dicts()
    assert merged == [alone]


def test_thiotepa_riemser_keeps_its_regimen_read(tmp_path: Path) -> None:
    # Part B's read: combination only "with other chemotherapy medicinal products", beside drug-alone data
    read = {**KEYTRUDA_READ, 'emaProductNumber': THIOTEPA_RIEMSER}
    indications, _ = _read(
        {THIOTEPA_RIEMSER: '4.1 Therapeutic indications In combination with other chemotherapy medicinal products'},
        tmp_path,
        lambda _text: {
            'combination_only': True,
            'regimen': 'with other chemotherapy medicinal products',
            'partners': [],
        },
    )
    merged = merge_indications(_regimens([read]), indications)
    assert merged.select(*REGIMEN_SCHEMA).to_dicts() == [read]
    assert merged['indicationCombinationOnly'].to_list() == [True]


def test_indication_partners_are_canonical(tmp_path: Path) -> None:
    indications, _ = _read(
        {MYOCET: MYOCET_TEXT},
        tmp_path,
        lambda _text: {
            'combination_only': True,
            'regimen': 'with cyclophosphamide',
            'partners': ['Cyclophosphamide', 'doxorubicin hydrochloride', 'cyclophosphamide'],
        },
    )
    assert indications['indicationPartners'].to_list() == [['cyclophosphamide']]


def test_indication_read_failure_is_an_error_not_a_raise(tmp_path: Path) -> None:
    indications, _ = _read({MYOCET: MYOCET_TEXT}, tmp_path, lambda _text: None)
    row = indications.to_dicts()[0]
    assert row['indicationReadError'] is not None
    assert row['indicationCombinationOnly'] is None
    assert row['indicationPartners'] is None
    merged = merge_indications(_regimens([KEYTRUDA_READ]), indications)
    myocet = merged.filter(pl.col('emaProductNumber') == MYOCET).to_dicts()[0]
    assert myocet['studiedWith'] is None
    assert myocet['hasDrugAloneData'] is None


def test_indication_records_reused(tmp_path: Path) -> None:
    first, _ = _read({MYOCET: MYOCET_TEXT}, tmp_path, _cyclophosphamide)
    second, batches = _read({MYOCET: MYOCET_TEXT}, tmp_path, _cyclophosphamide)
    assert batches.sent == []
    assert second.equals(first)


def test_changed_indication_text_sends_a_new_request(tmp_path: Path) -> None:
    _read({MYOCET: MYOCET_TEXT}, tmp_path, _cyclophosphamide)
    _, batches = _read({MYOCET: f'{MYOCET_TEXT} Changed.'}, tmp_path, _cyclophosphamide)
    assert len(batches.sent) == 1


def test_indication_monotherapy_only(tmp_path: Path) -> None:
    def alone(_text: str) -> dict:
        return {'combination_only': False, 'regimen': None, 'partners': [], 'monotherapy_only': True}

    result, _ = _read({KEYTRUDA: KEYTRUDA_TEXT}, tmp_path, alone)
    assert result['indicationMonotherapyOnly'].to_list() == [True]
    assert result['indicationCombinationOnly'].to_list() == [False]


def test_indication_without_monotherapy_answer_is_not_monotherapy_only(tmp_path: Path) -> None:
    result, _ = _read({MYOCET: MYOCET_TEXT}, tmp_path, _cyclophosphamide)
    assert result['indicationMonotherapyOnly'].to_list() == [False]


def test_indication_max_tokens_enters_the_revision(monkeypatch) -> None:
    assert indications.INDICATION_MAX_TOKENS == 1000
    revision = indication_revision()
    monkeypatch.setattr(indications, 'INDICATION_MAX_TOKENS', 500)
    assert indication_revision() != revision


MYOCET_NAME = 'Myocet liposomal (previously Myocet)'
MYOCET_HEADING = (
    'The following adverse reactions have been reported with Myocet liposomal during clinical studies and post '
    'marketing experience'
)


def _merged(product: str, partners: list[str], regimen: str) -> pl.DataFrame:
    read = {**KEYTRUDA_READ, 'emaProductNumber': product}
    return _regimens([read]).with_columns(
        indicationCombinationOnly=pl.lit(value=True),
        indicationMonotherapyOnly=pl.lit(value=False),
        indicationRegimen=pl.lit(regimen),
        indicationPartners=pl.lit(partners, dtype=pl.List(pl.String)),
    )


def _contexts(product: str, kinds: list[tuple[str, str | None]]) -> pl.DataFrame:
    return pl.DataFrame(
        [{'emaProductNumber': product, 'regimenType': k, 'treatmentFrom': f} for k, f in kinds],
        schema={'emaProductNumber': pl.String, 'regimenType': pl.String, 'treatmentFrom': pl.String},
    )


def test_unbacked_drug_alone_read_gives_way_to_the_indication():
    # Myocet: the main-regimen read finds drug-alone data, but 4.8 only names the product
    merged = _merged(MYOCET, ['cyclophosphamide'], 'with cyclophosphamide')
    backed = unbacked_drug_alone(merged, _contexts(MYOCET, [('unstated', None), ('unstated', None)]))
    row = backed.row(0, named=True)
    assert (row['hasDrugAloneData'], row['studiedWith'], row['studiedWithPartners']) == (
        False,
        'with cyclophosphamide',
        ['cyclophosphamide'],
    )
    assert backed.columns == merged.columns


def test_backed_drug_alone_read_keeps_it():
    merged = _merged(MYOCET, ['cyclophosphamide'], 'with cyclophosphamide')
    kept = unbacked_drug_alone(merged, _contexts(MYOCET, [('unstated', None), ('alone', 'heading')]))
    assert kept.equals(merged)
    # a label default does not back it
    default = unbacked_drug_alone(merged, _contexts(MYOCET, [('alone', 'indication')]))
    assert default['hasDrugAloneData'].to_list() == [False]


def test_indication_without_partners_never_overrides_drug_alone_data():
    # D54: Thiotepa Riemser "with other chemotherapy medicinal products"
    merged = _merged(THIOTEPA_RIEMSER, [], 'with other chemotherapy medicinal products')
    assert unbacked_drug_alone(merged, _contexts(THIOTEPA_RIEMSER, [('unstated', None)])).equals(merged)


def test_myocet_rows_take_the_indication_regimen():
    # the heading types alone in the typing pass; it names the product, so the 4.1 regimen becomes the main one
    from pts.transformers.clinical_mira.side_effects_ema import labelled_summary
    from tests.clinical_mira.side_effects.label_fixtures import ctx, frame, typed

    contexts = frame([
        ctx('6', 'Neutropenia', frequencyWord='very common', headingText=MYOCET_HEADING),
        ctx('6', 'Alopecia', frequencyWord='very common', headingText=MYOCET_HEADING),
    ]).with_columns(emaProductNumber=pl.lit(MYOCET))
    products = PRODUCTS.filter(pl.col('emaProductNumber') == MYOCET).with_columns(medicineName=pl.lit(MYOCET_NAME))
    answers = {MYOCET_HEADING: ('alone', []), 'with cyclophosphamide': ('combination', ['cyclophosphamide'])}
    seen: list[list[str]] = []

    def type_texts(pairs: pl.DataFrame) -> pl.DataFrame:
        seen.append(sorted(pairs['text'].to_list()))
        known = {t: a for t, a in answers.items() if t in pairs['text'].to_list()}
        return typed(known).with_columns(emaProductNumber=pl.lit(MYOCET))

    labelled, summary, _ = labelled_summary(
        contexts, products, _merged(MYOCET, ['cyclophosphamide'], 'with cyclophosphamide'), type_texts
    )
    # the heading names only the product: it takes the main regimen at its own level (R4)
    assert set(labelled['treatmentFrom']) == {'heading'}
    assert set(labelled['regimenType']) == {'combination'}
    assert labelled['isMainRegimen'].all()
    assert set(summary['attribution']) == {'product'}
    assert seen == [[MYOCET_HEADING], ['with cyclophosphamide']]
