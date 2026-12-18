"""Cut an EMA product-information PDF into page units around section 4.8 (Undesirable effects).

Each SmPC in the PDF that has a 4.8 yields one `Section`; each page of it becomes a `Unit`:
the cropped page as a PDF, preceded by the previous page of the section as context.

pdfium reads every page's text cheaply; it picks the pages pdfplumber reads to locate the sections.
"""

import hashlib
import io
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, field, replace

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
# tried only for an SmPC where SECTION_START finds no 4.8: the heading closing a line after a sentence (Waylivra)
SECTION_START_AFTER_SENTENCE = re.compile(r'^(?:.*[.!?]\s+)?4\.8\.?\s+Undesirable\s+effects', re.IGNORECASE)
# loose matches on pdfium text, to choose the pages pdfplumber reads: an extra page costs only time
SMPC_START_ANYWHERE = re.compile(r'1\.\s*NAME\s+OF\s+THE\s+MEDICINAL\s+PRODUCT', re.IGNORECASE)
SECTION_START_ANYWHERE = re.compile(r'4\.8\.?\s*Undesirable', re.IGNORECASE)
INDICATION_START = re.compile(r'^4\.1\.?\s+Therapeutic\s+indications', re.IGNORECASE)
INDICATION_END = re.compile(r'^4\.2\.?\s+Posology', re.IGNORECASE)
MAX_INDICATION_PAGES = 15  # the first SmPC's 4.1 sits within its first pages
MAX_INDICATION_CHARS = 6000

type Line = tuple[int, float, str]  # page index, top in points from the page top, text
type Box = tuple[float, float, float, float]  # left, bottom, right, top in PDF points


@dataclass(frozen=True)
class Located:
    """Where a 4.8 sits: per page index, the top and bottom of the section (None = page edge)."""

    smpc_index: int
    smpc_name: str
    pages: list[tuple[int, float | None, float | None]]
    truncated: bool = False
    end_page: int | None = field(default=None, compare=False)  # page of the line that closed it; None: document end


@dataclass(frozen=True)
class Section:
    smpc_index: int
    smpc_name: str
    pages: list[tuple[int, Box]]  # page index, crop box
    text: str  # normalised 4.8 text
    truncated: bool = False  # cut at MAX_SECTION_PAGES, its end was not found
    pdfium_text: bool = False  # located on pdfium's text: pdfplumber reads (almost) none of the PDF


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


def locate_sections(lines: Sequence[Line], start: re.Pattern[str] = SECTION_START) -> list[Located]:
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
        current = replace(current, end_page=None if bottom is None else page)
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
            current = replace(current, pages=kept, truncated=True)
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
        elif smpc_index not in seen and heading(start, i):
            seen.add(smpc_index)
            current = Located(smpc_index, smpc_name, [(page, top, None)])
    if current:
        close(current.pages[-1][0], None)
    return found


def locate(lines: Sequence[Line]) -> list[Located]:
    """``locate_sections``, then, for each SmPC where it finds no 4.8, a heading after a sentence end."""
    found = locate_sections(lines)
    indices = {located.smpc_index for located in found}
    extra = [s for s in locate_sections(lines, SECTION_START_AFTER_SENTENCE) if s.smpc_index not in indices]
    return sorted(found + extra, key=lambda located: located.smpc_index)


def _pdfium_lines(source: pdfium.PdfDocument, index: int, *, tops: bool = False) -> list[Line]:
    """The page's pdfium text lines.

    With ``tops``, each line's top in points from the top of the crop box, and the lines ordered by it; else each
    line's position in pdfium's text order.
    """
    page = source[index]
    textpage = page.get_textpage()
    try:
        raw = textpage.get_text_range().split('\r\n')  # pdfium's char indices count the line breaks it inserts
        if not tops:
            texts = (line.replace('\ufffe', '').strip() for line in raw)
            return [(index, float(n), text) for n, text in enumerate(texts) if text]
        edge = page.get_cropbox()[3]
        lines, offset = [], 0
        for line in raw:
            boxes = [textpage.get_charbox(k) for k in range(offset, offset + len(line))]
            char_tops = [box[3] for box in boxes if box[3] > box[1]]
            text = line.replace('\ufffe', '').strip()
            if text and char_tops:
                lines.append((index, edge - max(char_tops), text))
            offset += len(line) + 2
        return sorted(lines, key=lambda line: line[1])
    finally:
        textpage.close()


