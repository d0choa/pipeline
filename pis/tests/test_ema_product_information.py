"""The EMA product information task and its `side_effects_ema` step."""

import asyncio
import json
import threading
from datetime import UTC, date, datetime, timedelta
from email.utils import format_datetime
from pathlib import Path
from typing import Any

import pytest
import requests
import yaml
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
    task = registry.build(Spec(**task_spec))
    assert isinstance(task, ema_product_information.EmaProductInformation)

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
    task = registry.build(Spec(**task_spec))
    assert isinstance(task, ema_product_information.EmaProductInformation)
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
    task = registry.build(Spec(**task_spec, max_concurrency=1))  # type: ignore[call-arg]
    assert isinstance(task, ema_product_information.EmaProductInformation)
    task.context.abort = threading.Event()
    asyncio.run(_run(task))
    assert task.context.abort.is_set(), 'the reporter marks a raised task as failed'
    assert task.manifest.result == Result.FAILURE
    assert 'in a row' in (task.manifest.failure_reason or '')
    assert not (tmp_path / 'input/ema/manifest.jsonl').exists()
    assert len(attempted) == ema_product_information.MAX_CONSECUTIVE_FAILURES
