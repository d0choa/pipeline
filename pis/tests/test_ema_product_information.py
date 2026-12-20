"""The EMA product information task and its `side_effects_ema` step."""

import asyncio
import json
import os
import threading
from datetime import UTC, date, datetime, timedelta
from email.utils import format_datetime
from pathlib import Path
from typing import Any

import pytest
import requests
import yaml
from loguru import logger
from otter.config.model import Config
from otter.manifest.model import Result
from otter.scratchpad.model import Scratchpad
from otter.task.model import Spec
from otter.task.task_registry import TaskRegistry

from pis.tasks import ema_product_information
from pis.tasks.ema_product_information import EmaProductInformationSpec, select_products

CONFIG_PATH = Path(__file__).parents[1] / 'config.yaml'
"""The config file that ships in the image, not a fixture."""

PI_URL = 'https://www.ema.europa.eu/en/documents/product-information/{}-epar-product-information_en.pdf'


def _medicine(number: str, category: str = 'Human', status: str = 'Authorised', **extra: str) -> dict[str, Any]:
    return {
        'category': category,
        'name_of_medicine': f'Med {number[-1]}',
        'ema_product_number': number,
        'medicine_status': status,
        'international_non_proprietary_name_common_name': 'inn',
        'active_substance': 'substance',
        'atc_code_human': 'L04AC05',
        'generic': 'No',
        'biosimilar': 'Yes',
        'revision_number': '7',
        'marketing_authorisation_date': '22/11/2018',
        'withdrawal_expiry_revocation_lapse_of_marketing_authorisation_date': '',
        'suspension_of_marketing_authorisation_date': '',
        'medicine_url': f'https://www.ema.europa.eu/en/medicines/human/EPAR/med-{number[-6:]}',
        **extra,
    }


def _document(
    number: str, url: str, doc_type: str = 'product-information', updated: str = '2026-05-04T10:00:00Z'
) -> dict[str, Any]:
    return {
        'type': doc_type,
        'ema_product_number': number,
        'document_url': url,
        'last_updated_date': updated,
    }


def test_select_products_keeps_authorised_human_with_pi() -> None:
    medicines = [
        _medicine('EMEA/H/C/000001'),
        _medicine('EMEA/H/C/000002', status='Refused'),
        _medicine('EMEA/V/C/000003', category='Veterinary'),
    ]
    documents = [_document(m['ema_product_number'], PI_URL.format(i)) for i, m in enumerate(medicines)]
    out = select_products(medicines, documents)
    assert [r['emaProductNumber'] for r in out] == ['EMEA/H/C/000001']
    assert out[0]['documentUrl'].endswith('-epar-product-information_en.pdf')
    assert out[0] | {'documentUrl': ''} == {
        'emaProductNumber': 'EMEA/H/C/000001',
        'medicineName': 'Med 1',
        'activeSubstance': 'substance',
        'inn': 'inn',
        'atc': 'L04AC05',
        'generic': False,
        'biosimilar': True,
        'documentUrl': '',
        'documentDate': date(2026, 5, 4),
        'documentUpdated': '2026-05-04T10:00:00Z',
        'revisionNumber': 7,
        'medicineStatus': 'Authorised',
        'authorisationDate': date(2018, 11, 22),
        'endDate': None,
        'pdfPath': 'EMEA_H_C_000001.pdf',
        'status': 'pending',
    }


def test_select_products_drops_products_without_pi() -> None:
    medicines = [_medicine('EMEA/H/C/000001')]
    documents = [_document('EMEA/H/C/000001', 'https://example.org/x_en.pdf', doc_type='overview')]
    assert select_products(medicines, documents) == []


def test_select_products_filters_bad_urls() -> None:
    numbers = [f'EMEA/H/C/00000{i}' for i in range(1, 5)]
    medicines = [_medicine(n) for n in numbers]
    urls = [
        'https://example.org/a_en.pdf-x',
        'https://example.org/a_en.xls',
        'https://example.org/a_de.pdf',
        'https://example.org/a_en.pdf',
    ]
    out = select_products(medicines, [_document(n, u) for n, u in zip(numbers, urls, strict=True)])
    assert [r['status'] for r in out] == ['skipped_url', 'skipped_url', 'skipped_url', 'pending']


def test_select_products_prefers_english_pdf_then_latest() -> None:
    medicines = [_medicine('EMEA/H/C/000001', revision_number='')]
    documents = [
        _document('EMEA/H/C/000001', 'https://example.org/a_de.pdf', updated='2026-09-01T00:00:00Z'),
        _document('EMEA/H/C/000001', 'https://example.org/old_en.pdf', updated='2020-01-01T00:00:00Z'),
        _document('EMEA/H/C/000001', 'https://example.org/new-en.pdf', updated='2024-01-01T00:00:00Z'),
    ]
    (row,) = select_products(medicines, documents)
    assert row['documentUrl'] == 'https://example.org/new-en.pdf'
    assert row['status'] == 'pending'
    assert row['revisionNumber'] is None


