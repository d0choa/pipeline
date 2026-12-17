"""Judge the side effects the extraction runs disagree on, and a sample of those they agree on.

Each ``(product, event, pages)`` is a record, answered by Claude from the unit PDF of every page the event was
extracted from. The record text carries the judge revision, so a change of prompt or model recomputes.
"""

from __future__ import annotations

import base64
import hashlib
import json
import random
from typing import TYPE_CHECKING, Any

import polars as pl

from pts.transformers.clinical_mira.record_store import read_records
from pts.transformers.clinical_mira.side_effects.extract import run_records
from pts.transformers.clinical_mira.side_effects.schemas import JudgeVerdict, load_prompt
from pts.transformers.clinical_mira.side_effects.units import UNIT_RENDER_VERSION, Unit
from pts.transformers.clinical_mira.staged_outputs import schema_digest

if TYPE_CHECKING:
    from otter.config.model import Config

JUDGE_MODEL = 'side_effects_judge'
"""Name of the model in the record store."""
JUDGE_EFFORT = 'medium'
JUDGE_MAX_TOKENS = 16000
QUESTION = (
    "Does this page state '{event}' as an observed adverse reaction of this medicine "
    '(not negated, hypothetical, a class effect, an animal finding, or placebo only)?'
)


def judge_revision(model: str, system_prompt: str) -> str:
    """The sha256 hex of what shapes a verdict: the schema digest, prompt, question, model and unit rendering."""
    document = json.dumps(
        {
            'schema': schema_digest(JudgeVerdict),
            'prompt': system_prompt,
            'question': QUESTION,
            'model': model,
            'render_version': UNIT_RENDER_VERSION,
            'effort': JUDGE_EFFORT,
            'max_tokens': JUDGE_MAX_TOKENS,
        },
        sort_keys=True,
    )
    return hashlib.sha256(document.encode('utf-8')).hexdigest()


def _is_prose_only(summary: pl.DataFrame) -> pl.Expr:
    """Rows all runs agree on that no table context or frequency category supports; none without ``tableContext``."""
    if 'tableContext' not in summary.columns or 'frequencyCategory' not in summary.columns:
        return pl.lit(False)
    return (pl.col('agreement') >= 1) & (pl.col('tableContext') == False) & pl.col('frequencyCategory').is_null()  # noqa: E712


def select_for_judging(
    summary: pl.DataFrame,
    sample_share: float = 0.05,
    seed: int = 0,
    prose_share: float = 0.5,
    widened_share: float = 0.15,
) -> pl.DataFrame:
    """Select the rows to judge: a seeded share of the widened rows, disagreements, and shares of the agreed ones.

    A row with ``quoteWidened`` is in the ``widened`` stratum and in no other: a seeded ``widened_share`` of those rows,
    agreed or not. Of the other rows, every one with ``agreement < 1``, a seeded ``prose_share`` of the prose-only
    agreed rows and a seeded ``sample_share`` of the rest of the agreed rows. A prose-only row is agreed, has no
    ``tableContext`` and no ``frequencyCategory``; a summary without ``tableContext`` has none. A summary without
    ``quoteWidened`` has no widened rows.

    Returns:
        pl.DataFrame: The selected rows in the order of ``summary``, with ``judgeReason`` (``widened``,
        ``disagreement``, ``prose_only`` or ``sample``).
    """
    widened = pl.col('quoteWidened').fill_null(False) if 'quoteWidened' in summary.columns else pl.lit(False)
    indexed = summary.with_row_index('_row').with_columns(
        widened.alias('_widened'), _is_prose_only(summary).alias('_prose')
    )
    rest = indexed.filter(~pl.col('_widened'))
    prose = rest.filter(pl.col('_prose'))
    other = rest.filter((pl.col('agreement') >= 1) & ~pl.col('_prose'))

    def draw(frame: pl.DataFrame, share: float) -> pl.DataFrame:
        return frame.sample(n=round(frame.height * share), seed=seed) if frame.height else frame

    return (
        pl
        .concat([
            draw(indexed.filter(pl.col('_widened')), widened_share).with_columns(
                pl.lit('widened').alias('judgeReason')
            ),
            rest.filter(pl.col('agreement') < 1).with_columns(pl.lit('disagreement').alias('judgeReason')),
            draw(prose, prose_share).with_columns(pl.lit('prose_only').alias('judgeReason')),
            draw(other, sample_share).with_columns(pl.lit('sample').alias('judgeReason')),
        ])
        .sort('_row')
        .drop('_row', '_widened', '_prose')
    )


def _record_text(row: dict, pages: list[Unit], revision: str) -> str:
    where = ','.join(unit.unit_key for unit in pages)
    return f'{row["emaProductNumber"]}|{row["adverseEvent"]}|{where}|judge={revision[:16]}'


def _requests(rows: list[dict], units: list[Unit], revision: str) -> list[tuple[str | None, list[Unit]]]:
    """Per row, its record text and the units of its ``unitKeys`` among ``units``; no text when there are none."""
    by_key = {unit.unit_key: unit for unit in units}
    requests: list[tuple[str | None, list[Unit]]] = []
    for row in rows:
        pages = [by_key[key] for key in row['unitKeys'] if key in by_key]
        requests.append((_record_text(row, pages, revision) if pages else None, pages))
    return requests


def pending_judgements(
    selected: pl.DataFrame,
    units: list[Unit],
    *,
    store_uri: str,
    config: Config,
    model: str = 'claude-sonnet-5-5',
) -> int:
    """The judge requests of ``selected`` (see :py:func:`judge`) without an ``ok`` record at the judge revision."""
    revision = judge_revision(model, load_prompt('judge'))
    texts = {text for text, _ in _requests(selected.to_dicts(), units, revision) if text is not None}
    records = read_records(f'{store_uri.rstrip("/")}/{JUDGE_MODEL}', config, pl.String())
    done = set(records.filter((pl.col('status') == 'ok') & (pl.col('model_revision') == revision))['text'].to_list())
    return len(texts - done)


