"""Score a full-run snapshot's summary by attribution view, and its ``confidence`` bins, on OnSIDES and the gold.

Views: ``full`` (every row), ``default`` (``attribution = product``), the product rows plus one other attribution, and
the full table without ``class`` and ``other_product`` rows. For each view: OnSIDES pooled union and majority
(string and concept, Iasibon apart as in ``fullrun/score_onsides.py``) and the 8 gold medicines (events, union and
reactions only, as in ``fullrun/score_gold.py``). Then the recall the default view gives up, by the attribution of
the rows that found it (OnSIDES union concept; gold union events), the gold false positives the full table adds by
attribution, and per ``confidence`` bin the share of first-SmPC summary rows that match an OnSIDES annotation
(concept) or a gold event.

Usage (from ``pts``): uv run --frozen python -I ../experiments/side_effects/partA/attribution_views.py
       SNAP ONSIDES_MANIFEST VOCAB BENCH LABEL_TEXT_JSON OUT [SAFETY2_ROOT]

``LABEL_TEXT_JSON`` is the ``label_text.json`` cache that ``fullrun/score_onsides.py`` writes.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parent
FULLRUN = HERE.parent / 'fullrun'
sys.path.insert(0, str(HERE.parent / 'onsides'))
sys.path.insert(0, str(HERE.parent / 'parity'))
import run_onsides as ro  # noqa: E402
import run_parity as rp  # noqa: E402
from score_onsides import (  # noqa: E402
    annotated_events,
    load_vocabulary,
    matches,
    normalise,
    term_ids,
    terms_ids,
)


def _load(name: str, path: Path) -> object:
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fullrun_onsides = _load('fullrun_score_onsides', FULLRUN / 'score_onsides.py')
fullrun_gold = _load('fullrun_score_gold', FULLRUN / 'score_gold.py')

ATTRIBUTIONS = ('product', 'combination', 'component', 'other_product', 'class')
VIEWS: dict[str, set[str] | None] = {
    'full': None,
    'default': {'product'},
    'product + combination': {'product', 'combination'},
    'product + component': {'product', 'component'},
    'product + other_product': {'product', 'other_product'},
    'product + class': {'product', 'class'},
    'full without class and other_product': {'product', 'combination', 'component'},
}
"""View name to the attributions it keeps (``None``: every row)."""
BINS = ((0.0, 0.5, '<0.50'), (0.5, 0.75, '0.50-0.75'), (0.75, 0.88, '0.75-0.88'), (0.88, 1.01, '>=0.88'))
NO_ROW = 'no non-product row (key differs)'


def show(*args: object) -> None:
    print(*args)  # noqa: T201


def view(frame: pl.DataFrame, kept: set[str] | None) -> pl.DataFrame:
    return frame if kept is None else frame.filter(pl.col('attribution').is_in(sorted(kept)))


def lost_by_attribution(lost: list[set[str]]) -> dict[str, int]:
    """Count each lost event once, under the non-product attributions whose rows found it."""
    return dict(Counter(' + '.join(sorted(attrs)) if attrs else NO_ROW for attrs in lost))


def confidence_bins(rows: pl.DataFrame) -> list[dict]:
    """Rows and the share ``correct`` per ``confidence`` bin."""
    result = []
    for low, high, name in BINS:
        part = rows.filter((pl.col('confidence') >= low) & (pl.col('confidence') < high))
        correct = int(part['correct'].sum())
        result.append({
            'bin': name,
            'rows': part.height,
            'correct': correct,
            'precision': round(correct / part.height, 3) if part.height else None,
        })
    return result


def _first(summary: pl.DataFrame) -> pl.DataFrame:
    return summary.filter(pl.col('smpcIds').list.eval(pl.element().str.ends_with(rp.GOLD_SMPC)).list.any())


def onsides(summary: pl.DataFrame, rows: list[dict], vocabulary: dict, no_section: set[str]) -> dict:
    pooled_rows = [r for r in rows if r['label'] not in fullrun_onsides.CHANGED_LABELS]
    scores = {}
    for name, kept in VIEWS.items():
        frame = view(summary, kept)
        contexts = fullrun_onsides.as_contexts(frame)
        roles, forms = ro.roles_by_product(contexts), ro.forms_by_product(contexts)
        arms = fullrun_onsides.arm_events(frame)
        scores[name] = {
            arm: ro.score_arm(pooled_rows, arms[arm], roles, vocabulary, no_section, forms)['pooled']
            for arm in ('union', 'majority')
        }
    first = _first(summary)
    lost, scored_rows = [], []
    for row in pooled_rows:
        number = row['emaProductNumber']
        if number in no_section:
            continue
        events = annotated_events(row['adverse_events'], vocabulary)
        if not events:
            continue
        mine = first.filter(pl.col('emaProductNumber') == number)
        by_attribution = {}
        for attribution in ATTRIBUTIONS:
            raw = mine.filter(pl.col('attribution') == attribution)['adverseEvent'].to_list()
            forms = {}
            for text in raw:
                forms.setdefault(normalise(text), set()).add(text)
            by_attribution[attribution] = (set(forms), terms_ids(set(forms), vocabulary, forms))
        for event in events:
            hits = {a for a, (names, ids) in by_attribution.items() if matches(event, names, ids, concept=True)}
            if hits and 'product' not in hits:
                lost.append(hits)
        names = set().union(*(e.names for e in events))
        ids = set().union(*(e.ids for e in events))
        for text, attribution, confidence in mine.select('adverseEvent', 'attribution', 'confidence').iter_rows():
            key = normalise(text)
            hit = key in names or bool(term_ids(key, vocabulary, {key: {text}}) & ids)
            scored_rows.append({'attribution': attribution, 'confidence': confidence, 'correct': hit})
    return {'views': scores, 'lost': lost, 'rows': pl.DataFrame(scored_rows)}


def gold(summary: pl.DataFrame, contexts: pl.DataFrame, root: Path, out: Path) -> dict:
    exact = rp.load_scorer(root / 'src')
    gold8 = out / 'gold8'
    gold8.mkdir(parents=True, exist_ok=True)
    golds = {}
    for doc in fullrun_gold.IDS.values():
        source = root / 'gold_standard' / 'all' / f'{doc}.csv'
        (gold8 / f'{doc}.csv').write_bytes(source.read_bytes())
        labels = exact.build_gold_doc(gold8 / f'{doc}.csv', doc)['gold'][rp.SECTION]['gold_labels']
        golds[doc] = {exact.normalise_label(x) for x in labels} - {None}
    react = pl.col('eventRole') == 'reaction'
    scores = {}
    for name, kept in VIEWS.items():
        rows, ctx = view(summary, kept), view(contexts, kept)
        scores[name] = {}
        for arm, condition in (('union', pl.lit(value=True)), ('reactions only', react)):
            target = out / 'gold' / name.replace(' ', '_') / arm.replace(' ', '_')
            rp.predictions(rows.filter(condition), ctx.filter(condition), fullrun_gold.IDS, target, category='contexts')
            scores[name][arm] = rp.pooled(rp.per_document(root / 'src', gold8, target))
    first = _first(summary)
    lost, added_fp, scored_rows = [], Counter(), []
    for number, doc in fullrun_gold.IDS.items():
        mine = first.filter(pl.col('emaProductNumber') == number).with_columns(
            key=pl.col('adverseEvent').map_elements(exact.normalise_label, return_dtype=pl.String)
        )
        product_keys = set(mine.filter(pl.col('attribution') == 'product')['key'].drop_nulls())
        for key, group in mine.filter(pl.col('key').is_not_null()).group_by('key'):
            attrs = set(group['attribution']) - {'product'}
            if key[0] in product_keys or not attrs:
                continue
            if key[0] in golds[doc]:
                lost.append(attrs)
            else:
                added_fp[' + '.join(sorted(attrs))] += 1
        for key, attribution, confidence in mine.select('key', 'attribution', 'confidence').iter_rows():
            scored_rows.append({'attribution': attribution, 'confidence': confidence, 'correct': key in golds[doc]})
    return {'views': scores, 'lost': lost, 'added_fp': dict(added_fp), 'rows': pl.DataFrame(scored_rows)}


def main() -> None:
    snap, manifest, vocab, bench, label_text, out = map(Path, sys.argv[1:7])
    root = Path(sys.argv[7]) if len(sys.argv) > 7 else fullrun_gold.SAFETY2
    rows = [json.loads(x) for x in manifest.read_text(encoding='utf-8').splitlines() if x.strip()]
    ours = {json.loads(x)['emaProductNumber'] for x in (bench / 'manifest.jsonl').read_text().splitlines() if x.strip()}
    texts = json.loads(label_text.read_text(encoding='utf-8'))
    rows = [{**r, 'label_text': texts[r['label']]} for r in rows if r['emaProductNumber'] in ours]
    cleaned, _dropped = ro.clean_rows(rows)
    products = pl.read_parquet(snap / 'products' / 'data.parquet')
    no_section = set(products.filter(pl.col('status') == 'no_section')['emaProductNumber'])
    summary = pl.read_parquet(snap / 'summary' / 'data.parquet')
    numbers = pl.Series(list(fullrun_gold.IDS)).implode()
    contexts = (
        pl.scan_parquet(snap / 'contexts' / 'data.parquet').filter(pl.col('emaProductNumber').is_in(numbers)).collect()
    )
    on = onsides(summary, cleaned, load_vocabulary(vocab), no_section)
    go = gold(summary.filter(pl.col('emaProductNumber').is_in(numbers)), contexts, root, out)
    result = {
        'onsides': on['views'],
        'onsides_lost_by_attribution': lost_by_attribution(on['lost']),
        'onsides_confidence': confidence_bins(on['rows']),
        'gold': go['views'],
        'gold_lost_by_attribution': lost_by_attribution(go['lost']),
        'gold_full_fp_by_attribution': go['added_fp'],
        'gold_confidence': confidence_bins(go['rows']),
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / 'attribution_views.json').write_text(json.dumps(result, indent=1, default=str), encoding='utf-8')
    for name in VIEWS:
        o = {
            arm: {m: [round(v['recall'], 4), round(v['precision'], 4)] for m, v in scored.items()}
            for arm, scored in on['views'][name].items()
        }
        g = {arm: [round(x, 4) for x in scored['events']] for arm, scored in go['views'][name].items()}
        show(f'{name:<40} onsides {json.dumps(o)} gold events {json.dumps(g)}')
    for key, value in result.items():
        if key not in ('onsides', 'gold'):
            show(key, json.dumps(value))


if __name__ == '__main__':
    main()
