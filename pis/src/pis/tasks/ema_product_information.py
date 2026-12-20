"""Fetches EMA's medicines and documents reports and the product information PDFs.

It keeps human medicines that are or were authorised (withdrawn, lapsed, expired, revoked or
suspended ones too), with their status and authorisation and end dates. A PDF the previous
staging version downloaded, at the same URL and update, is copied from it rather than fetched
again. Downloads that fail are fetched once more, one at a time, after a wait.
"""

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
RETRY_PASS_WAIT_SECONDS = 600
"""The wait before the second pass over failed downloads, for EMA's throttling to lift."""
COPY_CONCURRENCY = 16
"""Simultaneous copies from the previous staging version; EMA is not involved, so more than downloads."""
TIMEOUT_SECONDS = 120
ENGLISH_PDF = re.compile(r'[_-]en\.pdf(-\d+)?$')
"""EMA's English PDFs end in `_en.pdf`; some carry a `-en.pdf` variant or a numbered suffix (`_en.pdf-0`)."""
STATUSES = ('Authorised', 'Withdrawn', 'Lapsed', 'Expired', 'Revoked', 'Suspended')
"""Medicine statuses of medicines that are or were authorised."""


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
        - previous (str | None): The absolute URI of the previous staging version's `input/ema`
            folder, whose unchanged PDFs are copied. None fetches every PDF.
    """

    medicines_url: str
    documents_url: str
    destination: str
    max_concurrency: int = 2
    previous: str | None = None


def _pdf_name(ema_product_number: str) -> str:
    return f'{ema_product_number.replace("/", "_")}.pdf'


def _revision(value: Any) -> int | None:
    return int(value) if str(value).strip().isdigit() else None


def _document_date(value: str) -> date | None:
    return date.fromisoformat(value[:10]) if value else None


def _ema_date(value: str) -> date | None:
    """A medicines report date, `DD/MM/YYYY`; None when empty or malformed."""
    try:
        return datetime.strptime(value, '%d/%m/%Y').date() if value else None
    except ValueError:
        return None


def _epar_slug(medicine_url: str) -> str | None:
    """The medicine's EPAR page name: the last path part after `/EPAR/`."""
    _, found, rest = (medicine_url or '').partition('/EPAR/')
    slug = rest.strip('/').rsplit('/', 1)[-1]
    return slug if found and slug else None


def _file_name(url: str) -> str:
    return url.rsplit('/', 1)[-1]


def _document_slug(url: str) -> str:
    """The EPAR slug a product information file name carries: the part before `-epar-product-information`."""
    return _file_name(url).partition('-epar-product-information')[0]


def _one_row_per_document(rows: list[dict[str, Any]], slugs: list[str | None]) -> list[dict[str, Any]]:
    """Keep one row per document: the row whose EPAR slug is the document's, else an authorised one, else the first."""
    keep: dict[str, int] = {}
    for i, row in enumerate(rows):
        url = row['documentUrl']
        rank = (slugs[i] == _document_slug(url), row['medicineStatus'] == 'Authorised')
        j = keep.get(url)
        if j is None or rank > (slugs[j] == _document_slug(url), rows[j]['medicineStatus'] == 'Authorised'):
            keep[url] = i
    kept = set(keep.values())
    return [row for i, row in enumerate(rows) if i in kept]


SLUG_PLUS_N = re.compile(r'^(.+)-\d+$')
"""An EPAR slug EMA numbered because an earlier page took the bare name (`docetaxel-mylan-0`)."""


def _best_document(candidates: list[dict[str, Any]]) -> dict[str, Any]:
    """An English PDF first, then the most recently updated."""
    return max(
        candidates,
        key=lambda d: (bool(ENGLISH_PDF.search(d['document_url'])), d.get('last_updated_date') or ''),
    )


