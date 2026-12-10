"""Tests for the sample evaluation report."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).parent))

from evaluate import efo_exact, evaluate, recall_proxy, weighted_precision

SNAPSHOT = Path(__file__).parents[3] / 'work/side-effects/parity/2026-12-10-r8a/side_effects'


def _summary() -> pl.DataFrame:
    """10 rows: 6 agreed (2 judged: yes, no; 1 unclear; 1 error), 4 disputed (2 judged, both yes)."""
    rows = [
        (1.0, 'sample', 'yes', None),
        (1.0, 'sample', 'no', None),
        (1.0, 'sample', 'unclear', None),
        (1.0, 'sample', None, 'boom'),
        (1.0, None, None, None),
        (1.0, None, None, None),
        (0.5, 'disagreement', 'yes', None),
        (0.5, 'disagreement', 'yes', None),
        (0.5, None, None, None),
        (0.5, None, None, None),
    ]
    return pl.DataFrame(
        rows,
        schema={'agreement': pl.Float64, 'judgeReason': pl.String, 'judgeVerdict': pl.String, 'judgeError': pl.String},
        orient='row',
    )


def test_weighted_precision() -> None:
    result = weighted_precision(_summary())
    # sample: 3 judged (yes, no, unclear), error excluded; stands for 6 of 10 rows
    assert result['sample_n_judged'] == 3
    assert result['sample_precision'] == pytest.approx(1 / 3)
    assert result['sample_unclear'] == pytest.approx(1 / 3)
    assert result['disagreement_n_judged'] == 2
    assert result['disagreement_precision'] == pytest.approx(1.0)
    assert result['precision'] == pytest.approx(0.6 / 3 + 0.4)
    assert result['unclear_share'] == pytest.approx(0.6 / 3)


def test_weighted_precision_without_judged_group_is_nan() -> None:
    result = weighted_precision(
        _summary().with_columns(
            pl.when(pl.col('agreement') < 1).then(None).otherwise(pl.col('judgeVerdict')).alias('judgeVerdict')
        )
    )
    assert math.isnan(result['disagreement_precision'])
    assert math.isnan(result['precision'])


OBO = """format-version: 1.4

[Term]
id: EFO:1
name: Nausea
synonym: "feeling sick" EXACT []
synonym: "queasy" RELATED []

[Term]
id: EFO:2
name: Old term
synonym: "gone" EXACT []
is_obsolete: true

