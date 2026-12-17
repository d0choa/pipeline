"""Evaluation report of the EMA sample snapshot: yield, drops, fill rates, judged precision, recall, EFO match, spend.

Every section is computed overall and per ``sampleStratum``. Writes ``report.json`` and ``report.md``.

Usage (from ``pts``): uv run --frozen python -I ../experiments/side_effects/sample/evaluate.py
       <snapshot_dir> <sample_manifest> <recall_dir> <out_dir> [--work DIR] [--efo PATH]
Paths may be local or ``gs://``. Without the recall outputs or ``--work`` those sections say ``not run`` or ``n/a``.
"""

from __future__ import annotations

import argparse
import io
import json
import math
import re
import statistics
import sys
import tempfile
from pathlib import Path
from typing import Any

import polars as pl
from otter.config.model import Config
from otter.storage.synchronous.handle import StorageHandle
from otter.util.errors import NotFoundError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'bakeoff'))
from pts.transformers.clinical_mira.moa.claude import read_usage
from score import CACHE_READ, PRICES

DEFAULT_EFO = Path(__file__).resolve().parents[3] / 'work/side-effects/raw/efo/efo.obo'
MIN_JUDGED = 5
"""Judged rows a group needs for its stratum precision to be reported."""


def _groups(summary: pl.DataFrame) -> dict[str, pl.Expr]:
    """The summary rows each ``judgeReason`` group stands for.

    ``widened`` (only with ``quoteWidened``) takes the widened rows, which the other groups exclude; no
    ``prose_only`` without ``tableContext``.
    """
    widened = pl.col('quoteWidened').fill_null(False) if 'quoteWidened' in summary.columns else pl.lit(False)
    agreed = (pl.col('agreement') >= 1) & ~widened
    groups = {'sample': agreed, 'disagreement': (pl.col('agreement') < 1) & ~widened}
    if 'tableContext' in summary.columns and 'frequencyCategory' in summary.columns:
        prose = agreed & (pl.col('tableContext') == False) & pl.col('frequencyCategory').is_null()  # noqa: E712
        groups = {'sample': agreed & ~prose, 'prose_only': prose, 'disagreement': groups['disagreement']}
    if 'quoteWidened' in summary.columns:
        groups = {'widened': widened, **groups}
    return groups


CONTEXT_FILL = ('frequencyPercent', 'frequencyWord', 'patientPopulation', 'severity')
SUMMARY_FILL = ('frequencyCategory',)
COST_MODELS = (('side_effects_extract', 'claude-haiku-5-5'), ('side_effects_judge', 'claude-sonnet-5-5'))


def _norm(text: str) -> str:
    return ' '.join(text.split()).casefold()


def weighted_precision(summary: pl.DataFrame) -> dict[str, float]:
    """Judged precision, each ``judgeReason`` group weighted by the summary rows it stands for.

    ``widened`` stands for the rows with ``quoteWidened`` (a summary without that column has no ``widened`` group).
    Of the others, ``disagreement`` stands for every row with ``agreement < 1``, ``prose_only`` for the agreed rows
    with no ``tableContext`` and no ``frequencyCategory`` and ``sample`` for the other agreed ones (a summary without
    ``tableContext`` has no ``prose_only`` group, and ``sample`` stands for every agreed row). Rows
    with a ``judgeError`` or no verdict are not judged. A group without judged rows makes its share, and the
    totals, ``nan``.

    Returns:
        dict[str, float]: ``precision`` and ``unclear_share`` overall, and per group ``<g>_n_judged``,
        ``<g>_precision``, ``<g>_unclear`` (shares of the group's judged rows) and ``<g>_weight``.
    """
    total = summary.height
    empty = math.nan if total == 0 else 0.0
    result: dict[str, float] = {'precision': empty, 'unclear_share': empty}
    for group, stands_for in _groups(summary).items():
        weight = summary.filter(stands_for).height / total if total else 0.0
        judged = summary.filter(
            (pl.col('judgeReason') == group) & pl.col('judgeVerdict').is_not_null() & pl.col('judgeError').is_null()
        )
        n = judged.height
        yes = judged.filter(pl.col('judgeVerdict') == 'yes').height
        unclear = judged.filter(pl.col('judgeVerdict') == 'unclear').height
        result[f'{group}_weight'] = weight
        result[f'{group}_n_judged'] = n
        result[f'{group}_precision'] = yes / n if n else math.nan
        result[f'{group}_unclear'] = unclear / n if n else math.nan
        if weight == 0:
            continue
        result['precision'] += weight * (yes / n) if n else math.nan
        result['unclear_share'] += weight * (unclear / n) if n else math.nan
    return result