STATUSES = ('Authorised', 'Withdrawn', 'Lapsed', 'Expired', 'Revoked', 'Suspended')


def test_formerly_authorised_kept() -> None:
    numbers = [f'EMEA/H/C/00000{i}' for i in range(1, len(STATUSES) + 1)]
    medicines = [_medicine(n, status=s) for n, s in zip(numbers, STATUSES, strict=True)]
    out = select_products(medicines, [_document(n, PI_URL.format(i)) for i, n in enumerate(numbers)])
    assert [(r['emaProductNumber'], r['medicineStatus']) for r in out] == list(zip(numbers, STATUSES, strict=True))
    assert ema_product_information.STATUSES == STATUSES


def test_never_authorised_left_out() -> None:
    statuses = ['Application withdrawn', 'Refused', 'Opinion', 'Withdrawn from rolling review']
    numbers = [f'EMEA/H/C/00000{i}' for i in range(1, len(statuses) + 1)]
    medicines = [_medicine(n, status=s) for n, s in zip(numbers, statuses, strict=True)]
    assert select_products(medicines, [_document(n, PI_URL.format(i)) for i, n in enumerate(numbers)]) == []


def test_status_and_dates() -> None:
    medicines = [
        _medicine(
            'EMEA/H/C/000249',
            status='Withdrawn',
            name_of_medicine='Sustiva',
            marketing_authorisation_date='28/05/1999',
            withdrawal_expiry_revocation_lapse_of_marketing_authorisation_date='01/02/2024',
        ),
        _medicine('EMEA/H/C/000001'),
    ]
    documents = [
        _document('EMEA/H/C/000249', PI_URL.format('sustiva')),
        _document('EMEA/H/C/000001', PI_URL.format('a')),
    ]
    sustiva, authorised = select_products(medicines, documents)
    assert (sustiva['medicineStatus'], sustiva['authorisationDate'], sustiva['endDate']) == (
        'Withdrawn',
        date(1999, 5, 28),
        date(2024, 2, 1),
    )
    assert authorised['medicineStatus'] == 'Authorised'
    assert authorised['endDate'] is None


def test_suspended_end_date_from_suspension_field() -> None:
    medicines = [
        _medicine(
            'EMEA/H/C/000001',
            status='Suspended',
            withdrawal_expiry_revocation_lapse_of_marketing_authorisation_date='01/02/2024',
            suspension_of_marketing_authorisation_date='26/09/2024',
        )
    ]
    (row,) = select_products(medicines, [_document('EMEA/H/C/000001', PI_URL.format('a'))])
    assert row['endDate'] == date(2024, 9, 26)


def test_ema_date() -> None:
    assert ema_product_information._ema_date('28/05/1999') == date(1999, 5, 28)
    assert ema_product_information._ema_date('') is None


def test_trailing_space_in_document_number_joins() -> None:
    medicines = [_medicine('EMEA/H/C/005679', name_of_medicine='Agamree')]
    documents = [_document('EMEA/H/C/005679 ', PI_URL.format('agamree'))]
    (row,) = select_products(medicines, documents)
    assert row['emaProductNumber'] == 'EMEA/H/C/005679'
    assert row['documentUrl'] == PI_URL.format('agamree')


def test_epar_slug() -> None:
    assert ema_product_information._epar_slug('https://www.ema.europa.eu/en/medicines/human/EPAR/cimzia') == 'cimzia'
    assert ema_product_information._epar_slug('https://www.ema.europa.eu/en/medicines/human/EPAR/cimzia/') == 'cimzia'
    assert ema_product_information._epar_slug('') is None


def test_slug_fallback() -> None:
    medicines = [
        _medicine(
            'EMEA/H/C/001037',
            name_of_medicine='Cimzia',
            medicine_url='https://www.ema.europa.eu/en/medicines/human/EPAR/cimzia',
        )
    ]
    documents = [
        _document('EMEA/H/C/000740', PI_URL.format('cimzia')),
        _document('EMEA/H/C/000740', PI_URL.format('cimzia-0')),
    ]
    (row,) = select_products(medicines, documents)
    assert row['emaProductNumber'] == 'EMEA/H/C/001037'
    assert row['documentUrl'] == PI_URL.format('cimzia')
    assert row['pdfPath'] == 'EMEA_H_C_001037.pdf'


def test_slug_never_replaces_a_number_match() -> None:
    medicines = [_medicine('EMEA/H/C/000001', medicine_url='https://www.ema.europa.eu/en/medicines/human/EPAR/med')]
    documents = [
        _document('EMEA/H/C/000001', PI_URL.format('own'), updated='2020-01-01T00:00:00Z'),
        _document('EMEA/H/C/000002', PI_URL.format('med'), updated='2026-09-01T00:00:00Z'),
    ]
    (row,) = select_products(medicines, documents)
    assert row['documentUrl'] == PI_URL.format('own')


