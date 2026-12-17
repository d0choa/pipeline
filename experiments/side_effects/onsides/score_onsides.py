"""Events recall and precision against the OnSIDES-ANNOT EU annotations (evaluation only, D11).

An annotation is ``[mention, llt_name, llt_id, pt_name, pt_id, offset, length]``; either id pair may be missing. A
distinct annotated event is the normalised ``llt_name`` (the mention when absent). String match: our normalised event
equals any of its normalised names. Concept match: the ids our normalised event has in the vocabulary (LLT or PT)
meet the ids the annotation carries, looking each name up under its variants (``variants``), read from the raw
text (``forms`` maps our normalised events to their raw texts). A concept match includes a string match. There is
no LLT to PT table, so this is an approximation.

``clean_annotations`` drops the annotation noise of an unbounded string matcher (OnSIDES annotates "spect" inside
"suspected", "fatal" for "Fatal familial insomnia", and headings such as "adverse reaction" or "eye disorders").
"""

from __future__ import annotations

import csv
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

_PUNCTUATION = re.compile(r'[^\w\s]')


def normalise(text: object) -> str:
    """Lowercase, punctuation to space, whitespace collapsed (as the bake-off scorer does)."""
    return ' '.join(_PUNCTUATION.sub(' ', (text if isinstance(text, str) else '').lower()).split())


def load_vocabulary(path: Path) -> dict[str, set[int]]:
    """Normalised MedDRA name (LLT or PT) to its ids."""
    vocabulary: dict[str, set[int]] = defaultdict(set)
    with path.open(encoding='utf-8', newline='') as handle:
        for row in csv.DictReader(handle):
            vocabulary[normalise(row['meddra_name'])].add(int(row['meddra_id']))
    return dict(vocabulary)


def _singular(word: str, suffix: str) -> str:
    if len(word) > 3 and word.endswith(suffix) and not word.endswith(('ss', 'us', 'is')):
        return word[: -len(suffix)]
    return word


# A trailing parenthetical, or a trailing all-capitals abbreviation of 2-6 letters.
_TRAILING_ABBREVIATION = re.compile(r'\s*(?:\([^()]*\)|(?<=\s)[A-Z]{2,6})\s*$')

Forms = dict[str, set[str]]


def _singular_variants(base: str) -> set[str]:
    words = base.split()
    result = {base}
    for suffix in ('s', 'es'):
        result.add(' '.join(_singular(w, suffix) for w in words))
    if words:
        result.add(' '.join([*words[:-1], _singular(words[-1], 's')]))
    return result


def variants(text: object, vocabulary: dict[str, set[int]]) -> set[str]:
    """The names to look the raw ``text`` up under.

    As is, words singularised (final "s" or "es" of words over 3 letters), and, when that leaves a vocabulary name,
    without a trailing parenthetical ("... symptoms (DRESS)") or all-capitals abbreviation of 2-6 letters
    ("... symptoms DRESS", not in an all-capitals text). An ordinary last word is never dropped.
    """
    result = _singular_variants(normalise(text))
    head = _TRAILING_ABBREVIATION.sub('', text, count=1) if isinstance(text, str) else ''
    if head and head != text and (text.rstrip().endswith(')') or any(c.islower() for c in head)):
        result |= {name for name in _singular_variants(normalise(head)) if name in vocabulary}
    return {r for r in result if r}


def term_ids(text: object, vocabulary: dict[str, set[int]], forms: Forms | None = None) -> set[int]:
    """The vocabulary ids (LLT or PT) of ``text``, and of its raw ``forms``, under any of their variants."""
    texts = {text, *(forms or {}).get(text, ())} if isinstance(text, str) else {text}
    return set().union(*(vocabulary.get(v, set()) for t in texts for v in variants(t, vocabulary)))


