"""Transformer that stages the side effects stated in section 4.8 of EMA's product information.

Each downloaded product's PDF is cut into page units, and every unit is extracted ``runs`` times through the record
store, so a rerun computes only what the store lacks. The extractions become grounded contexts, dropped contexts and
a per-product summary, labelled with each product's main regimen, read from its 4.8 and, for a medicine indicated
only in combination, from its 4.1; of its ``product`` and ``combination`` rows, those the runs disagree on and a
sample of the rest are judged. The snapshot is five write-once tables beneath ``<destination>/<tag>/``:
``products``, ``dropped``, ``contexts``, ``rejected`` (the summary rows the judge answered ``no`` to) and, last,
``summary``, so a published summary means a complete snapshot.
"""

from __future__ import annotations

import hashlib
import io
import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Literal

import polars as pl
from loguru import logger
from otter.storage.synchronous.handle import StorageHandle
from pydantic import BaseModel, ConfigDict

from pts.transformers.clinical_mira.record_store import ComputeAborted, publish_snapshot, read_records
from pts.transformers.clinical_mira.side_effects.extract import (
    EXTRACT_EFFORT,
    EXTRACT_MODEL,
    EXTRACT_PROMPT,
    extract_units,
    merge_parts,
    needs_retry,
    record_text,
)
from pts.transformers.clinical_mira.side_effects.indications import (
    merge_indications,
    read_indications,
    unbacked_drug_alone,
)
from pts.transformers.clinical_mira.side_effects.judge import cap_judging, judge, select_for_judging
from pts.transformers.clinical_mira.side_effects.labels import active_substances, label_contexts
from pts.transformers.clinical_mira.side_effects.layers import grounded_frames, summary_frame, units_frame
from pts.transformers.clinical_mira.side_effects.regimens import read_main_regimens, regimen_texts, type_regimens
from pts.transformers.clinical_mira.side_effects.schemas import ExtractPrompt, extraction_schema
from pts.transformers.clinical_mira.side_effects.scopes import LEVELS, carry_scopes, label_defaults, scopes_frame
from pts.transformers.clinical_mira.side_effects.structure import (
    carry_table_numbers,
    footnote_members,
    resolve_footnotes,
)
from pts.transformers.clinical_mira.side_effects.units import (
    Unit,
    build_units,
    half_key,
    half_units,
    pdf_indication,
)
from pts.transformers.clinical_mira.staged_outputs import SIDE_EFFECTS_EMA
from pts.transformers.clinical_mira.staging_errors import ComputeTooLarge

if TYPE_CHECKING:
    from collections.abc import Callable

    from otter.config.model import Config

JUDGE_SEED = 0
"""Seed of the sample of agreed summary rows sent to the judge."""
DEFAULT_FILTER = 'attribution = product'
"""The filter a reader of the summary applies unless they ask for other attributions."""
JUDGED_ATTRIBUTIONS = ('product', 'combination')
"""The attributions the judge's question fits; rows of the others keep a null verdict and stay in the summary."""
JUDGE_COLUMNS = ['judgeReason', 'judgeVerdict', 'judgeRationale', 'judgeError']
MAX_SPLIT_DEPTH = 2
"""How many times a unit-run stopped at ``max_tokens`` is halved: into half-pages, then a capped half into quarters.
    A part still stopped at ``max_tokens`` at this depth is final, and its unit-run keeps the error."""
SPLIT_NAMES = {1: 'half-page', 2: 'quarter-page'}
PDF_SCHEMA = {'emaProductNumber': pl.String, 'pdfSha256': pl.String, 'downloadedAt': pl.Datetime('us', 'UTC')}
"""The version of the PDF a product was read from: ``pdfSha256``, the hex SHA-256 of its bytes, and ``downloadedAt``,
    the manifest's (when pis fetched the PDF, kept when it copies the PDF forward), else the storage's modification
    time (for GCS, otter's ``stat().mtime`` is the blob's ``updated``: the copy time for a copied PDF), null when
    neither gives one."""
MEDICINE_SCHEMA = {'medicineStatus': pl.String, 'authorisationDate': pl.Date, 'endDate': pl.Date}
"""The manifest's medicine columns the summary carries, null when the manifest lacks them."""


@dataclass
class ProductRead:
    """What the step reads from one product's PDF: its page units, its section 4.1 and the version of its bytes."""

    units: list[Unit]
    indication: str | None
    """The text of its section 4.1 (:py:func:`.units.pdf_indication`), None when there is none."""
    pdf_sha256: str
    """The hex SHA-256 of the bytes read."""
    downloaded_at: datetime | None
    """The storage's modification time, in UTC, None when it gives none. ``downloadedAt`` takes it only when the
        manifest has none (see ``PDF_SCHEMA``)."""


