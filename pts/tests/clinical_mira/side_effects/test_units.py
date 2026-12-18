import array
import ctypes
import io
import re
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
import pytest
from pdfplumber.utils.exceptions import PdfminerException

from pts.transformers.clinical_mira.side_effects import units
from pts.transformers.clinical_mira.side_effects.units import (
    HALF_OVERLAP,
    MAX_SECTION_PAGES,
    Located,
    build_units,
    clamp_vertical,
    distinct_sections,
    find_sections,
    half_units,
    locate,
    locate_sections,
    near_duplicate,
    normalise,
    pages_to_read,
    pdf_indication,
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
    # the Xarelto strengths share one 4.8 text (Jaccard 0.96), so they merge; different products do not
    assert distinct_sections(sections + sections) == sections[:1]
    assert len(distinct_sections(sections[:1] + find_sections(read('vaxchora_4_8.pdf')))) == 2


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


def test_build_units_alt_text_and_context():
    units = build_units(read('vaxchora_4_8.pdf'), 'EMEA/H/C/003876')
    assert all(u.page_text_alt for u in units)
    assert all('\ufffe' not in u.page_text_alt for u in units)
    assert (units[0].context_text, units[0].context_page) == ('', None)
    assert units[1].context_text == units[0].page_text
    assert units[1].context_page == units[0].page
    assert 'Overdose' not in units[-1].page_text_alt


def test_section_without_end_is_truncated():
    lines = [
        (0, 50.0, '1. NAME OF THE MEDICINAL PRODUCT'),
        (0, 60.0, 'Drug A'),
        (0, 300.0, '4.8 Undesirable effects'),
        *[(page, 100.0, 'text') for page in range(1, 50)],
    ]
    [located] = locate_sections(lines)
    assert len(located.pages) == MAX_SECTION_PAGES == 40
    assert located.truncated
    assert located.pages[0] == (0, 300.0, None)
    assert located.pages[-1] == (39, None, None)


def test_section_ends_at_section_5():
    # 4.9 missing: section 5 closes the section, also when its heading is split over two lines
    headings = [
        [(1, 200.0, '5. PHARMACOLOGICAL PROPERTIES')],
        [(1, 200.0, '5.'), (1, 210.0, 'Pharmacological properties')],
    ]
    for heading in headings:
        lines = [
            (0, 50.0, '1. NAME OF THE MEDICINAL PRODUCT'),
            (0, 60.0, 'Drug A'),
            (0, 300.0, '4.8 Undesirable effects'),
            (1, 100.0, 'rash'),
            *heading,
            (1, 300.0, '5.1 Pharmacodynamic properties'),
        ]
        assert locate_sections(lines) == [Located(1, 'Drug A', [(0, 300.0, None), (1, None, 200.0)])]


def test_find_sections_ends_at_section_5():
    [section] = find_sections(read('no_4_9.pdf'))
    assert not section.truncated
    assert [page for page, _ in section.pages] == [0, 1]
    assert 'Common: rash' in section.text
    assert 'PHARMACOLOGICAL' not in section.text


def test_near_duplicate():
    words = [f'w{i % 97}x{i}' for i in range(300)]
    text = ' '.join(words)
    assert near_duplicate(text, text)
    assert near_duplicate(text, ' '.join(['Olanzapine Glenmark 5 mg tablets', *words[5:]]))  # one header line differs
    assert not near_duplicate(text, ' '.join(f'v{i}y{i * 7}' for i in range(300)))
    assert not near_duplicate('', text)


def test_distinct_sections_drops_near_duplicates():
    sections = find_sections(read('near_duplicate_smpcs.pdf'))
    assert len(sections) == 2
    assert sections[0].text != sections[1].text
    assert distinct_sections(sections) == [sections[0]]
    assert len(build_units(read('near_duplicate_smpcs.pdf'), 'EMEA/H/C/001086')) == len(sections[0].pages)


def test_section_with_end_is_not_truncated():
    assert not find_sections(read('vaxchora_4_8.pdf'))[0].truncated


def _crop_text(pdf: bytes) -> tuple[str, tuple[float, ...], tuple[float, ...]]:
    """Text inside the cropbox of the last page of a unit PDF, with its cropbox and mediabox."""
    doc = pdfium.PdfDocument(pdf)
    page = doc[len(doc) - 1]
    left, bottom, right, top = page.get_cropbox()
    text = page.get_textpage().get_text_bounded(left, bottom, right, top)
    return normalise(text), page.get_cropbox(), page.get_mediabox()


def test_unit_crop_geometry():
    units = build_units(read('vaxchora_4_8.pdf'), 'EMEA/H/C/003876')
    for unit in units:
        text, (left, bottom, right, top), (m_left, m_bottom, m_right, m_top) = _crop_text(unit.pdf)
        assert m_left <= left < right <= m_right
        assert m_bottom <= bottom < top <= m_top
        assert 'Overdose' not in text
        # a trailing page number can come first in pdfium's reading order
        words = [word for word in unit.page_text.split() if not word.isdigit()]
        assert ' '.join(words[-4:]) in text
    first_text, *_ = _crop_text(units[0].pdf)
    # the page number can come first in pdfium's reading order
    assert re.match(r'(\d+ )?4\.8 Undesirable effects', first_text)
    assert 'drive or use machines' not in first_text  # section 4.7, above the heading


def test_build_units_crop_box_a_hair_above_the_page():
    units = build_units(read('offset_cropbox.pdf'), 'EMEA/H/C/000001')
    assert [u.page for u in units] == [1, 2]
    assert all(u.page_text for u in units)


def test_clamp_vertical_keeps_the_box_on_the_page_and_non_empty():
    assert clamp_vertical(None, None, 0.0, 800.0) == (0.0, 800.0)
    assert clamp_vertical(-0.004, 900.0, 0.0, 800.0) == (0.0, 800.0)
    for top, bottom in ((900.0, 950.0), (-20.0, -10.0), (800.0, None), (None, 0.0)):
        low, high = clamp_vertical(top, bottom, 0.0, 800.0)
        assert 0.0 <= low < high <= 800.0


def test_pdf_pdfminer_cannot_open_is_read_through_pdfium(monkeypatch):
    # EMEA/H/C/004697 and 006027: a trailer without /Root, which pdfium reads and pdfminer does not
    pdf = read('vaxchora_4_8.pdf')
    expected = [(u.page, u.page_text, u.page_text_alt, u.context_text) for u in build_units(pdf, 'EMEA/H/C/000001')]
    plumber_open = units.pdfplumber.open

    def open_unless_original(stream, *args, **kwargs):
        if stream.getvalue() == pdf:
            raise PdfminerException('No /Root object! - Is this really a PDF?')
        return plumber_open(stream, *args, **kwargs)

    monkeypatch.setattr(units.pdfplumber, 'open', open_unless_original)

    built = build_units(pdf, 'EMEA/H/C/000001')

    assert [(u.page, u.page_text, u.page_text_alt, u.context_text) for u in built] == expected


def _last_box(pdf: bytes) -> tuple[float, float, float, float]:
    doc = pdfium.PdfDocument(pdf)
    try:
        return tuple(doc[len(doc) - 1].get_cropbox())
    finally:
        doc.close()


def _pages(pdf: bytes) -> int:
    doc = pdfium.PdfDocument(pdf)
    try:
        return len(doc)
    finally:
        doc.close()


def _page_box(pdf: bytes, index: int) -> tuple[float, float, float, float]:
    doc = pdfium.PdfDocument(pdf)
    try:
        return tuple(doc[index].get_cropbox())
    finally:
        doc.close()


def test_half_units_cut_at_midpoint():
    unit = build_units(read('vaxchora_4_8.pdf'), 'EMEA/H/C/003876')[0]
    left, bottom, right, top = _last_box(unit.pdf)
    mid = (bottom + top) / 2

    first, second = half_units(unit)

    assert HALF_OVERLAP == 18.0
    assert _last_box(first.pdf) == pytest.approx((left, mid - 18, right, top))
    assert _last_box(second.pdf) == pytest.approx((left, bottom, right, mid + 18))


def test_half_units_context_pages():
    unit = build_units(read('vaxchora_4_8.pdf'), 'EMEA/H/C/003876')[1]
    assert unit.has_context
    left, bottom, right, top = _last_box(unit.pdf)
    mid = (bottom + top) / 2

    first, second = half_units(unit)

    assert _pages(first.pdf) == _pages(second.pdf) == 2
    assert _page_box(first.pdf, 0) == pytest.approx(_page_box(unit.pdf, 0))
    assert _page_box(second.pdf, 0) == pytest.approx((left, mid - 18, right, top))


def test_half_units_keys():
    unit = build_units(read('vaxchora_4_8.pdf'), 'EMEA/H/C/003876')[1]

    first, second = half_units(unit)

    assert first.unit_key == f'{unit.unit_key}|half=1'
    assert second.unit_key == f'{unit.unit_key}|half=2'
    assert first.page_text == second.page_text == unit.page_text
    assert (first.page, first.smpc_id, first.has_context) == (unit.page, unit.smpc_id, unit.has_context)


def test_half_units_second_half_has_its_context_page():
    unit = build_units(read('vaxchora_4_8.pdf'), 'EMEA/H/C/003876')[0]
    assert not unit.has_context

    first, second = half_units(unit)

    assert not first.has_context
    assert second.has_context
    assert _pages(second.pdf) == 2


def test_half_units_of_a_half_are_quarters_with_their_context_page():
    unit = build_units(read('vaxchora_4_8.pdf'), 'EMEA/H/C/003876')[0]
    _, second = half_units(unit)
    left, bottom, right, top = _last_box(second.pdf)
    mid = (bottom + top) / 2

    upper, lower = half_units(second)

    assert upper.unit_key == f'{unit.unit_key}|half=2|half=1'
    assert lower.unit_key == f'{unit.unit_key}|half=2|half=2'
    # the quarter above the cut keeps the half's context page, the top half of the page
    assert _pages(upper.pdf) == _pages(lower.pdf) == 2
    assert _page_box(upper.pdf, 0) == pytest.approx(_page_box(second.pdf, 0))
    assert _last_box(upper.pdf) == pytest.approx((left, mid - 18, right, top))
    assert _last_box(lower.pdf) == pytest.approx((left, bottom, right, mid + 18))


def _loose(*pages: list[str]) -> list[tuple[int, float, str]]:
    """pdfium-style lines: each page's lines in text order."""
    return [(page, float(n), text) for page, lines in enumerate(pages) for n, text in enumerate(lines)]


def test_pages_to_read_heading_to_end_and_smpc_starts():
    lines = _loose(
        ['1', '1. NAME OF THE MEDICINAL PRODUCT', 'Drug A 10 mg'],  # 0: SmPC start, name below it
        ['4.4 Special warnings'],
        ['4.7 Effects on ability to drive', '4.8 Undesirable effects'],  # 2: heading
        ['Common: rash'],
        ['4.9 Overdose'],  # 4: end
        ['5.1 Pharmacodynamic properties'],
        ['1. NAME OF THE MEDICINAL PRODUCT'],  # 6: SmPC start, last line: its name is on the next page with text
        [],
        ['Drug A 20 mg'],  # 8
        ['4.8', 'Undesirable effects'],  # 9: heading split over two lines
        ['Very common: headache'],
        ['1. NAME OF THE MEDICINAL PRODUCT'],  # 11: the next SmPC ends the section without a 4.9
        ['ANNEX III'],
        ['1. NAME OF THE MEDICINAL PRODUCT'],  # 13: labelling, past the last section
    )
    assert pages_to_read(lines, 14) == {0, 2, 3, 4, 6, 7, 8, 9, 10, 11}


def test_pages_to_read_section_runs_to_the_document_end():
    lines = _loose(['1. NAME OF THE MEDICINAL PRODUCT', 'Drug A'], ['4.8 Undesirable effects'], ['rash'], ['pruritus'])
    assert pages_to_read(lines, 4) == {0, 1, 2, 3}


def test_pages_to_read_includes_first_page():
    # Pomalidomide Teva (006302): pdfium's text of page 0 misses its "1. NAME OF THE MEDICINAL PRODUCT"
    lines = _loose(['Pomalidomide Teva 1 mg hard capsules'], ['4.8 Undesirable effects'], ['4.9 Overdose'])
    assert pages_to_read(lines, 3) == {0, 1, 2}


def test_first_page_read_keeps_the_smpc_ids():
    # pdfplumber reading page 0 renumbers only a PDF whose page-0 SmPC start pdfium missed (006302: #0 back to #1)
    assert {u.smpc_id for u in build_units(read('vaxchora_4_8.pdf'), 'X')} == {'X#1'}
    assert {u.smpc_id for u in build_units(read('two_smpcs.pdf'), 'X')} == {'X#1'}
    assert {u.smpc_id for u in build_units(read('offset_cropbox.pdf'), 'X')} == {'X#0'}


def test_pages_to_read_falls_back_to_every_page():
    assert pages_to_read(_loose(['1. NAME OF THE MEDICINAL PRODUCT', 'Drug A'], ['4.9 Overdose']), 2) is None
    far = _loose(['4.8 Undesirable effects'], *[['rash']] * MAX_SECTION_PAGES, ['4.9 Overdose'])
    assert pages_to_read(far, len(far)) is None


@pytest.mark.parametrize(
    'chosen',
    [
        {4},  # the section runs past the pages read: every page is read
        {0, 1},  # no 4.8 among the pages read, against pdfium's one: every page is read
    ],
)
def test_find_sections_reads_every_page_when_the_chosen_ones_fall_short(monkeypatch, chosen):
    expected = find_sections(read('vaxchora_4_8.pdf'))
    monkeypatch.setattr(units, 'pages_to_read', lambda lines, page_count: chosen)
    assert find_sections(read('vaxchora_4_8.pdf')) == expected


def test_find_sections_reads_only_the_chosen_pages(monkeypatch):
    read_pages = []
    plumber_lines = units._plumber_lines
    monkeypatch.setattr(
        units, '_plumber_lines', lambda doc, indices: read_pages.append(list(indices)) or plumber_lines(doc, indices)
    )
    [section] = find_sections(read('vaxchora_4_8.pdf'))
    # the first page, the SmPC start, the 4.8 page and the 4.9 page; not the 4.4 pages
    assert read_pages == [[0, 1, 4, 5]]
    assert [page for page, _ in section.pages] == [4, 5]


def test_heading_after_a_sentence_end():
    # Waylivra: "... drive and use machines. 4.8 Undesirable" / "effects"
    sentence = 'Volanesorsen has no or negligible influence on the ability to drive and use machines.'
    lines = [
        (0, 50.0, '1. NAME OF THE MEDICINAL PRODUCT'),
        (0, 60.0, 'Waylivra 285 mg solution for injection in pre-filled syringe'),
        (5, 400.0, f'{sentence} 4.8 Undesirable'),
        (5, 412.0, 'effects'),
        (6, 100.0, 'thrombocytopenia'),
        (7, 200.0, '4.9 Overdose'),
    ]
    assert locate_sections(lines) == []
    assert locate(lines) == [
        Located(
            1,
            'Waylivra 285 mg solution for injection in pre-filled syringe',
            [(5, 400.0, None), (6, None, None), (7, None, 200.0)],
        )
    ]


def test_heading_after_a_sentence_end_only_where_no_heading_starts_a_line():
    lines = [
        (0, 50.0, '1. NAME OF THE MEDICINAL PRODUCT'),
        (0, 60.0, 'Drug A'),
        (0, 300.0, 'Reported in trials. 4.8 Undesirable effects are listed below.'),
        (1, 100.0, '4.8 Undesirable effects'),
        (1, 200.0, '4.9 Overdose'),
    ]
    assert locate(lines) == [Located(1, 'Drug A', [(1, 100.0, 200.0)])]


def test_section_located_on_pdfium_text_when_pdfplumber_reads_none():
    # Norvir: pdfplumber reads no characters from these pages, pdfium reads them all
    [section] = find_sections(read('pdfplumber_blind.pdf'))
    assert section.pdfium_text
    assert section.smpc_name.startswith('Norvir')
    assert section.text.startswith('24 4.8 Undesirable effects')  # pdfium reads the page number first
    assert 'Overdose' not in section.text
    assert [page for page, _ in section.pages] == [1, 2, 3, 4]
    built = build_units(read('pdfplumber_blind.pdf'), 'EMEA/H/C/000127')
    assert [u.page for u in built] == [2, 3, 4, 5]
    assert built[0].page_text == normalise(built[0].page_text_alt)
    assert built[1].context_text == built[0].page_text


def test_find_sections_reads_every_page_when_the_chosen_ones_locate_none(monkeypatch):
    # pdfium's text has "4.8Undesirable effects": its loose search finds a candidate, its strict locate counts none
    expected = find_sections(read('vaxchora_4_8.pdf'))
    pdfium_lines = units._pdfium_lines

    def squeezed(source, index, *, tops=False):
        lines = pdfium_lines(source, index, tops=tops)
        return lines if tops else [(p, t, text.replace('4.8 Undesirable', '4.8Undesirable')) for p, t, text in lines]

    monkeypatch.setattr(units, '_pdfium_lines', squeezed)
    monkeypatch.setattr(units, 'pages_to_read', lambda lines, page_count: {0, 1})
    sections = find_sections(read('vaxchora_4_8.pdf'))
    assert sections == expected
    assert not sections[0].pdfium_text


def _drawn_pdf(pages: list[list[str]]) -> bytes:
    """A PDF with each page's lines drawn top-down in Helvetica, as fixtures/build_fixtures.py draws no_4_9.pdf."""
    doc = pdfium.PdfDocument.new()
    for lines in pages:
        page = doc.new_page(595, 842)
        for n, text in enumerate(lines):
            obj = pdfium_c.FPDFPageObj_NewTextObj(doc, b'Helvetica', 11)
            chars = array.array('H', (text + '\0').encode('utf-16-le'))
            pdfium_c.FPDFText_SetText(obj, ctypes.cast(chars.buffer_info()[0], ctypes.POINTER(pdfium_c.FPDF_WCHAR)))
            pdfium_c.FPDFPageObj_Transform(obj, 1, 0, 0, 1, 72, 760 - 20 * n)
            pdfium_c.FPDFPage_InsertObject(page, obj)
        page.gen_content()
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


MYOCET_PAGES = [
    [
        '1. NAME OF THE MEDICINAL PRODUCT',
        'Myocet liposomal 50 mg powder, dispersion and solvent for concentrate for dispersion for infusion',
        '4. CLINICAL PARTICULARS',
        '4.1 Therapeutic indications',
        'Myocet liposomal, in combination with cyclophosphamide, is indicated for the first line',
    ],
    [
        'treatment of metastatic breast cancer in adult women.',
        '4.2 Posology and method of administration',
        'The use of Myocet liposomal should be confined to units specialised in the administration of',
    ],
]


def test_pdf_indication_reads_until_posology():
    text = pdf_indication(_drawn_pdf(MYOCET_PAGES))
    assert text == (
        '4.1 Therapeutic indications Myocet liposomal, in combination with cyclophosphamide, is indicated for the '
        'first line treatment of metastatic breast cancer in adult women.'
    )


def test_indication_heading_only_at_line_start():
    pdf = _drawn_pdf([
        [
            '1. NAME OF THE MEDICINAL PRODUCT',
            'Myocet liposomal 50 mg powder, dispersion and solvent for concentrate for dispersion for infusion',
            'For the indicated use, see section 4.1 Therapeutic indications.',
        ]
    ])
    assert pdf_indication(pdf) is None


def test_indication_text_is_capped():
    pages = [MYOCET_PAGES[0], *([['treatment of metastatic breast cancer in adult women.'] * 30] * 6)]
    text = pdf_indication(_drawn_pdf(pages))
    assert text is not None
    assert len(text) == units.MAX_INDICATION_CHARS


def test_indication_past_the_page_limit_is_not_read():
    pages = [['4. CLINICAL PARTICULARS']] * units.MAX_INDICATION_PAGES + MYOCET_PAGES
    assert pdf_indication(_drawn_pdf(pages)) is None