def _manifest_row(m: dict[str, Any], doc: dict[str, Any]) -> dict[str, Any]:
    number = m['ema_product_number']
    status = m['medicine_status']
    end_field = (
        'suspension_of_marketing_authorisation_date'
        if status == 'Suspended'
        else 'withdrawal_expiry_revocation_lapse_of_marketing_authorisation_date'
    )
    valid = bool(ENGLISH_PDF.search(doc['document_url']))
    return {
        'emaProductNumber': number,
        'medicineName': m.get('name_of_medicine', ''),
        'activeSubstance': m.get('active_substance', ''),
        'inn': m.get('international_non_proprietary_name_common_name', ''),
        'atc': m.get('atc_code_human', ''),
        'generic': m.get('generic') == 'Yes',
        'biosimilar': m.get('biosimilar') == 'Yes',
        'documentUrl': doc['document_url'],
        'documentDate': _document_date(doc.get('last_updated_date', '')),
        'documentUpdated': doc.get('last_updated_date') or None,
        'revisionNumber': _revision(m.get('revision_number', '')),
        'medicineStatus': status,
        'authorisationDate': _ema_date(m.get('marketing_authorisation_date', '')),
        'endDate': _ema_date(m.get(end_field, '')),
        'pdfPath': _pdf_name(number),
        'status': 'pending' if valid else 'skipped_url',
    }


