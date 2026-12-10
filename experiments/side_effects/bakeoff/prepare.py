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

START = re.compile(r'^\s*4\.8\.?\s+Undesirable\s+effects', re.I | re.M)
END = re.compile(r'^\s*4\.9\.?\s+Overdos', re.I | re.M)


def _heading_y(page: pymupdf.Page, pattern: re.Pattern) -> float | None:
    for x0, y0, x1, y1, text, *_ in page.get_text('blocks'):
        if pattern.search(text):
            return y0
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
    for x0, y0, x1, y1, text, *_ in page.get_text('blocks', clip=clip):
        block = pymupdf.Rect(x0, y0, x1, y1)
        if any(block.intersects(b) for b in boxes):
            continue
        text = ' '.join(text.split())
        if text:
            items.append((y0, text))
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
            context = f'## Previous page of section 4.8 (context only, do not extract from it)\n\n{texts[n - 1]}\n\n' if prev else ''
            (doc_dir / f'p{n + 1:02d}.md').write_text(f'{context}## Page to extract from\n\n{texts[n]}\n', encoding='utf-8')
            (doc_dir / f'p{n + 1:02d}.pdf').write_bytes(cropped_pdf(doc, [prev, (index, rect)] if prev else [(index, rect)]))
            manifest.append({'unit': unit, 'doc': pdf.stem, 'page_index': index, 'has_context': prev is not None,
                             'chars': len(texts[n])})
        print(f'{pdf.stem}: 4.8 on pages {pages[0][0] + 1}-{pages[-1][0] + 1} ({len(pages)} units)')
    (out_dir / 'manifest.json').write_text(json.dumps(manifest, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