def cap_judging(
    selected: pl.DataFrame,
    units: list[Unit],
    *,
    max_requests: int | None,
    seed: int,
    sample_reserve: float = 0.3,
    store_uri: str,
    config: Config,
    model: str = 'claude-sonnet-5-5',
) -> pl.DataFrame:
    """Keep rows of ``selected`` so that at most ``max_requests`` judge requests are sent.

    Rows with a stored ``ok`` judgement (or no units) cost no request and are all kept. Of the rest, a seeded random
    order comes first for the ``widened`` rows, then for the ``round(max_requests * sample_reserve)`` reserved rows of
    ``sample`` (the larger half) and ``prose_only``, a short group's remainder going to the other; then the
    ``disagreement`` rows, then the rest, truncated to the cap.

    Returns:
        pl.DataFrame: The kept rows in the order of ``selected``; ``selected`` itself when ``max_requests`` is None
        or not exceeded.
    """
    if max_requests is None:
        return selected
    revision = judge_revision(model, load_prompt('judge'))
    rows = selected.to_dicts()
    records = read_records(f'{store_uri.rstrip("/")}/{JUDGE_MODEL}', config, pl.String())
    done = set(records.filter((pl.col('status') == 'ok') & (pl.col('model_revision') == revision))['text'].to_list())
    costly = [
        i for i, (text, _) in enumerate(_requests(rows, units, revision)) if text is not None and text not in done
    ]
    if len(costly) <= max_requests:
        return selected
    rng = random.Random(seed)
    groups: dict[str, list[int]] = {}
    for reason in ('widened', 'disagreement', 'sample', 'prose_only'):
        groups[reason] = [i for i in costly if rows[i]['judgeReason'] == reason]
        rng.shuffle(groups[reason])
    reserve = round(max_requests * sample_reserve)
    take_sample = min(len(groups['sample']), reserve - reserve // 2)
    take_prose = min(len(groups['prose_only']), reserve - take_sample)
    take_sample = min(len(groups['sample']), reserve - take_prose)
    ordered = (
        groups['widened']
        + groups['sample'][:take_sample]
        + groups['prose_only'][:take_prose]
        + groups['disagreement']
        + groups['sample'][take_sample:]
        + groups['prose_only'][take_prose:]
    )
    dropped = set(ordered[max_requests:])
    return selected.with_row_index('_row').filter(~pl.col('_row').is_in(dropped)).drop('_row')


def _content(row: dict, pages: list[Unit]) -> list[dict]:
    documents = [
        {
            'type': 'document',
            'source': {
                'type': 'base64',
                'media_type': 'application/pdf',
                'data': base64.standard_b64encode(unit.pdf).decode(),
            },
        }
        for unit in pages
    ]
    return [*documents, {'type': 'text', 'text': QUESTION.format(event=row['adverseEvent'])}]


def judge(
    selected: pl.DataFrame,
    units: list[Unit],
    *,
    store_uri: str,
    snapshot: str,
    config: Config,
    client: Any = None,
    model: str = 'claude-sonnet-5-5',
) -> pl.DataFrame:
    """Add ``judgeVerdict``, ``judgeRationale`` and ``judgeError`` to the rows of ``selected``.

    The judge sees the PDF of each unit in the row's ``unitKeys`` that is among ``units``, one document block per
    unit. A row with no such unit (``judgeError`` ``no_units``), or whose request failed (``judgeError`` the error
    type), has null verdict and rationale.

    Args:
        selected: Summary rows (:py:func:`select_for_judging`), with ``emaProductNumber``, ``adverseEvent`` and
            ``unitKeys``.
        units: The page units the summary was built from.
        store_uri: Root of the record stores, an absolute URI.
        snapshot: The staging version, naming the batch state file.
        config: The otter config.
        client: The Anthropic client, ``AnthropicGoogleCloud()`` when ``None`` and there is something to judge.
        model: The judge's Claude model, part of the records' revision.

    Returns:
        pl.DataFrame: ``selected`` with the two columns added, in its order.

    Raises:
        ComputeAborted: If there is something to judge, no client is given and the workspace id variable is unset.
    """
    system_prompt = load_prompt('judge')
    revision = judge_revision(model, system_prompt)
    rows = selected.to_dicts()
    requests = _requests(rows, units, revision)
    texts = [text for text, _ in requests]
    contents = {
        text: _content(row, pages) for row, (text, pages) in zip(rows, requests, strict=True) if text is not None
    }
    outputs, errors = (
        run_records(
            contents,
            response_model=JudgeVerdict,
            system_prompt=system_prompt,
            revision=revision,
            model=model,
            effort=JUDGE_EFFORT,
            max_tokens=JUDGE_MAX_TOKENS,
            record_model=JUDGE_MODEL,
            batch_name=f'side_effects_judge-{snapshot}-{revision[:16]}',
            run_tag=f'{snapshot}-judge',
            store_uri=store_uri,
            config=config,
            client=client,
        )
        if contents
        else ({}, {})
    )
    verdicts = [JudgeVerdict.model_validate_json(outputs[t]) if t is not None and t in outputs else None for t in texts]
    judge_errors = ['no_units' if t is None else None if t in outputs else errors.get(t, 'failed') for t in texts]
    return selected.with_columns(
        pl.Series('judgeVerdict', [v.verdict if v else None for v in verdicts], dtype=pl.String),
        pl.Series('judgeRationale', [v.reason if v else None for v in verdicts], dtype=pl.String),
        pl.Series('judgeError', judge_errors, dtype=pl.String),
    )