class SideEffectsEmaSettings(BaseModel):
    """Settings for the side_effects_ema transformer."""

    model_config = ConfigDict(extra='forbid')

    store_uri: str
    """Root of the record stores, an absolute URI. Sits outside the staging version so a unit seen in an earlier
        version is not extracted again."""
    snapshot: str
    """The staging version. Prefixes the id of the runs this step writes and names the batch state files."""
    runs: int = SIDE_EFFECTS_EMA.params['runs']
    """Independent extractions of each unit."""
    max_products: int | None = None
    """The most products to process, the first by EMA product number among the downloaded ones, or None for all.
        When set, ``products`` lists only those; otherwise it lists every manifest row."""
    judge_sample_share: float = SIDE_EFFECTS_EMA.params['judge_sample_share']
    """Share of the summary rows all runs agree on, other than the prose-only ones, that is judged too."""
    judge_prose_share: float = SIDE_EFFECTS_EMA.params['judge_prose_share']
    """Share of the prose-only agreed rows (no table context, no frequency category) that is judged."""
    judge_widened_share: float = SIDE_EFFECTS_EMA.params['judge_widened_share']
    """Share of the rows with a widened quote (``quoteWidened``) that is judged, whatever their agreement."""
    judge_sample_reserve: float = SIDE_EFFECTS_EMA.params['judge_sample_reserve']
    """Share of ``max_judge`` reserved for the ``sample`` and ``prose_only`` rows, ahead of the disagreements; the
        ``widened`` rows come before both."""
    extract_effort: Literal['low', 'medium', 'high'] = EXTRACT_EFFORT
    """Claude effort of the extraction. Part of the extraction revision, so of the snapshot tag."""
    extract_prompt: ExtractPrompt = EXTRACT_PROMPT
    """Packaged prompt of the extraction. Part of the extraction revision, so of the snapshot tag."""
    max_compute: int | None = None
    """The most unit extractions the run may compute, or None for no limit. More aborts the run before any batch."""
    max_judge: int | None = None
    """The most judge requests the run may send, or None for no limit. Beyond it a seeded subset is judged,
        the widened rows first, then the reserved share of agreed rows, then disagreements, and the other
        selected rows keep a null verdict."""
    confidence_model: dict[str, float] | None = None
    """Coefficients of the summary's ``confidence`` (``intercept`` and the features of ``layers.CONFIDENCE_FEATURES``),
        or None to leave it null. Part of the snapshot tag when set."""
    workspace_id_env: str = 'ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID'
    """Name of the environment variable holding the Claude workspace id."""

    def params(self) -> dict[str, Any]:
        """The parameters of the snapshot tag these settings stage."""
        return {
            **SIDE_EFFECTS_EMA.params,
            'runs': self.runs,
            'judge_sample_share': self.judge_sample_share,
            'judge_prose_share': self.judge_prose_share,
            'judge_widened_share': self.judge_widened_share,
            'judge_sample_reserve': self.judge_sample_reserve,
            **({} if self.confidence_model is None else {'confidence_model': self.confidence_model}),
        }


def read_manifest(uri: str, config: Config) -> pl.DataFrame:
    """The products of the pis manifest ``uri`` (jsonl), ordered by product number.

    ``documentDate``, ``authorisationDate`` and ``endDate`` are dates and ``downloadedAt`` a UTC datetime, null when
    unparsable; ``medicineStatus``, ``authorisationDate``, ``endDate`` and ``downloadedAt`` are null when the manifest
    lacks them.

    Raises:
        ValueError: If a product number appears on more than one row.
    """
    content, _ = StorageHandle(uri, config=config).read()
    manifest = pl.read_ndjson(io.BytesIO(content), infer_schema_length=None)
    duplicated = manifest.filter(pl.col('emaProductNumber').is_duplicated())['emaProductNumber'].unique().sort()
    if duplicated.len():
        msg = f'{duplicated.len()} products on more than one manifest row, e.g. {duplicated.head(5).to_list()}'
        raise ValueError(msg)
    absent = [c for c in (*MEDICINE_SCHEMA, 'downloadedAt') if c not in manifest.columns]
    return (
        manifest
        .with_columns(pl.lit(None, dtype=pl.String).alias(c) for c in absent)
        .with_columns(
            *(
                pl.col(c).cast(pl.String).str.to_date(strict=False)
                for c in ('documentDate', 'authorisationDate', 'endDate')
            ),
            pl.col('medicineStatus').cast(pl.String),
            pl.col('downloadedAt').cast(pl.String).str.to_datetime(time_unit='us', time_zone='UTC', strict=False),
        )
        .sort('emaProductNumber')
    )


