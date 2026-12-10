"""Check that an extracted side effect is backed by its quote and the quote by the page text."""

import re
import unicodedata

MIN_WORD = 4  # event words shorter than this are ignored when matching word by word
QUOTES = str.maketrans({0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"'})


def normalise(text: str) -> str:
    """Fold typography, join words hyphenated over a line break, collapse whitespace and lowercase."""
    text = unicodedata.normalize('NFKC', text).replace('­', '').translate(QUOTES)
    return ' '.join(re.sub(r'-\s*\n\s*', '', text).split()).lower()


def _squash(text: str) -> str:
    """Normalise and drop hyphens and whitespace, so line-break hyphenation compares equal."""
    return re.sub(r'[\s-]+', '', normalise(text))


def _words_on_page(norm_quote: str, page_text: str) -> bool:
    """Whether every word of the quote occurs on the page, as in a quote stitched from table cells."""
    quote_words = re.findall(r'\w+', norm_quote)
    return bool(quote_words) and set(quote_words) <= set(re.findall(r'\w+', normalise(page_text)))


def ground(event: str, quote: str | None, page_text: str) -> str | None:
    """Return None when the quote is on the page and names the event, else the drop reason."""
    if not quote or not quote.strip():
        return 'no_quote'
    norm_quote = normalise(quote)
    if _squash(quote) not in _squash(page_text) and not _words_on_page(norm_quote, page_text):
        return 'quote_not_on_page'
    norm_event = normalise(event)
    words = [w for w in re.findall(r'\w+', norm_event) if len(w) >= MIN_WORD]
    if norm_event in norm_quote or (words and all(w in norm_quote for w in words)):
        return None
    return 'event_not_in_quote'
