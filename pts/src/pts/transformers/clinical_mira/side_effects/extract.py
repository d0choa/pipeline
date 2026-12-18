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
from pts.transformers.clinical_mira.side_effects.schemas import (
    ExtractPrompt,
    SideEffectExtraction,
    extraction_schema,
    load_prompt,
)
from pts.transformers.clinical_mira.side_effects.units import UNIT_RENDER_VERSION, Unit
from pts.transformers.clinical_mira.staged_outputs import schema_digest

if TYPE_CHECKING:
    from pydantic import BaseModel

WORKSPACE_ID_ENV = 'ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID'
"""Environment variable holding the Claude workspace id of the default client."""
EXTRACT_MODEL = 'side_effects_extract'
"""Name of the model in the record store."""
EXTRACT_EFFORT = 'medium'
EXTRACT_MAX_TOKENS = 32000
EXTRACT_PROMPT: ExtractPrompt = 'extract_v8'
PDF_TASK = (
    'The attached PDF holds part of section 4.8 "Undesirable effects" of an EU summary of product '
    'characteristics, cropped to the section. Extract the adverse events from the last page only. When the '
    'PDF has two pages, the first is the previous page, given as context (for example for a table that '
    'continues); do not extract from it.'
)


def side_effects_revision(
    model: str,
    system_prompt: str,
    render_version: int,
    effort: str,
    max_tokens: int,
    schema: type[BaseModel] = SideEffectExtraction,
) -> str:
    """The sha256 hex of what shapes a side-effect extraction.

    The digest of the response ``schema``, ``system_prompt``, ``model``, ``render_version``, ``effort``,
    ``max_tokens`` and the PDF task text.
    """
    document = json.dumps(
        {
            'schema': schema_digest(schema),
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


def record_text(unit: Unit, run: int, attempt: int = 1) -> str:
    """The record store's text of ``unit`` in ``run``; attempt 1 carries no suffix, so earlier records stay valid."""
    text = f'{unit.unit_key}|run={run}'
    return text if attempt == 1 else f'{text}|attempt={attempt}'


def merge_parts(outputs: list[str], schema: type[BaseModel]) -> str:
    """One extraction JSON of ``schema`` holding the lists of ``outputs``, in part order.

    The adverse events are concatenated. A footnote repeated with the same marker, text and table number, and a
    scope statement repeated with the same text and ``applies_to``, as on the page two parts overlap, are kept once.
    """
    parts = [schema.model_validate_json(output).model_dump() for output in outputs]
    merged = {'adverse_events': [event for part in parts for event in part['adverse_events']]}
    keys = {'footnotes': ('marker', 'text', 'table_number'), 'scope_statements': ('text', 'applies_to')}
    for field, key in keys.items():
        if field not in schema.model_fields:
            continue
        seen = set()
        merged[field] = []
        for item in (item for part in parts for item in part[field]):
            if (identity := tuple(item[name] for name in key)) not in seen:
                seen.add(identity)
                merged[field].append(item)
    return schema.model_validate(merged).model_dump_json()


def needs_retry(output: str | None, *, min_contexts: int = 4, max_unquoted: float = 0.5) -> bool:
    """Whether an extraction output has at least ``min_contexts`` contexts and more than ``max_unquoted`` unquoted."""
    if output is None:
        return False
    contexts = [c for event in json.loads(output)['adverse_events'] for c in event['contexts']]
    if len(contexts) < min_contexts:
        return False
    unquoted = sum(not (c.get('evidence_quote') or '').strip() for c in contexts)
    return unquoted / len(contexts) > max_unquoted


def _content(unit: Unit) -> list[dict]:
    data = base64.standard_b64encode(unit.pdf).decode()
    return [
        {'type': 'document', 'source': {'type': 'base64', 'media_type': 'application/pdf', 'data': data}},
        {'type': 'text', 'text': PDF_TASK},
    ]


def run_records(
    contents: dict[str, list[dict]],
    *,
    response_model: type[BaseModel],
    system_prompt: str,
    revision: str,
    model: str,
    effort: str,
    max_tokens: int,
    record_model: str,
    batch_name: str,
    run_tag: str,
    store_uri: str,
    config: Config,
    client: Any = None,
    max_systemic_rounds: int = 3,
    final_errors: tuple[str, ...] = (),
) -> tuple[dict[str, str], dict[str, str]]:
    """Answer each record text with Claude, through the record store.

    ``contents`` maps a record text to its message content blocks. Records are scoped by ``revision``, which must
    cover everything that shapes an answer. A text that fails with an error outside
    :py:data:`.moa.claude.CONTENT_ERRORS` is recorded nowhere and submitted again in a new round, up to
    ``max_systemic_rounds`` rounds in all. A text that fails with an error in ``final_errors`` gets no further
    attempt, in this run or a later one.

    Returns:
        The output JSON per text that has one, and the last error per text that has none: this run's, else that of
        its latest stored failed record.

    Raises:
        ComputeAborted: If there is something to compute, no client is given and the workspace id variable is unset.
    """
    store_root = store_uri.rstrip('/')
    errors: dict[str, str] = {}

    def compute(texts: list[str]) -> list[tuple[str | None, str | None] | None]:
        if client is None and not os.environ.get(WORKSPACE_ID_ENV):
            msg = f'{WORKSPACE_ID_ENV} is not set, so {len(texts)} requests cannot be sent to Claude'
            raise ComputeAborted(msg)
        results, failed = run_batch_cached(
            [(text, text) for text in texts],
            system_prompt=system_prompt,
            response_model=response_model,
            model=model,
            effort=effort,
            max_tokens=max_tokens,
            # scoped by the revision: the batch runner's result key does not cover effort or max tokens
            cache_path=config.work_path / f'{record_model}_cache-{revision[:16]}.jsonl',
            state_uri=f'{store_root}/batches/{batch_name}.json',
            client=client,
            contents={text: contents[text] for text in texts},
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
    last_errors: dict[str, str] = {}
    pending = list(contents)
    for round_number in range(max_systemic_rounds):
        errors.clear()
        mapped = map_texts(
            pl.Series('text', pending),
            compute,
            f'{store_root}/{record_model}',
            record_model,
            revision,
            new_run_id(f'{run_tag}-round{round_number}'),
            config,
            output_dtype=pl.String(),
            allow_failures=True,
            final_errors=final_errors,
        )
        outputs.update(zip(mapped.frame['text'].to_list(), mapped.frame['output'].to_list(), strict=True))
        last_errors.update(mapped.errors)
        last_errors.update(errors)
        pending = [text for text in pending if text not in outputs and errors.get(text) not in (None, *CONTENT_ERRORS)]
        if not pending:
            break
    return outputs, {text: error for text, error in last_errors.items() if text not in outputs}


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
    attempt: int = 1,
    effort: str = EXTRACT_EFFORT,
    prompt: ExtractPrompt = EXTRACT_PROMPT,
) -> pl.DataFrame:
    """Extract the side effects of ``units`` in run number ``run``.

    A unit that fails with an error outside :py:data:`.moa.claude.CONTENT_ERRORS` (an expired request, an
    overloaded API) is recorded nowhere, so it uses up no attempt, and is submitted again in a new round, each with
    its own run id, up to ``max_systemic_rounds`` rounds in all. A unit still failing so after the last round has a
    null ``output`` and its error. A unit that fails every attempt carries its last error, stored by an earlier run
    when this one computes nothing for it. A unit that stops at ``max_tokens`` gets one attempt only.

    Args:
        units: The page units.
        run: The run number, one of the K independent extractions of a unit.
        store_uri: Root of the record stores, an absolute URI.
        snapshot: The staging version. Prefixes the id of the run written and names the batch state file.
        config: The otter config.
        client: The Anthropic client, ``AnthropicGoogleCloud()`` when ``None``.
        model: The Claude model, part of the records' revision.
        max_systemic_rounds: Rounds of submissions, the first included, a unit may take for systemic failures.
        attempt: The attempt number; a retry (2), a half-page extraction (3) and a quarter-page one (4) have their
            own records and tags.
        effort: The Claude effort, part of the records' revision.
        prompt: The packaged extraction prompt, part of the records' revision.

    Returns:
        pl.DataFrame: ``unit_key``, ``run``, ``output`` (the JSON of the prompt's :py:func:`extraction_schema`, or null)
        and ``error`` (or null), one row per unit.

    Raises:
        ComputeAborted: If there is something to extract, no client is given and the workspace id variable is unset.
    """
    system_prompt = load_prompt(prompt)
    schema = extraction_schema(prompt)
    revision = side_effects_revision(model, system_prompt, UNIT_RENDER_VERSION, effort, EXTRACT_MAX_TOKENS, schema)
    by_text = {record_text(unit, run, attempt): unit for unit in units}
    suffix = {1: '', 2: '-retry', 3: '-half', 4: '-quarter'}[attempt]
    outputs, errors = run_records(
        {text: _content(unit) for text, unit in by_text.items()},
        response_model=schema,
        system_prompt=system_prompt,
        revision=revision,
        model=model,
        effort=effort,
        max_tokens=EXTRACT_MAX_TOKENS,
        record_model=EXTRACT_MODEL,
        batch_name=f'side_effects-{snapshot}-{revision[:16]}-run{run}{suffix}',
        run_tag=f'{snapshot}-run{run}{suffix}',
        store_uri=store_uri,
        config=config,
        client=client,
        max_systemic_rounds=max_systemic_rounds,
        # a page cut short at the output cap is cut short again; it is halved instead
        final_errors=('max_tokens',),
    )
    rows = []
    for unit in units:
        text = record_text(unit, run, attempt)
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