def efo_exact(terms: list[str], obo_path: str | Path) -> dict[str, str | None]:
    """The EFO id of each term whose name or EXACT synonym equals it, up to case and whitespace.

    Obsolete terms are ignored. Terms matching several EFO terms get the first in file order.
    """
    index: dict[str, str] = {}
    stanza: list[str] | None = None
    for line in [*Path(obo_path).read_text(encoding='utf-8').splitlines(), '[End]']:
        if line.startswith('['):
            if stanza is not None:
                _index_term(stanza, index)
            stanza = [] if line == '[Term]' else None
        elif stanza is not None:
            stanza.append(line)
    return {term: index.get(_norm(term)) for term in terms}


def _index_term(stanza: list[str], index: dict[str, str]) -> None:
    if 'is_obsolete: true' in stanza:
        return
    ident = next((s[4:].strip() for s in stanza if s.startswith('id: ')), None)
    if ident is None:
        return
    for line in stanza:
        if line.startswith('name: '):
            index.setdefault(_norm(line[6:]), ident)
        elif match := re.match(r'synonym: "((?:[^"\\]|\\.)*)" EXACT\b', line):
            index.setdefault(_norm(match.group(1).replace('\\"', '"')), ident)


def recall_proxy(contexts: pl.DataFrame, missed: pl.DataFrame, checked: pl.DataFrame) -> dict[str, Any]:
    """Recall on the checked units: extracted events on the unit's page / (extracted + missed).

    Each row of ``checked`` (``unitKey, emaProductNumber, smpcId, page``) is a data point, keyed on all four columns.
    Extracted events are the distinct events of any run on that product, smpc and page; missed ones are the unit's
    distinct missed events. A unit with neither is vacuous: recall 1.0 in the macro mean, nothing in the pooled counts.
    """
    unit = ['unitKey', 'emaProductNumber', 'smpcId', 'page']
    extracted = contexts.group_by('emaProductNumber', 'smpcId', 'page').agg(found=pl.col('adverseEvent').n_unique())
    lost = missed.group_by(unit).agg(missed=pl.col('adverseEvent').n_unique())
    units = (
        checked
        .select(unit)
        .unique()
        .join(extracted, on=['emaProductNumber', 'smpcId', 'page'], how='left')
        .join(lost, on=unit, how='left')
        .with_columns(pl.col('found', 'missed').fill_null(0))
        .with_columns(
            recall=pl
            .when(pl.col('found') + pl.col('missed') > 0)
            .then(pl.col('found') / (pl.col('found') + pl.col('missed')))
            .otherwise(1.0)
        )
    )
    found, lost_n = int(units['found'].sum()), int(units['missed'].sum())
    return {
        'status': 'run',
        'units_checked': units.height,
        'units_vacuous': units.filter(pl.col('found') + pl.col('missed') == 0).height,
        'found': found,
        'missed': lost_n,
        'recall': found / (found + lost_n) if found + lost_n else None,
        'recall_macro': units['recall'].mean() if units.height else None,
    }


def _location(path: str | Path) -> str:
    """The URI, or the absolute local path (otter resolves relative ones against its work path)."""
    return str(path) if '://' in str(path) else str(Path(path).resolve())


def _join(base: str | Path, *parts: str) -> str:
    return '/'.join([_location(base).rstrip('/'), *parts])


def _read_bytes(location: str | Path, config: Config) -> bytes:
    return StorageHandle(_location(location), config=config).read()[0]


def _read_frame(location: str | Path, config: Config) -> pl.DataFrame:
    return pl.read_parquet(io.BytesIO(_read_bytes(location, config)))


def _read_optional(location: str, config: Config) -> pl.DataFrame | None:
    """The parquet at ``location``, or ``None`` when it does not exist; any other error raises."""
    try:
        return _read_frame(location, config)
    except NotFoundError:
        return None


def _write(content: str, location: str, config: Config) -> None:
    if '://' not in location:
        Path(location).parent.mkdir(parents=True, exist_ok=True)
    with StorageHandle(location, config=config).open('wb') as handle:
        handle.write(content.encode('utf-8'))


def cost(work: Path, n_products: int) -> dict[str, Any]:
    """Tokens and USD per model from the batch caches in ``work`` (the ``run_parity.cost`` pattern)."""
    models: dict[str, dict[str, float]] = {}
    for record_model, model in COST_MODELS:
        t = {'input': 0, 'output': 0, 'cache_read': 0, 'cache_write': 0, 'requests': 0}
        for cache in work.glob(f'{record_model}_cache-*.jsonl'):
            for usage in read_usage(cache).values():
                t['requests'] += 1
                t['input'] += usage['input_tokens']
                t['output'] += usage['output_tokens']
                t['cache_read'] += usage['cache_read_input_tokens']
                t['cache_write'] += usage['cache_creation_input_tokens']
        p_in, p_out = PRICES[model]
        input_cost = t['input'] + t['cache_write'] * 1.25 + t['cache_read'] * CACHE_READ
        t['usd'] = (input_cost * p_in + t['output'] * p_out) / 1e6
        models[model] = t
    usd = sum(t['usd'] for t in models.values())
    return {'models': models, 'usd': usd, 'usd_per_product': usd / n_products if n_products else None}


