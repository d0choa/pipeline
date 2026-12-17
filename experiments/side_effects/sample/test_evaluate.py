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


def test_weighted_precision_three_groups() -> None:
    rows = [
        (1.0, False, None, 'prose_only', 'no'),
        (1.0, False, None, 'prose_only', 'yes'),
        (1.0, False, None, None, None),
        (1.0, False, 'common', 'sample', 'yes'),
        (1.0, True, None, 'sample', 'yes'),
        (1.0, True, 'rare', None, None),
        (0.5, False, None, 'disagreement', 'no'),
        (0.5, True, 'common', None, None),
    ]
    summary = pl.DataFrame(
        rows,
        schema={
            'agreement': pl.Float64,
            'tableContext': pl.Boolean,
            'frequencyCategory': pl.String,
            'judgeReason': pl.String,
            'judgeVerdict': pl.String,
        },
        orient='row',
    ).with_columns(pl.lit(None, dtype=pl.String).alias('judgeError'))

    result = weighted_precision(summary)

    assert result['prose_only_weight'] == pytest.approx(3 / 8)
    assert result['sample_weight'] == pytest.approx(3 / 8)
    assert result['disagreement_weight'] == pytest.approx(2 / 8)
    assert result['prose_only_precision'] == pytest.approx(0.5)
    assert result['sample_precision'] == pytest.approx(1.0)
    assert result['disagreement_precision'] == pytest.approx(0.0)
    assert result['precision'] == pytest.approx(3 / 8 * 0.5 + 3 / 8)


def test_weighted_precision_reports_widened_group() -> None:
    rows = [
        (1.0, False, None, False, 'prose_only', 'no'),
        (1.0, False, None, False, None, None),
        (1.0, False, 'common', False, 'sample', 'yes'),
        (1.0, False, 'common', False, None, None),
        (1.0, False, None, True, 'widened', 'yes'),
        (1.0, False, None, True, 'widened', 'no'),
        (0.5, False, None, True, None, None),
        (0.5, False, None, False, 'disagreement', 'yes'),
    ]
    summary = pl.DataFrame(
        rows,
        schema={
            'agreement': pl.Float64,
            'tableContext': pl.Boolean,
            'frequencyCategory': pl.String,
            'quoteWidened': pl.Boolean,
            'judgeReason': pl.String,
            'judgeVerdict': pl.String,
        },
        orient='row',
    ).with_columns(pl.lit(None, dtype=pl.String).alias('judgeError'))

    result = weighted_precision(summary)

    assert result['widened_weight'] == pytest.approx(3 / 8)
    assert result['widened_n_judged'] == 2
    assert result['widened_precision'] == pytest.approx(0.5)
    assert result['prose_only_weight'] == pytest.approx(2 / 8)
    assert result['sample_weight'] == pytest.approx(2 / 8)
    assert result['disagreement_weight'] == pytest.approx(1 / 8)
    weights = sum(result[f'{g}_weight'] for g in ('widened', 'prose_only', 'sample', 'disagreement'))
    assert weights == pytest.approx(1.0)
    assert result['precision'] == pytest.approx(3 / 8 * 0.5 + 2 / 8 * 0.0 + 2 / 8 * 1.0 + 1 / 8 * 1.0)