def test_a_document_belongs_to_one_medicine() -> None:
    """Liprolog's only label is filed under the withdrawn 000143; the authorised 000393, slug `liprolog`, keeps it."""
    epar = 'https://www.ema.europa.eu/en/medicines/human/EPAR/'
    medicines = [
        _medicine(
            'EMEA/H/C/000143',
            status='Withdrawn',
            name_of_medicine='Liprolog',
            medicine_url=f'{epar}liprolog-0',
            withdrawal_expiry_revocation_lapse_of_marketing_authorisation_date='19/02/2001',
        ),
        _medicine('EMEA/H/C/000393', name_of_medicine='Liprolog', medicine_url=f'{epar}liprolog'),
    ]
    (row,) = select_products(medicines, [_document('EMEA/H/C/000143', PI_URL.format('liprolog'))])
    assert row['emaProductNumber'] == 'EMEA/H/C/000393'


def test_a_shared_document_goes_to_the_authorised_row_without_a_slug_match() -> None:
    medicines = [
        _medicine('EMEA/H/C/000001', status='Withdrawn', medicine_url='https://example.org/EPAR/old'),
        _medicine('EMEA/H/C/000002', medicine_url='https://example.org/EPAR/new'),
    ]
    documents = [
        _document('EMEA/H/C/000001', PI_URL.format('other')),
        _document('EMEA/H/C/000002', PI_URL.format('other')),
    ]
    assert [r['emaProductNumber'] for r in select_products(medicines, documents)] == ['EMEA/H/C/000002']


EPAR = 'https://www.ema.europa.eu/en/medicines/human/EPAR/'
DOCETAXEL_MYLAN_PI = (
    'https://www.ema.europa.eu/en/documents/product-information/docetaxel-mylan-epar-product-information_en.pdf'
)


def _docetaxel_mylan(number: str, slug: str, status: str, **extra: str) -> dict[str, Any]:
    return _medicine(
        number,
        status=status,
        name_of_medicine='Docetaxel Mylan',
        medicine_url=f'{EPAR}{slug}',
        international_non_proprietary_name_common_name='docetaxel',
        active_substance='docetaxel',
        generic='Yes',
        biosimilar='No',
        **extra,
    )


def test_a_never_authorised_rows_document_goes_to_its_slug_plus_n_row() -> None:
    """002317 (Lapsed, `docetaxel-mylan-0`) has no document; its label is filed under 001193 (`docetaxel-mylan`)."""
    medicines = [
        _docetaxel_mylan(
            'EMEA/H/C/002317',
            'docetaxel-mylan-0',
            'Lapsed',
            atc_code_human='L01CD02',
            revision_number='6',
            marketing_authorisation_date='31/01/2012',
            withdrawal_expiry_revocation_lapse_of_marketing_authorisation_date='31/01/2015',
        ),
        _docetaxel_mylan(
            'EMEA/H/C/001193',
            'docetaxel-mylan',
            'Application withdrawn',
            atc_code_human='',
            revision_number='',
            marketing_authorisation_date='',
        ),
    ]
    documents = [_document('EMEA/H/C/001193', DOCETAXEL_MYLAN_PI, updated='2015-03-12T01:00:00Z')]
    messages: list[str] = []
    sink = logger.add(messages.append, format='{message}')
    try:
        (row,) = select_products(medicines, documents)
    finally:
        logger.remove(sink)
    assert row['emaProductNumber'] == 'EMEA/H/C/002317'
    assert row['medicineStatus'] == 'Lapsed'
    assert row['documentUrl'] == DOCETAXEL_MYLAN_PI
    assert row['pdfPath'] == 'EMEA_H_C_002317.pdf'
    assert row['endDate'] == date(2015, 1, 31)
    assert any('EMEA/H/C/001193' in m and 'EMEA/H/C/002317' in m for m in messages)


def test_an_ambiguous_slug_plus_n_match_moves_nothing() -> None:
    medicines = [
        _docetaxel_mylan('EMEA/H/C/002317', 'docetaxel-mylan-0', 'Lapsed'),
        _docetaxel_mylan('EMEA/H/C/002318', 'docetaxel-mylan-1', 'Withdrawn'),
        _docetaxel_mylan('EMEA/H/C/001193', 'docetaxel-mylan', 'Application withdrawn'),
    ]
    assert select_products(medicines, [_document('EMEA/H/C/001193', DOCETAXEL_MYLAN_PI)]) == []


