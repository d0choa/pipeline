"""Check that an extracted side effect is backed by its quote and the quote by the page text."""

import re
import unicodedata

MIN_WORD = 4  # event words shorter than this are ignored when matching word by word
QUOTES = str.maketrans({0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"'})


def normalise(text: str) -> str:
    """Fold typography, join words hyphenated over a line break, collapse whitespace and lowercase."""
    text = unicodedata.normalize('NFKC', text).replace('­', '').translate(QUOTES)
    return ' '.join(re.sub(r'-\s*\n\s*', '', text).split()).lower()


def _squash(norm_text: str) -> str:
    """Drop hyphens and whitespace from normalised text, so line-break hyphenation compares equal."""
    return re.sub(r'[\s-]+', '', norm_text)


def _on_page(norm_quote: str, norm_page: str) -> bool:
    """Whether the quote is on the page, whole or word by word (stitched from table cells, words split in cells)."""
    squashed_page = _squash(norm_page)
    if _squash(norm_quote) in squashed_page:
        return True
    quote_words = set(re.findall(r'\w+', norm_quote))
    missing = quote_words - set(re.findall(r'\w+', norm_page))
    return bool(quote_words) and all(w in squashed_page for w in missing)


def ground(event: str, quote: str | None, page_text: str) -> str | None:
    """Return None when the quote is on the page and names the event, else the drop reason."""
    if not quote or not quote.strip():
        return 'no_quote'
    norm_quote = normalise(quote)
    if not _on_page(norm_quote, normalise(page_text)):
        return 'quote_not_on_page'
    norm_event = normalise(event)
    words = [w for w in re.findall(r'\w+', norm_event) if len(w) >= MIN_WORD]
    if norm_event in norm_quote or (words and all(w in norm_quote for w in words)):
        return None
    return 'event_not_in_quote'
