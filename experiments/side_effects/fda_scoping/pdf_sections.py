"""Text of EMA SmPC sections 4.4, 4.6, 4.8 from a PDF.

Usage: python -I pdf_sections.py PDF OUT_TXT
"""

import pathlib
import re
import sys

import pypdfium2 as pdfium


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


pdf = pdfium.PdfDocument(sys.argv[1])
say('pages', len(pdf))
text = '\n'.join(f'<<page {i + 1}>>\n' + pdf[i].get_textpage().get_text_range() for i in range(len(pdf)))
pathlib.Path(sys.argv[2]).write_text(text)
heads = [
    (m.start(), m.group(0).strip())
    for m in re.finditer(r'\n\s*(4\.[1-9]\s+[A-Z][^\n]{3,80}|5\.1\s+Pharmacodynamic properties|ANNEX II)', text)
]
seen = set()
for i, (pos, h) in enumerate(heads):
    key = h[:3]
    if key in seen:
        continue
    seen.add(key)
    end = next((p for p, hh in heads[i + 1 :] if not hh.startswith(key)), len(text))
    body = text[pos:end]
    pages = sorted(set(re.findall(r'<<page (\d+)>>', body)))[:3]
    say(f'{h[:70]!r}: chars={len(body)} pct={body.count("%")} pages={pages}')