def _read_product(number: str, uri: str, config: Config) -> ProductRead | str:
    """What the step reads from one product's PDF, or the error that kept it from being read or cut."""
    try:
        handle = StorageHandle(uri, config=config)
        content, _ = handle.read()
        mtime = handle.stat().mtime
        return ProductRead(
            units=build_units(content, number),
            indication=pdf_indication(content),
            pdf_sha256=hashlib.sha256(content).hexdigest(),
            downloaded_at=None if mtime is None else datetime.fromtimestamp(mtime, tz=UTC),
        )
    except Exception as e:
        logger.error(f'{number}: could not cut {uri} into units: {e}')
        return f'{type(e).__name__}: {e}'


def _product_units(
    manifest: pl.DataFrame, pdf_dir: str, config: Config
) -> tuple[list[Unit], dict[str, str], dict[str, ProductRead]]:
    """The page units of every product, the error of each unreadable PDF and the read of every other one.

    The errors and reads are keyed by product. One product a task over a process pool of the machine's cores; results
    are gathered in manifest order.
    """
    rows = manifest.select('emaProductNumber', 'pdfPath').rows()
    if not rows:
        return [], {}, {}
    numbers = [number for number, _ in rows]
    uris = [f'{pdf_dir.rstrip("/")}/{pdf_path.rpartition("/")[2]}' for _, pdf_path in rows]
    units: list[Unit] = []
    errors: dict[str, str] = {}
    reads: dict[str, ProductRead] = {}
    # spawn, not fork: polars' thread pool does not survive a fork
    with ProcessPoolExecutor(
        max_workers=min(os.cpu_count() or 1, len(rows)), mp_context=multiprocessing.get_context('spawn')
    ) as pool:
        for number, result in zip(numbers, pool.map(_read_product, numbers, uris, [config] * len(rows)), strict=True):
            if isinstance(result, str):
                logger.error(f'{number}: {result}')
                errors[number] = result
            else:
                units += result.units
                reads[number] = result
    return units, errors, reads


def _pdf_versions(reads: dict[str, ProductRead], manifest: pl.DataFrame) -> pl.DataFrame:
    """Per product read, the version of its PDF (``PDF_SCHEMA``): the manifest's ``downloadedAt``, else the read's."""
    read = pl.DataFrame(
        [(number, read.pdf_sha256, read.downloaded_at) for number, read in reads.items()],
        schema=PDF_SCHEMA,
        orient='row',
    )
    return (
        read
        .join(manifest.select('emaProductNumber', 'downloadedAt'), on='emaProductNumber', how='left', suffix='Manifest')
        .with_columns(downloadedAt=pl.coalesce('downloadedAtManifest', 'downloadedAt'))
        .select(*PDF_SCHEMA)
    )


def _with_versions(summary: pl.DataFrame, versions: pl.DataFrame, manifest: pl.DataFrame) -> pl.DataFrame:
    """The summary with its product's ``pdfSha256``, ``downloadedAt`` and ``MEDICINE_SCHEMA`` after ``documentDate``."""
    columns = summary.columns
    at = columns.index('documentDate') + 1
    return (
        summary
        .join(versions, on='emaProductNumber', how='left', maintain_order='left')
        .join(
            manifest.select('emaProductNumber', *MEDICINE_SCHEMA),
            on='emaProductNumber',
            how='left',
            maintain_order='left',
        )
        .select(*columns[:at], 'pdfSha256', 'downloadedAt', *MEDICINE_SCHEMA, *columns[at:])
    )


def _records(store_uri: str, revision: str, config: Config) -> pl.DataFrame:
    """The extraction records at ``revision``."""
    records = read_records(f'{store_uri.rstrip("/")}/{EXTRACT_MODEL}', config, pl.String())
    return records.filter(pl.col('model_revision') == revision)


def _missing(texts: set[str], store_uri: str, revision: str, config: Config, *, capped_done: bool = False) -> int:
    """The record ``texts`` with no ``ok`` record at ``revision``, nor, if ``capped_done``, a ``max_tokens`` one.

    A record stopped at ``max_tokens`` is final: :py:func:`.extract_units` never sends its text again.
    """
    records = _records(store_uri, revision, config)
    done = records.filter(pl.col('status') == 'ok')['text'].to_list()
    if capped_done:
        done += _capped_texts(records)
    return len(texts - set(done))


def _capped_texts(records: pl.DataFrame) -> list[str]:
    """The texts of ``records`` stopped at ``max_tokens``."""
    return records.filter((pl.col('status') == 'failed') & (pl.col('error') == 'max_tokens'))['text'].to_list()


def _split_attempt(depth: int) -> int:
    """The extraction attempt of a part ``depth`` halvings below its unit: 3 for a half-page, 4 for a quarter."""
    return 2 + depth


def _split_done(part: Unit, run: int, depth: int, ok: set[str], capped: set[str]) -> bool:
    """Whether every leaf of the split below ``part``, a capped part ``depth`` halvings deep, is stored.

    A leaf is a part stored ``ok``, or one stopped at ``max_tokens`` at ``MAX_SPLIT_DEPTH``, which is final; a part
    stopped at ``max_tokens`` above that depth is halved again. The record texts depend on the key alone, so no part
    is cut.
    """
    for n in (1, 2):
        half = replace(part, unit_key=half_key(part.unit_key, n))
        text = record_text(half, run, _split_attempt(depth + 1))
        if text in ok:
            continue
        if text in capped and (depth + 1 == MAX_SPLIT_DEPTH or _split_done(half, run, depth + 1, ok, capped)):
            continue
        return False
    return True


