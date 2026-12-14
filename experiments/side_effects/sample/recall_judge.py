"""Recall judge: what the extraction missed on a seeded sample of page units.

Sonnet gets each sampled unit's PDF and the events extracted from its last page, and returns the adverse reactions
stated there that are not in the list. Batches only, through the record store (model ``side_effects_recall``).

Usage (from ``pts``): uv run --frozen --extra llm python -I ../experiments/side_effects/sample/recall_judge.py
       <snapshot_dir> <pdf_dir> <out_dir> [--store-uri URI] [--n-units 300] [--n-products N]
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import random
import tempfile
from pathlib import Path
from typing import Any

import polars as pl
from otter.config.model import Config
from otter.storage.synchronous.handle import StorageHandle
from pts.transformers.clinical_mira.record_store import read_records
from pts.transformers.clinical_mira.side_effects.extract import run_records
from pts.transformers.clinical_mira.side_effects.units import UNIT_RENDER_VERSION, Unit, build_units
from pts.transformers.clinical_mira.staged_outputs import schema_digest
from pydantic import BaseModel

RECALL_MODEL = 'side_effects_recall'
"""Name of the model in the record store."""
JUDGE_MODEL = 'claude-sonnet-5-5'
EFFORT = 'medium'
MAX_TOKENS = 8000
REQUEST_COST = 0.015
BUDGET = 5.0
SEED = 20261210
PROMPT = Path(__file__).with_name('recall.txt')


class MissedEvent(BaseModel):
    adverse_event: str
    evidence_quote: str


class Missed(BaseModel):
    """The adverse reactions of a page that the extraction did not list."""

    missed: list[MissedEvent]


class BudgetExceededError(RuntimeError):
    """The pending requests would cost more than the recall judge's share."""


def load_prompt() -> str:
    return PROMPT.read_text(encoding='utf-8')


def recall_revision(system_prompt: str, model: str = JUDGE_MODEL) -> str:
    """The sha256 hex of what shapes an answer: schema, prompt, model, unit rendering, effort and max tokens."""
    document = json.dumps(
        {
            'schema': schema_digest(Missed),
            'prompt': system_prompt,
            'model': model,
            'render_version': UNIT_RENDER_VERSION,
            'effort': EFFORT,
            'max_tokens': MAX_TOKENS,
        },
        sort_keys=True,
    )
    return hashlib.sha256(document.encode('utf-8')).hexdigest()


def _norm(text: str) -> str:
    return ' '.join(text.split()).casefold()


def sample_unit_keys(keys: list[str], n_units: int, seed: int) -> list[str]:
    """``n_units`` distinct keys drawn with ``seed`` (all of them when there are fewer), sorted."""
    distinct = sorted(set(keys))
    return sorted(random.Random(seed).sample(distinct, min(n_units, len(distinct))))


def sample_products(products: pl.DataFrame, n_products: int, seed: int) -> pl.DataFrame:
    """``n_products`` products with units drawn with ``seed`` (all of them when there are fewer), by number."""
    numbers = sorted(set(products.filter(pl.col('units') > 0)['emaProductNumber'].to_list()))
    chosen = random.Random(seed).sample(numbers, min(n_products, len(numbers)))
    return products.filter(pl.col('emaProductNumber').is_in(chosen)).sort('emaProductNumber')


def extracted_events(contexts: pl.DataFrame, unit: Unit) -> list[str]:
    """The distinct events of the product's contexts on the unit's last page, from any run and any unit, sorted."""
    rows = contexts.filter(
        (pl.col('emaProductNumber') == unit.ema_product_number)
        & (pl.col('smpcId') == unit.smpc_id)
        & (pl.col('page') == unit.page)
    )
    return sorted(set(rows['adverseEvent'].to_list()))


def _question(events: list[str]) -> str:
    listed = '\n'.join(f'- {e}' for e in events) or '(none)'
    return f'Events already extracted from the last page:\n{listed}'


def _record_text(unit: Unit, events: list[str], revision: str) -> str:
    digest = hashlib.sha256(json.dumps(events).encode()).hexdigest()[:16]
    return f'{unit.ema_product_number}|{unit.unit_key}|{digest}|recall={revision[:16]}'