# Generic terms and MedDRA system organ class (SOC) headings, with the short forms the annotations carry.
# Compared as sets of singularised words without "nos", "and", "incl" and "of", so word order and plurals do not matter.
_STOPWORDS = frozenset({'nos', 'and', 'incl', 'of'})
GENERIC_TERMS = (
    'adverse reaction',
    'adverse event',
    'adverse drug reaction',
    'side effect',
    # the 27 SOC names
    'blood and lymphatic system disorders',
    'cardiac disorders',
    'congenital, familial and genetic disorders',
    'ear and labyrinth disorders',
    'endocrine disorders',
    'eye disorders',
    'gastrointestinal disorders',
    'general disorders and administration site conditions',
    'hepatobiliary disorders',
    'immune system disorders',
    'infections and infestations',
    'injury, poisoning and procedural complications',
    'investigations',
    'metabolism and nutrition disorders',
    'musculoskeletal and connective tissue disorders',
    'neoplasms benign, malignant and unspecified (incl cysts and polyps)',
    'nervous system disorders',
    'pregnancy, puerperium and perinatal conditions',
    'product issues',
    'psychiatric disorders',
    'renal and urinary disorders',
    'reproductive system and breast disorders',
    'respiratory, thoracic and mediastinal disorders',
    'skin and subcutaneous tissue disorders',
    'social circumstances',
    'surgical and medical procedures',
    'vascular disorders',
    # short and reordered forms seen in the annotations
    'disorder cardiac',
    'disorder gastrointestinal',
    'infestation',
    'neoplasm',
    'procedural complication',
    'connective tissue disorder',
    'mediastinal disorder',
)


def _canonical(text: object) -> frozenset[str]:
    return frozenset(_singular(w, 's') for w in normalise(text).split() if w not in _STOPWORDS)


_GENERIC = frozenset(_canonical(t) for t in GENERIC_TERMS)
RULES = ('not_in_text', 'not_whole_word', 'part_of_longer_name', 'generic_or_heading')
SHIFTED = 'shifted_mention'
# After a mention: nothing, a plural or verb ending, or one letter (a footnote marker as in "lymphoedemag").
_WORD_END = re.compile(r'(?:es|ed|[^\W\d_])?(?![^\W\d_])')
_WORD_EDGES = re.compile(r'^\w(?:.*\w)?$', re.DOTALL)


def _letters(text: str) -> str:
    return re.sub(r'\W+', '', text.lower())


def _rule(annotation: list, section_text: str | None, label_text: str | None = None) -> str | None:
    """The first cleaning rule that drops ``annotation``, if any."""
    mention, llt_name, _llt_id, pt_name, *_ = annotation
    if label_text is not None and _letters(str(mention)) not in label_text:
        return 'not_in_text'
    offset, length = annotation[5], annotation[6]
    if section_text is not None:
        start, end = int(offset), int(offset) + int(length)
        if (start > 0 and section_text[start - 1].isalpha()) or not _WORD_END.match(section_text, end):
            return 'not_whole_word'
    name = ' '.join(w for w in (normalise(llt_name) or normalise(pt_name)).split() if w != 'nos')  # "x NOS" is x
    short = normalise(mention)
    if name and short != name and len(short) < len(name) and f' {short} ' in f' {name} ':
        return 'part_of_longer_name'
    if _canonical(llt_name if isinstance(llt_name, str) else mention) in _GENERIC or _canonical(mention) in _GENERIC:
        return 'generic_or_heading'
    return None


def _unshift(annotation: list, section_text: str | None) -> list:
    """``annotation`` with its mention read as its MedDRA name (LLT, else PT).

    With no name, the mention is widened to whole words in ``section_text`` ("verse reactions " to "adverse reactions").
    """
    mention, llt_name, _llt_id, pt_name, *_ = annotation
    name = next((n.strip() for n in (llt_name, pt_name) if isinstance(n, str) and n.strip()), None)
    if name is None and section_text is not None:
        start, end = int(annotation[5]), int(annotation[5]) + int(annotation[6])
        while start < end and not section_text[start].isalnum():
            start += 1
        while end > start and not section_text[end - 1].isalnum():
            end -= 1
        while start > 0 and section_text[start - 1].isalnum():
            start -= 1
        while end < len(section_text) and section_text[end].isalnum():
            end += 1
        name = section_text[start:end]
    return [name or mention, *annotation[1:]]


def clean_annotations(
    adverse_events: list[list], section_text: str | None = None, label_text: str | None = None
) -> tuple[list[list], Counter]:
    """The annotations that survive the cleaning rules, and how many each rule dropped.

    ``label_text`` is the label's 4.8 text from our own PDF: a mention that does not occur in it (spaces, case and
    punctuation aside, as line breaks and hyphens differ) is glued PDF text or a footnote letter
    ("disordersdiarrhoea") and is dropped. OnSIDES' own text keeps the glue, so it cannot tell.

    A mention that does not start and end on a word character ("oteinuria (") is a slice OnSIDES stored shifted: it is
    kept, read as its MedDRA name (``_unshift``), checked by the name rules only, and counted as ``shifted_mention``.
    """
    kept, counts = [], Counter()
    label_text = None if label_text is None else _letters(label_text)
    for annotation in adverse_events:
        mention = annotation[0] if isinstance(annotation[0], str) else ''
        if _WORD_EDGES.match(mention):
            rule = _rule(annotation, section_text, label_text)
        else:
            annotation = _unshift(annotation, section_text)
            rule = _rule(annotation, None)
            if rule is None:
                counts[SHIFTED] += 1
        if rule is None:
            kept.append(annotation)
        else:
            counts[rule] += 1
    return kept, counts


