"""Events recall and precision against the OnSIDES-ANNOT EU annotations (evaluation only, D11).

An annotation is ``[mention, llt_name, llt_id, pt_name, pt_id, offset, length]``; either id pair may be missing. A
distinct annotated event is the normalised ``llt_name`` (the mention when absent). String match: our normalised event
equals any of its normalised names. Concept match: the ids our normalised event has in the vocabulary (LLT or PT)
meet the ids the annotation carries. There is no LLT to PT table, so this is an approximation.
"""

from __future__ import annotations

import csv
import math
import re
from collections import defaultdict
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


@dataclass(frozen=True)
class Event:
    key: str
    names: frozenset[str]
    ids: frozenset[int]


def _id(value: object) -> int | None:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    return int(value)  # type: ignore[call-overload]


def annotated_events(adverse_events: list[list]) -> list[Event]:
    """The distinct annotated events of one label, merging mentions that share a normalised name."""
    merged: dict[str, tuple[set[str], set[int]]] = {}
    for mention, llt_name, llt_id, pt_name, pt_id, *_ in adverse_events:
        key = normalise(llt_name) or normalise(mention)
        if not key:
            continue
        names, ids = merged.setdefault(key, (set(), set()))
        names.update(n for n in (normalise(mention), key, normalise(pt_name)) if n)
        ids.update(i for i in (_id(llt_id), _id(pt_id)) if i is not None)
    return [Event(k, frozenset(n), frozenset(i)) for k, (n, i) in merged.items()]


def matches(event: Event, ours: set[str], vocabulary: dict[str, set[int]], *, concept: bool) -> bool:
    if bool(event.names & ours):  # a concept match relaxes the string match
        return True
    return concept and any(vocabulary.get(name, set()) & event.ids for name in ours)


def score_label(
    adverse_events: list[list], ours: set[str], vocabulary: dict[str, set[int]]
) -> dict[str, dict[str, int]] | None:
    """Counts per measure (``string``, ``concept``) for one label, or ``None`` when it has no annotated event.

    ``ours`` are our distinct normalised events. ``matched_ours`` counts our events that match any annotation.
    """
    events = annotated_events(adverse_events)
    if not events:
        return None
    result = {}
    for measure in ('string', 'concept'):
        concept = measure == 'concept'
        found = sum(matches(e, ours, vocabulary, concept=concept) for e in events)
        if concept:
            ids = set().union(*(e.ids for e in events))
            names = set().union(*(e.names for e in events))
            ours_hit = sum(o in names or bool(vocabulary.get(o, set()) & ids) for o in ours)
        else:
            names = set().union(*(e.names for e in events))
            ours_hit = len(ours & names)
        result[measure] = {'annotated': len(events), 'found': found, 'ours': len(ours), 'ours_matched': ours_hit}
    return result


def missed_events(adverse_events: list[list], ours: set[str], vocabulary: dict[str, set[int]]) -> list[Event]:
    """Annotated events with no concept match (which includes string matches) among ``ours``."""
    return [e for e in annotated_events(adverse_events) if not matches(e, ours, vocabulary, concept=True)]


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
