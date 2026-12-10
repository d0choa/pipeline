"""Fetches EMA's medicines and documents reports and the product information PDFs."""

import asyncio
import json
import random
import re
import time
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from typing import Any, Self

import requests
from loguru import logger
from otter.storage.synchronous.handle import StorageHandle
from otter.task.model import Spec, Task, TaskContext
from otter.task.task_reporter import report
from otter.util.errors import OtterError

ATTEMPTS = 8
BACKOFF_CAP_SECONDS = 60
RETRY_AFTER_CAP_SECONDS = 300
RETRY_AFTER_FLOOR_SECONDS = 1.0
MAX_CONSECUTIVE_FAILURES = 20
TIMEOUT_SECONDS = 120
ENGLISH_PDF = re.compile(r'[_-]en\.pdf$')
"""EMA's English PDFs end in `_en.pdf`; some carry a `-en.pdf` variant."""


class EmaProductInformationError(OtterError):
    """Base class for EMA product information errors."""


class EmaProductInformationSpec(Spec):
    """Configuration fields for the EMA product information task.

    This task has the following custom configuration fields:
        - medicines_url (str): The EMA medicines JSON report.
        - documents_url (str): The EMA EPAR documents JSON report.
        - destination (str): The folder, relative to `release_uri`, to write
            `medicines.json`, `documents.json`, `manifest.jsonl` and `pdf/` to.
        - max_concurrency (int): Simultaneous PDF downloads. EMA answers 429 to bursts, so keep it low.
    """

    medicines_url: str
    documents_url: str
    destination: str
    max_concurrency: int = 2


def _pdf_name(ema_product_number: str) -> str:
    return f'{ema_product_number.replace("/", "_")}.pdf'


def _revision(value: Any) -> int | None:
    return int(value) if str(value).strip().isdigit() else None


def _document_date(value: str) -> date | None:
    return date.fromisoformat(value[:10]) if value else None