def _documents_from_ineligible_rows(
    medicines: list[dict[str, Any]],
    unmatched: list[tuple[dict[str, Any], str]],
    by_product: dict[str, list[dict[str, Any]]],
    used_urls: set[str],
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """Pair eligible rows that have no document with the document of an ineligible row whose slug is theirs minus `-N`.

    A pair is made only when exactly one unmatched row and exactly one ineligible human row
    share the base slug, and the document is no other row's.
    """
    targets: dict[str, list[dict[str, Any]]] = {}
    for m, slug in unmatched:
        if found := SLUG_PLUS_N.match(slug):
            targets.setdefault(found.group(1), []).append(m)
    donors: dict[str, list[dict[str, Any]]] = {}
    for m in medicines:
        slug = _epar_slug(m.get('medicine_url', ''))
        if m.get('category') == 'Human' and m.get('medicine_status') not in STATUSES and slug in targets:
            donors.setdefault(slug, []).append(m)
    pairs = []
    for base, (donor, *more_donors) in donors.items():
        documents = by_product.get(donor['ema_product_number'])
        if more_donors or len(targets[base]) != 1 or not documents:
            continue
        doc = _best_document(documents)
        if doc['document_url'] in used_urls:
            continue
        target = targets[base][0]
        logger.info(
            f'{doc["document_url"]} filed under {donor["ema_product_number"]} ({donor["medicine_status"]}, '
            f'slug {base}) goes to {target["ema_product_number"]} ({target["medicine_status"]})'
        )
        pairs.append((target, doc))
    return pairs


def select_products(medicines: list[dict[str, Any]], documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Build the manifest rows, before download, for human medicines in `STATUSES` with a product information document.

    Documents join medicines by product number, stripped of spaces. A medicine with no
    product information document under its number takes those whose URL file name starts
    with `{slug}-epar-product-information`, the slug being its EPAR page name. A medicine
    still without one, whose slug is a base slug plus `-N`, takes the document of the one
    ineligible row whose slug is that base, when it is the only such medicine and no other
    row has the document. A document belongs to one medicine: when several rows resolve
    to it, the row whose slug the file name carries keeps it, else the authorised row,
    and the others are left out.

    Rows whose document URL is not an English PDF get `status='skipped_url'`; the rest
    get `status='pending'`. When a product has several documents, an English PDF wins,
    then the most recently updated. `endDate` is the withdrawal, expiry, revocation or
    lapse date, or the suspension date for a suspended medicine. `documentUpdated` is the
    document's `last_updated_date` as the report gives it.
    """
    product_information = [d for d in documents if d.get('type') == 'product-information']
    by_product: dict[str, list[dict[str, Any]]] = {}
    for d in product_information:
        by_product.setdefault(d['ema_product_number'].replace(' ', ''), []).append(d)

    rows = []
    slugs: list[str | None] = []
    unmatched: list[tuple[dict[str, Any], str]] = []
    used_urls: set[str] = set()
    for m in medicines:
        if m.get('category') != 'Human' or m.get('medicine_status') not in STATUSES:
            continue
        slug = _epar_slug(m.get('medicine_url', ''))
        candidates = by_product.get(m['ema_product_number'])
        if not candidates and slug:
            prefix = f'{slug}-epar-product-information'
            candidates = [d for d in product_information if _file_name(d['document_url']).startswith(prefix)]
        if not candidates:
            if slug:
                unmatched.append((m, slug))
            continue
        used_urls.update(d['document_url'] for d in candidates)
        rows.append(_manifest_row(m, _best_document(candidates)))
        slugs.append(slug)
    for m, doc in _documents_from_ineligible_rows(medicines, unmatched, by_product, used_urls):
        rows.append(_manifest_row(m, doc))
        slugs.append(_epar_slug(m.get('medicine_url', '')))
    return _one_row_per_document(rows, slugs)


def _same_document(row: dict[str, Any], previous: dict[str, Any]) -> bool:
    """Same URL and update; a previous row without `documentUpdated` compares its date-only `documentDate`."""
    updated = row['documentUpdated']
    if not updated or row['documentUrl'] != previous.get('documentUrl'):
        return False
    if previous.get('documentUpdated'):
        return updated == previous['documentUpdated']
    return updated[:10] == previous.get('documentDate')


def carried_forward(rows: list[dict[str, Any]], previous: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Map each product number to its previous manifest row if that row was downloaded and its document is unchanged."""
    by_number = {p['emaProductNumber']: p for p in previous if p.get('status') == 'downloaded'}
    return {
        row['emaProductNumber']: by_number[row['emaProductNumber']]
        for row in rows
        if row['emaProductNumber'] in by_number and _same_document(row, by_number[row['emaProductNumber']])
    }


def _now() -> str:
    return datetime.now(UTC).isoformat()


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
            row.update(status='downloaded', downloadSource='fetched', downloadedAt=_now())
        except Exception as e:
            logger.error(f'could not download {row["documentUrl"]}: {e}')
            row['status'] = 'failed'

    def _copy_pdf(self, row: dict[str, Any], previous: dict[str, Any]) -> bool:
        """Copy the previous version's PDF; it keeps the previous `downloadedAt`, else the previous blob's mtime."""
        source = StorageHandle(f'{self.spec.previous}/pdf/{row["pdfPath"]}', self.context.config)
        try:
            downloaded_at = previous.get('downloadedAt')
            if downloaded_at is None:
                mtime = source.stat().mtime
                downloaded_at = None if mtime is None else datetime.fromtimestamp(mtime, tz=UTC).isoformat()
            content, _ = source.read()
            self._write(f'pdf/{row["pdfPath"]}', content)
        except Exception as e:
            logger.warning(f'could not copy {source.absolute}, fetching it instead: {e}')
            return False
        row.update(status='downloaded', downloadSource='copied', downloadedAt=downloaded_at)
        return True

    def _previous_rows(self) -> list[dict[str, Any]]:
        if self.spec.previous is None:
            return []
        text, _ = StorageHandle(f'{self.spec.previous}/manifest.jsonl', self.context.config).read_text()
        return [json.loads(line) for line in text.splitlines() if line.strip()]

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
        for row in rows:
            row.update(downloadSource=None, downloadedAt=None)
        pending = [r for r in rows if r['status'] == 'pending']
        carried = carried_forward(pending, self._previous_rows())
        copy_semaphore = asyncio.Semaphore(COPY_CONCURRENCY)

        async def copy(row: dict[str, Any]) -> bool:
            async with copy_semaphore:
                return await asyncio.to_thread(self._copy_pdf, row, carried[row['emaProductNumber']])

        to_copy = [r for r in pending if r['emaProductNumber'] in carried]
        copied = await asyncio.gather(*(copy(r) for r in to_copy))
        copied_numbers = {r['emaProductNumber'] for r, ok in zip(to_copy, copied, strict=True) if ok}
        pending = [r for r in pending if r['emaProductNumber'] not in copied_numbers]
        logger.info(f'{len(rows)} products selected, {len(copied_numbers)} PDFs copied, {len(pending)} to download')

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
        failed = [r for r in pending if r['status'] == 'failed']
        if failed:
            logger.info(f'{len(failed)} PDFs failed, fetching them again in {RETRY_PASS_WAIT_SECONDS}s')
            await asyncio.to_thread(time.sleep, RETRY_PASS_WAIT_SECONDS)
            for row in failed:
                await asyncio.to_thread(self._download_pdf, row)

        for row in rows:
            row['pdfPath'] = f'{self.spec.destination}/pdf/{row["pdfPath"]}'
        lines = (json.dumps(r, default=lambda o: o.isoformat()) for r in rows)
        self._write('manifest.jsonl', ('\n'.join(lines) + '\n').encode())
        failed = sum(r['status'] == 'failed' for r in rows)
        logger.info(f'manifest written: {len(rows)} rows, {failed} failed')
        return self
