"""Rebuild the PDF fixtures from the EMA product-information PDFs.

Usage (from pts/): uv run --frozen python -I \
    tests/clinical_mira/side_effects/fixtures/build_fixtures.py <vaxchora.pdf> <xarelto.pdf>

Page numbers are 0-based indices into the source PDFs.
"""

import sys
from pathlib import Path

import pypdfium2 as pdfium
from loguru import logger

HERE = Path(__file__).parent
# (output, source, pages)
SLICES = [
    ('vaxchora_4_8.pdf', 'vaxchora', [0, 1, 2, 3, 4, 5]),  # title page, 1. NAME, 4.8 on p5, 4.9 on p6
    ('no_section.pdf', 'vaxchora', [0]),  # title page, no 4.8
    # two SmPCs of one document: each 1. NAME page, then its 4.8 pages
    ('two_smpcs.pdf', 'xarelto', [1, 9, 10, 11, 12, 13, 28, 36, 37, 38, 39, 40]),
]


def main(vaxchora: Path, xarelto: Path) -> None:
    sources = {'vaxchora': vaxchora, 'xarelto': xarelto}
    for name, source, pages in SLICES:
        src = pdfium.PdfDocument(sources[source])
        out = pdfium.PdfDocument.new()
        out.import_pages(src, pages)
        out.save(HERE / name)
        logger.info(f'{name}: {len(pages)} pages of {source}')


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