def test_a_slug_plus_n_row_never_takes_an_eligible_rows_document() -> None:
    medicines = [
        _docetaxel_mylan('EMEA/H/C/002317', 'docetaxel-mylan-0', 'Lapsed'),
        _docetaxel_mylan('EMEA/H/C/001193', 'docetaxel-mylan', 'Authorised'),
    ]
    (row,) = select_products(medicines, [_document('EMEA/H/C/001193', DOCETAXEL_MYLAN_PI)])
    assert row['emaProductNumber'] == 'EMEA/H/C/001193'


def test_a_slug_plus_n_row_with_its_own_document_keeps_it() -> None:
    medicines = [
        _docetaxel_mylan('EMEA/H/C/002317', 'docetaxel-mylan-0', 'Lapsed'),
        _docetaxel_mylan('EMEA/H/C/001193', 'docetaxel-mylan', 'Application withdrawn'),
    ]
    documents = [
        _document('EMEA/H/C/002317', PI_URL.format('docetaxel-mylan-0')),
        _document('EMEA/H/C/001193', DOCETAXEL_MYLAN_PI),
    ]
    (row,) = select_products(medicines, documents)
    assert (row['emaProductNumber'], row['documentUrl']) == ('EMEA/H/C/002317', PI_URL.format('docetaxel-mylan-0'))


def test_en_pdf_numbered_suffix_accepted() -> None:
    url = 'https://www.ema.europa.eu/en/documents/product-information/clopidogrel-ratiopharm-epar-product-information_en.pdf-0'
    (row,) = select_products(
        [_medicine('EMEA/H/C/001173', name_of_medicine='Clopidogrel ratiopharm')], [_document('EMEA/H/C/001173', url)]
    )
    assert row['status'] == 'pending'


def test_side_effects_ema_step_parses() -> None:
    config = yaml.safe_load(CONFIG_PATH.read_text())
    (task,) = config['steps']['side_effects_ema']
    assert task['name'].split()[0] == 'ema_product_information'
    spec = EmaProductInformationSpec(**task)
    assert spec.destination == 'input/ema'
    assert spec.max_concurrency == 2
    assert spec.medicines_url.endswith('medicines_json-report_en.json')
    assert spec.documents_url.endswith('epar_documents_json-report_en.json')
    assert spec.previous == 'gs://side_effects_staging/ema/2026-12-10/input/ema'


