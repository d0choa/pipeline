"""Cut an EMA product-information PDF into page units around section 4.8 (Undesirable effects).

Each SmPC in the PDF that has a 4.8 yields one `Section`; each page of it becomes a `Unit`:
the cropped page as a PDF, preceded by the previous page of the section as context.
"""

import hashlib
import io
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, replace

import pdfplumber
import pypdfium2 as pdfium
from loguru import logger
from pdfplumber.utils.exceptions import PdfminerException

UNIT_RENDER_VERSION = 1
# a section longer than this lost its end heading: keep its first pages only
MAX_SECTION_PAGES = 40
NEAR_DUPLICATE_THRESHOLD = 0.90  # word 5-gram Jaccard; one changed header line in 300 words gives ~0.92
SHINGLE_WORDS = 5
MIN_BOX_HEIGHT = 1.0  # points
HALF_OVERLAP = 18.0  # points each half of a page reaches past the cut, so a line on it is whole in one half

SMPC_START = re.compile(r'^1\.\s+NAME OF THE MEDICINAL PRODUCT', re.IGNORECASE)
SECTION_START = re.compile(r'^4\.8\.?\s+Undesirable\s+effects', re.IGNORECASE)
SECTION_END = re.compile(r'^(4\.9\.?\s+Overdos|5\.?\s+PHARMACOLOGICAL\s+PROPERTIES)', re.IGNORECASE)

type Line = tuple[int, float, str]  # page index, top in points from the page top, text
type Box = tuple[float, float, float, float]  # left, bottom, right, top in PDF points


@dataclass(frozen=True)
class Located:
    """Where a 4.8 sits: per page index, the top and bottom of the section (None = page edge)."""

    smpc_index: int
    smpc_name: str
    pages: list[tuple[int, float | None, float | None]]
    truncated: bool = False


@dataclass(frozen=True)
class Section:
    smpc_index: int
    smpc_name: str
    pages: list[tuple[int, Box]]  # page index, crop box
    text: str  # normalised 4.8 text
    truncated: bool = False  # cut at MAX_SECTION_PAGES, its end was not found


@dataclass(frozen=True)
class Unit:
    unit_key: str
    ema_product_number: str
    smpc_id: str
    page: int  # 1-based page number in the PDF
    pdf: bytes  # the cropped page, preceded by the cropped previous page when `has_context`
    page_text: str
    has_context: bool
    page_text_alt: str = ''  # the page text in pdfium's order, which keeps a table cell's lines together
    context_text: str = ''  # the context page's text
    context_page: int | None = None  # 1-based page number of the context page


def normalise(text: str) -> str:
    return ' '.join(unicodedata.normalize('NFKC', text).replace('­', '').split())


def locate_sections(lines: Sequence[Line]) -> list[Located]:
    """Find each SmPC's 4.8 in text lines ordered by page and top.

    A heading's number and title can be separate lines, so each line is also tried joined to
    the next one on its page. A section ends at 4.9, at section 5 or where the next SmPC starts.
    """

    def heading(pattern: re.Pattern[str], i: int) -> bool:
        page, _, text = lines[i]
        following = lines[i + 1] if i + 1 < len(lines) and lines[i + 1][0] == page else None
        return bool(pattern.match(text)) or bool(following and pattern.match(f'{text} {following[2]}'))

    found: list[Located] = []
    smpc_index, smpc_name, name_pending = 0, '', False
    seen: set[int] = set()
    current: Located | None = None

    def close(page: int, bottom: float | None) -> None:
        nonlocal current
        assert current is not None
        if bottom is not None:
            if current.pages[-1][0] == page:
                _, top, _ = current.pages[-1]
                current.pages[-1] = (page, top, bottom)
            elif any(p == page and t < bottom for p, t, _ in lines):  # something above the next SmPC
                current.pages.append((page, None, bottom))
        if len(current.pages) > MAX_SECTION_PAGES:
            logger.warning(
                f'SmPC {smpc_index} ({smpc_name}): no 4.9 or 5. within {MAX_SECTION_PAGES} pages of its 4.8; truncated'
            )
            kept = current.pages[:MAX_SECTION_PAGES]
            kept[-1] = (kept[-1][0], kept[-1][1], None)
            current = Located(current.smpc_index, current.smpc_name, kept, truncated=True)
        found.append(current)
        current = None

    for i, (page, top, text) in enumerate(lines):
        if name_pending and text.strip():
            smpc_name, name_pending = normalise(text), False
        elif SMPC_START.match(text):
            if current:
                close(page, top)
            smpc_index, smpc_name, name_pending = smpc_index + 1, '', True
        elif (
            current
            and heading(SECTION_END, i)
            and not (page == current.pages[-1][0] and top <= (current.pages[-1][1] or 0))
        ):
            if current.pages[-1][0] != page:
                current.pages.append((page, None, None))
            close(page, top)
        elif current:
            if current.pages[-1][0] != page:
                current.pages.append((page, None, None))
        elif smpc_index not in seen and heading(SECTION_START, i):
            seen.add(smpc_index)
            current = Located(smpc_index, smpc_name, [(page, top, None)])
    if current:
        close(current.pages[-1][0], None)
    return found


