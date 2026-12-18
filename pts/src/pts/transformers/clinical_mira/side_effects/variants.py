"""Fold the variants of a term within one label: generic transaminase forms and severity or immune-mediated prefixes."""

import polars as pl

from pts.transformers.clinical_mira.side_effects.terms import event_key

GENERIC_LAB_FORMS = frozenset(event_key(t) for t in ('Aminotransferase increased', 'Transaminase elevations'))
"""Event keys of the generic transaminase forms ("Transaminases increased" shares the second)."""
SPECIFIC_LAB_FORMS = frozenset(event_key(t) for t in ('ALT increased', 'AST increased'))
"""Event keys of the specific transaminase tests."""
PREFIXES = ('immune-mediated', 'immune mediated', 'severe', 'serious')
"""Leading words a term loses to fold into the product's row of its remainder."""
GENERIC_GROUPINGS = frozenset(event_key(t) for t in ('Adverse reactions', 'Adverse events', 'Adverse drug reactions'))
"""Event keys of groupings that name no event: a qualified grouping never folds into one."""
_SCOPE_PREFIXES = ('severe', 'serious')
"""Prefixes that scope the folded contexts' rates."""


def _strip(term: str) -> list[tuple[str, str | None]]:
    """Each remainder of ``term`` losing one leading prefix at a time, with the first scope word stripped so far."""
    remainders: list[tuple[str, str | None]] = []
    text, scope = term.strip(), None
    while prefix := next((p for p in PREFIXES if text.casefold().startswith(f'{p} ')), None):
        text = text[len(prefix) :].strip()
        scope = scope or (prefix if prefix in _SCOPE_PREFIXES else None)
        remainders.append((text, scope))
    return remainders


def _product_folds(counts: dict[str, int], terms: dict[str, list[str]]) -> dict[str, tuple[str, str | None]]:
    """Per event key of one product and attribution that folds, its row key and the scope word its contexts take.

    ``counts`` holds the row keys and their number of contexts; ``terms`` the terms stating each key.
    """
    folds: dict[str, tuple[str, str | None]] = {}
    generic = sorted((k for k in counts if k in GENERIC_LAB_FORMS), key=lambda k: (-counts[k], k))
    specific = [k for k in counts if k in SPECIFIC_LAB_FORMS]
    if generic:
        target = specific[0] if len(specific) == 1 else generic[0]
        folds.update({key: (target, None) for key in generic if key != target})
    for key in sorted(set(counts) - set(generic)):
        for term in sorted(terms.get(key, [])):
            found = next(
                (
                    (event_key(r), s)
                    for r, s in _strip(term)
                    if event_key(r) in counts and event_key(r) not in GENERIC_GROUPINGS
                ),
                None,
            )
            if found is not None:
                folds[key] = found
                break
    resolved: dict[str, tuple[str, str | None]] = {}
    for key, (into, scope) in folds.items():
        seen = {key}
        while into in folds and into not in seen:
            seen.add(into)
            into, further = folds[into]
            scope = scope or further
        resolved[key] = (into, scope)
    return resolved


def variant_keys(contexts: pl.DataFrame) -> pl.DataFrame:
    """``contexts`` plus ``variantKey``: the row key its ``eventKey`` folds into within its product and attribution.

    The row keys of a product and attribution are the event keys of its contexts with that ``attribution``. The rules,
    in order:

    1. A generic transaminase form (:py:data:`GENERIC_LAB_FORMS`) takes the product's one specific test
       (:py:data:`SPECIFIC_LAB_FORMS`) when it has exactly one, else the product's commonest generic key.
    2. A term (``termCanonical``, else ``adverseEvent``) starting with one of :py:data:`PREFIXES` loses them one at a
       time and takes the first remainder whose event key is a row key. A ``severe`` or ``serious`` prefix stripped on
       the way becomes the ``severityScope`` of the key's contexts scoped ``all``; ``immune-mediated`` leaves it. A
       remainder that is a generic grouping (:py:data:`GENERIC_GROUPINGS`) is not taken: Keytruda's
       "immune-mediated adverse reactions" stays apart from "adverse reactions".
    3. Any other key is its own.

    A key folding into one that folds further follows it. No key folds across products or attributions (Jemperli's
    product "immune-mediated myocarditis" stays apart from its combination "Myocarditis"); a context without
    attribution keeps its key.
    """
    group = ['emaProductNumber', 'attribution']
    term = pl.coalesce('termCanonical', 'adverseEvent')
    rows = contexts.filter(pl.col('attribution').is_not_null() & pl.col('eventKey').is_not_null())
    counts = rows.group_by(*group, 'eventKey').agg(pl.len().alias('n'), term.unique().alias('terms'))
    folds: dict[tuple[str, str, str], tuple[str, str | None]] = {}
    by_group: dict[tuple[str, str], tuple[dict[str, int], dict[str, list[str]]]] = {}
    for product, attribution, key, n, terms in counts.iter_rows():
        group_counts, group_terms = by_group.setdefault((product, attribution), ({}, {}))
        group_counts[key] = n
        group_terms[key] = [t for t in terms if t is not None]
    for (product, attribution), (group_counts, group_terms) in by_group.items():
        for key, fold in _product_folds(group_counts, group_terms).items():
            folds[product, attribution, key] = fold
    if not folds:
        return contexts.with_columns(variantKey=pl.col('eventKey'))
    table = pl.DataFrame(
        [
            {'emaProductNumber': p, 'attribution': a, 'eventKey': k, 'variantKey': v, 'variantScope': s}
            for (p, a, k), (v, s) in folds.items()
        ],
        schema=dict.fromkeys(('emaProductNumber', 'attribution', 'eventKey', 'variantKey', 'variantScope'), pl.String),
    )
    scoped = pl.col('variantScope').is_not_null() & (pl.col('severityScope') == 'all')
    return (
        contexts
        .join(table, on=[*group, 'eventKey'], how='left', maintain_order='left')
        .with_columns(
            variantKey=pl.coalesce('variantKey', 'eventKey'),
            severityScope=pl.when(scoped).then('variantScope').otherwise('severityScope'),
        )
        .drop('variantScope')
    )
