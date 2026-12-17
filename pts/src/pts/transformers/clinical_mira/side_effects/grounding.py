"""Check that an extracted side effect is backed by its quote and the quote by the page text."""

import itertools
import re
import unicodedata
from collections.abc import Iterable, Iterator

from pts.transformers.clinical_mira.side_effects.terms import ABBREVIATIONS, display_term, event_key

MAX_PAGE_QUOTE = 600  # longest passage of a page taken as a quote
MIN_WORD = 4  # event words shorter than this are ignored when matching word by word
DEFINITION = re.compile(r'([A-Za-z][A-Za-z -]{3,80}?)\s*\(([A-Z][A-Za-z0-9-]{1,7})\)')
QUOTES = str.maketrans({0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"'})
SOFT_HYPHENS = str.maketrans('', '', '\xad\ufffe\x02')  # soft hyphen, pdfium's mark for it, and its U+0002 in page text


def normalise(text: str) -> str:
    """Fold typography, drop soft hyphens, join words hyphenated over a line break, collapse space and lowercase."""
    text = unicodedata.normalize('NFKC', text).translate(SOFT_HYPHENS).translate(QUOTES)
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


def _stem(word: str) -> str:
    """The word without a final ``ed``, ``es``, ``e``, ``s`` or ``d``, keeping at least four letters."""
    for suffix in ('ed', 'es', 'e', 's', 'd'):
        if word.endswith(suffix) and len(word) - len(suffix) >= MIN_WORD:
            return word[: -len(suffix)]
    return word


def _stems_in_quote(term: str, quote_words: list[str]) -> bool:
    """Whether every long word of the term, stemmed, begins a word of the quote."""
    stems = [_stem(w) for w in re.findall(r'\w+', normalise(term)) if len(w) >= MIN_WORD]
    return bool(stems) and all(any(q.startswith(s) for q in quote_words) for s in stems)


def _abbreviations(text: str) -> list[tuple[list[str], str]]:
    """The ``full name (ABBR)`` pairs the text defines, normalised, for ABBRs of at least two capitals.

    The regex also takes the words before the name, so each pair holds the endings of the capture that start with the
    ABBR's initial and have two words or more, or are the whole capture; a capture with none is no definition.
    """
    pairs = []
    for full, abbreviation in DEFINITION.findall(text):
        if sum(c.isupper() for c in abbreviation) < 2:
            continue
        words, initial = normalise(full).split(), abbreviation[0].lower()
        names = [
            ' '.join(words[i:])
            for i, w in enumerate(words)
            if w.startswith(initial) and (i == 0 or len(words) - i >= 2)
        ]
        if names:
            pairs.append((names, abbreviation.lower()))
    return pairs


def _linked_by_abbreviation(norm_event: str, norm_quote: str, texts: list[str]) -> bool:
    """Whether a defined abbreviation links the event and the quote, one naming the full name, the other the ABBR."""
    event_words, quote_words = set(re.findall(r'\w+', norm_event)), set(re.findall(r'\w+', norm_quote))
    return any(
        (name in norm_event and abbreviation in quote_words) or (abbreviation in event_words and name in norm_quote)
        for text in texts
        for names, abbreviation in _abbreviations(text)
        for name in names
    )


def _named_by_known_abbreviation(event: str, quote: str) -> bool:
    """Whether an uppercase token of the original quote is a known abbreviation whose expansion is the event."""
    key = event_key(event)
    return any(
        event_key(ABBREVIATIONS[w]) == key
        for w in map(str.lower, re.findall(r'\b[A-Z]{2,6}\b', quote))
        if w in ABBREVIATIONS
    )


def ground(
    event: str,
    quote: str | None,
    page_text: str,
    *,
    alt_text: str = '',
    context_text: str = '',
    term_canonical: str | None = None,
) -> tuple[str | None, bool]:
    """Check that the quote is on the page and names the event.

    The quote may be on ``page_text``, on ``alt_text`` (the same page read in another order) or else on
    ``context_text`` (the previous page). The event is named when its words are in the quote, when every word of it
    or of ``term_canonical`` stemmed begins a quote word, when an abbreviation the page defines links the two, or
    when the quote has a known abbreviation of the event in capitals.

    Returns:
        The drop reason (None when grounded) and whether the quote was found on the context page only.
    """
    if not quote or not quote.strip():
        return 'no_quote', False
    norm_quote = normalise(quote)
    if _on_page(norm_quote, normalise(page_text)) or (alt_text and _on_page(norm_quote, normalise(alt_text))):
        context_only = False
    elif context_text and _on_page(norm_quote, normalise(context_text)):
        context_only = True
    else:
        return 'quote_not_on_page', False
    norm_event = normalise(display_term(event))
    words = [w for w in re.findall(r'\w+', norm_event) if len(w) >= MIN_WORD]
    if norm_event in norm_quote or (words and all(w in norm_quote for w in words)):
        return None, context_only
    quote_words = re.findall(r'\w+', norm_quote)
    if any(_stems_in_quote(term, quote_words) for term in (display_term(event), term_canonical) if term):
        return None, context_only
    if _linked_by_abbreviation(norm_event, norm_quote, [page_text, alt_text, context_text]):
        return None, context_only
    if _named_by_known_abbreviation(event, quote):
        return None, context_only
    return 'event_not_in_quote', context_only


SENTENCE_END = r'(?<=[.;])\s+'  # a sentence ends after a ``.`` or ``;`` followed by whitespace


def _segments(text: str) -> list[str]:
    """The parts of the text's lines inside one sentence each, keeping the punctuation."""
    return [part.strip() for part in re.split(rf'{SENTENCE_END}|\n', text) if part.strip()]


def _sentences(text: str) -> list[str]:
    """The sentences of the text, each within a run of lines that continue one another.

    A line continues into the next when it ends in a lowercase letter or ``,`` (joined by a space) or ``-`` (joined
    as is) and is at least half as long as the text's longest line. So table rows, which end in a cell, and headings
    and term cells, which are short, are never part of a sentence of other lines.
    """
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    width = max(map(len, lines), default=0)
    runs, run = [], ''
    for line in lines:
        run = f'{run}{line}' if run.endswith('-') or not run else f'{run} {line}'
        if not (re.search(r'[a-z,-]$', line) and 2 * len(line) >= width):
            runs.append(run)
            run = ''
    runs.append(run)
    return [part.strip() for r in runs for part in re.split(SENTENCE_END, r) if part.strip()]


def _squashed_run(squashed: str, candidate: str) -> bool:
    """Whether squashed text holds the squashed quote, without cutting a number out of a longer one ("10" in "110")."""
    before = r'(?<![0-9.])' if squashed[0].isdigit() else ''
    after = r'(?![0-9])' if squashed[-1].isdigit() else ''
    return re.search(before + re.escape(squashed) + after, candidate) is not None


def _holds(quote: str, candidate: str) -> bool:
    """Whether the candidate contains the quote as one contiguous run.

    A run of the normalised words, in order, or of the text with hyphens and whitespace dropped (PDF text that fuses
    words, Ibrance "in1.7% ofpatients").
    """
    norm_quote, norm_candidate = normalise(quote), normalise(candidate)
    squashed = _squash(norm_quote)
    if squashed and _squashed_run(squashed, _squash(norm_candidate)):
        return True
    quote_words = re.findall(r'\w+', norm_quote)
    words = re.findall(r'\w+', norm_candidate)
    size = len(quote_words)
    return bool(quote_words) and any(words[i : i + size] == quote_words for i in range(len(words) - size + 1))


def _candidates(text: str) -> list[str]:
    """Every segment of the text, then every pair of adjacent segments joined by a space, up to ``MAX_PAGE_QUOTE``.

    The segments are :py:func:`_segments`.
    """
    segments = [f for f in _segments(text) if len(f) <= MAX_PAGE_QUOTE]
    pairs = (f'{a} {b}' for a, b in itertools.pairwise(segments))
    return [*segments, *(p for p in pairs if len(p) <= MAX_PAGE_QUOTE)]


def _grounded_candidates(
    event: str,
    candidates: Iterable[str],
    page_text: str,
    alt_text: str,
    context_text: str,
    term_canonical: str | None,
) -> Iterator[tuple[str, bool]]:
    """Each candidate of at most ``MAX_PAGE_QUOTE`` characters that :py:func:`ground` accepts, and its context flag."""
    for candidate in candidates:
        if len(candidate) > MAX_PAGE_QUOTE:
            continue
        reason, context_only = ground(
            event, candidate, page_text, alt_text=alt_text, context_text=context_text, term_canonical=term_canonical
        )
        if reason is None:
            yield candidate, context_only


def _words_start(term: str, candidate_words: set[str]) -> bool:
    """Whether every word of the term, stemmed, starts a candidate word; a word under four letters must equal one."""
    words = re.findall(r'\w+', normalise(display_term(term)))
    return bool(words) and all(
        w in candidate_words if len(w) < MIN_WORD else any(c.startswith(_stem(w)) for c in candidate_words)
        for w in words
    )


def quote_from_page(
    event: str,
    parent: str,
    page_text: str,
    *,
    alt_text: str = '',
    context_text: str = '',
    term_canonical: str | None = None,
) -> tuple[str, bool] | None:
    """Find a short passage of the page that names a manifestation the model gave no quote for.

    Searches ``page_text``, then ``alt_text``, then ``context_text``, each only when the parent is named on that same
    text (every long word of it, stemmed, begins a word of the text). On each, the quote is the first segment, or else
    pair of adjacent segments, that :py:func:`ground` accepts as naming the event; one that also names the parent wins
    over one that names the event only. A passage is a candidate only when every word of the event (or of
    ``term_canonical``) starts one of its words, a word under four letters being one of them.

    Returns:
        The quote and whether it came from ``context_text``, or None when no passage names the event.
    """
    terms = [t for t in (event, term_canonical) if t]
    for text in (page_text, alt_text, context_text):
        if not text or not _stems_in_quote(parent, re.findall(r'\w+', normalise(text))):
            continue
        naming = (
            c for c in _candidates(text) if any(_words_start(t, set(re.findall(r'\w+', normalise(c)))) for t in terms)
        )
        accepted = []
        for candidate, context_only in _grounded_candidates(
            event, naming, page_text, alt_text, context_text, term_canonical
        ):
            if _stems_in_quote(parent, re.findall(r'\w+', normalise(candidate))):
                return candidate, context_only
            accepted.append((candidate, context_only))
        if accepted:
            return accepted[0]
    return None


def widen_quote(
    event: str,
    quote: str,
    page_text: str,
    *,
    alt_text: str = '',
    context_text: str = '',
    term_canonical: str | None = None,
) -> tuple[str, bool] | None:
    """Widen a quote that does not name its event to the table row or sentence around it that does.

    Searches ``page_text``, then ``alt_text``, then ``context_text``, each only when the quote is on it. On each, the
    candidates are its lines cut at sentence ends (a table row stays whole), then its sentences (see
    :py:func:`_sentences`), each only when it holds the quote (see :py:func:`_holds`). The first candidate of at most
    ``MAX_PAGE_QUOTE`` characters that :py:func:`ground` accepts wins; two table rows or two sentences are never
    joined. A line part that does not end a sentence gives way to its sentence, when that ends in ``.`` or ``;``.

    Returns:
        The widened passage and whether it came from ``context_text``, or None when no candidate names the event.
    """
    norm_quote = normalise(quote)
    for text in (page_text, alt_text, context_text):
        if not text or not _on_page(norm_quote, normalise(text)):
            continue
        sentences = _sentences(text)
        holding = (c for c in (*_segments(text), *sentences) if _holds(quote, c))
        found = next(_grounded_candidates(event, holding, page_text, alt_text, context_text, term_canonical), None)
        if found:
            return _bounded_sentence(found, sentences) or found
    return None


def _bounded_sentence(found: tuple[str, bool], sentences: list[str]) -> tuple[str, bool] | None:
    """The sentence ending in ``.`` or ``;`` around a found line part that does not end one, within the length cap."""
    passage, context_only = found
    if re.search(r'[.;]$', passage):
        return None
    sentence = next((s for s in sentences if _holds(passage, s)), None)
    if sentence and sentence != passage and re.search(r'[.;]$', sentence) and len(sentence) <= MAX_PAGE_QUOTE:
        return sentence, context_only
    return None