def _content(unit: Unit, events: list[str]) -> list[dict]:
    document = {
        'type': 'document',
        'source': {
            'type': 'base64',
            'media_type': 'application/pdf',
            'data': base64.standard_b64encode(unit.pdf).decode(),
        },
    }
    return [document, {'type': 'text', 'text': _question(events)}]


def drop_extracted(missed: list[dict], events: list[str]) -> list[dict]:
    """The ``missed`` entries whose event is not in ``events``, up to case and whitespace."""
    known = {_norm(e) for e in events}
    return [m for m in missed if _norm(m['adverse_event']) not in known]


def _join(base: str | Path, *parts: str) -> str:
    return '/'.join([str(base).rstrip('/'), *parts])


def _read(snapshot_dir: str | Path, table: str, config: Config) -> pl.DataFrame:
    content, _ = StorageHandle(_join(snapshot_dir, table, 'data.parquet'), config=config).read()
    return pl.read_parquet(io.BytesIO(content))


def _write(frame: pl.DataFrame, location: str, config: Config) -> None:
    buffer = io.BytesIO()
    frame.write_parquet(buffer)
    with StorageHandle(location, config=config).open('wb') as handle:
        handle.write(buffer.getvalue())


def _units(products: pl.DataFrame, pdf_dir: str | Path, config: Config) -> list[Unit]:
    units: dict[str, Unit] = {}
    for number, pdf_path in products.filter(pl.col('units') > 0).select('emaProductNumber', 'pdfPath').iter_rows():
        content, _ = StorageHandle(_join(pdf_dir, pdf_path.rpartition('/')[2]), config=config).read()
        for unit in build_units(content, number):
            units[unit.unit_key] = unit
    return list(units.values())


def _pending(texts: list[str], store_uri: str, revision: str, config: Config) -> int:
    records = read_records(f'{store_uri.rstrip("/")}/{RECALL_MODEL}', config, pl.String())
    done = set(records.filter((pl.col('status') == 'ok') & (pl.col('model_revision') == revision))['text'].to_list())
    return len(set(texts) - done)