def _fill(frame: pl.DataFrame, fields: tuple[str, ...]) -> dict[str, float | None]:
    n = frame.height
    return {f: (frame[f].is_not_null().sum() / n if n and f in frame.columns else None) for f in fields}


def _efo(terms: pl.Series, matches: dict[str, str | None]) -> dict[str, float | None]:
    """Share of distinct terms (up to case and whitespace) and of non-null rows that match EFO."""
    rows = [t for t in terms.to_list() if t is not None]
    distinct = {_norm(t): t for t in rows}
    return {
        'rows': terms.len(),
        'null_rows': terms.null_count(),
        'distinct_terms': len(distinct),
        'distinct_rate': sum(matches.get(t) is not None for t in distinct.values()) / len(distinct)
        if distinct
        else None,
        'row_rate': sum(matches.get(t) is not None for t in rows) / len(rows) if rows else None,
    }


def _judge(summary: pl.DataFrame, metadata: dict[str, Any] | None) -> dict[str, Any]:
    """The judge section; ``summary`` includes the rejected rows, which are judged ``no``."""
    result: dict[str, Any] = weighted_precision(summary)
    verdicts = summary.filter(pl.col('judgeVerdict').is_not_null())['judgeVerdict'].value_counts()
    result['verdicts'] = dict(verdicts.iter_rows())
    result['errors'] = summary.filter(pl.col('judgeError').is_not_null()).height
    result['precision_too_few'] = any(
        result[f'{g}_n_judged'] < MIN_JUDGED
        for g in _groups(summary)
        if g != 'widened' or summary.filter(pl.col('quoteWidened').fill_null(False)).height
    )
    if metadata and 'judge' in metadata:
        result['run'] = metadata['judge']
    return result