def clamp_vertical(top: float | None, bottom: float | None, y0: float, y1: float) -> tuple[float, float]:
    """The section's top and bottom on a page spanning ``y0`` to ``y1``, inside the page and at least a point apart.

    A line can sit a hair outside the page, and pdfplumber rejects a box that does; a heading wholly off the page
    would leave an empty box, which it rejects too.
    """
    top = y0 if top is None else min(max(top, y0), y1)
    bottom = y1 if bottom is None else min(max(bottom, y0), y1)
    if bottom - top < MIN_BOX_HEIGHT:
        bottom = min(top + MIN_BOX_HEIGHT, y1)
        top = max(bottom - MIN_BOX_HEIGHT, y0)
    return top, bottom


def find_sections(pdf: bytes) -> list[Section]:
    sections = []
    with pdfplumber.open(io.BytesIO(pdf)) as doc:
        lines = [
            (index, float(line['top']), line['text'].strip())
            for index, page in enumerate(doc.pages)
            for line in page.extract_text_lines()
        ]
        for located in locate_sections(lines):
            pages, texts = [], []
            for index, top, bottom in located.pages:
                page = doc.pages[index]
                x0, y0, x1, y1 = page.bbox  # y0 is the top of the page
                top, bottom = clamp_vertical(top, bottom, y0, y1)
                texts.append(normalise(page.within_bbox((x0, top, x1, bottom)).extract_text() or ''))
                _, _, _, edge = page.cropbox
                pages.append((index, (round(x0, 2), round(edge - bottom, 2), round(x1, 2), round(edge - top, 2))))
            sections.append(Section(located.smpc_index, located.smpc_name, pages, ' '.join(texts), located.truncated))
    return sections


def _shingles(text: str) -> set[tuple[str, ...]]:
    words = text.split()
    return {tuple(words[i : i + SHINGLE_WORDS]) for i in range(len(words) - SHINGLE_WORDS + 1)}


def near_duplicate(a: str, b: str, threshold: float = NEAR_DUPLICATE_THRESHOLD) -> bool:
    """Whether the word 5-gram Jaccard similarity of two texts reaches ``threshold``."""
    first, second = _shingles(a), _shingles(b)
    union = first | second
    return bool(union) and len(first & second) / len(union) >= threshold


def distinct_sections(sections: list[Section]) -> list[Section]:
    """Drop sections that duplicate an earlier kept one: equal text, or near-equal (formulations of one SmPC)."""
    distinct: list[Section] = []
    for section in sections:
        if not any(section.text == kept.text or near_duplicate(section.text, kept.text) for kept in distinct):
            distinct.append(section)
    return distinct


def _cropped_pdf(source: pdfium.PdfDocument, pages: list[tuple[int, Box]]) -> bytes:
    out = pdfium.PdfDocument.new()
    out.import_pages(source, [index for index, _ in pages])
    for position, (_, box) in enumerate(pages):
        out[position].set_cropbox(*box)
    buffer = io.BytesIO()
    out.save(buffer)
    return buffer.getvalue()