def _pending(units: list[Unit], runs: int, store_uri: str, revision: str, config: Config) -> int:
    """The first-attempt unit extractions without an ``ok`` record at ``revision``.

    A unit-run that stopped at ``max_tokens`` counts as done when every leaf of its split is stored (see
    :py:func:`_split_done` and :py:func:`_retry_capped`): a part capped at ``MAX_SPLIT_DEPTH`` is final, and the run
    keeps its error.
    """
    records = _records(store_uri, revision, config)
    ok = set(records.filter(pl.col('status') == 'ok')['text'].to_list())
    capped = set(_capped_texts(records))
    pending = {
        (unit.unit_key, run)
        for unit in units
        for run in range(1, runs + 1)
        if record_text(unit, run) not in ok
        and not (record_text(unit, run) in capped and _split_done(unit, run, 0, ok, capped))
    }
    return len(pending)


def _retry_flagged(
    extractions: pl.DataFrame,
    units: list[Unit],
    settings: SideEffectsEmaSettings,
    revision: str,
    pending: int,
    config: Config,
    client: Any,
) -> tuple[pl.DataFrame, int, int]:
    """Extract once more each unit-run whose output is mostly unquoted, and replace its row where there is output.

    Returns:
        The extractions, the number of unit-runs whose row a retry replaced and the number of retries the store
        lacked when it began.

    Raises:
        ComputeTooLarge: If the first pass and the retries still to compute pass ``max_compute``: a snapshot published
            without them could not take them later, so the operator raises the cap and reruns.
    """
    by_key = {unit.unit_key: unit for unit in units}
    flagged = {
        run: [by_key[key] for key, output in rows if needs_retry(output)]
        for run, rows in (
            (run, extractions.filter(pl.col('run') == run).select('unit_key', 'output').iter_rows())
            for run in range(1, settings.runs + 1)
        )
    }
    total = sum(len(flagged_units) for flagged_units in flagged.values())
    if not total:
        return extractions, 0, 0
    texts = {record_text(unit, run, 2) for run, flagged_units in flagged.items() for unit in flagged_units}
    # a retry stopped at max_tokens is final, as extract_units never sends its text again
    to_compute = _missing(texts, settings.store_uri, revision, config, capped_done=True)
    if settings.max_compute is not None and pending + to_compute > settings.max_compute:
        msg = (
            f'{total} unit runs returned most contexts without a quote; {to_compute} retries and {pending} '
            f'extractions to compute, more than max_compute {settings.max_compute}'
        )
        raise ComputeTooLarge(msg)
    logger.info(f'retrying {total} unit runs that returned most contexts without a quote')
    retried = pl.concat([
        extract_units(
            flagged_units,
            run=run,
            store_uri=settings.store_uri,
            snapshot=settings.snapshot,
            config=config,
            client=client,
            model=SIDE_EFFECTS_EMA.model,
            attempt=2,
            effort=settings.extract_effort,
            prompt=settings.extract_prompt,
        )
        for run, flagged_units in flagged.items()
        if flagged_units
    ]).filter(pl.col('output').is_not_null())
    replaced = extractions.join(retried, on=['unit_key', 'run'], how='left', suffix='_retry', maintain_order='left')
    logger.info(f'{retried.height} of {total} retried unit runs replaced')
    return (
        replaced.with_columns(
            output=pl.coalesce('output_retry', 'output'),
            error=pl
            .when(pl.col('output_retry').is_not_null())
            .then(pl.lit(None, pl.String))
            .otherwise(pl.col('error')),
        ).select(extractions.columns),
        retried.height,
        to_compute,
    )


