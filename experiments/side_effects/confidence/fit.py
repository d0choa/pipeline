"""Fit the summary's first ``confidence``: a logistic regression of "a real side effect" on the row's features.

A row is true when it matches an annotation of one of the pooled OnSIDES labels (concept level, as ``fullrun``
scores) or a row of the gold medicines' gold; the other rows of those products' first SmPC are false. Plain numpy,
5-fold cross-validation grouped by product. Reports the held-out AUC, the precision per confidence decile, and the
share of the judge's verdicts that are ``yes`` per decile.

Usage (from ``pts``): uv run --frozen python -I ../experiments/side_effects/confidence/fit.py
       SNAP ONSIDES_MANIFEST VOCAB BENCH LABEL_TEXT OUT [SAFETY2_ROOT]

``LABEL_TEXT`` is the ``label_text.json`` cache of ``fullrun/score_onsides.py``. ``OUT/confidence_fit.json`` holds the
coefficients (raw feature scale) and the numbers; the coefficients also print as YAML for ``pts/config.yaml``.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl
from pts.transformers.clinical_mira.side_effects.layers import CONFIDENCE_FEATURES, confidence_features

HERE = Path(__file__).resolve().parent
FOLDS = 5
SEED = 0
L2 = 1.0
GOLD_SMPC = '#1'


def standardise(x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """``x`` centred and scaled by column (a constant column keeps scale 1), with the centres and scales."""
    mean, scale = x.mean(axis=0), x.std(axis=0)
    scale = np.where(scale > 0, scale, 1.0)
    return (x - mean) / scale, mean, scale


def fit_logistic(x: np.ndarray, y: np.ndarray, l2: float = L2, iterations: int = 50) -> tuple[float, np.ndarray]:
    """``(intercept, coefficients)`` on the raw scale of ``x``: IRLS with an L2 penalty on the standardised features."""
    z, mean, scale = standardise(x)
    design = np.hstack([np.ones((len(z), 1)), z])
    penalty = np.diag([0.0, *([l2] * z.shape[1])])
    beta = np.zeros(design.shape[1])
    for _ in range(iterations):
        p = 1 / (1 + np.exp(-design @ beta))
        weight = p * (1 - p) + 1e-9
        step = np.linalg.solve(design.T @ (design * weight[:, None]) + penalty, design.T @ (y - p) - penalty @ beta)
        beta += step
        if np.abs(step).max() < 1e-8:
            break
    coefficients = beta[1:] / scale
    return float(beta[0] - (mean * coefficients).sum()), coefficients


def predict(x: np.ndarray, intercept: float, coefficients: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-(intercept + x @ coefficients)))


def grouped_folds(groups: list[str], folds: int = FOLDS, seed: int = SEED) -> np.ndarray:
    """The fold of each entry of ``groups``: every group sits in one fold, groups spread evenly in a seeded order."""
    distinct = sorted(set(groups))
    order = np.random.default_rng(seed).permutation(len(distinct))
    fold_of = {distinct[i]: rank % folds for rank, i in enumerate(order)}
    return np.array([fold_of[g] for g in groups])


def auc(y: np.ndarray, score: np.ndarray) -> float:
    """Probability a true row outscores a false one (ties count half), by rank sums."""
    ranks = pl.Series(score).rank('average').to_numpy()
    positives = int(y.sum())
    negatives = len(y) - positives
    if not positives or not negatives:
        return float('nan')
    return float((ranks[y == 1].sum() - positives * (positives + 1) / 2) / (positives * negatives))


def by_decile(score: np.ndarray, value: np.ndarray) -> list[dict]:
    """Rows in ten equal-count bins of ``score``, lowest first: count, mean score and mean ``value`` of each."""
    order = np.argsort(score, kind='stable')
    return [
        {'decile': i + 1, 'rows': len(b), 'meanConfidence': float(score[b].mean()), 'share': float(value[b].mean())}
        for i, b in enumerate(np.array_split(order, 10))
        if len(b)
    ]


def cross_validate(x: np.ndarray, y: np.ndarray, groups: list[str]) -> np.ndarray:
    """Held-out probabilities: each fold is predicted by a model fitted on the others."""
    fold = grouped_folds(groups)
    held = np.zeros(len(y))
    for k in range(FOLDS):
        test = fold == k
        intercept, coefficients = fit_logistic(x[~test], y[~test])
        held[test] = predict(x[test], intercept, coefficients)
    return held


def feature_matrix(features: pl.DataFrame) -> np.ndarray:
    return features.select(CONFIDENCE_FEATURES).to_numpy().astype(float)


def _load(name: str, path: Path):
    """The module at ``path`` under ``name`` (``fullrun`` and ``onsides`` both have a ``score_onsides``)."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def label_rows(summary, manifest, vocab, bench, label_text, root):
    """The summary rows of the labelled products' first SmPC as ``(emaProductNumber, eventKey, label)`` rows.

    ``label`` is true when the row matches an OnSIDES annotation (concept level) or a gold event of its product.
    """
    sys.path.insert(0, str(HERE.parent / 'onsides'))
    sys.path.insert(0, str(HERE.parent / 'parity'))
    sys.path.insert(0, str(HERE.parent / 'fullrun'))
    import run_onsides as ro
    import run_parity as rp
    import score_gold as sg
    from score import load_scorer

    changed = _load('fullrun_score_onsides', HERE.parent / 'fullrun' / 'score_onsides.py').CHANGED_LABELS
    from score_onsides import annotated_events, load_vocabulary, matches, normalise, term_ids

    rows = [json.loads(x) for x in manifest.read_text(encoding='utf-8').splitlines() if x.strip()]
    ours = {json.loads(x)['emaProductNumber'] for x in (bench / 'manifest.jsonl').read_text().splitlines() if x.strip()}
    texts = json.loads(label_text.read_text(encoding='utf-8'))
    rows = [
        {**r, 'label_text': texts[r['label']]}
        for r in rows
        if r['emaProductNumber'] in ours and r['label'] not in changed
    ]
    cleaned, _ = ro.clean_rows(rows)
    vocabulary = load_vocabulary(vocab)
    first = summary.filter(pl.col('smpcIds').list.eval(pl.element().str.ends_with(GOLD_SMPC)).list.any())
    truth: dict[tuple[str, str], bool] = {}
    for row in cleaned:
        events = annotated_events(row['adverse_events'], vocabulary)
        product = first.filter(pl.col('emaProductNumber') == row['emaProductNumber'])
        for key, term in product.select('eventKey', 'adverseEvent').iter_rows():
            ids = term_ids(term, vocabulary)
            hit = any(matches(e, {normalise(term)}, ids, concept=True) for e in events)
            truth[row['emaProductNumber'], key] = truth.get((row['emaProductNumber'], key), False) or hit
    exact = load_scorer(root / 'src')
    for number, doc in sg.IDS.items():
        gold = exact.build_gold_doc(root / 'gold_standard' / 'all' / f'{doc}.csv', doc)['gold'][rp.SECTION]
        wanted = {exact.normalise_label(x) for x in gold['gold_labels']} - {None}
        product = first.filter(pl.col('emaProductNumber') == number)
        for key, term in product.select('eventKey', 'adverseEvent').iter_rows():
            truth[number, key] = truth.get((number, key), False) or exact.normalise_label(term) in wanted
    return pl.DataFrame(
        [(n, k, v) for (n, k), v in truth.items()],
        schema={'emaProductNumber': pl.String, 'eventKey': pl.String, 'label': pl.Boolean},
        orient='row',
    )