def _indication_span(lines: Sequence[Line]) -> tuple[int, int | None] | None:
    """The index of the line starting 4.1 and of the line starting 4.2 after it (None: not yet read), or None."""
    joined = [
        f'{text} {lines[i + 1][2]}' if i + 1 < len(lines) and lines[i + 1][0] == page else text
        for i, (page, _, text) in enumerate(lines)
    ]
    start = next((i for i, text in enumerate(joined) if INDICATION_START.match(text)), None)
    if start is None:
        return None
    return start, next((i for i in range(start + 1, len(lines)) if INDICATION_END.match(joined[i])), None)


def pdf_indication(pdf: bytes) -> str | None:
    """The normalised text of the first SmPC's 4.1 (Therapeutic indications), from its heading to the 4.2 heading.

    Read on pdfium's lines, page by page until the 4.2 heading or ``MAX_INDICATION_PAGES`` pages, and cut at
    ``MAX_INDICATION_CHARS``. A heading counts only at the start of a line, alone or joined to the next line of its
    page. None when no 4.1 heading does.
    """
    source = pdfium.PdfDocument(pdf)
    lines: list[Line] = []
    span = None
    try:
        for index in range(min(len(source), MAX_INDICATION_PAGES)):
            lines.extend(_pdfium_lines(source, index))
            span = _indication_span(lines)
            if span is not None and span[1] is not None:
                break
    finally:
        source.close()
    if span is None:
        return None
    start, end = span
    return normalise(' '.join(text for _, _, text in lines[start:end]))[:MAX_INDICATION_CHARS]


def pages_to_read(lines: Sequence[Line], page_count: int) -> set[int] | None:
    """The pages pdfplumber must read to locate every 4.8 that ``lines`` (pdfium's, in text order) suggests.

    For each 4.8 heading, its page through the first page holding a section end or an SmPC start after it, or the
    document's last page; every page before the last of those with an SmPC start and, when the start is its page's last
    line, the pages up to the next one with text (its name); and the first page, whose SmPC start pdfium's text can
    miss. None, to read every page, when pdfium finds no 4.8 or a heading's end lies more than ``MAX_SECTION_PAGES``
    pages on.
    """
    with_text = sorted({page for page, _, _ in lines})
    joined = [
        f'{text} {lines[i + 1][2]}' if i + 1 < len(lines) and lines[i + 1][0] == page else text
        for i, (page, _, text) in enumerate(lines)
    ]
    headings = [i for i, text in enumerate(joined) if SECTION_START_ANYWHERE.search(text)]
    if not headings:
        return None
    chosen: set[int] = {0}
    for i in headings:
        first = lines[i][0]
        last = next(
            (
                lines[j][0]
                for j in range(i + 1, len(lines))
                if SECTION_END.match(joined[j]) or SMPC_START.match(lines[j][2])
            ),
            page_count - 1,
        )
        if last - first > MAX_SECTION_PAGES:
            return None
        chosen.update(range(first, last + 1))
    # an SmPC start past the last section (the labelling's "1. NAME" boxes) changes no section
    for i, text in enumerate(joined):
        page = lines[i][0]
        if page < max(chosen) and SMPC_START_ANYWHERE.search(text):
            last_on_page = i + 1 == len(lines) or lines[i + 1][0] != page
            name = next((p for p in with_text if p > page), page) if last_on_page else page
            chosen.update(range(page, name + 1))
    return chosen


def _read_whole(located: Located, chosen: set[int], page_count: int) -> bool:
    """Whether every page from the section's heading to the line that closed it was read."""
    first = located.pages[0][0]
    last = page_count - 1 if located.end_page is None else located.end_page
    return all(page in chosen for page in range(first, last + 1))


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


