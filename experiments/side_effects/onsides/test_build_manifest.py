"""Tests for the OnSIDES label to EMA product matching."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from build_manifest import match_labels

MANIFEST = [
    {'emaProductNumber': 'EMEA/H/C/1', 'medicineName': 'Afinitor', 'status': 'downloaded', 'pdfPath': 'p/1.pdf'},
    {'emaProductNumber': 'EMEA/H/C/2', 'medicineName': 'Zoledronic Teva', 'status': 'downloaded', 'pdfPath': 'p/2.pdf'},
    {'emaProductNumber': 'EMEA/H/C/3', 'medicineName': 'Gold-Drug', 'status': 'downloaded', 'pdfPath': 'p/3.pdf'},
    {'emaProductNumber': 'EMEA/H/C/4', 'medicineName': 'Withdrawn', 'status': 'failed', 'pdfPath': None},
]


def _entry(label: str) -> dict:
    return {'label_id': label, 'adverse_events': [['rash']]}


def test_matching_and_reasons() -> None:
    entries = [
        _entry('afinitor'),
        _entry('zoledronic teva (previously zoledronic old)'),
        _entry('gold drug'),
        _entry('withdrawn'),
        _entry('unknown'),
    ]
    matched, unmatched = match_labels(entries, MANIFEST, excluded={'EMEA/H/C/3'})
    assert [m['emaProductNumber'] for m in matched] == ['EMEA/H/C/1', 'EMEA/H/C/2']
    assert matched[0]['pdfPath'] == 'p/1.pdf'
    assert matched[0]['adverse_events'] == [['rash']]
    assert unmatched == [
        {'label': 'gold drug', 'reason': 'gold'},
        {'label': 'withdrawn', 'reason': 'not_downloaded'},
        {'label': 'unknown', 'reason': 'no_name_match'},
    ]


def test_same_name_on_two_products_is_ambiguous() -> None:
    manifest = [
        {'emaProductNumber': 'A', 'medicineName': 'Twin', 'status': 'downloaded', 'pdfPath': 'a'},
        {'emaProductNumber': 'B', 'medicineName': 'TWIN', 'status': 'downloaded', 'pdfPath': 'b'},
    ]
    matched, unmatched = match_labels([_entry('twin')], manifest, set())
    assert matched == []
    assert unmatched == [{'label': 'twin', 'reason': 'ambiguous'}]


def test_gold_excluded_by_name_even_with_synthetic_numbers() -> None:
    manifest = [
        {'emaProductNumber': 'X', 'medicineName': 'Eliquis', 'status': 'downloaded', 'pdfPath': 'x'},
        {'emaProductNumber': 'Y', 'medicineName': 'Thalidomide BMS', 'status': 'downloaded', 'pdfPath': 'y'},
    ]
    entries = [_entry('eliquis'), _entry('thalidomide bms (previously thalidomide celgene)')]
    matched, unmatched = match_labels(entries, manifest, set())
    assert matched == []
    assert [u['reason'] for u in unmatched] == ['gold', 'gold']


def test_downloaded_row_preferred_for_the_same_product() -> None:
    manifest = [
        {'emaProductNumber': 'A', 'medicineName': 'Dup', 'status': 'failed', 'pdfPath': None},
        {'emaProductNumber': 'A', 'medicineName': 'Dup', 'status': 'downloaded', 'pdfPath': 'a'},
    ]
    matched, _ = match_labels([_entry('dup')], manifest, set())
    assert matched[0]['pdfPath'] == 'a'
