"""Bake-off, step 1: cut section 4.8 of the first SmPC of each gold PDF into page units.

Throwaway spike (D14). Each unit is one page of 4.8, cropped to the section, plus the
previous 4.8 page as context. Two renderings of the same unit:

- A (``text``): pymupdf tables as Markdown grids with row numbers, text outside tables
  in reading order.
- B (``pdf``): the cropped pages themselves, as a two-page (or one-page) PDF.

Usage: python -I prepare.py <pdf_dir> <out_dir>
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pymupdf

START = re.compile(r'^\s*4\.8\.?\s+Undesirable\s+effects', re.IGNORECASE | re.MULTILINE)
END = re.compile(r'^\s*4\.9\.?\s+Overdos', re.IGNORECASE | re.MULTILINE)


def _heading_y(page: pymupdf.Page, pattern: re.Pattern) -> float | None:
    """Top of the first text line that matches, not of the block that holds it."""
    lines = [
        (''.join(span['text'] for span in line['spans']).strip(), line['bbox'][1])
        for block in page.get_text('dict')['blocks']
        for line in block.get('lines', [])
    ]
    if not lines:
        return None
    # A heading's number and title can be separate lines ("4.9" then "Overdose")
    for (text, top), (following, _) in zip(lines, [*lines[1:], ('', 0.0)], strict=True):
        if pattern.search(text) or (re.fullmatch(r'4\.[89]\.?', text) and pattern.search(f'{text} {following}')):
            return top
    return None


def locate(doc: pymupdf.Document) -> list[tuple[int, pymupdf.Rect]]:
    """Pages of the first 4.8 section, each with the clip rectangle that holds the section."""
    pages: list[tuple[int, pymupdf.Rect]] = []
    for i, page in enumerate(doc):
        top = _heading_y(page, START) if not pages else None
        if not pages and top is None:
            continue
        rect = pymupdf.Rect(page.rect)
        if top is not None:
            rect.y0 = top
        bottom = _heading_y(page, END)
        if bottom is not None and bottom > rect.y0:
            rect.y1 = bottom
            pages.append((i, rect))
            return pages
        pages.append((i, rect))
        if len(pages) > 40:
            break
    raise ValueError('no 4.9 heading after 4.8')


def _cell(text: str | None) -> str:
    lines = (' '.join(line.split()) for line in (text or '').splitlines())
    return ' <br> '.join(line for line in lines if line).replace('|', '/')


def render_text(page: pymupdf.Page, clip: pymupdf.Rect) -> str:
    """Tables as Markdown grids, other text as paragraphs, in top-to-bottom order."""
    items: list[tuple[float, str]] = []
    tables = page.find_tables(clip=clip)
    boxes = []
    for t_index, table in enumerate(tables.tables, 1):
        rows = table.extract()
        if not rows:
            continue
        boxes.append(pymupdf.Rect(table.bbox))
        width = max(len(r) for r in rows)
        columns = ' | '.join(f'col {c}' for c in range(1, width + 1))
        lines = [f'[table {t_index}; rows as printed, the first may be a header or a continuation]',
                 f'| row | {columns} |', '|---' * (width + 1) + '|']
        for r_index, row in enumerate(rows, 1):
            cells = [_cell(c) for c in row] + [''] * (width - len(row))
            lines.append(f'| {r_index} | ' + ' | '.join(cells) + ' |')
        items.append((table.bbox[1], '\n'.join(lines)))
    # Line by line: one text block can span a table and the paragraphs below it
    for block in page.get_text('dict', clip=clip)['blocks']:
        run: list[str] = []
        top = None
        for line in block.get('lines', []):
            rect = pymupdf.Rect(line['bbox'])
            inside = any(b.contains(pymupdf.Point((rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2)) for b in boxes)
            text = ' '.join(''.join(span['text'] for span in line['spans']).split())
            if inside or not text or not clip.intersects(rect):
                if run:
                    items.append((top, ' '.join(run)))
                    run, top = [], None
                continue
            top = rect.y0 if top is None else top
            run.append(text)
        if run:
            items.append((top, ' '.join(run)))
    return '\n\n'.join(text for _, text in sorted(items, key=lambda item: item[0]))


def cropped_pdf(doc: pymupdf.Document, units: list[tuple[int, pymupdf.Rect]]) -> bytes:
    out = pymupdf.open()
    for index, rect in units:
        out.insert_pdf(doc, from_page=index, to_page=index)
        page = out[-1]
        page.set_cropbox(rect & page.mediabox)
    return out.tobytes(garbage=3, deflate=True)


def main(pdf_dir: Path, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = []
    for pdf in sorted(pdf_dir.glob('*.pdf')):
        doc = pymupdf.open(pdf)
        pages = locate(doc)
        doc_dir = out_dir / pdf.stem
        doc_dir.mkdir(exist_ok=True)
        texts = [render_text(doc[i], rect) for i, rect in pages]
        for n, (index, rect) in enumerate(pages):
            prev = pages[n - 1] if n else None
            unit = f'{pdf.stem}/p{n + 1:02d}'
            context = (
                f'## Previous page of section 4.8 (context only, do not extract from it)\n\n{texts[n - 1]}\n\n'
                if prev
                else ''
            )
            (doc_dir / f'p{n + 1:02d}.md').write_text(
                f'{context}## Page to extract from\n\n{texts[n]}\n', encoding='utf-8'
            )
            (doc_dir / f'p{n + 1:02d}.pdf').write_bytes(
                cropped_pdf(doc, [prev, (index, rect)] if prev else [(index, rect)])
            )
            manifest.append({'unit': unit, 'doc': pdf.stem, 'page_index': index, 'has_context': prev is not None,
                             'chars': len(texts[n])})
        print(f'{pdf.stem}: 4.8 on pages {pages[0][0] + 1}-{pages[-1][0] + 1} ({len(pages)} units)')  # noqa: T201
    (out_dir / 'manifest.json').write_text(json.dumps(manifest, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