def select_products(medicines: list[dict[str, Any]], documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Build the manifest rows, before download, for authorised human medicines with a product information document.

    Rows whose document URL is not an English PDF get `status='skipped_url'`; the rest
    get `status='pending'`. When a product has several documents, an English PDF wins,
    then the most recently updated.
    """
    by_product: dict[str, list[dict[str, Any]]] = {}
    for d in documents:
        if d.get('type') == 'product-information':
            by_product.setdefault(d['ema_product_number'], []).append(d)

    rows = []
    for m in medicines:
        number = m['ema_product_number']
        if m.get('category') != 'Human' or m.get('medicine_status') != 'Authorised' or number not in by_product:
            continue
        doc = max(
            by_product[number],
            key=lambda d: (bool(ENGLISH_PDF.search(d['document_url'])), d.get('last_updated_date') or ''),
        )
        valid = bool(ENGLISH_PDF.search(doc['document_url']))
        rows.append({
            'emaProductNumber': number,
            'medicineName': m.get('name_of_medicine', ''),
            'activeSubstance': m.get('active_substance', ''),
            'inn': m.get('international_non_proprietary_name_common_name', ''),
            'atc': m.get('atc_code_human', ''),
            'generic': m.get('generic') == 'Yes',
            'biosimilar': m.get('biosimilar') == 'Yes',
            'documentUrl': doc['document_url'],
            'documentDate': _document_date(doc.get('last_updated_date', '')),
            'revisionNumber': _revision(m.get('revision_number', '')),
            'pdfPath': _pdf_name(number),
            'status': 'pending' if valid else 'skipped_url',
        })
    return rows


def _retry_after(value: str | None) -> float | None:
    """Seconds to wait from a `Retry-After` header, given as seconds (EMA sends fractions) or an HTTP date."""
    if not value:
        return None
    value = value.strip()
    try:
        return min(max(float(value), 0.0), RETRY_AFTER_CAP_SECONDS)
    except ValueError:
        pass
    try:
        when = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    return min(max((when - datetime.now(UTC)).total_seconds(), 0.0), RETRY_AFTER_CAP_SECONDS)


def _backoff(attempt: int) -> float:
    """Exponential delay with jitter, capped."""
    return min(2**attempt, BACKOFF_CAP_SECONDS) * random.uniform(0.5, 1.0)


def _get(url: str) -> bytes:
    """GET, retrying connection errors, 429 and 5xx with backoff; other 4xx fail at once. Raises the last error."""
    for attempt in range(1, ATTEMPTS + 1):
        wait = None
        try:
            response = requests.get(url, timeout=TIMEOUT_SECONDS)
            if response.status_code == requests.codes.too_many_requests or response.status_code >= 500:
                wait = _retry_after(response.headers.get('Retry-After'))
            response.raise_for_status()
            return response.content
        except requests.RequestException as e:
            status = e.response.status_code if e.response is not None else None
            retryable = status is None or status == requests.codes.too_many_requests or status >= 500
            if not retryable or attempt == ATTEMPTS:
                raise
            delay = _backoff(attempt) if wait is None else max(wait, RETRY_AFTER_FLOOR_SECONDS)
            logger.warning(f'attempt {attempt}/{ATTEMPTS} failed for {url}: {e}; retrying in {delay:.1f}s')
            time.sleep(delay)
    raise AssertionError('unreachable')


class EmaProductInformation(Task):
    """Download EMA's product information PDFs and write a manifest of them.

    .. note:: `destination` is relative to the :py:obj:`otter.config.model.Config.release_uri`
        (or `work_path` for local runs).
    """

    def __init__(self, spec: EmaProductInformationSpec, context: TaskContext) -> None:
        super().__init__(spec, context)
        self.spec: EmaProductInformationSpec

    def _write(self, name: str, content: bytes) -> None:
        with StorageHandle(f'{self.spec.destination}/{name}', self.context.config).open('wb') as f:
            f.write(content)

    def _download_pdf(self, row: dict[str, Any]) -> None:
        try:
            self._write(f'pdf/{row["pdfPath"]}', _get(row['documentUrl']))
            row['status'] = 'downloaded'
        except Exception as e:
            logger.error(f'could not download {row["documentUrl"]}: {e}')
            row['status'] = 'failed'

    @report
    async def run(self) -> Self:
        reports = {}
        for name, url in (('medicines', self.spec.medicines_url), ('documents', self.spec.documents_url)):
            try:
                content = await asyncio.to_thread(_get, url)
            except requests.RequestException as e:
                raise EmaProductInformationError(f'could not download the {name} report: {e}')
            self._write(f'{name}.json', content)
            reports[name] = json.loads(content)['data']

        rows = select_products(reports['medicines'], reports['documents'])
        pending = [r for r in rows if r['status'] == 'pending']
        logger.info(f'{len(rows)} products selected, {len(pending)} PDFs to download')

        semaphore = asyncio.Semaphore(self.spec.max_concurrency)

        consecutive_failures = 0

        async def fetch(row: dict[str, Any]) -> None:
            nonlocal consecutive_failures
            async with semaphore:
                if consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                    return
                await asyncio.to_thread(self._download_pdf, row)
                consecutive_failures = consecutive_failures + 1 if row['status'] == 'failed' else 0

        await asyncio.gather(*(fetch(r) for r in pending))
        if consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
            raise EmaProductInformationError(
                f'{MAX_CONSECUTIVE_FAILURES} PDF downloads failed in a row, EMA may be blocking this host'
            )

        for row in rows:
            row['pdfPath'] = f'{self.spec.destination}/pdf/{row["pdfPath"]}'
        lines = (json.dumps(r, default=lambda o: o.isoformat()) for r in rows)
        self._write('manifest.jsonl', ('\n'.join(lines) + '\n').encode())
        failed = sum(r['status'] == 'failed' for r in rows)
        logger.info(f'manifest written: {len(rows)} rows, {failed} failed')
        return self