@dataclass(frozen=True)
class Event:
    key: str
    names: frozenset[str]
    ids: frozenset[int]


def _id(value: object) -> int | None:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    return int(value)  # type: ignore[call-overload]


def annotated_events(adverse_events: list[list], vocabulary: dict[str, set[int]] | None = None) -> list[Event]:
    """The distinct annotated events of one label, merging mentions that share a normalised name.

    With a ``vocabulary``, an event's ids also include those its names have there (under their variants).
    """
    merged: dict[str, tuple[set[str], set[int], set[str]]] = {}
    for mention, llt_name, llt_id, pt_name, pt_id, *_ in adverse_events:
        key = normalise(llt_name) or normalise(mention)
        if not key:
            continue
        names, ids, raw = merged.setdefault(key, (set(), set(), set()))
        names.update(n for n in (normalise(mention), key, normalise(pt_name)) if n)
        ids.update(i for i in (_id(llt_id), _id(pt_id)) if i is not None)
        raw.update(t for t in (mention, llt_name, pt_name) if isinstance(t, str))
    if vocabulary is not None:
        for _names, ids, raw in merged.values():
            for text in raw:
                ids |= term_ids(text, vocabulary)
    return [Event(k, frozenset(n), frozenset(i)) for k, (n, i, _) in merged.items()]


def matches(event: Event, ours: set[str], ours_ids: set[int], *, concept: bool) -> bool:
    """``ours`` are our normalised events and ``ours_ids`` the ids of their variants (``terms_ids``)."""
    return bool(event.names & ours) or (concept and bool(event.ids & ours_ids))


def terms_ids(terms: set[str], vocabulary: dict[str, set[int]], forms: Forms | None = None) -> set[int]:
    return set().union(*(term_ids(t, vocabulary, forms) for t in terms)) if terms else set()


def score_label(
    adverse_events: list[list], ours: set[str], vocabulary: dict[str, set[int]], forms: Forms | None = None
) -> dict[str, dict[str, int]] | None:
    """Counts per measure (``string``, ``concept``) for one label, or ``None`` when it has no annotated event.

    ``ours`` are our distinct normalised events, ``forms`` their raw texts. ``ours_matched`` counts our events that
    match any annotation.
    """
    events = annotated_events(adverse_events, vocabulary)
    if not events:
        return None
    names = set().union(*(e.names for e in events))
    ids = set().union(*(e.ids for e in events))
    ours_ids = terms_ids(ours, vocabulary, forms)
    result = {}
    for measure in ('string', 'concept'):
        concept = measure == 'concept'
        found = sum(matches(e, ours, ours_ids, concept=concept) for e in events)
        if concept:
            ours_hit = sum(o in names or bool(term_ids(o, vocabulary, forms) & ids) for o in ours)
        else:
            ours_hit = len(ours & names)
        result[measure] = {'annotated': len(events), 'found': found, 'ours': len(ours), 'ours_matched': ours_hit}
    return result


def missed_events(
    adverse_events: list[list], ours: set[str], vocabulary: dict[str, set[int]], forms: Forms | None = None
) -> list[Event]:
    """Annotated events with no concept match (which includes string matches) among ``ours``."""
    ours_ids = terms_ids(ours, vocabulary, forms)
    return [e for e in annotated_events(adverse_events, vocabulary) if not matches(e, ours, ours_ids, concept=True)]


def pool(per_label: dict[str, dict[str, dict[str, int]] | None]) -> dict[str, dict[str, float]]:
    """Pooled recall and precision per measure over the labels that have annotated events."""
    result = {}
    for measure in ('string', 'concept'):
        rows = [s[measure] for s in per_label.values() if s is not None]
        total = {k: sum(r[k] for r in rows) for k in ('annotated', 'found', 'ours', 'ours_matched')}
        annotated, found, ours, matched = total.values()
        result[measure] = {
            'labels': len(rows),
            'recall': found / annotated if annotated else 0.0,
            'precision': matched / ours if ours else 0.0,
        }
    return result