def _page_texts(pdf: bytes, section: Section) -> list[str]:
    """Normalised text of each page of the section, cropped to it."""
    texts = []
    with pdfplumber.open(io.BytesIO(pdf)) as doc:
        for index, (left, bottom, right, top) in section.pages:
            page = doc.pages[index]
            edge = page.cropbox[3]
            x0, y0, x1, y1 = page.bbox
            box = (max(left, x0), max(edge - top, y0), min(right, x1), min(edge - bottom, y1))
            texts.append(normalise(page.within_bbox(box).extract_text() or ''))
    return texts


def _alt_text(source: pdfium.PdfDocument, index: int, box: Box) -> str:
    """The page's text inside the box, read by pdfium, with line breaks kept."""
    textpage = source[index].get_textpage()
    try:
        return textpage.get_text_bounded(*box).replace('\ufffe', '')
    finally:
        textpage.close()


def _readable(pdf: bytes, source: pdfium.PdfDocument) -> bytes:
    """``pdf``, or pdfium's rewrite of ``source`` when pdfminer cannot open it (a trailer without /Root)."""
    try:
        with pdfplumber.open(io.BytesIO(pdf)):
            return pdf
    except PdfminerException as e:
        logger.warning(f"pdfminer cannot open the PDF ({e}); reading pdfium's rewrite of it")
    buffer = io.BytesIO()
    source.save(buffer)
    return buffer.getvalue()


def build_units(pdf: bytes, ema_product_number: str) -> list[Unit]:
    units = []
    source = pdfium.PdfDocument(pdf)
    try:
        pdf = _readable(pdf, source)
        for section in distinct_sections(find_sections(pdf)):
            texts = _page_texts(pdf, section)
            for n, (index, box) in enumerate(section.pages):
                context = section.pages[n - 1] if n else None
                context_text = texts[n - 1] if n else ''
                key = f'{UNIT_RENDER_VERSION}|{texts[n]}|{box}|{context_text}'
                units.append(
                    Unit(
                        unit_key=hashlib.sha256(key.encode()).hexdigest(),
                        ema_product_number=ema_product_number,
                        smpc_id=f'{ema_product_number}#{section.smpc_index}',
                        page=index + 1,
                        pdf=_cropped_pdf(source, [context, (index, box)] if context else [(index, box)]),
                        page_text=texts[n],
                        has_context=context is not None,
                        page_text_alt=_alt_text(source, index, box),
                        context_text=context_text,
                        context_page=context[0] + 1 if context else None,
                    )
                )
    finally:
        source.close()
    return units


def half_units(unit: Unit) -> tuple[Unit, Unit]:
    """The unit's page cut at its vertical midpoint into two units, each reaching ``HALF_OVERLAP`` past the cut.

    Half 1 is the top half, preceded by the unit's context page when it has one; half 2 is the bottom half, preceded
    by the top half as its context page. Both end in the page to extract, as the extraction prompt expects.
    """
    source = pdfium.PdfDocument(unit.pdf)
    try:
        last = len(source) - 1
        left, bottom, right, top = source[last].get_cropbox()
        mid = (bottom + top) / 2
        upper: Box = (left, max(bottom, mid - HALF_OVERLAP), right, top)
        lower: Box = (left, bottom, right, min(top, mid + HALF_OVERLAP))
        first_pages = [*([(0, source[0].get_cropbox())] if unit.has_context else []), (last, upper)]
        halves = []
        for n, pages in enumerate((first_pages, [(last, upper), (last, lower)]), start=1):
            # has_context and context_text stay the unit's: they do not describe the half's PDF, and nothing reads them
            halves.append(
                replace(
                    unit,
                    unit_key=f'{unit.unit_key}|half={n}',
                    pdf=_cropped_pdf(source, pages),
                )
            )
    finally:
        source.close()
    return halves[0], halves[1]