def _plumber_lines(doc: pdfplumber.PDF, indices: Sequence[int]) -> list[Line]:
    return [
        (index, float(line['top']), line['text'].strip())
        for index in indices
        for line in doc.pages[index].extract_text_lines()
    ]


def find_sections(pdf: bytes) -> list[Section]:
    source = pdfium.PdfDocument(pdf)
    try:
        with pdfplumber.open(io.BytesIO(pdf)) as doc:
            return _find_sections(doc, source)
    finally:
        source.close()


def _find_sections(doc: pdfplumber.PDF, source: pdfium.PdfDocument) -> list[Section]:
    """The SmPCs' 4.8 sections, located on pdfplumber's lines of the pages pdfium's text points to.

    Every page is read when pdfium finds no 4.8, when the chosen pages locate none or fewer sections than pdfium's text
    does, or when a section runs past them. When pdfplumber locates none, pdfium's own lines locate them.
    """
    page_count = len(source)
    loose = [line for index in range(page_count) for line in _pdfium_lines(source, index)]
    chosen = pages_to_read(loose, page_count)
    located = None
    if chosen is not None:
        located = locate(_plumber_lines(doc, sorted(chosen)))
        if (
            not located
            or len(located) < len(locate(loose))
            or not all(_read_whole(section, chosen, page_count) for section in located)
        ):
            logger.debug(f'{len(chosen)} pages located {len(located)} sections short or open; reading all')
            located = None
    if located is None:
        located = locate(_plumber_lines(doc, range(page_count)))
    from_pdfium = False
    if not located:
        located = locate([line for index in range(page_count) for line in _pdfium_lines(source, index, tops=True)])
        from_pdfium = bool(located)
    sections = []
    for section in located:
        pages, texts = [], []
        for index, top, bottom in section.pages:
            page = doc.pages[index]
            x0, y0, x1, y1 = page.bbox  # y0 is the top of the page
            top, bottom = clamp_vertical(top, bottom, y0, y1)
            _, _, _, edge = page.cropbox
            box = (round(x0, 2), round(edge - bottom, 2), round(x1, 2), round(edge - top, 2))
            if from_pdfium:
                texts.append(normalise(_alt_text(source, index, box)))
            else:
                texts.append(normalise(page.within_bbox((x0, top, x1, bottom)).extract_text() or ''))
            pages.append((index, box))
        sections.append(
            Section(
                section.smpc_index,
                section.smpc_name,
                pages,
                ' '.join(texts),
                section.truncated,
                pdfium_text=from_pdfium,
            )
        )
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


def _page_texts(doc: pdfplumber.PDF, section: Section) -> list[str]:
    """Normalised text of each page of the section, cropped to it."""
    texts = []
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
        with pdfplumber.open(io.BytesIO(_readable(pdf, source))) as doc:
            for section in distinct_sections(_find_sections(doc, source)):
                if section.pdfium_text:
                    texts = [normalise(_alt_text(source, index, box)) for index, box in section.pages]
                else:
                    texts = _page_texts(doc, section)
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


def half_key(unit_key: str, n: int) -> str:
    """The unit key of half ``n`` (1 or 2) of the unit ``unit_key``."""
    return f'{unit_key}|half={n}'


def half_units(unit: Unit) -> tuple[Unit, Unit]:
    """The unit's page cut at its vertical midpoint into two units, each reaching ``HALF_OVERLAP`` past the cut.

    Half 1 is the top half, preceded by the unit's context page when it has one; half 2 is the bottom half, preceded
    by the top half as its context page. Both end in the page to extract, as the extraction prompt expects. A half
    is halved the same way: its keys are then ``…|half=n|half=m``.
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
            # has_context says whether the half's PDF opens with a context page, which halving the half reads;
            # context_text stays the unit's
            halves.append(
                replace(
                    unit,
                    unit_key=half_key(unit.unit_key, n),
                    pdf=_cropped_pdf(source, pages),
                    has_context=len(pages) > 1,
                )
            )
    finally:
        source.close()
    return halves[0], halves[1]
