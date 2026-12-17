"""Extract PDF text and print sentences matching regexes.

Usage: python -I pdf_grep.py PDF REGEX [REGEX...]
"""

import re
import sys

import pypdfium2 as pdfium


def say(*args, **kwargs):
    """Print one result line."""
    print(*args, **kwargs)  # noqa: T201


pdf = pdfium.PdfDocument(sys.argv[1])
text = ' '.join(' '.join(pdf[i].get_textpage().get_text_range().split()) for i in range(len(pdf)))
say('pages', len(pdf), '| title:', text[:300])
sents = re.split(r'(?<=[.;])\s+', text)
for rx in sys.argv[2:]:
    hits = [s for s in sents if re.search(rx, s, re.IGNORECASE)]
    say(f'\n## {rx}: {len(hits)}')
    for s in hits[:6]:
        say(' -', s[:420])
