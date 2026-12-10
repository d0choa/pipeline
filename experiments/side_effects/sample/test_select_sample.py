"""Tests for the sample selection."""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from select_sample import select_sample


def _population(spec: dict[tuple[str, str], int], status: str = 'downloaded') -> tuple[list[dict], list[dict]]:
    """Manifest and medicines for ``{(date, kind): count}``."""
    manifest, medicines = [], []
    i = 0
    for (date, kind), count in spec.items():
        for _ in range(count):
            number = f'EMEA/H/C/{i:06d}'
            i += 1
            manifest.append({'emaProductNumber': number, 'status': status})
            medicine = {'ema_product_number': number, 'marketing_authorisation_date': date}
            if kind == 'vaccine':
                medicine['atc_code_human'] = 'J07BB01'
            elif kind != 'other':
                medicine[kind] = 'Yes'
            medicines.append(medicine)
    return manifest, medicines


SPEC = {
    ('01/02/2005', 'other'): 300,
    ('01/02/2015', 'generic'): 300,
    ('01/02/2021', 'biosimilar'): 200,
    ('01/02/2021', 'vaccine'): 100,
    ('01/02/2021', 'advanced_therapy'): 5,
}


def test_select_sample_is_seeded_and_sized() -> None:
    manifest, medicines = _population(SPEC)
    manifest += _population({('01/01/2020', 'other'): 50}, status='failed')[0]
    first = select_sample(manifest, medicines)
    again = select_sample(manifest, medicines)
    assert len(first) == 100
    assert [r['emaProductNumber'] for r in first] == [r['emaProductNumber'] for r in again]
    assert {r['status'] for r in first} == {'downloaded'}
    other = select_sample(manifest, medicines, seed=1)
    assert {r['emaProductNumber'] for r in other} != {r['emaProductNumber'] for r in first}


def test_select_sample_fills_short_strata() -> None:
    manifest, medicines = _population({('01/02/2005', 'other'): 1, ('01/02/2021', 'generic'): 300})
    counts = Counter(r['sampleStratum'] for r in select_sample(manifest, medicines))
    assert counts['<2010|other'] == 1
    assert sum(counts.values()) == 100
    small, med = _population({('01/02/2005', 'other'): 7})
    assert len(select_sample(small, med)) == 7


def test_select_sample_missing_fields() -> None:
    manifest, medicines = _population({('', 'other'): 20, ('not a date', 'other'): 5})
    manifest.append({'emaProductNumber': 'EMEA/H/C/unknown', 'status': 'downloaded'})
    sample = select_sample(manifest, medicines)
    assert len(sample) == 26
    assert {r['sampleStratum'] for r in sample} == {'undated|other'}


def test_select_sample_strata_proportional() -> None:
    manifest, medicines = _population(SPEC)
    counts = Counter(r['sampleStratum'] for r in select_sample(manifest, medicines))
    total = sum(SPEC.values())
    assert abs(counts['<2010|other'] - 100 * 300 / total) <= 1
    assert abs(counts['2010-2018|generic'] - 100 * 300 / total) <= 1
    assert counts['>=2019|advanced_therapy'] >= 1
    assert sum(counts.values()) == 100
