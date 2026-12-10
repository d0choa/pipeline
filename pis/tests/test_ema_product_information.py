"""The EMA product information task and its `side_effects_ema` step."""

import asyncio
import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest
import requests
import yaml
from otter.config.model import Config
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
        _medicine('EMEA/H/C/000002', status='Withdrawn'),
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
        'revisionNumber': 7,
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
        'https://example.org/a_en.pdf-0',
        'https://example.org/a_en.xls',
        'https://example.org/a_de.pdf',
        'https://example.org/a_en.pdf',
    ]
    out = select_products(medicines, [_document(n, u) for n, u in zip(numbers, urls, strict=True)])
    assert [r['status'] for r in out] == ['skipped_url', 'skipped_url', 'skipped_url', 'pending']


def test_select_products_prefers_english_pdf_then_latest() -> None:
    medicines = [_medicine('EMEA/H/C/000001', revision_number='')]
    documents = [
        _document('EMEA/H/C/000001', 'https://example.org/a_en.pdf-0', updated='2026-09-01T00:00:00Z'),
        _document('EMEA/H/C/000001', 'https://example.org/old_en.pdf', updated='2020-01-01T00:00:00Z'),
        _document('EMEA/H/C/000001', 'https://example.org/new-en.pdf', updated='2024-01-01T00:00:00Z'),
    ]
    (row,) = select_products(medicines, documents)
    assert row['documentUrl'] == 'https://example.org/new-en.pdf'
    assert row['status'] == 'pending'
    assert row['revisionNumber'] is None


def test_side_effects_ema_step_parses() -> None:
    config = yaml.safe_load(CONFIG_PATH.read_text())
    (task,) = config['steps']['side_effects_ema']
    assert task['name'].split()[0] == 'ema_product_information'
    spec = EmaProductInformationSpec(**task)
    assert spec.destination == 'input/ema'
    assert spec.max_concurrency == 8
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