def test_side_effects_ema_step_runs_and_writes_manifest(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The registry builds the task from the shipped step config; a run writes reports, PDFs and manifest."""
    numbers = [f'EMEA/H/C/00000{i}' for i in range(1, 5)]
    urls = [PI_URL.format(f'p{i}') for i in range(1, 4)] + ['https://example.org/p4_de.pdf']
    medicines = {'data': [_medicine(n) for n in numbers]}
    documents = {'data': [_document(n, u) for n, u in zip(numbers, urls, strict=True)]}

    task_spec = yaml.safe_load(CONFIG_PATH.read_text())['steps']['side_effects_ema'][0]
    responses: dict[str, bytes | Exception] = {
        task_spec['medicines_url']: json.dumps(medicines).encode(),
        task_spec['documents_url']: json.dumps(documents).encode(),
        urls[0]: b'%PDF-one',
        urls[1]: b'%PDF-two',
        urls[2]: requests.ConnectionError('boom'),
    }

    def fake_get(url: str) -> bytes:
        response = responses[url]
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr(ema_product_information, '_get', fake_get)

    config = Config(step='side_effects_ema', steps=['side_effects_ema'], work_path=tmp_path)
    registry = TaskRegistry(config, Scratchpad())
    registry.register('pis.tasks')
    task = registry.build(Spec.model_validate({**task_spec, 'previous': None}))
    assert isinstance(task, ema_product_information.EmaProductInformation)
    monkeypatch.setattr(ema_product_information.time, 'sleep', lambda _s: None)

    async def run() -> None:
        await task.run()

    asyncio.run(run())

    out = tmp_path / 'input' / 'ema'
    assert json.loads((out / 'medicines.json').read_text()) == medicines
    assert json.loads((out / 'documents.json').read_text()) == documents
    manifest = [json.loads(line) for line in (out / 'manifest.jsonl').read_text().splitlines()]
    assert [(r['emaProductNumber'], r['status']) for r in manifest] == [
        ('EMEA/H/C/000001', 'downloaded'),
        ('EMEA/H/C/000002', 'downloaded'),
        ('EMEA/H/C/000003', 'failed'),
        ('EMEA/H/C/000004', 'skipped_url'),
    ]
    assert [r['pdfPath'] for r in manifest] == [f'input/ema/pdf/EMEA_H_C_00000{i}.pdf' for i in range(1, 5)]
    assert manifest[0]['documentDate'] == '2026-05-04'
    assert (tmp_path / manifest[0]['pdfPath']).read_bytes() == b'%PDF-one'
    assert (tmp_path / manifest[1]['pdfPath']).read_bytes() == b'%PDF-two'
    assert not (tmp_path / manifest[2]['pdfPath']).exists()
    assert not (tmp_path / manifest[3]['pdfPath']).exists()


class _Response:
    def __init__(self, status: int, headers: dict[str, str] | None = None, content: bytes = b'') -> None:
        self.status_code = status
        self.headers = headers or {}
        self.content = content

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f'{self.status_code}', response=self)  # type: ignore[arg-type]


def _fake_requests(monkeypatch: pytest.MonkeyPatch, responses: list[_Response]) -> list[float]:
    """Serve `responses` in order; return the list the sleeps are appended to."""
    queue = iter(responses)
    sleeps: list[float] = []
    monkeypatch.setattr(ema_product_information.requests, 'get', lambda *_a, **_k: next(queue))
    monkeypatch.setattr(ema_product_information.time, 'sleep', sleeps.append)
    return sleeps


def test_get_waits_the_retry_after_seconds_on_429(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps = _fake_requests(monkeypatch, [_Response(429, {'Retry-After': '7'}), _Response(200, content=b'%PDF')])
    assert ema_product_information._get('https://example.org/a_en.pdf') == b'%PDF'
    assert sleeps == [7.0]


def test_get_waits_a_fractional_retry_after(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps = _fake_requests(monkeypatch, [_Response(429, {'Retry-After': '3.035'}), _Response(200, content=b'ok')])
    assert ema_product_information._get('https://example.org/a_en.pdf') == b'ok'
    assert sleeps == [3.035]


def test_get_waits_until_a_retry_after_http_date(monkeypatch: pytest.MonkeyPatch) -> None:
    when = datetime.now(UTC) + timedelta(seconds=30)
    sleeps = _fake_requests(
        monkeypatch,
        [_Response(429, {'Retry-After': format_datetime(when, usegmt=True)}), _Response(200, content=b'ok')],
    )
    assert ema_product_information._get('https://example.org/a_en.pdf') == b'ok'
    assert 25 <= sleeps[0] <= 30


def test_get_backs_off_exponentially_without_retry_after(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps = _fake_requests(monkeypatch, [_Response(503), _Response(429), _Response(200, content=b'ok')])
    assert ema_product_information._get('https://example.org/a_en.pdf') == b'ok'
    assert 1 <= sleeps[0] <= 2
    assert 2 <= sleeps[1] <= 4


def test_get_fails_at_once_on_404(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps = _fake_requests(monkeypatch, [_Response(404)])
    with pytest.raises(requests.HTTPError):
        ema_product_information._get('https://example.org/a_en.pdf')
    assert sleeps == []


def test_get_raises_after_exhausting_attempts_on_500(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps = _fake_requests(monkeypatch, [_Response(500)] * ema_product_information.ATTEMPTS)
    with pytest.raises(requests.HTTPError):
        ema_product_information._get('https://example.org/a_en.pdf')
    assert len(sleeps) == ema_product_information.ATTEMPTS - 1
    assert max(sleeps) <= ema_product_information.BACKOFF_CAP_SECONDS


def test_get_floors_a_zero_retry_after(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps = _fake_requests(monkeypatch, [_Response(429, {'Retry-After': '0'}), _Response(200, content=b'ok')])
    assert ema_product_information._get('https://example.org/a_en.pdf') == b'ok'
    assert sleeps == [ema_product_information.RETRY_AFTER_FLOOR_SECONDS]


def test_get_caps_a_long_retry_after(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps = _fake_requests(monkeypatch, [_Response(503, {'Retry-After': '86400'}), _Response(200, content=b'ok')])
    assert ema_product_information._get('https://example.org/a_en.pdf') == b'ok'
    assert sleeps == [ema_product_information.RETRY_AFTER_CAP_SECONDS]


def test_get_retries_a_connection_error(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = iter([requests.ConnectionError('reset'), _Response(200, content=b'ok')])
    sleeps: list[float] = []

    def fake_get(*_a: Any, **_k: Any) -> _Response:
        item = next(calls)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(ema_product_information.requests, 'get', fake_get)
    monkeypatch.setattr(ema_product_information.time, 'sleep', sleeps.append)
    assert ema_product_information._get('https://example.org/a_en.pdf') == b'ok'
    assert len(sleeps) == 1


async def _run(task: ema_product_information.EmaProductInformation) -> None:
    await task.run()


def test_a_failing_write_marks_the_product_failed_and_the_manifest_is_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pdf = b'%PDF'
    numbers = ['EMEA/H/C/000001', 'EMEA/H/C/000002']
    reports = {
        'm': {'data': [_medicine(n) for n in numbers]},
        'd': {'data': [_document(n, PI_URL.format(i)) for i, n in enumerate(numbers)]},
    }
    task_spec = yaml.safe_load(CONFIG_PATH.read_text())['steps']['side_effects_ema'][0]
    by_url = {task_spec['medicines_url']: reports['m'], task_spec['documents_url']: reports['d']}
    monkeypatch.setattr(
        ema_product_information, '_get', lambda url: json.dumps(by_url[url]).encode() if url in by_url else pdf
    )
    config = Config(step='side_effects_ema', steps=['side_effects_ema'], work_path=tmp_path)
    registry = TaskRegistry(config, Scratchpad())
    registry.register('pis.tasks')
    task = registry.build(Spec.model_validate({**task_spec, 'previous': None}))
    assert isinstance(task, ema_product_information.EmaProductInformation)
    monkeypatch.setattr(ema_product_information.time, 'sleep', lambda _s: None)
    real_write = task._write

    def write(name: str, content: bytes) -> None:
        if name.startswith('pdf/') and name.endswith('000001.pdf'):
            raise RuntimeError('storage client error')
        real_write(name, content)

    monkeypatch.setattr(task, '_write', write)
    asyncio.run(_run(task))
    manifest = [json.loads(line) for line in (tmp_path / 'input/ema/manifest.jsonl').read_text().splitlines()]
    assert [r['status'] for r in manifest] == ['failed', 'downloaded']


def test_the_step_aborts_after_consecutive_failures(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    count = ema_product_information.MAX_CONSECUTIVE_FAILURES + 5
    attempted: list[str] = []
    numbers = [f'EMEA/H/C/{i:06d}' for i in range(1, count + 1)]
    task_spec: dict[str, Any] = yaml.safe_load(CONFIG_PATH.read_text())['steps']['side_effects_ema'][0]
    by_url = {
        task_spec['medicines_url']: json.dumps({'data': [_medicine(n) for n in numbers]}).encode(),
        task_spec['documents_url']: json.dumps({
            'data': [_document(n, PI_URL.format(n[-6:])) for n in numbers]
        }).encode(),
    }

    def fake_get(url: str) -> bytes:
        if url in by_url:
            return by_url[url]
        attempted.append(url)
        raise requests.ConnectionError('blocked')

    monkeypatch.setattr(ema_product_information, '_get', fake_get)
    config = Config(step='side_effects_ema', steps=['side_effects_ema'], work_path=tmp_path)
    registry = TaskRegistry(config, Scratchpad())
    registry.register('pis.tasks')
    task = registry.build(Spec.model_validate({**task_spec, 'previous': None, 'max_concurrency': 1}))
    assert isinstance(task, ema_product_information.EmaProductInformation)
    task.context.abort = threading.Event()
    asyncio.run(_run(task))
    assert task.context.abort.is_set(), 'the reporter marks a raised task as failed'
    assert task.manifest.result == Result.FAILURE
    assert 'in a row' in (task.manifest.failure_reason or '')
    assert not (tmp_path / 'input/ema/manifest.jsonl').exists()
    assert len(attempted) == ema_product_information.MAX_CONSECUTIVE_FAILURES


UPDATED = '2026-10-08T12:03:00Z'
"""A `last_updated_date` as the documents report gives it."""


def _previous_row(number: str, url: str, **extra: Any) -> dict[str, Any]:
    """A previous row in the 2026-12-10 shape: a date-only `documentDate`, no `documentUpdated` or `downloadedAt`."""
    return {
        'emaProductNumber': number,
        'documentUrl': url,
        'documentDate': '2026-10-08',
        'pdfPath': f'input/ema/pdf/{number.replace("/", "_")}.pdf',
        'status': 'downloaded',
        **extra,
    }


def _write_previous(root: Path, rows: list[dict[str, Any]], pdfs: dict[str, bytes]) -> str:
    """Write a previous `input/ema` folder (manifest and PDFs by product number) and return its absolute URI."""
    (root / 'pdf').mkdir(parents=True)
    (root / 'manifest.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
    for number, content in pdfs.items():
        (root / 'pdf' / f'{number.replace("/", "_")}.pdf').write_bytes(content)
    return str(root)


def _incremental_run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    medicines: list[dict[str, Any]],
    documents: list[dict[str, Any]],
    previous: str | None,
    responses: dict[str, list[bytes | Exception]],
) -> tuple[list[dict[str, Any]], list[str], list[float]]:
    """Run the shipped step with `previous`; `responses` serves each PDF URL's answers in order.

    Returns the manifest, the PDF URLs fetched in order and the `time.sleep` calls.
    """
    task_spec = yaml.safe_load(CONFIG_PATH.read_text())['steps']['side_effects_ema'][0]
    reports = {
        task_spec['medicines_url']: json.dumps({'data': medicines}).encode(),
        task_spec['documents_url']: json.dumps({'data': documents}).encode(),
    }
    queues = {url: iter(answers) for url, answers in responses.items()}
    fetched: list[str] = []
    sleeps: list[float] = []

    def fake_get(url: str) -> bytes:
        if url in reports:
            return reports[url]
        fetched.append(url)
        answer = next(queues[url])
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(ema_product_information, '_get', fake_get)
    monkeypatch.setattr(ema_product_information.time, 'sleep', sleeps.append)
    work = tmp_path / 'work'
    config = Config(step='side_effects_ema', steps=['side_effects_ema'], work_path=work)
    registry = TaskRegistry(config, Scratchpad())
    registry.register('pis.tasks')
    task = registry.build(Spec.model_validate({**task_spec, 'previous': previous}))
    assert isinstance(task, ema_product_information.EmaProductInformation)
    asyncio.run(_run(task))
    assert task.manifest.result != Result.FAILURE, task.manifest.failure_reason
    manifest = [json.loads(line) for line in (work / 'input/ema/manifest.jsonl').read_text().splitlines()]
    for row in manifest:
        row['bytes'] = (work / row['pdfPath']).read_bytes() if row['status'] == 'downloaded' else None
    return manifest, fetched, sleeps


def test_carried_forward_matches_url_and_update() -> None:
    medicines = [_medicine(f'EMEA/H/C/00000{i}') for i in range(1, 6)]
    documents = [_document(m['ema_product_number'], PI_URL.format(i), updated=UPDATED) for i, m in enumerate(medicines)]
    rows = select_products(medicines, documents)
    previous = [
        _previous_row('EMEA/H/C/000001', PI_URL.format(0)),
        _previous_row('EMEA/H/C/000002', PI_URL.format(1), documentDate='2026-10-07'),
        _previous_row('EMEA/H/C/000003', 'https://example.org/old_en.pdf'),
        _previous_row('EMEA/H/C/000004', PI_URL.format(3), status='failed'),
        _previous_row('EMEA/H/C/000005', PI_URL.format(4), documentUpdated='2026-10-08T09:00:00Z'),
    ]
    assert ema_product_information.carried_forward(rows, previous) == {'EMEA/H/C/000001': previous[0]}


def test_carried_forward_compares_document_updated_when_the_previous_row_has_it() -> None:
    (row,) = select_products(
        [_medicine('EMEA/H/C/000001')], [_document('EMEA/H/C/000001', PI_URL.format('a'), updated=UPDATED)]
    )
    previous = _previous_row('EMEA/H/C/000001', PI_URL.format('a'), documentUpdated=UPDATED, documentDate='2020-01-01')
    assert ema_product_information.carried_forward([row], [previous]) == {'EMEA/H/C/000001': previous}


def test_unchanged_pdf_copied_not_fetched(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    number = 'EMEA/H/C/000001'
    url = PI_URL.format('a')
    previous = _write_previous(tmp_path / 'previous', [_previous_row(number, url)], {number: b'%PDF-previous'})
    (row,), fetched, _ = _incremental_run(
        tmp_path, monkeypatch, [_medicine(number)], [_document(number, url, updated=UPDATED)], previous, {}
    )
    assert fetched == []
    assert (row['status'], row['downloadSource'], row['bytes']) == ('downloaded', 'copied', b'%PDF-previous')
    assert row['documentUpdated'] == UPDATED


def test_changed_date_fetched(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    number = 'EMEA/H/C/000001'
    url = PI_URL.format('a')
    previous = _write_previous(
        tmp_path / 'previous', [_previous_row(number, url, documentDate='2026-05-04')], {number: b'%PDF-previous'}
    )
    (row,), fetched, _ = _incremental_run(
        tmp_path,
        monkeypatch,
        [_medicine(number)],
        [_document(number, url, updated=UPDATED)],
        previous,
        {url: [b'%PDF-new']},
    )
    assert fetched == [url]
    assert (row['status'], row['downloadSource'], row['bytes']) == ('downloaded', 'fetched', b'%PDF-new')


def test_new_product_fetched(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Sustiva, withdrawn, was not in the 2026-12-10 manifest, which held authorised medicines only."""
    medicines = [
        _medicine('EMEA/H/C/000001'),
        _medicine('EMEA/H/C/000249', status='Withdrawn', name_of_medicine='Sustiva'),
    ]
    urls = [PI_URL.format('a'), PI_URL.format('sustiva')]
    documents = [_document(m['ema_product_number'], u, updated=UPDATED) for m, u in zip(medicines, urls, strict=True)]
    previous = _write_previous(
        tmp_path / 'previous', [_previous_row('EMEA/H/C/000001', urls[0])], {'EMEA/H/C/000001': b'%PDF-a'}
    )
    manifest, fetched, _ = _incremental_run(
        tmp_path, monkeypatch, medicines, documents, previous, {urls[1]: [b'%PDF-sustiva']}
    )
    assert fetched == [urls[1]]
    assert [(r['emaProductNumber'], r['downloadSource'], r['bytes']) for r in manifest] == [
        ('EMEA/H/C/000001', 'copied', b'%PDF-a'),
        ('EMEA/H/C/000249', 'fetched', b'%PDF-sustiva'),
    ]


def test_copied_pdf_keeps_downloaded_at(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A copy keeps the previous row's `downloadedAt`, else the previous PDF's mtime; a fetch takes the fetch time."""
    numbers = ['EMEA/H/C/000001', 'EMEA/H/C/000002', 'EMEA/H/C/000003']
    urls = [PI_URL.format(i) for i in range(3)]
    previous = _write_previous(
        tmp_path / 'previous',
        [
            _previous_row(numbers[0], urls[0], documentUpdated=UPDATED, downloadedAt='2026-11-02T08:15:00+00:00'),
            _previous_row(numbers[1], urls[1]),
        ],
        {numbers[0]: b'%PDF-0', numbers[1]: b'%PDF-1'},
    )
    mtime = datetime(2026, 12, 10, 14, 30, tzinfo=UTC)
    blob = tmp_path / 'previous/pdf/EMEA_H_C_000002.pdf'
    blob.touch()

    os.utime(blob, (mtime.timestamp(), mtime.timestamp()))
    before = datetime.now(UTC)
    manifest, _, _ = _incremental_run(
        tmp_path,
        monkeypatch,
        [_medicine(n) for n in numbers],
        [_document(n, u, updated=UPDATED) for n, u in zip(numbers, urls, strict=True)],
        previous,
        {urls[2]: [b'%PDF-2']},
    )
    assert [r['downloadSource'] for r in manifest] == ['copied', 'copied', 'fetched']
    assert manifest[0]['downloadedAt'] == '2026-11-02T08:15:00+00:00'
    assert datetime.fromisoformat(manifest[1]['downloadedAt']) == mtime
    assert before <= datetime.fromisoformat(manifest[2]['downloadedAt']) <= datetime.now(UTC)


def test_no_previous_fetches_everything(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    numbers = ['EMEA/H/C/000001', 'EMEA/H/C/000002', 'EMEA/H/C/000003']
    urls = [PI_URL.format(i) for i in range(2)] + ['https://example.org/p3_de.pdf']
    manifest, fetched, sleeps = _incremental_run(
        tmp_path,
        monkeypatch,
        [_medicine(n) for n in numbers],
        [_document(n, u, updated=UPDATED) for n, u in zip(numbers, urls, strict=True)],
        None,
        {urls[0]: [b'%PDF-0'], urls[1]: [b'%PDF-1']},
    )
    assert sorted(fetched) == sorted(urls[:2])
    assert [(r['status'], r['downloadSource']) for r in manifest] == [
        ('downloaded', 'fetched'),
        ('downloaded', 'fetched'),
        ('skipped_url', None),
    ]
    assert all(datetime.fromisoformat(r['downloadedAt']).tzinfo == UTC for r in manifest[:2])
    assert manifest[2]['downloadedAt'] is None
    assert sleeps == [], 'no failed row, no second pass'


def test_second_pass_retries_failed_rows_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    numbers = ['EMEA/H/C/000001', 'EMEA/H/C/000002', 'EMEA/H/C/000003']
    urls = [PI_URL.format(i) for i in range(3)]
    too_many = requests.HTTPError('429', response=_Response(429))  # type: ignore[arg-type]
    manifest, fetched, sleeps = _incremental_run(
        tmp_path,
        monkeypatch,
        [_medicine(n) for n in numbers],
        [_document(n, u, updated=UPDATED) for n, u in zip(numbers, urls, strict=True)],
        None,
        {urls[0]: [b'%PDF-0'], urls[1]: [too_many, b'%PDF-1'], urls[2]: [too_many, too_many]},
    )
    assert sleeps == [ema_product_information.RETRY_PASS_WAIT_SECONDS] == [600]
    assert [(r['status'], r['downloadSource'], r['bytes']) for r in manifest] == [
        ('downloaded', 'fetched', b'%PDF-0'),
        ('downloaded', 'fetched', b'%PDF-1'),
        ('failed', None, None),
    ]
    assert manifest[2]['downloadedAt'] is None
    assert fetched.count(urls[1]) == 2
    assert fetched.count(urls[2]) == 2, 'the second pass fetches a failed row once'
    assert fetched[-2:] == urls[1:], 'the second pass runs after the first'


def test_a_missing_previous_pdf_is_fetched(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    number = 'EMEA/H/C/000001'
    url = PI_URL.format('a')
    previous = _write_previous(tmp_path / 'previous', [_previous_row(number, url)], {})
    (row,), fetched, _ = _incremental_run(
        tmp_path,
        monkeypatch,
        [_medicine(number)],
        [_document(number, url, updated=UPDATED)],
        previous,
        {url: [b'%PDF']},
    )
    assert fetched == [url]
    assert (row['status'], row['downloadSource'], row['bytes']) == ('downloaded', 'fetched', b'%PDF')
