"""Tests for the attribution views and their bookkeeping."""

from __future__ import annotations

import sys
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).parent))

from attribution_views import VIEWS, confidence_bins, lost_by_attribution, view

ROWS = pl.DataFrame({
    'adverseEvent': ['Rash', 'Nausea', 'Hypoglycaemia', 'Angioedema', 'Torsade de pointes'],
    'attribution': ['product', 'combination', 'component', 'other_product', 'class'],
    'confidence': [0.9, 0.8, 0.4, 0.6, 0.95],
})


def test_default_view_is_the_product_rows() -> None:
    assert view(ROWS, VIEWS['default'])['adverseEvent'].to_list() == ['Rash']


def test_full_view_keeps_every_row() -> None:
    assert view(ROWS, VIEWS['full']).height == ROWS.height


def test_view_without_class_and_other_product() -> None:
    kept = view(ROWS, VIEWS['full without class and other_product'])['attribution'].to_list()
    assert kept == ['product', 'combination', 'component']


def test_lost_event_counted_under_each_matching_attribution_once() -> None:
    lost = [{'combination'}, {'class'}, {'class', 'other_product'}, set()]
    assert lost_by_attribution(lost) == {
        'combination': 1,
        'class': 1,
        'class + other_product': 1,
        'no non-product row (key differs)': 1,
    }


def test_confidence_bins_share_correct() -> None:
    rows = pl.DataFrame({'confidence': [0.2, 0.3, 0.9, 0.95, 0.99], 'correct': [False, True, True, True, False]})
    bins = {b['bin']: b for b in confidence_bins(rows)}
    assert bins['<0.50'] == {'bin': '<0.50', 'rows': 2, 'correct': 1, 'precision': 0.5}
    assert bins['>=0.88']['rows'] == 3
    assert bins['0.50-0.75']['rows'] == 0