[Typedef]
id: part_of
name: part of
"""


def test_efo_exact_names_and_exact_synonyms(tmp_path: Path) -> None:
    obo = tmp_path / 'efo.obo'
    obo.write_text(OBO, encoding='utf-8')
    result = efo_exact(['nausea', '  Feeling   SICK ', 'queasy', 'gone', 'Old term', 'part of'], obo)
    assert result == {
        'nausea': 'EFO:1',
        '  Feeling   SICK ': 'EFO:1',
        'queasy': None,
        'gone': None,
        'Old term': None,
        'part of': None,
    }


def test_recall_proxy() -> None:
    contexts = pl.DataFrame({
        'emaProductNumber': ['P1', 'P1', 'P1', 'P2'],
        'smpcId': ['P1#1'] * 3 + ['P2#1'],
        'page': [3, 3, 4, 5],
        'adverseEvent': ['a', 'b', 'c', 'd'],
        'unitKeys': [['u1'], ['u1', 'u2'], ['u3'], ['u4']],
    })
    missed = pl.DataFrame({
        'emaProductNumber': ['P1', 'P3'],
        'smpcId': ['P1#1', 'P3#1'],
        'page': [3, 9],
        'unitKey': ['u1', 'u5'],
        'adverseEvent': ['x', 'y'],
        'evidenceQuote': ['q', 'q'],
    })
    checked = pl.DataFrame({'unitKey': ['u1', 'u4', 'u5', 'u6']})
    result = recall_proxy(contexts, missed, checked)
    # u1: 2 found, 1 missed; u4: 1 found; u5: 0 found, 1 missed; u6 unresolved (nothing found or missed)
    assert result['units_checked'] == 4
    assert result['units_resolved'] == 3
    assert result['found'] == 3
    assert result['missed'] == 2
    assert result['recall'] == pytest.approx(3 / 5)
    assert result['recall_macro'] == pytest.approx((2 / 3 + 1.0 + 0.0) / 3)


def test_evaluate_synthetic(tmp_path: Path) -> None:
    snapshot = tmp_path / 'snap'
    for name, frame in {
        'summary': pl.DataFrame({
            'emaProductNumber': ['P1', 'P2'],
            'adverseEvent': ['Nausea', 'rash'],
            'termCanonical': ['Nausea', None],
            'frequencyCategory': ['common', None],
            'agreement': [1.0, 0.3],
            'judgeReason': ['sample', 'disagreement'],
            'judgeVerdict': ['yes', 'no'],
            'judgeError': [None, None],
        }),
        'contexts': pl.DataFrame({
            'emaProductNumber': ['P1', 'P2'],
            'smpcId': ['P1#1', 'P2#1'],
            'page': [1, 2],
            'adverseEvent': ['Nausea', 'rash'],
            'termCanonical': ['Nausea', None],
            'assertion': ['observed', 'negated'],
            'frequencyPercent': [1.0, None],
            'frequencyWord': [None, None],
            'patientPopulation': ['adults', None],
            'severity': [None, None],
            'unitKeys': [['u1'], ['u2']],
        }),
        'dropped': pl.DataFrame({'emaProductNumber': ['P1'], 'dropReason': ['no_quote']}),
        'products': pl.DataFrame({
            'emaProductNumber': ['P1', 'P2', 'P3'],
            'status': ['extracted', 'extracted', 'no_section'],
            'units': [2, 4, 0],
        }),
    }.items():
        (snapshot / name).mkdir(parents=True)
        frame.write_parquet(snapshot / name / 'data.parquet')
    (snapshot / 'summary' / 'metadata.json').write_text(json.dumps({'judge': {'judged': 2}}), encoding='utf-8')
    manifest = tmp_path / 'sample.jsonl'
    manifest.write_text(
        '\n'.join(
            json.dumps({'emaProductNumber': p, 'sampleStratum': s}) for p, s in [('P1', 'a'), ('P2', 'a'), ('P3', 'b')]
        ),
        encoding='utf-8',
    )
    obo = tmp_path / 'efo.obo'
    obo.write_text(OBO, encoding='utf-8')
    recall_dir = tmp_path / 'recall'
    recall_dir.mkdir()
    out = tmp_path / 'out'
    report = evaluate(snapshot, manifest, recall_dir, out, efo_path=obo, work=None)
    assert (out / 'report.json').exists()
    assert (out / 'report.md').exists()
    overall = report['sections']['overall']
    assert overall['products']['extracted'] == 2
    assert overall['products']['no_section'] == 1
    assert overall['units_per_product'] == {'min': 2, 'median': 3.0, 'max': 4}
    assert overall['dropped']['share'] == pytest.approx(1 / 3)
    assert overall['efo']['adverseEvent']['row_rate'] == pytest.approx(0.5)
    assert overall['recall'] is None
    assert report['cost'] is None
    assert set(report['sections']) == {'overall', 'a', 'b'}
    assert report['sections']['a']['judge']['precision_too_few'] is True


@pytest.mark.skipif(not SNAPSHOT.exists(), reason='parity snapshot not available')
def test_evaluate_parity_snapshot(tmp_path: Path) -> None:
    snapshot = next(SNAPSHOT.iterdir())
    products = pl.read_parquet(snapshot / 'products' / 'data.parquet')['emaProductNumber'].to_list()
    manifest = tmp_path / 'sample.jsonl'
    manifest.write_text(
        '\n'.join(json.dumps({'emaProductNumber': p, 'sampleStratum': f's{i % 2}'}) for i, p in enumerate(products)),
        encoding='utf-8',
    )
    (tmp_path / 'recall').mkdir()
    report = evaluate(snapshot, manifest, tmp_path / 'recall', tmp_path / 'out', efo_path=None, work=None)
    assert report['sections']['overall']['products']['extracted'] == len(products)