def section(
    tables: dict[str, pl.DataFrame],
    products: set[str],
    *,
    recall: tuple[pl.DataFrame, pl.DataFrame] | None,
    matches: dict[str, str | None] | None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The report of the ``products`` among ``tables`` (``summary``, ``contexts``, ``dropped``, ``products``).

    A ``rejected`` table joins ``summary`` for the judge section only.
    """
    pick = {k: v.filter(pl.col('emaProductNumber').is_in(products)) for k, v in tables.items()}
    summary, contexts, dropped, prods = pick['summary'], pick['contexts'], pick['dropped'], pick['products']
    extracted = prods.filter(pl.col('status') == 'extracted')
    units = [u for u in extracted['units'].to_list() if u is not None]
    n_dropped = dropped.height
    out: dict[str, Any] = {
        'products': {
            'total': len(products),
            **dict(prods['status'].value_counts().iter_rows()),
            'missing_from_snapshot': len(products) - prods.height,
        }
        | ({'truncated_sections': int(prods['truncated'].fill_null(0).sum())} if 'truncated' in prods.columns else {}),
        'units_per_product': {'min': min(units), 'median': statistics.median(units), 'max': max(units)}
        if units
        else None,
        'rows': {'summary': summary.height, 'contexts': contexts.height, 'dropped': n_dropped},
        'dropped': {
            'share': n_dropped / (n_dropped + contexts.height) if n_dropped + contexts.height else None,
            'by_reason': dict(dropped['dropReason'].value_counts().iter_rows()),
            'by_reason_share': {
                r: n / (n_dropped + contexts.height) for r, n in dropped['dropReason'].value_counts().iter_rows()
            },
        },
        'fill_rates': {'contexts': _fill(contexts, CONTEXT_FILL), 'summary': _fill(summary, SUMMARY_FILL)},
        'assertions': dict(contexts['assertion'].value_counts().iter_rows()),
        'judge': _judge(pl.concat([summary, pick['rejected']]) if 'rejected' in pick else summary, metadata),
        'efo': None,
    }
    if recall is None:
        out['recall'] = {'status': 'not run'}
    else:
        missed, checked = recall
        out['recall'] = recall_proxy(
            contexts,
            missed.filter(pl.col('emaProductNumber').is_in(products)),
            checked.filter(pl.col('emaProductNumber').is_in(products)),
        )
    if matches is not None:
        out['efo'] = {
            'adverseEvent': _efo(summary['adverseEvent'], matches),
            'termCanonical': _efo(contexts['termCanonical'], matches),
        }
    return out


def _clean(value: Any) -> Any:
    """JSON-safe copy: ``nan`` becomes ``None``."""
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def _flatten(value: Any, prefix: str = '') -> dict[str, Any]:
    if isinstance(value, dict):
        return {k: v for key, item in value.items() for k, v in _flatten(item, f'{prefix}{key}.').items()}
    return {prefix.rstrip('.'): value}


def _cell(value: Any) -> str:
    if value is None:
        return 'n/a'
    return f'{value:.3f}' if isinstance(value, float) else str(value)


def markdown(report: dict[str, Any]) -> str:
    """The report as one table per section: a row per measure, a column for overall and each stratum."""
    names = list(report['sections'])
    heads = [n.replace('|', '\\|') for n in names]
    flat = {n: _flatten(report['sections'][n]) for n in names}
    keys = list(dict.fromkeys(k for n in names for k in flat[n]))
    lines = [f'# Sample evaluation: {report["snapshot"]}', '']
    for top in dict.fromkeys(k.split('.')[0] for k in keys):
        lines += [f'## {top}', '', '| measure | ' + ' | '.join(heads) + ' |', '|---|' + '---|' * len(names)]
        lines += [
            f'| {k[len(top) + 1 :] or top} | ' + ' | '.join(_cell(flat[n].get(k)) for n in names) + ' |'
            for k in keys
            if k.split('.')[0] == top
        ]
        lines.append('')
    lines += ['## cost', '', '```json', json.dumps(report['cost'], indent=2), '```', '']
    return '\n'.join(lines)


def evaluate(
    snapshot_dir: str | Path,
    manifest: str | Path,
    recall_dir: str | Path,
    out_dir: str | Path,
    *,
    efo_path: str | Path | None = DEFAULT_EFO,
    work: Path | None = None,
    config: Config | None = None,
) -> dict[str, Any]:
    """Write ``report.json`` and ``report.md`` under ``out_dir`` and return the report."""
    config = config or Config(
        step='side_effects_eval', steps=['side_effects_eval'], work_path=Path(tempfile.mkdtemp(prefix='eval-'))
    )
    tables = {
        t: _read_frame(_join(snapshot_dir, t, 'data.parquet'), config)
        for t in ('summary', 'contexts', 'dropped', 'products')
    }
    rejected = _read_optional(_join(snapshot_dir, 'rejected', 'data.parquet'), config)
    if rejected is not None:
        tables['rejected'] = rejected
    metadata = None
    for candidate in (_join(snapshot_dir, 'summary', 'metadata.json'), _join(snapshot_dir, 'metadata.json')):
        try:
            metadata = json.loads(_read_bytes(candidate, config))
            break
        except NotFoundError:  # absent in either place
            continue
    rows = [json.loads(line) for line in _read_bytes(manifest, config).decode('utf-8').splitlines() if line.strip()]
    strata: dict[str, set[str]] = {}
    for row in rows:
        strata.setdefault(row['sampleStratum'], set()).add(row['emaProductNumber'])
    sampled = set().union(*strata.values()) if strata else set()
    missed = _read_optional(_join(recall_dir, 'missed.parquet'), config)
    checked = _read_optional(_join(recall_dir, 'units_checked.parquet'), config)
    if (missed is None) != (checked is None):
        msg = f'{recall_dir} has only one of missed.parquet and units_checked.parquet'
        raise ValueError(msg)
    recall = None if missed is None or checked is None else (missed, checked)
    matches = None
    if efo_path is not None and Path(efo_path).exists():
        terms = {
            t
            for col, table in (('adverseEvent', 'summary'), ('termCanonical', 'contexts'))
            for t in tables[table][col].drop_nulls().to_list()
        }
        matches = efo_exact(sorted(terms), efo_path)
    sections = {
        name: section(
            tables, products, recall=recall, matches=matches, metadata=metadata if name == 'overall' else None
        )
        for name, products in {'overall': sampled, **dict(sorted(strata.items()))}.items()
    }
    report = {
        'snapshot': str(snapshot_dir),
        'recall_run': recall is not None,
        'sections': _clean(sections),
        'cost': cost(work, len(sampled)) if work is not None else None,
    }
    out = _location(out_dir).rstrip('/')
    _write(json.dumps(report, indent=2, default=str), f'{out}/report.json', config)
    _write(markdown(report), f'{out}/report.md', config)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot_dir')
    parser.add_argument('sample_manifest')
    parser.add_argument('recall_dir')
    parser.add_argument('out_dir')
    parser.add_argument('--work', type=Path, help='directory of the batch caches, for the cost section')
    parser.add_argument('--efo', type=Path, default=DEFAULT_EFO)
    args = parser.parse_args()
    report = evaluate(
        args.snapshot_dir, args.sample_manifest, args.recall_dir, args.out_dir, efo_path=args.efo, work=args.work
    )
    if not report['recall_run']:
        print(f'WARNING: no recall outputs in {args.recall_dir}; the recall section says "not run"')  # noqa: T201
    print(f'wrote report for {len(report["sections"]) - 1} strata to {args.out_dir}')  # noqa: T201


if __name__ == '__main__':
    main()