def missed_events(
    snapshot_dir: str | Path,
    pdf_dir: str | Path,
    out_dir: str | Path,
    *,
    n_units: int = 300,
    n_products: int | None = None,
    seed: int = SEED,
    client: Any = None,
    store_uri: str | None = None,
    config: Config | None = None,
) -> pl.DataFrame:
    """Events stated on a sample of units that the extraction did not list.

    Writes ``units_checked.parquet`` (the sampled ``unitKey`` with its ``emaProductNumber``, ``smpcId`` and ``page``)
    and ``missed.parquet`` under ``out_dir``.

    Args:
        snapshot_dir: A published snapshot (``products``, ``contexts`` tables), a path or URI.
        pdf_dir: Path or URI of the directory of the products' PDFs, by the ``pdfPath`` file names.
        out_dir: Output path or URI; local directories are created.
        n_units: Number of distinct units to check.
        n_products: Read only this many products, drawn with ``seed``, before the unit sample; all when ``None``.
        seed: Seed of the product and unit samples.
        client: The Anthropic client; ``AnthropicGoogleCloud()`` when ``None`` and the workspace id is set.
        store_uri: Root of the record stores; ``<out_dir>/store`` when ``None``.
        config: The otter config; one with a temporary work path when ``None``.

    Returns:
        pl.DataFrame: ``emaProductNumber, smpcId, page, unitKey, adverseEvent, evidenceQuote``.

    Raises:
        BudgetExceededError: If the requests without a stored answer would cost more than the budget.
    """
    out = str(out_dir).rstrip('/')
    if '://' not in out:
        Path(out).mkdir(parents=True, exist_ok=True)
    store_uri = store_uri or f'{out}/store'
    config = config or Config(
        step='side_effects_recall', steps=['side_effects_recall'], work_path=Path(tempfile.mkdtemp(prefix='recall-'))
    )
    contexts = _read(snapshot_dir, 'contexts', config)
    products = _read(snapshot_dir, 'products', config)
    if n_products is not None:
        products = sample_products(products, n_products, seed)
    units = _units(products, pdf_dir, config)
    chosen = set(sample_unit_keys([u.unit_key for u in units], n_units, seed))
    sampled = [u for u in units if u.unit_key in chosen]
    checked = pl.DataFrame(
        [
            {'unitKey': u.unit_key, 'emaProductNumber': u.ema_product_number, 'smpcId': u.smpc_id, 'page': u.page}
            for u in sorted(sampled, key=lambda u: u.unit_key)
        ],
        schema={'unitKey': pl.String, 'emaProductNumber': pl.String, 'smpcId': pl.String, 'page': pl.Int64},
    )
    _write(checked, f'{out}/units_checked.parquet', config)
    system_prompt = load_prompt()
    revision = recall_revision(system_prompt)
    events = {u.unit_key: extracted_events(contexts, u) for u in sampled}
    texts = {u.unit_key: _record_text(u, events[u.unit_key], revision) for u in sampled}
    pending = _pending(list(texts.values()), store_uri, revision, config)
    if pending * REQUEST_COST > BUDGET:
        msg = f'{pending} requests would cost about ${pending * REQUEST_COST:.2f}, over the ${BUDGET:.2f} budget'
        raise BudgetExceededError(msg)
    outputs, _ = run_records(
        {texts[u.unit_key]: _content(u, events[u.unit_key]) for u in sampled},
        response_model=Missed,
        system_prompt=system_prompt,
        revision=revision,
        model=JUDGE_MODEL,
        effort=EFFORT,
        max_tokens=MAX_TOKENS,
        record_model=RECALL_MODEL,
        batch_name=f'{RECALL_MODEL}-{revision[:16]}',
        run_tag=RECALL_MODEL,
        store_uri=store_uri,
        config=config,
        client=client,
    )
    rows = []
    for unit in sampled:
        output = outputs.get(texts[unit.unit_key])
        if output is None:
            continue
        rows += [
            {
                'emaProductNumber': unit.ema_product_number,
                'smpcId': unit.smpc_id,
                'page': unit.page,
                'unitKey': unit.unit_key,
                'adverseEvent': item['adverse_event'],
                'evidenceQuote': item['evidence_quote'],
            }
            for item in drop_extracted(json.loads(output)['missed'], events[unit.unit_key])
        ]
    schema = dict.fromkeys(['emaProductNumber', 'smpcId', 'unitKey', 'adverseEvent', 'evidenceQuote'], pl.String) | {
        'page': pl.Int64
    }
    frame = pl.DataFrame(rows, schema=schema).select(
        'emaProductNumber', 'smpcId', 'page', 'unitKey', 'adverseEvent', 'evidenceQuote'
    )
    _write(frame, f'{out}/missed.parquet', config)
    return frame


def client() -> Any:
    import google.auth
    from anthropic import AnthropicGoogleCloud
    from google.auth import impersonated_credentials

    source, _ = google.auth.default(scopes=['https://www.googleapis.com/auth/cloud-platform'])
    credentials = impersonated_credentials.Credentials(
        source_credentials=source,
        target_principal='clinical-staging-llm@open-targets-eu-dev.iam.gserviceaccount.com',
        target_scopes=['https://www.googleapis.com/auth/cloud-platform'],
    )
    return AnthropicGoogleCloud(
        project='open-targets-eu-dev', workspace_id='wrkspc_01PEuYsbEifFUZBttcpwP49Q', credentials=credentials
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot_dir')
    parser.add_argument('pdf_dir')
    parser.add_argument('out_dir')
    parser.add_argument('--store-uri')
    parser.add_argument('--n-units', type=int, default=300)
    parser.add_argument('--n-products', type=int, help='read only this many seeded products, then sample their units')
    args = parser.parse_args()
    frame = missed_events(
        args.snapshot_dir,
        args.pdf_dir,
        args.out_dir,
        n_units=args.n_units,
        n_products=args.n_products,
        client=client(),
        store_uri=args.store_uri,
    )
    print(f'{frame.height} missed events in {frame["unitKey"].n_unique()} units')  # noqa: T201


if __name__ == '__main__':
    main()
