"""Extract the side effects of EMA page units with Claude, through the record store.

Each ``(unit, run)`` is a record: the text is ``<unit_key>|run=<run>``, so the runs of one unit are separate records
and a rerun computes only what the store lacks. The unit's PDF travels as a document block; the text identifies it,
as ``unit_key`` covers the page content and crop. The revision covers everything else that shapes an answer.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
from typing import TYPE_CHECKING, Any

import polars as pl
from otter.config.model import Config

from pts.transformers.clinical_mira.moa.claude import CONTENT_ERRORS, run_batch_cached
from pts.transformers.clinical_mira.record_store import ComputeAborted, map_texts, new_run_id
from pts.transformers.clinical_mira.side_effects.schemas import SideEffectExtraction, load_prompt
from pts.transformers.clinical_mira.side_effects.units import UNIT_RENDER_VERSION, Unit
from pts.transformers.clinical_mira.staged_outputs import schema_digest

if TYPE_CHECKING:
    from collections.abc import Callable

    Compute = Callable[[list[str]], list[tuple[str | None, str | None] | None]]

WORKSPACE_ID_ENV = 'ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID'
"""Environment variable holding the Claude workspace id of the default client."""
EXTRACT_MODEL = 'side_effects_extract'
"""Name of the model in the record store."""
EXTRACT_EFFORT = 'medium'
EXTRACT_MAX_TOKENS = 32000
PDF_TASK = (
    'The attached PDF holds part of section 4.8 "Undesirable effects" of an EU summary of product '
    'characteristics, cropped to the section. Extract the adverse events from the last page only. When the '
    'PDF has two pages, the first is the previous page, given as context (for example for a table that '
    'continues); do not extract from it.'
)


def side_effects_revision(model: str, system_prompt: str, render_version: int, effort: str, max_tokens: int) -> str:
    """The sha256 hex of what shapes a side-effect extraction.

    The response schema digest, ``system_prompt``, ``model``, ``render_version``, ``effort``, ``max_tokens`` and the
    PDF task text.
    """
    document = json.dumps(
        {
            'schema': schema_digest(SideEffectExtraction),
            'prompt': system_prompt,
            'task': PDF_TASK,
            'model': model,
            'render_version': render_version,
            'effort': effort,
            'max_tokens': max_tokens,
        },
        sort_keys=True,
    )
    return hashlib.sha256(document.encode('utf-8')).hexdigest()


def record_text(unit: Unit, run: int) -> str:
    """The record store's text of ``unit`` in ``run``."""
    return f'{unit.unit_key}|run={run}'


def _content(unit: Unit) -> list[dict]:
    data = base64.standard_b64encode(unit.pdf).decode()
    return [
        {'type': 'document', 'source': {'type': 'base64', 'media_type': 'application/pdf', 'data': data}},
        {'type': 'text', 'text': PDF_TASK},
    ]


def extract_units(
    units: list[Unit],
    *,
    run: int,
    store_uri: str,
    snapshot: str,
    config: Config,
    client: Any = None,
    model: str = 'claude-haiku-5-5',
    max_systemic_rounds: int = 3,
) -> pl.DataFrame:
    """Extract the side effects of ``units`` in run number ``run``.

    A unit that fails with an error outside :py:data:`.moa.claude.CONTENT_ERRORS` (an expired request, an
    overloaded API) is recorded nowhere, so it uses up no attempt, and is submitted again in a new round, each with
    its own run id, up to ``max_systemic_rounds`` rounds in all. A unit still failing so after the last round has a
    null ``output`` and its error. A unit that fails every attempt carries its last error.

    Args:
        units: The page units.
        run: The run number, one of the K independent extractions of a unit.
        store_uri: Root of the record stores, an absolute URI.
        snapshot: The staging version. Prefixes the id of the run written and names the batch state file.
        config: The otter config.
        client: The Anthropic client, ``AnthropicGoogleCloud()`` when ``None``.
        model: The Claude model, part of the records' revision.
        max_systemic_rounds: Rounds of submissions, the first included, a unit may take for systemic failures.

    Returns:
        pl.DataFrame: ``unit_key``, ``run``, ``output`` (the JSON of a :py:class:`SideEffectExtraction`, or null)
        and ``error`` (or null), one row per unit.

    Raises:
        ComputeAborted: If there is something to extract, no client is given and the workspace id variable is unset.
    """
    system_prompt = load_prompt('extract_v2')
    revision = side_effects_revision(model, system_prompt, UNIT_RENDER_VERSION, EXTRACT_EFFORT, EXTRACT_MAX_TOKENS)
    store_root = store_uri.rstrip('/')
    by_text = {record_text(unit, run): unit for unit in units}
    errors: dict[str, str] = {}

    def compute(texts: list[str]) -> list[tuple[str | None, str | None] | None]:
        if client is None and not os.environ.get(WORKSPACE_ID_ENV):
            msg = f'{WORKSPACE_ID_ENV} is not set, so {len(texts)} units cannot be sent to Claude'
            raise ComputeAborted(msg)
        results, failed = run_batch_cached(
            [(text, text) for text in texts],
            system_prompt=system_prompt,
            response_model=SideEffectExtraction,
            model=model,
            effort=EXTRACT_EFFORT,
            max_tokens=EXTRACT_MAX_TOKENS,
            # scoped by the revision: the batch runner's result key does not cover effort or max tokens
            cache_path=config.work_path / f'side_effects_extract_cache-{revision[:16]}.jsonl',
            state_uri=f'{store_root}/batches/side_effects-{snapshot}-{revision[:16]}-run{run}.json',
            client=client,
            contents={text: _content(by_text[text]) for text in texts},
        )
        outcomes: list[tuple[str | None, str | None] | None] = []
        for text in texts:
            if text in results:
                outcomes.append((results[text].model_dump_json(), None))
                continue
            error = failed.get(text, 'missing')
            errors[text] = error
            outcomes.append((None, error) if error in CONTENT_ERRORS else None)
        return outcomes

    outputs: dict[str, str] = {}
    pending = list(by_text)
    for round_number in range(max_systemic_rounds):
        errors.clear()
        mapped = map_texts(
            pl.Series('text', pending),
            compute,
            f'{store_root}/{EXTRACT_MODEL}',
            EXTRACT_MODEL,
            revision,
            new_run_id(f'{snapshot}-run{run}-round{round_number}'),
            config,
            output_dtype=pl.String(),
            allow_failures=True,
        )
        outputs.update(zip(mapped.frame['text'].to_list(), mapped.frame['output'].to_list(), strict=True))
        pending = [text for text in pending if text not in outputs and errors.get(text) not in (None, *CONTENT_ERRORS)]
        if not pending:
            break
    rows = []
    for unit in units:
        text = record_text(unit, run)
        output = outputs.get(text)
        rows.append({
            'unit_key': unit.unit_key,
            'run': run,
            'output': output,
            'error': None if output is not None else errors.get(text, 'failed'),
        })
    return pl.DataFrame(
        rows,
        schema={'unit_key': pl.String, 'run': pl.Int64, 'output': pl.String, 'error': pl.String},
        orient='row',
    )