def _retry_capped(
    extractions: pl.DataFrame,
    units: list[Unit],
    settings: SideEffectsEmaSettings,
    revision: str,
    pending: int,
    config: Config,
    client: Any,
) -> tuple[pl.DataFrame, int, int]:
    """Extract as two half-pages each unit-run that stopped at ``max_tokens``, and merge its parts into its row.

    A half that stops at ``max_tokens`` is halved again, down to ``MAX_SPLIT_DEPTH`` (quarters). A row is replaced
    when every leaf of its split has output, by the leaves' outputs merged in page order; otherwise it keeps its
    output and error.

    Returns:
        The extractions, the number of unit-runs whose row their parts replaced and the number of unit-runs whose
        split went down to quarters.

    Raises:
        ComputeTooLarge: If, at a depth, the first pass, the retries and the split extractions still to compute pass
            ``max_compute``; ``pending`` counts the first two.
    """
    by_key = {unit.unit_key: unit for unit in units}
    roots = {
        run: [
            by_key[key]
            for key in extractions.filter((pl.col('run') == run) & (pl.col('error') == 'max_tokens'))['unit_key']
        ]
        for run in range(1, settings.runs + 1)
    }
    total = sum(len(run_roots) for run_roots in roots.values())
    if not total:
        return extractions, 0, 0
    halves: dict[tuple[str, int], tuple[Unit, Unit]] = {}
    outputs: dict[tuple[str, int], str | None] = {}
    computed = 0
    level = roots
    for depth in range(1, MAX_SPLIT_DEPTH + 1):
        if not any(level.values()):
            break
        parts = {}
        for run, run_level in level.items():
            for part in run_level:
                halves[(part.unit_key, run)] = half_units(part)
            parts[run] = [half for part in run_level for half in halves[(part.unit_key, run)]]
        attempt = _split_attempt(depth)
        texts = {record_text(part, run, attempt) for run, run_parts in parts.items() for part in run_parts}
        to_compute = _missing(texts, settings.store_uri, revision, config, capped_done=True)
        stopped = sum(len(run_level) for run_level in level.values())
        if settings.max_compute is not None and pending + computed + to_compute > settings.max_compute:
            what = 'unit runs' if depth == 1 else f'{SPLIT_NAMES[depth - 1]} extractions'
            msg = (
                f'{stopped} {what} stopped at max_tokens; {to_compute} {SPLIT_NAMES[depth]} extractions and '
                f'{pending + computed} extractions to compute, more than max_compute {settings.max_compute}'
            )
            raise ComputeTooLarge(msg)
        computed += to_compute
        logger.info(f'extracting {stopped} parts that stopped at max_tokens as {SPLIT_NAMES[depth]}s')
        answered = pl.concat([
            extract_units(
                run_parts,
                run=run,
                store_uri=settings.store_uri,
                snapshot=settings.snapshot,
                config=config,
                client=client,
                model=SIDE_EFFECTS_EMA.model,
                attempt=attempt,
                effort=settings.extract_effort,
                prompt=settings.extract_prompt,
            )
            for run, run_parts in parts.items()
            if run_parts
        ])
        rows = answered.select('unit_key', 'run', 'output', 'error').iter_rows()
        stopped_keys = set()
        for key, run, output, error in rows:
            outputs[(key, run)] = output
            if error == 'max_tokens':
                stopped_keys.add((key, run))
        level = {
            run: [part for part in run_parts if (part.unit_key, run) in stopped_keys]
            for run, run_parts in parts.items()
        }

    def leaves(part: Unit, run: int) -> list[str] | None:
        """The outputs of the leaves of ``part``'s split, in page order, or None when one has none."""
        if (own := outputs.get((part.unit_key, run))) is not None:
            return [own]
        if (part.unit_key, run) not in halves:
            return None
        found = [leaves(half, run) for half in halves[(part.unit_key, run)]]
        return None if any(f is None for f in found) else [o for f in found if f is not None for o in f]

    schema = extraction_schema(settings.extract_prompt)
    merged = {}
    quartered = 0
    for run, run_roots in roots.items():
        for unit in run_roots:
            quartered += any((half.unit_key, run) in halves for half in halves[(unit.unit_key, run)])
            if (parts_out := leaves(unit, run)) is not None:
                merged[(unit.unit_key, run)] = merge_parts(parts_out, schema)
    logger.info(
        f'{len(merged)} of {total} unit runs that stopped at max_tokens replaced by their parts, '
        f'{quartered} split into quarters'
    )
    output = [
        merged.get((key, run), old) for key, run, old in extractions.select('unit_key', 'run', 'output').iter_rows()
    ]
    error = [
        None if (key, run) in merged else old
        for key, run, old in extractions.select('unit_key', 'run', 'error').iter_rows()
    ]
    return (
        extractions.with_columns(output=pl.Series(output, dtype=pl.String), error=pl.Series(error, dtype=pl.String)),
        len(merged),
        quartered,
    )


