"""Rebuild the PDF fixtures from the EMA product-information PDFs.

Usage (from pts/): uv run --frozen python -I \
    tests/clinical_mira/side_effects/fixtures/build_fixtures.py <vaxchora.pdf> <xarelto.pdf> <olanzapine.pdf> \
    <norvir.pdf>

Page numbers are 0-based indices into the source PDFs (vaxchora EMEA/H/C/003876, xarelto EMEA/H/C/000944,
olanzapine Glenmark EMEA/H/C/001086, norvir EMEA/H/C/000127).
"""

import array
import ctypes
import sys
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
from loguru import logger

HERE = Path(__file__).parent
# (output, source, pages)
SLICES = [
    ('vaxchora_4_8.pdf', 'vaxchora', [0, 1, 2, 3, 4, 5]),  # title page, 1. NAME, 4.8 on p5, 4.9 on p6
    ('no_section.pdf', 'vaxchora', [0]),  # title page, no 4.8
    # two SmPCs of one document: each 1. NAME page, then its 4.8 pages
    ('two_smpcs.pdf', 'xarelto', [1, 9, 10, 11, 12, 13, 28, 36, 37, 38, 39, 40]),
    # two formulations' SmPCs with the same 4.8 text: each 1. NAME page, then its 4.8 to 5. on p12
    ('near_duplicate_smpcs.pdf', 'olanzapine', [1, 6, 7, 8, 9, 10, 11, 16, 21, 22, 23, 24, 25, 26]),
    # pdfplumber reads no text from Norvir: the tablets SmPC's 1. NAME page, then its 4.8 to 4.9 on p26
    ('pdfplumber_blind.pdf', 'norvir', [1, 23, 24, 25, 26]),
]
# no_4_9.pdf: a SmPC whose 4.8 runs straight into section 5, no 4.9 (drawn, not sliced)
NO_4_9_PAGES = [
    [
        (700, '1. NAME OF THE MEDICINAL PRODUCT'),
        (680, 'Drug 10 mg tablets'),
        (400, '4.8 Undesirable effects'),
        (380, 'Summary of the safety profile'),
        (360, 'The most common adverse reaction is headache.'),
    ],
    [
        (700, 'Tabulated list of adverse reactions'),
        (680, 'Common: rash, nausea.'),
        (600, '5. PHARMACOLOGICAL PROPERTIES'),
        (580, '5.1 Pharmacodynamic properties'),
    ],
]


def draw_no_4_9(path: Path) -> None:
    doc = pdfium.PdfDocument.new()
    for lines in NO_4_9_PAGES:
        page = doc.new_page(595, 842)
        for y, text in lines:
            obj = pdfium_c.FPDFPageObj_NewTextObj(doc, b'Helvetica', 11)
            units = array.array('H', (text + '\0').encode('utf-16-le'))  # FPDF_WCHAR is 16 bits
            pdfium_c.FPDFText_SetText(obj, ctypes.cast(units.buffer_info()[0], ctypes.POINTER(pdfium_c.FPDF_WCHAR)))
            pdfium_c.FPDFPageObj_Transform(obj, 1, 0, 0, 1, 72, y)
            pdfium_c.FPDFPage_InsertObject(page, obj)
        page.gen_content()
    doc.save(path)


def main(vaxchora: Path, xarelto: Path, olanzapine: Path, norvir: Path) -> None:
    sources = {'vaxchora': vaxchora, 'xarelto': xarelto, 'olanzapine': olanzapine, 'norvir': norvir}
    for name, source, pages in SLICES:
        src = pdfium.PdfDocument(sources[source])
        out = pdfium.PdfDocument.new()
        out.import_pages(src, pages)
        out.save(HERE / name)
        logger.info(f'{name}: {len(pages)} pages of {source}')
    draw_no_4_9(HERE / 'no_4_9.pdf')


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
