from pathlib import Path

from pts.transformers.clinical_mira.side_effects.units import (
    Located,
    build_units,
    distinct_sections,
    find_sections,
    locate_sections,
)

FIXTURES = Path(__file__).parent / 'fixtures'


def read(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def test_find_sections_vaxchora():
    sections = find_sections(read('vaxchora_4_8.pdf'))
    assert len(sections) == 1
    assert sections[0].smpc_name.startswith('Vaxchora')
    assert sections[0].text.startswith('4.8 Undesirable effects')
    assert 'Overdose' not in sections[0].text
    assert [page for page, _ in sections[0].pages] == [4, 5]


def test_heading_split_over_two_lines():
    lines = [
        (0, 50.0, '1. NAME OF THE MEDICINAL PRODUCT'),
        (0, 60.0, 'Drug 10 mg'),
        (0, 300.0, '4.8'),
        (0, 310.0, 'Undesirable effects'),
        (1, 100.0, 'rash'),
        (1, 200.0, '4.9'),
        (1, 210.0, 'Overdose'),
    ]
    assert locate_sections(lines) == [Located(1, 'Drug 10 mg', [(0, 300.0, None), (1, None, 200.0)])]


def test_section_stops_at_next_smpc():
    # 4.9 missing from the first SmPC: the section ends where the second SmPC starts
    lines = [
        (0, 50.0, '1. NAME OF THE MEDICINAL PRODUCT'),
        (0, 60.0, 'Drug A'),
        (0, 300.0, '4.8 Undesirable effects'),
        (1, 100.0, 'rash'),
        (2, 30.0, 'page header'),
        (2, 50.0, '1. NAME OF THE MEDICINAL PRODUCT'),
        (2, 60.0, 'Drug B'),
        (2, 300.0, '4.8 Undesirable effects'),
        (2, 400.0, '4.9 Overdose'),
    ]
    assert locate_sections(lines) == [
        Located(1, 'Drug A', [(0, 300.0, None), (1, None, None), (2, None, 50.0)]),
        Located(2, 'Drug B', [(2, 300.0, 400.0)]),
    ]


def test_next_smpc_at_page_top_adds_no_page():
    lines = [
        (0, 50.0, '1. NAME OF THE MEDICINAL PRODUCT'),
        (0, 60.0, 'Drug A'),
        (0, 300.0, '4.8 Undesirable effects'),
        (1, 50.0, '1. NAME OF THE MEDICINAL PRODUCT'),
    ]
    assert locate_sections(lines) == [Located(1, 'Drug A', [(0, 300.0, None)])]


def test_units_pdf_without_section():
    assert build_units(read('no_section.pdf'), 'EMEA/H/C/1') == []


def test_distinct_sections_two_smpcs():
    sections = find_sections(read('two_smpcs.pdf'))
    assert [s.smpc_index for s in sections] == [1, 2]
    assert len(distinct_sections(sections + sections)) == 2


def test_distinct_sections_drops_repeats():
    section = find_sections(read('vaxchora_4_8.pdf'))[0]
    assert distinct_sections([section, section]) == [section]


def test_build_units_context_page():
    units = build_units(read('vaxchora_4_8.pdf'), 'EMEA/H/C/003876')
    assert [u.has_context for u in units] == [False] + [True] * (len(units) - 1)
    assert all(u.pdf.startswith(b'%PDF') for u in units)
    assert len({u.unit_key for u in units}) == len(units)
    assert [u.page for u in units] == [5, 6]
    assert {u.smpc_id for u in units} == {'EMEA/H/C/003876#1'}
    assert 'Overdose' not in units[-1].page_text