def _products(
    manifest: pl.DataFrame,
    units: list[Unit],
    extractions: pl.DataFrame,
    pdf_errors: dict[str, str],
    versions: pl.DataFrame,
) -> pl.DataFrame:
    """The manifest rows with their units, ``status``, error, substances and PDF version.

    The error is a failed product's; the PDF version (``PDF_SCHEMA``) is null when the PDF was not read, even when the
    manifest gives a ``downloadedAt``.

    ``failed``: the PDF was not downloaded (``error`` ``download: <manifest status>``) or could not be cut, or a unit
    has no output in some run; ``no_section``: no 4.8 was found.
    """
    unit_products = pl.DataFrame(
        {'unit_key': [u.unit_key for u in units], 'emaProductNumber': [u.ema_product_number for u in units]},
        schema={'unit_key': pl.String, 'emaProductNumber': pl.String},
    )
    failed = (
        extractions
        .filter(pl.col('output').is_null())
        .join(unit_products.unique(), on='unit_key')
        .group_by('emaProductNumber')
        .agg(pl.col('error').min().alias('extractionError'))
    )
    counts = unit_products.group_by('emaProductNumber').agg(pl.len().cast(pl.Int64).alias('units'))
    pdf = pl.DataFrame(
        {'emaProductNumber': list(pdf_errors), 'pdfError': list(pdf_errors.values())},
        schema={'emaProductNumber': pl.String, 'pdfError': pl.String},
    )
    return (
        manifest
        .drop('downloadedAt')
        .join(counts, on='emaProductNumber', how='left', maintain_order='left')
        .join(failed, on='emaProductNumber', how='left', maintain_order='left')
        .join(pdf, on='emaProductNumber', how='left', maintain_order='left')
        .with_columns(
            pl.col('units').fill_null(0),
            error=pl.coalesce(
                pl.when(pl.col('status') != 'downloaded').then(pl.lit('download: ') + pl.col('status')),
                'pdfError',
                'extractionError',
            ),
        )
        .with_columns(
            status=pl
            .when(pl.col('error').is_not_null())
            .then(pl.lit('failed'))
            .when(pl.col('units') == 0)
            .then(pl.lit('no_section'))
            .otherwise(pl.lit('extracted'))
        )
        .drop('pdfError', 'extractionError')
        .with_columns(
            activeSubstances=pl.col('inn').map_elements(
                active_substances, return_dtype=pl.List(pl.String), skip_nulls=False
            )
        )
        .with_columns(combinationProduct=pl.col('activeSubstances').list.len() > 1)
        .join(versions, on='emaProductNumber', how='left', maintain_order='left')
    )


def structured_contexts(
    extractions: pl.DataFrame, unit_rows: pl.DataFrame, manifest: pl.DataFrame, runs: int
) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """The grounded contexts with their footnotes and carried scopes, the dropped contexts, footnotes and scopes.

    Grounding joins the cells a page break cut (:py:func:`.layers.grounded_frames`); then
    :py:func:`.structure.carry_table_numbers`, :py:func:`.structure.resolve_footnotes`,
    :py:func:`.structure.footnote_members`, :py:func:`.scopes.scopes_frame` and :py:func:`.scopes.carry_scopes`.
    """
    contexts, dropped, footnotes = grounded_frames(extractions, unit_rows, manifest, runs=runs)
    scopes = scopes_frame(extractions, unit_rows, runs=runs)
    numbered = carry_table_numbers(contexts, unit_rows)
    expanded = footnote_members(resolve_footnotes(numbered, footnotes), footnotes, unit_rows)
    return carry_scopes(expanded, scopes, unit_rows, manifest), dropped, footnotes, scopes


def labelled_summary(
    contexts: pl.DataFrame,
    products: pl.DataFrame,
    regimens: pl.DataFrame,
    type_texts: Callable[[pl.DataFrame], pl.DataFrame],
    confidence_model: dict[str, float] | None = None,
) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """The labelled contexts, their summary and the typing of the regimen texts.

    ``contexts`` come from :py:func:`structured_contexts`; ``products`` hold ``inn``; ``regimens`` are the merged
    main-regimen and 4.1 reads (:py:func:`.indications.merge_indications`), one row per product. The label defaults
    (:py:func:`.scopes.label_defaults`) join the level texts in :py:func:`.regimens.regimen_texts`, which
    ``type_texts`` types (:py:func:`.regimens.type_regimens` in the step); then :py:func:`.labels.label_contexts` and
    :py:func:`.layers.summary_frame`. A drug-alone read that no context backs gives way to a 4.1 combination-only read
    (:py:func:`.indications.unbacked_drug_alone`): the contexts are labelled again, the new default texts typed.
    """
    defaults = label_defaults(regimens)
    typed = type_texts(regimen_texts(contexts, defaults))
    labelled = label_contexts(contexts, products, regimens, typed, defaults)
    backed = unbacked_drug_alone(regimens, labelled)
    if not backed.equals(regimens):
        regimens, defaults = backed, label_defaults(backed)
        texts = regimen_texts(contexts, defaults).join(
            typed.select('emaProductNumber', 'text'), on=['emaProductNumber', 'text'], how='anti'
        )
        typed = pl.concat([typed, type_texts(texts)], how='diagonal_relaxed')
        labelled = label_contexts(contexts, products, regimens, typed, defaults)
    labelled = labelled.drop('productOnly')
    return labelled, summary_frame(labelled, regimens, confidence_model), typed


def _by_level(column: pl.Series) -> dict[str, int]:
    """The count of each level of :py:data:`.scopes.LEVELS` in ``column``, ``null`` for the contexts with none."""
    found = dict(column.value_counts().iter_rows())
    return {level: int(found.get(level, 0)) for level in LEVELS} | {'null': int(column.null_count())}