def test_summary_without_quote_widened_has_no_widened_group() -> None:
    result = weighted_precision(_summary())

    assert 'widened_weight' not in result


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
    })
    missed = pl.DataFrame({
        'emaProductNumber': ['P1', 'P3', 'P5'],
        'smpcId': ['P1#1', 'P3#1', 'P5#1'],
        'page': [3, 9, 2],
        'unitKey': ['u1', 'u5', 'same'],
        'adverseEvent': ['x', 'y', 'z'],
        'evidenceQuote': ['q', 'q', 'q'],
    })
    # u7 and u8 are two units on the same page; u6 is vacuous; 'same' is one key in two products
    checked = pl.DataFrame({
        'unitKey': ['u1', 'u4', 'u5', 'u6', 'u7', 'u8', 'same', 'same'],
        'emaProductNumber': ['P1', 'P2', 'P3', 'P4', 'P1', 'P1', 'P5', 'P1'],
        'smpcId': ['P1#1', 'P2#1', 'P3#1', 'P4#1', 'P1#1', 'P1#1', 'P5#1', 'P1#1'],
        'page': [3, 5, 9, 1, 4, 4, 2, 4],
    })
    result = recall_proxy(contexts, missed, checked)
    # u1 2/3, u4 1/1, u5 0/1, u6 vacuous 1.0, u7 and u8 1/1 each, same@P5 0/1, same@P1 1/1 (the miss is P5's)
    assert result['units_checked'] == 8
    assert result['units_vacuous'] == 1
    assert result['found'] == 6
    assert result['missed'] == 3
    assert result['recall'] == pytest.approx(6 / 9)
    assert result['recall_macro'] == pytest.approx((2 / 3 + 1 + 0 + 1 + 1 + 1 + 0 + 1) / 8)


def test_weighted_precision_empty_summary_is_nan() -> None:
    assert math.isnan(weighted_precision(_summary().clear())['precision'])


def test_recall_dir_errors_are_not_swallowed(tmp_path: Path) -> None:
    snapshot, manifest = _synthetic(tmp_path)
    recall = tmp_path / 'recall'
    recall.mkdir()
    (recall / 'missed.parquet').write_bytes(b'not parquet')
    (recall / 'units_checked.parquet').write_bytes(b'not parquet')
    with pytest.raises(pl.exceptions.ComputeError):
        evaluate(snapshot, manifest, recall, tmp_path / 'out', efo_path=None)


def _synthetic(tmp_path: Path) -> tuple[Path, Path]:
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
            json.dumps({'emaProductNumber': p, 'sampleStratum': s})
            for p, s in [('P1', 'a'), ('P2', 'a'), ('P3', 'b'), ('P4', 'b')]
        ),
        encoding='utf-8',
    )
    return snapshot, manifest


def test_evaluate_synthetic(tmp_path: Path) -> None:
    snapshot, manifest = _synthetic(tmp_path)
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
    assert overall['products']['total'] == 4
    assert overall['products']['missing_from_snapshot'] == 1
    assert overall['units_per_product'] == {'min': 2, 'median': 3.0, 'max': 4}
    assert overall['dropped']['share'] == pytest.approx(1 / 3)
    assert overall['efo']['adverseEvent']['row_rate'] == pytest.approx(0.5)
    assert overall['recall'] == {'status': 'not run'}
    assert report['recall_run'] is False
    assert overall['efo']['adverseEvent']['null_rows'] == 0
    assert overall['efo']['termCanonical']['null_rows'] == 1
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


def _judged(n: int, verdict: str) -> pl.DataFrame:
    return pl.DataFrame(
        {
            'emaProductNumber': ['P1'] * n,
            'agreement': [1.0] * n,
            'judgeReason': ['sample'] * n,
            'judgeVerdict': [verdict] * n,
            'judgeError': [None] * n,
        },
        schema={
            'emaProductNumber': pl.String,
            'agreement': pl.Float64,
            'judgeReason': pl.String,
            'judgeVerdict': pl.String,
            'judgeError': pl.String,
        },
    )


def _sample_precision(tmp_path: Path, rejected: pl.DataFrame | None) -> float:
    snapshot, manifest = _synthetic(tmp_path)
    _judged(9, 'yes').write_parquet(snapshot / 'summary' / 'data.parquet')
    if rejected is not None:
        (snapshot / 'rejected').mkdir()
        rejected.write_parquet(snapshot / 'rejected' / 'data.parquet')
    (tmp_path / 'recall').mkdir()
    report = evaluate(snapshot, manifest, tmp_path / 'recall', tmp_path / 'out', efo_path=None, work=None)
    return report['sections']['a']['judge']['sample_precision']


def test_rejected_rows_counted_in_precision(tmp_path: Path) -> None:
    assert _sample_precision(tmp_path / 'with', _judged(1, 'no')) == pytest.approx(0.9)
    assert _sample_precision(tmp_path / 'without', None) == pytest.approx(1.0)