def main() -> None:
    snap, manifest, vocab, bench, label_text, out = map(Path, sys.argv[1:7])
    root = Path(sys.argv[7]) if len(sys.argv) > 7 else HERE.parents[2] / 'work/side-effects/raw/safety2_archive/safety2'
    from pts.transformers.clinical_mira.side_effects.labels import canonical_event_key

    summary = pl.read_parquet(snap / 'summary' / 'data.parquet').with_columns(eventKey=canonical_event_key())
    contexts = pl.read_parquet(snap / 'contexts' / 'data.parquet')
    features = confidence_features(summary, contexts)
    keys = ['emaProductNumber', 'eventKey']
    labelled = features.join(label_rows(summary, manifest, vocab, bench, label_text, root), on=keys, how='inner')
    x, y = feature_matrix(labelled), labelled['label'].to_numpy().astype(float)
    groups = labelled['emaProductNumber'].to_list()
    held = cross_validate(x, y, groups)
    intercept, coefficients = fit_logistic(x, y)
    judged = summary.join(features.select(*keys), on=keys, how='left').filter(pl.col('judgeVerdict').is_not_null())
    judged_x = feature_matrix(features.join(judged.select(keys), on=keys, how='inner'))
    judged_score = predict(judged_x, intercept, coefficients)
    judged_yes = (
        features.join(judged.select(*keys, 'judgeVerdict'), on=keys, how='inner')['judgeVerdict'].to_numpy() == 'yes'
    ).astype(float)
    result = {
        'rows': len(y),
        'products': len(set(groups)),
        'trueShare': float(y.mean()),
        'coefficients': {
            'intercept': intercept,
            **dict(zip(CONFIDENCE_FEATURES, map(float, coefficients), strict=True)),
        },
        'heldOutAuc': auc(y, held),
        'aucByAgreementOnly': auc(y, labelled['agreement'].to_numpy()),
        'heldOutByDecile': by_decile(held, y),
        'judged': {
            'rows': len(judged_yes),
            'yesShare': float(judged_yes.mean()),
            'auc': auc(judged_yes, judged_score),
            'byDecile': by_decile(judged_score, judged_yes),
        },
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / 'confidence_fit.json').write_text(json.dumps(result, indent=1), encoding='utf-8')
    sys.stdout.write(json.dumps(result, indent=1) + '\n')
    sys.stdout.write('confidence_model:\n')
    for name, value in result['coefficients'].items():
        sys.stdout.write(f'  {name}: {round(value, 4)}\n')


if __name__ == '__main__':
    main()