def _structure_counts(contexts: pl.DataFrame, footnotes: pl.DataFrame, scopes: pl.DataFrame) -> dict[str, Any]:
    """The table-structure counts of the metadata.

    ``footnotes`` and ``scope_statements`` are the merged page footnotes and scope statements; ``marks`` the contexts'
    row marks and ``marks_resolved`` those a footnote resolved (each mark takes at most one footnote, see
    :py:func:`.side_effects.structure.resolve_footnotes`, so it never exceeds ``marks``); ``treatment_from`` and
    ``source_from`` the contexts by level (see :py:func:`_by_level`); ``cut_cells_joined`` the contexts with a cell
    joined across a page break.
    """
    return {
        'footnotes': footnotes.height,
        'scope_statements': scopes.height,
        'marks': int(contexts['rowMarks'].list.len().sum()),
        'marks_resolved': int(contexts['rowFootnotes'].list.len().sum()),
        'treatment_from': _by_level(contexts['treatmentFrom']),
        'source_from': _by_level(contexts['sourceFrom']),
        'cut_cells_joined': int(contexts['cutCellJoined'].fill_null(value=False).sum()),
    }


def stage_side_effects(
    source: dict[str, str],
    destination: str,
    settings: SideEffectsEmaSettings,
    config: Config,
    client: Any = None,
) -> dict[str, Any]:
    """Stage the side effects of the downloaded EMA product information and publish them as a snapshot.

    Args:
        source: Keys ``manifest``, the pis manifest (jsonl), and ``pdf_dir``, the directory of the downloaded PDFs.
        destination: The directory holding one snapshot per tag.
        settings: The validated settings.
        config: The otter config.
        client: The Anthropic client, ``AnthropicGoogleCloud()`` when ``None``.

    Returns:
        dict[str, Any]: The snapshot tag, the counts in its metadata, the unit extractions to compute, and whether the
        summary was published.

    Raises:
        ValueError: If a product appears on more than one manifest row.
        ComputeTooLarge: If more unit extractions than ``max_compute`` have no ``ok`` record at the current revision,
            counting the retries of mostly unquoted unit runs and the half- and quarter-page extractions of those that
            stopped at ``max_tokens`` (each checked after the pass before it, before publishing).
        ComputeAborted: If there are unit extractions to compute, no client is given and the workspace id variable
            is unset.
    """
    params = settings.params()
    metadata = SIDE_EFFECTS_EMA.metadata(
        params, settings.max_products, settings.extract_effort, settings.extract_prompt
    )
    tag = metadata['tag']
    revision = metadata['model_revisions'][SIDE_EFFECTS_EMA.model]

    manifest = read_manifest(source['manifest'], config)
    downloaded = manifest.filter(pl.col('status') == 'downloaded')
    if settings.max_products is not None:
        downloaded = downloaded.head(settings.max_products)
        manifest = downloaded
    units, pdf_errors, reads = _product_units(downloaded, source['pdf_dir'], config)
    versions = _pdf_versions(reads, manifest)
    logger.info(
        f'{manifest.height} products, {downloaded.height} downloaded, {len(units)} units, '
        f'{len(pdf_errors)} PDFs unreadable'
    )

    pending = _pending(units, settings.runs, settings.store_uri, revision, config)
    if settings.max_compute is not None and pending > settings.max_compute:
        msg = f'{pending} unit extractions to compute, more than max_compute {settings.max_compute}'
        raise ComputeTooLarge(msg)
    if pending and client is None and not os.environ.get(settings.workspace_id_env):
        msg = f'{settings.workspace_id_env} is not set, so {pending} unit extractions cannot be sent to Claude'
        raise ComputeAborted(msg)

    # a unit key is the page's content: products sharing a PDF share their units, extracted once
    distinct = list({unit.unit_key: unit for unit in units}.values())
    first_pass = pl.concat([
        extract_units(
            distinct,
            run=run,
            store_uri=settings.store_uri,
            snapshot=settings.snapshot,
            config=config,
            client=client,
            model=SIDE_EFFECTS_EMA.model,
            effort=settings.extract_effort,
            prompt=settings.extract_prompt,
        )
        for run in range(1, settings.runs + 1)
    ])
    extractions, retried, retries = _retry_flagged(first_pass, distinct, settings, revision, pending, config, client)
    extractions, halved, quartered = _retry_capped(
        extractions, distinct, settings, revision, pending + retries, config, client
    )
    capped_unit_runs = int((first_pass['error'] == 'max_tokens').sum())
    unit_rows = units_frame(units)
    contexts, dropped, footnotes, scopes = structured_contexts(extractions, unit_rows, manifest, settings.runs)
    regimens = read_main_regimens(
        units,
        manifest,
        contexts,
        store_uri=settings.store_uri,
        snapshot=settings.snapshot,
        config=config,
        client=client,
    )
    indications = read_indications(
        {number: read.indication for number, read in reads.items()},
        manifest,
        store_uri=settings.store_uri,
        snapshot=settings.snapshot,
        config=config,
        client=client,
    )
    product_regimens = merge_indications(regimens, indications)
    contexts, summary, typed = labelled_summary(
        contexts,
        manifest,
        product_regimens,
        lambda pairs: type_regimens(
            pairs,
            manifest,
            store_uri=settings.store_uri,
            snapshot=settings.snapshot,
            config=config,
            client=client,
        ),
        settings.confidence_model,
    )

    selected = select_for_judging(
        summary.filter(pl.col('attribution').is_in(JUDGED_ATTRIBUTIONS)),
        settings.judge_sample_share,
        seed=JUDGE_SEED,
        prose_share=settings.judge_prose_share,
        widened_share=settings.judge_widened_share,
    )
    selected_count = selected.height
    selected = cap_judging(
        selected,
        units,
        max_requests=settings.max_judge,
        seed=JUDGE_SEED,
        sample_reserve=settings.judge_sample_reserve,
        store_uri=settings.store_uri,
        config=config,
        model=params['judge_model'],
    )
    logger.info(
        f'judging {selected.height} of {selected_count} selected rows '
        f'({selected_count - selected.height} left unjudged by max_judge {settings.max_judge})'
    )
    judged = judge(
        selected,
        units,
        store_uri=settings.store_uri,
        snapshot=settings.snapshot,
        config=config,
        client=client,
        model=params['judge_model'],
    )
    # keyed on the merge key: two keys of a product can share a display label
    summary = summary.join(
        judged.select('emaProductNumber', 'eventKey', *JUDGE_COLUMNS),
        on=['emaProductNumber', 'eventKey'],
        how='left',
        maintain_order='left',
    ).drop('eventKey')
    summary = _with_versions(summary, versions, manifest)
    rejected = summary.filter(pl.col('judgeVerdict') == 'no')
    summary = summary.filter(pl.col('judgeVerdict').is_null() | (pl.col('judgeVerdict') != 'no'))
    products = _products(manifest, units, extractions, pdf_errors, versions).join(
        product_regimens, on='emaProductNumber', how='left', maintain_order='left'
    )

    statuses = products['status'].value_counts()
    counts = {
        'products': {
            s: int(statuses.filter(pl.col('status') == s)['count'].sum()) for s in ('extracted', 'no_section', 'failed')
        },
        'units': len(units),
        'contexts': contexts.height,
        'dropped': dropped.height,
        'summary': summary.height,
        'rejected': rejected.height,
        'judged': judged.height,
        'retried': retried,
        'halved': halved,
        'quartered': quartered,
        'regimen_reads': regimens.height,
        'regimen_types': typed.height,
        'indication_reads': indications.height,
        'widened': int(contexts['quoteWidened'].fill_null(value=False).sum()),
        'widened_rows': int(summary['quoteWidened'].fill_null(value=False).sum()),
        'variant_merges': int((contexts['variantKey'] != contexts['eventKey']).fill_null(value=False).sum()),
        'by_attribution': {a: int(n) for a, n in summary.group_by('attribution').len().sort('attribution').iter_rows()},
        **_structure_counts(contexts, footnotes, scopes),
        'capped_unit_runs': capped_unit_runs,
    }
    judge_counts = {
        'max_judge': settings.max_judge,
        'selected': selected_count,
        'judged': judged.height,
        'dropped_by_cap': selected_count - judged.height,
    }
    metadata = {**metadata, 'counts': counts, 'judge': judge_counts, 'default_filter': DEFAULT_FILTER}
    uri = f'{destination.rstrip("/")}/{tag}'
    published = False
    for table, frame in (
        ('products', products),
        ('dropped', dropped),
        ('contexts', contexts),
        ('rejected', rejected),
        ('summary', summary),
    ):
        published = publish_snapshot(frame, f'{uri}/{table}', {**metadata, 'table': table}, config)

    return {'tag': tag, **counts, 'to_compute': pending, 'published': published}


def side_effects_ema(
    source: dict[str, str], destination: dict[str, str], settings: dict[str, Any], config: Config
) -> None:
    """Stage the side effects stated in EMA's product information, reusing earlier extractions.

    Args:
        source: Keys ``manifest``, the pis manifest (jsonl), and ``pdf_dir``, the directory of the downloaded PDFs.
        destination: Key ``side_effects``, the directory of tagged snapshots.
        settings: See :py:class:`SideEffectsEmaSettings`.
        config: The otter config.
    """
    s = SideEffectsEmaSettings.model_validate(settings)
    stats = stage_side_effects(source, destination['side_effects'], s, config)
    logger.info(f'side effects staged: {stats}')
