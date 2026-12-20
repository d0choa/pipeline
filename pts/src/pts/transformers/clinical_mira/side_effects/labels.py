"""Label each context with whose side effect it states and what its rate is scoped to, before the summary votes."""

import re

import polars as pl

from pts.transformers.clinical_mira.side_effects.regimens import (
    ALONE,
    COMPARATOR,
    DEFAULT_TEXTS,
    LEVEL_TEXTS,
    brand_names,
    canonical_partner,
    canonical_partners,
    component_alone,
    listed_regimens,
    names_a_component,
    pooled_partners,
    product_brands,
    regimen_candidate,
    type_regimen,
)
from pts.transformers.clinical_mira.side_effects.scopes import LEVELS
from pts.transformers.clinical_mira.side_effects.structure import (
    CLINICAL,
    FOOTNOTE_REACH,
    POSTMARKETING,
    footnote_says,
    plain_text,
    table_key_expr,
)
from pts.transformers.clinical_mira.side_effects.terms import (
    abbreviates,
    event_key,
    label_key,
    population_key,
    severity_scope,
    study_of,
    treatment_key,
)
from pts.transformers.clinical_mira.side_effects.variants import variant_keys

ATTRIBUTIONS = ('product', 'component', 'combination', 'other_product', 'class')
"""Attribution values, in the order that breaks ties between pages."""
NOT_SIDE_EFFECTS = ('negated', 'hypothetical', 'placebo_only', 'animal')
"""Assertions that state no side effect: their contexts have no attribution and stay out of the summary."""
_INN_SPLIT = re.compile(r';| / ')
_COMPOUND = re.compile(r'\s+(?:and|or|including)\s+|\s*/\s*', re.IGNORECASE)
_FAMILY = {'product': 'observed', 'combination': 'observed'}
"""Attributions the label states as observed share one side of the page vote: two regimens' columns do not compete."""
_FAMILY_ORDER = (
    'observed',
    'component',
    'other_product',
    'class',
)  # ATTRIBUTIONS' tie order, combination beside product

NO_REGIMENS = pl.DataFrame(
    schema={'emaProductNumber': pl.String, 'hasDrugAloneData': pl.Boolean, 'studiedWithPartners': pl.List(pl.String)}
)
"""No main-regimen reads: every product reads as unread."""
NO_TYPES = pl.DataFrame(
    schema={
        'emaProductNumber': pl.String,
        'text': pl.String,
        'regimenType': pl.String,
        'regimenPartners': pl.List(pl.String),
    }
)
"""No typing pass: a text the rules leave undecided states no regimen."""

LEVEL_COLUMNS = dict(zip(LEVELS, (*LEVEL_TEXTS, *DEFAULT_TEXTS), strict=True))
"""The column holding each level's text, nearest first."""
STRUCTURAL_LEVELS = ('footnote', 'column', 'caption', 'heading', 'section')
"""The levels of the label's structure, whose text a row may repeat."""
_SOURCE_COLUMNS = ('captionSource', 'headingSource', 'sectionSource')
_ROW_FOOTNOTES = pl.List(pl.Struct({'marker': pl.String, 'text': pl.String, 'page': pl.Int64}))
_PRECEDENCE = pl.Struct({
    'regimenType': pl.String,
    'regimenPartners': pl.List(pl.String),
    'scopedTreatment': pl.String,
    'treatmentFrom': pl.String,
    'source': pl.String,
    'sourceFrom': pl.String,
    'footnoteSays': pl.String,
    'componentAlone': pl.Boolean,
    'regimenAmbiguous': pl.Boolean,
    'productOnly': pl.Boolean,
})
_COLUMN_TYPES = ('alone', 'combination', 'sequence', 'pooled')
"""Regimen types a table context states as a column of its own."""
_NOT_REGIMEN_FOOTNOTES = ('not_components', 'postmarketing')
"""What a footnote says that states the product or the source, not a regimen: the treatment walk skips it."""
_SHADOWING_LEVELS = ('row', 'column')
"""Where a shadowing context's treatment comes from: its own cell (D51), not a scope over many."""
_SCOPE_LEVELS = ('caption', 'heading', 'section')
"""Levels whose statement describes a table or a passage: typed ``comparator``, it must name one first."""
_ROW_STRUCTURE = ('footnote', 'column', 'caption')
"""The table levels nearer than a heading: a row naming only the product yields to one stating a combination."""
_NAMED_LEVELS = ('row', 'caption', 'heading', 'section')
"""Levels whose text naming only the product states no regimen, but takes the main regimen when nothing else does."""
_FOOTNOTE_REGIMEN = re.compile(
    r'\b(?:monotherap\w*|alone|single[- ]agents?|in combination|combined with|co-?administ\w*|added to)\b',
    re.IGNORECASE,
)
"""Regimen words that make a footnote state a regimen."""
_INDICATION_READS = {'indicationCombinationOnly': pl.Boolean, 'indicationPartners': pl.List(pl.String)}
"""The 4.1 read columns the main regimen uses; null when the reads lack them."""


def active_substances(inn: str | None) -> list[str]:
    """The product's active substances: ``inn`` split on ``;`` and `` / ``, stripped and lower-cased."""
    return [s.strip().lower() for s in _INN_SPLIT.split(inn or '') if s.strip()]


def filled_canonical() -> pl.Expr:
    """``termCanonical``, or when null the most common one among the product's contexts stating the same event."""
    stated = pl.col('adverseEvent').map_elements(event_key, return_dtype=pl.String, skip_nulls=True)
    return pl.col('termCanonical').fill_null(
        pl.col('termCanonical').drop_nulls().mode().sort().first().over('emaProductNumber', stated)
    )


def canonical_event_key(canonical: pl.Expr | None = None) -> pl.Expr:
    """The merge key of the canonical term, or of the stated one when there is none.

    ``canonical`` defaults to ``termCanonical``; pass :py:func:`filled_canonical`, or fill ``termCanonical`` with it
    first, so a context without one keys with the others.
    """
    term = pl.col('termCanonical') if canonical is None else canonical
    return pl.coalesce(term, 'adverseEvent').map_elements(event_key, return_dtype=pl.String, skip_nulls=True)


_COMPARATOR_START = r'^\s*(comparator\b|placebo\b|vehicle\b|soct?\b|standard of care|best supportive care)'


def comparator() -> pl.Expr:
    """True when the context's treatment is a comparator arm."""
    return (
        pl
        .col('treatmentDescription')
        .str.strip_chars()
        .str.to_lowercase()
        .str.contains(_COMPARATOR_START)
        .fill_null(False)
    )


_REGIMEN_WORD = re.compile(
    r'\b(alone|monotherapy|single[- ]agents?|without|combin\w*|plus|added to|add-on|together with|co-?administ\w*'
    r'|including|regimens?|conditioning|backbone|background|followed by)\b'
)


_SALT = re.compile(
    r'^(\S+)\s+\(?(?:(?:di|mono|hemi|tri)?hydrate|anhydrous|(?:di|hydro)?(?:bromide|chloride)|sodium|potassium|calcium'
    r'|magnesium|mesilate|mesylate|maleate|fumarate|tartrate|citrate|sulfate|sulphate|phosphate|acetate|succinate'
    r'|besilate|tosilate|furoate|(?:di)?propionate)\)?$'
)
"""A substance written with its counter-ion or hydrate: glycopyrronium bromide, methylphenidate hydrochloride."""


def product_names(own: list[str], brands: list[str]) -> set[str]:
    """The names a text gives the product: its brands, its substances, and a salt's first word.

    Only a salt goes by its first word (Trixeo "glycopyrronium" is glycopyrronium bromide): the first word of another
    substance is generic, Kyinsu "insulin" of insulin icodec.
    """
    salts = {found.group(1) for s in own if (found := _SALT.match(s.lower().strip()))}
    return {*brands, *(s.lower() for s in own), *salts}


def names_only_the_product(text: str, decided: tuple[str, list[str]], own: list[str], brands: list[str]) -> bool:
    """True when ``text`` names the product and no regimen: a statement about the product, not about its regimen.

    The product is named by :py:func:`product_names`, or "the combination" on a fixed combination; a regimen
    word (``alone``, ``monotherapy``, ``single agent``, ``without``, ``in combination``, ``including``…) or a typed
    partner other than the product's own names states a regimen, and so does a text naming one substance of a fixed
    combination (see :py:func:`.regimens.names_a_component`). Myocet liposomal "The following adverse reactions
    have been reported with Myocet liposomal during clinical studies and post marketing experience"; Trixeo "the
    combination".
    """
    kind, partners = decided
    if kind not in {'alone', 'combination'} or names_a_component(text, own, brands):
        return False
    lower = text.lower()
    fixed = len(own) > 1 and 'the combination' in lower
    names = product_names(own, brands)
    named = fixed or any(re.search(rf'(?<![\w-]){re.escape(n)}(?![\w-])', lower) for n in names if n)
    rest = lower.replace('the combination', ' ') if fixed else lower
    return (
        named and _REGIMEN_WORD.search(rest) is None and set(partners) <= names | {canonical_partner(n) for n in names}
    )


def names_a_comparator(text: str) -> bool:
    """True when the text starts with a comparator word (``placebo``, ``comparator``, ``control``, ``vehicle``…)."""
    lower = text.strip().lower()
    return re.search(_COMPARATOR_START, lower) is not None or COMPARATOR.search(lower) is not None


def subset() -> pl.Expr:
    """True when the context's rate counts a subset of patients: those with another event.

    A manifestation quoted as a rate ``among patients with`` another reaction is a subset too, whatever its population.
    A severity beyond all grades is not a subset; ``severityScope`` holds it.
    """
    population = pl.col('patientPopulation').str.strip_chars().str.to_lowercase()
    quote = pl.col('evidenceQuote').str.to_lowercase()
    pattern = r'\b(who|that) (experienced|developed|had)\b|\bamong\b|\bwith (a|an) [\w -]*\b(reaction|event)s?\b'
    ordinary = r'\bhad (undergone|received|been|normal)\b'  # no look-around in the regex engine
    among = (pl.col('eventRole') == 'manifestation') & quote.str.contains(
        r'\bamong (patients|those|subjects) (with|who)\b'
    )
    return (population.str.contains(pattern) & ~population.str.contains(ordinary)).fill_null(False) | among.fill_null(
        False
    )


def _substances(products: pl.DataFrame) -> dict[str, list[str]]:
    return {number: active_substances(inn) for number, inn in products.select('emaProductNumber', 'inn').iter_rows()}


def _names_the_product(substances: dict[str, list[str]], brands: dict[str, list[str]]) -> pl.Expr:
    """True when the context's ``treatmentDescription`` names the product (see :py:func:`product_names`)."""

    def names(row: dict) -> bool:
        text = (row['treatmentDescription'] or '').lower()
        product = row['emaProductNumber']
        found = product_names(
            substances.get(product, []), [n.lower() for b in brands.get(product, []) for n in brand_names(b)]
        )
        return bool(text) and any(re.search(rf'(?<![\w-]){re.escape(n)}(?![\w-])', text) for n in found if n)

    return pl.struct('emaProductNumber', 'treatmentDescription').map_elements(
        names, return_dtype=pl.Boolean, skip_nulls=False
    )


def _placebo_only_guard(substances: dict[str, list[str]], brands: dict[str, list[str]]) -> pl.Expr:
    """``assertion``, with ``placebo_only`` read as ``observed`` when the treatment names the product.

    ``placebo_only`` is an event seen in the placebo or comparator arm and not in the medicine's: a context whose
    treatment names the product (see :py:func:`product_names`) and is no comparator arm is the medicine's own,
    "similar to placebo" or not (Rybelsus "0.4% for semaglutide and 0.4% for placebo", Mepact "MEPACT plus
    chemotherapy").
    """

    def guarded(row: dict) -> str | None:
        assertion, text = row['assertion'], row['treatmentDescription']
        if assertion != 'placebo_only' or not text or names_a_comparator(text):
            return assertion
        lower = text.lower()
        product = row['emaProductNumber']
        names = product_names(
            substances.get(product, []), [n.lower() for b in brands.get(product, []) for n in brand_names(b)]
        )
        named = any(re.search(rf'(?<![\w-]){re.escape(n)}(?![\w-])', lower) for n in names if n)
        return 'observed' if named else assertion

    return (
        pl
        .struct('emaProductNumber', 'assertion', 'treatmentDescription')
        .map_elements(guarded, return_dtype=pl.String, skip_nulls=False)
        .alias('assertion')
    )


def _with_levels(contexts: pl.DataFrame, defaults: pl.DataFrame | None) -> pl.DataFrame:
    """``contexts`` with every level column, null where missing, and the label ``defaults`` joined by product."""
    texts = [*LEVEL_TEXTS[1:], *_SOURCE_COLUMNS, 'termAsWritten', 'tableNumber']
    if defaults is not None:
        contexts = contexts.drop(DEFAULT_TEXTS, strict=False).join(
            defaults.select('emaProductNumber', *DEFAULT_TEXTS),
            on='emaProductNumber',
            how='left',
            maintain_order='left',
        )
    missing = [pl.lit(None, dtype=pl.String).alias(c) for c in (*texts, *DEFAULT_TEXTS) if c not in contexts.columns]
    if 'rowFootnotes' not in contexts.columns:
        missing.append(pl.lit([], dtype=_ROW_FOOTNOTES).alias('rowFootnotes'))
    return contexts.with_columns(missing)


def _text_source(text: str | None) -> str | None:
    """The source a text names, by :py:data:`.structure.POSTMARKETING` and :py:data:`.structure.CLINICAL`.

    None when it names none, or both.
    """
    if not text:
        return None
    plain = plain_text(text)
    postmarketing, clinical = POSTMARKETING.search(plain), CLINICAL.search(plain)
    if postmarketing and clinical:
        return None
    return 'postmarketing' if postmarketing else 'clinical_trial' if clinical else None


def _repeats(text: str, level_text: str | None, substances: list[str]) -> bool:
    """True when the row's text repeats what the level states.

    Every word of the row's text, by :py:func:`.terms.treatment_key` or :py:func:`.terms.label_key`, is in the
    level's text.
    """
    if not level_text:
        return False
    for key in (lambda t: treatment_key(t, substances), label_key):
        words = set(key(text).split())
        if words and words <= set(key(level_text).split()):
            return True
    return False


def _in_quote(text: str | None, quote: str | None) -> bool:
    """True when the row's treatment text is in its quote: the row states it, not a copy of a level's."""
    if not text or not quote:
        return False
    return ' '.join(text.lower().split()) in ' '.join(quote.lower().split())


def _named_in(text: str, substance: str) -> bool:
    """True when the text names, or abbreviates in capitals, the substance."""
    words = re.findall(r'[^\W_]+', text)
    lower = [w.lower() for w in words]
    name = substance.lower().split()
    return any(lower[i : i + len(name)] == name for i in range(len(lower))) or any(
        w.isupper() and abbreviates(w, substance) for w in words
    )


def _names_every_substance(text: str, substances: list[str]) -> bool:
    """True when the text names, or abbreviates, every one of the product's substances."""
    return all(_named_in(text, s) for s in substances)


def _same(decided: tuple[str, list[str]] | None, kind: str, partners: list[str]) -> bool:
    """True when ``decided`` is the regimen ``kind`` with the same ``partners``."""
    return decided is not None and decided[0] == kind and sorted(decided[1] or []) == sorted(partners or [])


def _source(row: dict, footnote_postmarketing: bool) -> tuple[str, str | None]:
    """``source`` and ``sourceFrom``: the row's stated source, else the nearest level stating one.

    The levels are ``footnote`` (a row footnote saying post-marketing), ``column`` (the header read by the source
    patterns), ``caption``, ``heading`` and ``section``. A row stating the source a level states is from that level.
    A row's marker footnote, then its column header, outranks the row's own reading: a post-marketing marker on a row
    of a clinical-trial table is post-marketing.
    """
    levels = {
        'footnote': 'postmarketing' if footnote_postmarketing else None,
        'column': _text_source(row['columnText']),
        'caption': row['captionSource'],
        'heading': row['headingSource'],
        'section': row['sectionSource'],
    }
    for level in ('footnote', 'column'):
        if (source := levels[level]) is not None:
            return source, level
    stated = row['source']
    if stated not in (None, 'unspecified'):
        return stated, next((level for level, source in levels.items() if source == stated), 'row')
    return next(((source, level) for level, source in levels.items() if source), ('unspecified', None))


def _precedence(
    substances: dict[str, list[str]],
    typed: pl.DataFrame,
    brands: dict[str, list[str]],
    reads: dict[str, tuple[bool | None, list[str]]] | None = None,
) -> pl.Expr:
    """The regimen and source each context takes by :py:data:`.scopes.LEVELS`, and what its footnotes say.

    A level's text states a regimen when it passes :py:func:`.regimens.regimen_candidate` and types, by the rules
    or else by the typing pass ``typed``, to anything but ``unstated``; a text naming one substance of a fixed
    combination and nothing more is that substance ``alone`` (Akynzeo's "Palonosetron:" sub-heading). The nearest
    such level wins: ``regimenType``, ``regimenPartners``, ``scopedTreatment`` (its text) and ``treatmentFrom`` (the
    level). When none does, the
    context is ``unstated``, ``scopedTreatment`` its own ``treatmentDescription`` and ``treatmentFrom`` null. A
    footnote saying ``not_components`` or ``postmarketing`` states the product or the source, not a regimen, and is
    skipped. A row footnote saying ``combination_only`` replaces a row, column or scope read as the drug alone: its
    text, typing and the ``footnote`` level (Kalydeco Influenza† "ivacaftor monotherapy" is "ivacaftor in
    combination with ivacaftor/tezacaftor/elexacaftor"). A row whose text repeats a structural level's (see
    :py:func:`_repeats`) that types to the same regimen and partners is from the nearest such level: v8 copies a
    caption's treatment into the row.

    A table whose caption lists several regimens (see :py:func:`.regimens.listed_regimens`, Kaftrio Table 4 "IVA/TEZ/
    ELX in combination with IVA, TEZ/IVA in combination with IVA, and IVA monotherapy") says which row is which by its
    marks, unless its column names a substance (Opdivo Table 21's regimen columns), whether the caption wins as a level
    (the typing pass typed the listing) or a farther level does. A marked row whose text repeats its footnote is from
    the ``footnote``; a row with no footnote or column stating its regimen, and no treatment of its own in its quote, is
    from one of the regimens the marks leave: ``regimenAmbiguous``, ``pooled`` from the ``caption``, and
    ``componentAlone`` when each listed regimen not naming every substance names some of them. ``source`` and
    ``sourceFrom`` are :py:func:`_source`'s. ``footnoteSays`` is the first of the row footnotes'
    :py:func:`.structure.footnote_says`; ``componentAlone`` is true when it is ``component_alone`` or
    :py:func:`.regimens.component_alone` accepts the winning text, or it types ``alone`` and names one substance
    of a fixed combination (:py:func:`.regimens.names_a_component`), whatever its level: Akynzeo's "Palonosetron:"
    sub-heading, "intravenous palonosetron".

    The product's medicine name (``brands``) is one of its own names. A row, caption, heading or section text naming
    only the product (see :py:func:`names_only_the_product`), or every one of its substances (Kyinsu "insulin
    icodec/semaglutide"), states no regimen of its own (I2): it takes the label's main regimen (``reads``) at its own
    level (``productOnly``; a row's only when no footnote, column or caption states a combination: Revlimid Table 2 rows
    "lenalidomide" are the caption's combination), the drug ``alone`` on a label with drug-alone data (Tecartus "Adverse
    drug reactions identified with Tecartus", Kalydeco "who received ivacaftor", Revlimid Table 1 "lenalidomide
    maintenance therapy"), else the main regimen's combination (Myocet "with cyclophosphamide"). When the read returned
    nothing it states nothing, and a farther level decides; so does a row repeating such a text of a farther level
    (Myocet liposomal, whose rows copy the heading). A caption, heading or section typed ``comparator`` that does not
    start with a comparator word (see :py:func:`names_a_comparator`) states no regimen: Ongentys "… in
    placebo-controlled Phase 3 studies".

    A footnote states a regimen only when it says ``combination_only`` or ``component_alone``, names a partner or one
    of a fixed combination's substances, or has a regimen word: a band split by prior treatment (Kyinsu footnote 9), a
    grouped term (Kyinsu footnote 2) or a post-marketing note (Onbrez footnote 1) leaves the treatment to the caption.
    A ``pooled`` text naming partners and not the drug alone is a ``combination`` (Revlimid "lenalidomide and
    dexamethasone (pooled MM-009 and MM-010)"). A row repeating a farther level is from that level, and a nearer level
    stating a regimen outranks it: Ibrance's Table 4 rows copying the 4.8 opening take Table 4's caption. On a fixed
    combination, a context left unstated, named only by the product, or stated only by the section or a label default,
    whose sentence (``_sentence``) names one substance and not the product is that substance ``alone`` from the
    ``row`` (Kivexa "in patients with abacavir hypersensitivity").
    """
    reads = reads or {}
    passed = {
        (row['emaProductNumber'], row['text']): (row['regimenType'], row['regimenPartners'] or [])
        for row in typed.iter_rows(named=True)
        if row['regimenType'] is not None
    }

    def typed_as(product: str, text: str | None, own: list[str]) -> tuple[str, list[str]] | None:
        if text is None:
            return None
        decided = None
        if regimen_candidate(text):
            decided = type_regimen(text, own, brands.get(product, [])) or passed.get((product, text))
        if decided in (None, ('unstated', [])) and names_a_component(text, own, brands.get(product, [])):
            return 'alone', []
        if decided is not None and decided[0] == 'pooled' and not ALONE.search(text.lower()):
            partners = decided[1] or pooled_partners(text, own)
            return ('combination', partners) if partners else decided
        return decided

    def product_only(product: str, text: str | None, own: list[str]) -> bool:
        decided = typed_as(product, text, own)
        own_names = [n for b in brands.get(product, []) for n in brand_names(b)]
        if text is None:
            return False
        if decided in (None, ('unstated', [])):
            decided = ('alone', [])
        return names_only_the_product(text, decided, own, own_names)

    def regimen(product: str, text: str | None, own: list[str], level: str) -> tuple[str, list[str]] | None:
        decided = typed_as(product, text, own)
        if decided is not None and decided[0] == 'comparator' and level in _SCOPE_LEVELS:
            return decided if text is not None and names_a_comparator(text) else None
        if level in _NAMED_LEVELS and product_only(product, text, own):
            return None
        if decided is not None and decided[0] == 'combination' and product_only(product, text, own):
            return None  # every substance named: the product, not a combination of its own components
        if level == 'footnote' and not states_a_regimen(product, text, own, decided):
            return None
        return None if decided is None or decided[0] == 'unstated' else decided

    def states_a_regimen(product: str, text: str | None, own: list[str], decided: tuple | None) -> bool:
        """True for a footnote with a regimen word, a partner or a substance of a fixed combination."""
        if text is None or decided is None:
            return False
        brand = brands.get(product, [])
        says = footnote_says(text, own, passed.get((product, text)), brand)
        return (
            says in {'combination_only', 'component_alone'}
            or bool(decided[1])
            or _FOOTNOTE_REGIMEN.search(text) is not None
            or names_a_component(text, own, brand)
        )

    def main_regimen(product: str) -> tuple[str, list[str]] | None:
        alone, partners = reads.get(product, (None, []))
        if alone is None:
            return None
        return ('alone', []) if alone else ('combination', sorted(partners or []))

    def walk(row: dict) -> dict:
        product = row['emaProductNumber']
        own = substances.get(product, [])
        texts = {level: row[column] for level, column in LEVEL_COLUMNS.items()}
        brand = brands.get(product, [])
        note = texts['footnote']
        if note and footnote_says(note, own, passed.get((product, note)), brand) in _NOT_REGIMEN_FOOTNOTES:
            texts['footnote'] = None
        if texts['row'] and any(
            _repeats(texts['row'], texts[s], own) and product_only(product, texts[s], own) for s in _SCOPE_LEVELS
        ):
            texts['row'] = None
        main = main_regimen(product)
        found, from_name = None, False
        for level in LEVELS:
            if level in _NAMED_LEVELS and texts[level] and product_only(product, texts[level], own):
                # a row naming only the product yields to a footnote, column or caption stating a combination
                stated = next(
                    (
                        (s, d)
                        for s in _ROW_STRUCTURE
                        if level == 'row'
                        and (d := regimen(product, texts[s], own, s)) is not None
                        and d[0] == 'combination'
                    ),
                    None,
                )
                if stated is not None:
                    found = stated
                    break
                if main is not None:  # the product's name: the main regimen, at the name's level
                    found, from_name = (level, main), True
                    break
                continue
            if (decided := regimen(product, texts[level], own, level)) is not None:
                found = (level, decided)
                break
        if found is None:
            kind, partners, level, text = 'unstated', [], None, row['treatmentDescription']
        else:
            (level, (kind, partners)), text = found, texts[found[0]]
            if level == 'row' and not from_name:
                level = next(
                    (
                        s
                        for s in STRUCTURAL_LEVELS
                        if _repeats(text, texts[s], own) and _same(regimen(product, texts[s], own, s), kind, partners)
                    ),
                    'row',
                )
                nearer = STRUCTURAL_LEVELS[: STRUCTURAL_LEVELS.index(level)] if level != 'row' else ()
                if stated := next(
                    ((s, d) for s in nearer if (d := regimen(product, texts[s], own, s)) is not None), None
                ):
                    (level, (kind, partners)), text = stated, texts[stated[0]]
        setting = row['_sentence']
        if (
            setting
            and (found is None or from_name or level in ('section', 'main_regimen', 'indication'))
            and names_a_component(setting, own, brand)
            and not (level == 'row' and _in_quote(text, setting) and not names_a_component(text or '', own, brand))
        ):
            words = re.findall(r'[^\W_]+', setting)
            named_substances = [s for s in own if _named_in(' '.join(words), s)]
            kind, partners, level, text = 'alone', [], 'row', ' and '.join(named_substances)
            from_name, found = False, ('row', ('alone', []))
        notes = row['rowFootnotes'] or []
        says = [footnote_says(note['text'], own, passed.get((product, note['text'])), brand) for note in notes]
        first = next((said for said in says if said), None)
        combined = next((n['text'] for n, said in zip(notes, says, strict=True) if said == 'combination_only'), None)
        if combined is not None and level != 'footnote' and kind == 'alone':
            typed_note = typed_as(product, combined, own)
            if typed_note is not None and typed_note[0] == 'combination':
                (kind, partners), level, text = typed_note, 'footnote', combined
        ambiguous = component = False
        column = texts['column'] or ''
        names_column = any(_named_in(column, s) for s in own)
        listing = (
            listed_regimens(texts['caption'], own) if level not in {'footnote', 'column'} and not names_column else []
        )
        if listing:
            note = texts['footnote']
            if level == 'row' and note and _repeats(text, note, own):
                level, text = 'footnote', note
            elif level != 'row' or not _in_quote(text, row['evidenceQuote']):
                others = [piece for piece in listing if not _names_every_substance(piece, own)]
                kind, partners, level, text, ambiguous = 'pooled', [], 'caption', texts['caption'], True
                component = bool(others) and all(names_a_component(piece, own, brand) for piece in others)
        source, source_from = _source(row, 'postmarketing' in says)
        return {
            'regimenType': kind,
            'regimenPartners': sorted(partners or []),
            'scopedTreatment': text,
            'treatmentFrom': level,
            'source': source,
            'sourceFrom': source_from,
            'footnoteSays': first,
            'regimenAmbiguous': ambiguous,
            'componentAlone': (ambiguous and component)
            or first == 'component_alone'
            or (
                found is not None
                and (component_alone(text, own) or (kind == 'alone' and names_a_component(text, own, brand)))
            ),
            'productOnly': from_name,
        }

    columns = [
        'emaProductNumber',
        'source',
        'rowFootnotes',
        'evidenceQuote',
        '_sentence',
        *LEVEL_COLUMNS.values(),
        *_SOURCE_COLUMNS,
    ]
    return pl.struct(columns).map_elements(walk, return_dtype=_PRECEDENCE, skip_nulls=False).alias('precedence')


def _with_sentences(contexts: pl.DataFrame) -> pl.DataFrame:
    """``contexts`` with ``_sentence``: the longest quote of the same event on the page holding the context's quote.

    Runs quote one sentence at different lengths: Kivexa's "Very rarely cases of erythema multiforme … have been
    reported" stops short of "where abacavir hypersensitivity could not be ruled out".
    """
    where = ('emaProductNumber', 'smpcId', 'page', 'adverseEvent')
    quotes: dict[tuple, list[str]] = {}
    for *place, quote in contexts.select(*where, 'evidenceQuote').iter_rows():
        if quote:
            quotes.setdefault((*place[:3], event_key(place[3])), []).append(quote)

    def sentence(row: dict) -> str | None:
        quote = row['evidenceQuote']
        if not quote:
            return quote
        plain = ' '.join(quote.lower().split())
        found = quotes.get((row['emaProductNumber'], row['smpcId'], row['page'], event_key(row['adverseEvent'])), [])
        return max((q for q in found if plain in ' '.join(q.lower().split())), key=len, default=quote)

    return contexts.with_columns(
        pl
        .struct(*where, 'evidenceQuote')
        .map_elements(sentence, return_dtype=pl.String, skip_nulls=False)
        .alias('_sentence')
    )


def _canonical_partners(substances: dict[str, list[str]]) -> pl.Expr:
    """``regimenPartners`` matched against the product's substances and ``studiedWithPartners``.

    See :py:func:`canonical_partners`.
    """

    def canonical(row: dict) -> list[str]:
        own = substances.get(row['emaProductNumber'], [])
        return canonical_partners(row['regimenPartners'] or [], own, row['studiedWithPartners'])

    return pl.struct('emaProductNumber', 'regimenPartners', 'studiedWithPartners').map_elements(
        canonical, return_dtype=pl.List(pl.String), skip_nulls=False
    )


def _treatment_key(substances: dict[str, list[str]]) -> pl.Expr:
    """``scopedTreatment``'s :py:func:`treatment_key` against the product's own substances."""

    def key(row: dict) -> str:
        return treatment_key(row['scopedTreatment'], substances.get(row['emaProductNumber'], []))

    return pl.struct('emaProductNumber', 'scopedTreatment').map_elements(key, return_dtype=pl.String, skip_nulls=False)


def context_table_key() -> pl.Expr:
    """The context's table key.

    :py:func:`.structure.table_key` of ``tableNumber``, else the "Table N" ``tableLocation`` starts with (a record
    before v8).
    """
    located = pl.lit('table') + pl.col('tableLocation').str.to_lowercase().str.extract(r'^\s*table\s*(\d+[a-z]?)', 1)
    return pl.coalesce(table_key_expr(pl.col('tableNumber')), located)


def _shared_rate() -> pl.Expr:
    """True when the context's rate is shared with another event: two or more events of one table row.

    ``termAsWritten`` is set, its :py:func:`.terms.event_key` differs from the event's, it joins parts (``_COMPOUND``:
    "nausea/vomiting") and two or more events on the page were split from it (D44). A condition moved out of the term
    leaves one event, so no shared rate.
    """
    written = pl.col('termAsWritten')
    stated = pl.col('adverseEvent').map_elements(event_key, return_dtype=pl.String, skip_nulls=True)
    events = stated.n_unique().over('emaProductNumber', 'smpcId', 'page', written)
    return (
        written.is_not_null()
        & (written.map_elements(event_key, return_dtype=pl.String, skip_nulls=True) != stated)
        & written.str.contains(f'(?i){_COMPOUND.pattern}')
        & (events >= 2)
    ).fill_null(value=False)


def states_rate() -> pl.Expr:
    """True for a context that states a rate (band or percentage) for a side effect."""
    rated = pl.col('frequencyWord').is_not_null() | pl.col('frequencyPercent').is_not_null()
    side_effect = pl.col('assertion').is_not_null() & ~pl.col('assertion').is_in(NOT_SIDE_EFFECTS)
    return rated & side_effect


def _shadowed() -> pl.Expr:
    """True for an ``unstated`` context whose product, SmPC, page and row key also hold a regimen-typed table context.

    The table context states a column of its own (:py:data:`_COLUMN_TYPES`), so the ``unstated`` one is most likely the
    same cell read without its column's treatment: Keytruda's repeated SmPC, Kalydeco's footnote-marked rows. Its
    regimen must come from its own row or column (``treatmentFrom``, D51): a caption, heading, section or default
    types many cells at once, so a context it types shadows nothing. When both have a table key (see
    :py:func:`context_table_key`) they must share it: Ibrance's Table 5 does not shadow Table 4's grade cells on the
    same page. It must state a rate for a side effect: a negated or placebo-only typed context, or one without a band or
    percentage, shadows nothing (Libtayo's footnote "pancreatitis ... was not observed in the monotherapy pool"). It
    must be at least as agreed as the ``unstated`` one: one run typing a cell the other two read unstated shadows
    nothing (Thiotepa Riemser's conditioning combination, 0.33 against 0.67). An ``unstated`` context with a null
    agreement is never shadowed: the comparison is null and filled false.
    """
    column = (
        pl.col('tableLocation').is_not_null()
        & pl.col('regimenType').is_in(_COLUMN_TYPES)
        & pl.col('treatmentFrom').is_in(_SHADOWING_LEVELS)
        & states_rate()
    )
    table = context_table_key()
    page = ('emaProductNumber', 'smpcId', 'page', 'variantKey')
    agreement = pl.col('agreement')
    best = (
        pl
        .when(table.is_null())
        .then(agreement.filter(column).max().over(page))
        .otherwise(
            pl.max_horizontal(
                agreement.filter(column).max().over(*page, table),
                agreement.filter(column & table.is_null()).max().over(page),
            )
        )
    )
    return ((pl.col('regimenType') == 'unstated') & (best >= agreement)).fill_null(value=False)


def _main_is_own(substances: dict[str, list[str]]) -> pl.Expr:
    """True when the product's ``studiedWithPartners`` are all its own substances (Kaftrio "with ivacaftor").

    A substance also goes by its first word, so a salt matches: Trixeo's glycopyrronium is glycopyrronium bromide.
    """

    def own(row: dict) -> bool:
        main = row['studiedWithPartners'] or []
        names = {n for s in substances.get(row['emaProductNumber'], []) for n in (s, s.split()[0])}
        return bool(main) and set(main) <= names

    return pl.struct('emaProductNumber', 'studiedWithPartners').map_elements(
        own, return_dtype=pl.Boolean, skip_nulls=False
    )


def _main_regimen() -> pl.Expr:
    """True for the label's main regimen: the drug alone when the label has drug-alone data, else ``studiedWith``.

    On a label without drug-alone data, a combination naming no partner is the main regimen: Trixeo "the
    combination", Sustiva "efavirenz … in combination therapy", Fuzeon "with optimised background". On any label, a
    context typed ``combination`` whose partners share one with a combination-only 4.1 read's
    (``indicationCombinationOnly``, ``indicationPartners``) is the main regimen too: Trecondi "treosulfan combined with
    fludarabine", whose 4.8 read saw drug-alone data. An ``unstated`` context never is (D54).

    A context matches ``studiedWith`` when its partners are some or all of the main regimen's partners (Ibrance "with
    fulvestrant" of "with letrozole or fulvestrant") or include them all (Thalidomide "with melphalan and prednisone or
    dexamethasone"). Partners are canonical first (see :py:func:`canonical_partners`): Ibrance "with endocrine therapy"
    is its main regimen. When the main regimen's partners are all the product's own substances (``mainIsOwn``), a
    combination whose partners are all its own too (none left once they are stripped) is the main regimen: Kaftrio's
    "IVA/TEZ/ELX in combination with IVA". False everywhere when the read returned nothing.
    """
    partners = pl.col('regimenPartners')
    main = pl.col('studiedWithPartners')
    overlap = partners.list.set_intersection(main).list.len()
    matches = (
        (partners.list.len() > 0)
        & (main.list.len() > 0)
        & ((overlap == partners.list.len()) | (overlap == main.list.len()))
    ) | ((pl.col('regimenType') == 'combination') & (partners.list.len() == 0))
    alone = pl.col('hasDrugAloneData')
    indicated = (
        pl.col('indicationCombinationOnly').fill_null(value=False)
        & (pl.col('regimenType') == 'combination')
        & (partners.list.set_intersection(pl.col('indicationPartners').fill_null([])).list.len() > 0)
    ).fill_null(value=False)
    return (
        pl
        .when(alone)
        .then(pl.col('regimenType') == 'alone')
        .when(alone.not_())
        .then(matches & (pl.col('regimenType') != 'comparator'))
        .otherwise(pl.lit(value=False))
        .fill_null(value=False)
    ) | indicated


def _names_a_component(substances: dict[str, list[str]]) -> pl.Expr:
    """True when the context's quote, treatment or table location names some but not all of the product's substances.

    A product with one active substance has no component.
    """

    def names(row: dict) -> bool:
        own = substances.get(row['emaProductNumber'], [])
        if len(own) < 2:
            return False
        text = ' '.join(row[c] or '' for c in ('evidenceQuote', 'treatmentDescription', 'tableLocation')).lower()
        named = [s for s in own if re.search(rf'(?<![\w-]){re.escape(s)}(?![\w-])', text)]
        return 0 < len(named) < len(own)

    return pl.struct('emaProductNumber', 'evidenceQuote', 'treatmentDescription', 'tableLocation').map_elements(
        names, return_dtype=pl.Boolean, skip_nulls=False
    )


def _other_product_twin() -> pl.Expr:
    """``_otherProduct``: an observed context the runs mostly read as another product's.

    Contexts of its event on its page with its row treatment assert ``other_product`` with more agreement, summed,
    than the observed ones: Rybelsus "diabetic retinopathy complications occurred in more patients treated with
    subcutaneous semaglutide" (two readings against one). Rivastigmine Actavis' "rivastigmine transdermal patches",
    observed by two runs of three, stays observed.
    """
    treatment = pl.col('treatmentDescription').str.strip_chars().str.to_lowercase()
    cell = ['emaProductNumber', 'smpcId', 'page', 'eventKey', treatment]
    agreement = pl.col('agreement').fill_null(0.0)
    other = agreement.filter(pl.col('assertion') == 'other_product').sum().over(cell)
    observed = agreement.filter(pl.col('assertion') == 'observed').sum().over(cell)
    twin = (pl.col('assertion') == 'observed') & treatment.is_not_null() & (other > observed)
    return twin.fill_null(value=False).alias('_otherProduct')


def _attribution(substances: dict[str, list[str]], brands: dict[str, list[str]]) -> pl.Expr:
    """Whose side effect the context states, from its assertion, footnotes and regimen; null when it states none.

    A comparator arm's context is nobody's: it never votes on a row (Kalydeco's placebo "5.0%"). It is a treatment
    starting with a comparator word, or an observed ``isComparator`` one not naming the product: Twinrix's "Twinrix or
    GlaxoSmithKline monovalent hepatitis A or B vaccines", typed ``comparator``, is the product's.

    In order:
    1. ``class_effect`` is ``class``;
    2. a row footnote saying the row was seen with the product but not its components (``footnoteSays``
       ``not_components``, Ultibro) is ``product``, whatever the regimen;
    3. one of the product's substances alone (``componentAlone``: a footnote, or the winning text, Akynzeo
       "palonosetron alone") is ``component``;
    4. ``other_product``, or an observed context whose treatment a context on the same page asserts
       ``other_product`` (Rybelsus "subcutaneous semaglutide", see :py:func:`_other_product_twin`), naming one of the
       product's own substances without the others is ``component`` (Kyinsu semaglutide), else ``other_product``;
    5. a context of a table listing several regimens that is not the product's own (``regimenAmbiguous``) is
       ``component`` when every other listed regimen names only some of the product's substances, else
       ``combination``;
    6. a row footnote typing to a combination (``combination_only``, Kalydeco's dagger) is ``combination`` unless the
       context is the main regimen; a row read as the drug alone does not shield it (Kalydeco's "ivacaftor
       monotherapy" rows); and so is an observed context of a combination that is not the main regimen.
    """
    assertion = pl.col('assertion')
    says = pl.col('footnoteSays')
    comparator_arm = comparator() | (
        pl.col('isComparator') & (assertion == 'observed') & ~_names_the_product(substances, brands)
    )
    return (
        pl
        .when(assertion.is_in(NOT_SIDE_EFFECTS) | assertion.is_null() | comparator_arm)
        .then(pl.lit(None, dtype=pl.String))
        .when(assertion == 'class_effect')
        .then(pl.lit('class'))
        .when(says == 'not_components')
        .then(pl.lit('product'))
        .when(pl.col('componentAlone'))
        .then(pl.lit('component'))
        .when((assertion == 'other_product') | pl.col('_otherProduct'))
        .then(pl.when(_names_a_component(substances)).then(pl.lit('component')).otherwise(pl.lit('other_product')))
        .when(pl.col('regimenAmbiguous'))
        .then(pl.lit('combination'))
        .when((says == 'combination_only') & (~pl.col('isMainRegimen') | (pl.col('regimenType') == 'alone')))
        .then(pl.lit('combination'))
        .when(
            pl.col('regimenType').is_in(['combination', 'sequence'])
            & ~pl.col('isMainRegimen')
            & ~pl.col('isComparator')
        )
        .then(pl.lit('combination'))
        .otherwise(pl.lit('product'))
    )


def page_vote(contexts: pl.DataFrame, keys: list[str]) -> pl.DataFrame:
    """Per ``keys``, the attribution of the best-agreed contexts and the family the vote keeps.

    Each family (the observed ``product`` and ``combination`` together, ``component``, ``other_product``, ``class``)
    weighs its largest ``agreement``; ties go to the observed family, then in the order of :py:data:`ATTRIBUTIONS`.
    A page the observed family wins is ``product`` when its best ``product`` context is at least as agreed as its best
    ``combination`` one, or a ``product`` context is the drug alone or the main regimen; else ``combination``. So a
    drug-alone column beside a combination column keeps the page the product's, and a stray context without a
    treatment does not. The caller leaves out the contexts that take no part in the vote (``isShadowed``).
    """
    order = {family: rank for rank, family in enumerate(_FAMILY_ORDER)}
    product = pl.col('attribution') == 'product'
    own_regimen = product & ((pl.col('regimenType') == 'alone') | pl.col('isMainRegimen'))
    return (
        contexts
        .filter(pl.col('attribution').is_not_null())
        .with_columns(family=pl.col('attribution').replace(_FAMILY))
        .group_by(*keys, 'family')
        .agg(
            pl.col('agreement').max().round(6).alias('weight'),
            pl.col('agreement').filter(product).max().round(6).alias('productWeight'),
            pl
            .col('agreement')
            .filter(pl.col('attribution') == 'combination')
            .max()
            .round(6)
            .alias('combinationWeight'),
            own_regimen.fill_null(value=False).any().alias('ownRegimen'),
        )
        .with_columns(order=pl.col('family').replace_strict(order, return_dtype=pl.Int64))
        .sort('weight', 'order', descending=[True, False])
        .group_by(keys, maintain_order=True)
        .agg(pl.col('family', 'productWeight', 'combinationWeight', 'ownRegimen').first())
        .rename({'family': 'keptFamily'})
        .with_columns(
            pageAttribution=pl
            .when(pl.col('keptFamily') != 'observed')
            .then('keptFamily')
            .when(
                pl.col('productWeight').is_not_null()
                & (
                    pl.col('ownRegimen')
                    | pl.col('combinationWeight').is_null()
                    | (pl.col('productWeight') >= pl.col('combinationWeight'))
                )
            )
            .then(pl.lit('product'))
            .otherwise(pl.lit('combination'))
        )
        .drop('productWeight', 'combinationWeight', 'ownRegimen')
    )


def family() -> pl.Expr:
    """The vote family of the context's attribution (see :py:func:`page_vote`)."""
    return pl.col('attribution').replace(_FAMILY)


def _parent_attribution(contexts: pl.DataFrame) -> pl.DataFrame:
    """A manifestation's observed contexts take the attribution of its parent's page vote when that is not ``product``.

    The parent is voted on its stated term on the same product, SmPC, page and table key (see
    :py:func:`context_table_key`; a context without one votes with the others without one): two tables on one page
    vote their parents apart (Revlimid p29). A parent not on the page and table leaves its manifestations as they are.
    """
    page = ['emaProductNumber', 'smpcId', 'page', '_parentTable']
    stated = pl.col('adverseEvent').map_elements(event_key, return_dtype=pl.String, skip_nulls=True)
    contexts = contexts.with_columns(_parentTable=context_table_key().fill_null(''))
    parents = page_vote(contexts.with_columns(parentKey=stated), [*page, 'parentKey']).select(
        *page, 'parentKey', pl.col('pageAttribution').alias('parentAttribution')
    )
    return (
        contexts
        .with_columns(
            parentKey=pl.when(pl.col('eventRole') == 'manifestation').then(
                pl.col('parentEvent').map_elements(event_key, return_dtype=pl.String, skip_nulls=True)
            )
        )
        .join(parents, on=[*page, 'parentKey'], how='left', maintain_order='left')
        .with_columns(
            attribution=pl
            .when(
                (family() == 'observed')
                & pl.col('parentAttribution').is_not_null()
                & (pl.col('parentAttribution') != 'product')
            )
            .then('parentAttribution')
            .otherwise('attribution')
        )
        .drop('parentKey', 'parentAttribution', '_parentTable')
    )


def _compound_roles(contexts: pl.DataFrame) -> pl.DataFrame:
    """A table term joining parts that are each an event of the same table on the same page becomes a ``grouping``.

    The term splits on "and", "or", "/" or "including" (Onbrez "Hyperglycaemia and diabetes mellitus"). Its parts
    become ``reaction`` without a parent, taking the whole's band when they state none. Only table contexts with the
    same ``tableLocation`` count and are re-tagged. No row is added.
    """
    page = ['emaProductNumber', 'smpcId', 'page', 'tableLocation']
    tables = contexts.filter(pl.col('tableLocation').is_not_null())
    on_page: dict[tuple, set[str]] = {}
    for *where, term in tables.select(*page, 'adverseEvent').iter_rows():
        on_page.setdefault(tuple(where), set()).add(event_key(term))
    compounds: dict[tuple, str | None] = {}  # (table on a page, part key) -> the whole's band
    wholes: set[tuple] = set()
    for row in tables.select(*page, 'adverseEvent', 'frequencyWord').iter_rows(named=True):
        parts = [p for p in _COMPOUND.split(row['adverseEvent']) if p.strip()]
        where = tuple(row[c] for c in page)
        keys = [event_key(p) for p in parts]
        if len(parts) < 2 or not all(k in on_page[where] for k in keys):
            continue
        wholes.add((*where, row['adverseEvent']))
        for k in keys:
            compounds.setdefault((*where, k), row['frequencyWord'])
    if not wholes:
        return contexts

    def roles(row: dict) -> dict:
        where = tuple(row[c] for c in page)
        if row['tableLocation'] is None:
            return {k: row[k] for k in ('eventRole', 'parentEvent', 'frequencyWord')}
        if (*where, row['adverseEvent']) in wholes:
            return {'eventRole': 'grouping', 'parentEvent': None, 'frequencyWord': row['frequencyWord']}
        part = (*where, event_key(row['adverseEvent']))
        if part in compounds:
            return {
                'eventRole': 'reaction',
                'parentEvent': None,
                'frequencyWord': row['frequencyWord'] or compounds[part],
            }
        return {k: row[k] for k in ('eventRole', 'parentEvent', 'frequencyWord')}

    dtype = pl.Struct({'eventRole': pl.String, 'parentEvent': pl.String, 'frequencyWord': pl.String})
    return (
        contexts
        .with_columns(
            pl
            .struct(*page, 'adverseEvent', 'eventRole', 'parentEvent', 'frequencyWord')
            .map_elements(roles, return_dtype=dtype, skip_nulls=False)
            .alias('roles')
        )
        .drop('eventRole', 'parentEvent', 'frequencyWord')
        .unnest('roles')
        .select(contexts.columns)
    )


def _grouping_rates(contexts: pl.DataFrame) -> pl.DataFrame:
    """``contexts`` without a manifestation's percentage that is its grouping's, read from the same quote.

    A grouping and a manifestation of one product, SmPC, page and ``evidenceQuote`` sharing a ``frequencyPercent``:
    the manifestation's is the grouping's rate copied onto an e.g. list (Invega "… prolactin levels (e.g.,
    amenorrhoea, …)" 2.0%), so it is dropped. The grouping is the manifestation's parent (by
    :py:func:`.terms.event_key`), or, when no grouping of the quote is, the quote's one grouping: v8 names Invega's
    parent "increases in serum prolactin". A grouping of the manifestation's own term is not its parent (005178
    "of which 1.1% had grade ≥3 cardiac arrhythmias").
    """
    where = ['emaProductNumber', 'smpcId', 'page', 'evidenceQuote']
    groupings: dict[tuple, dict[str, set[float]]] = {}
    for row in contexts.filter(pl.col('eventRole') == 'grouping', pl.col('frequencyPercent').is_not_null()).iter_rows(
        named=True
    ):
        rates = groupings.setdefault(tuple(row[c] for c in where), {})
        rates.setdefault(event_key(row['adverseEvent']), set()).add(row['frequencyPercent'])

    def copied(row: dict) -> bool:
        found = groupings.get(tuple(row[c] for c in where))
        if row['eventRole'] != 'manifestation' or row['frequencyPercent'] is None or not found:
            return False
        others = {k: v for k, v in found.items() if k != event_key(row['adverseEvent'])}
        parent = event_key(row['parentEvent']) if row['parentEvent'] else None
        rates = others.get(parent) if parent in others else next(iter(others.values())) if len(others) == 1 else None
        return rates is not None and row['frequencyPercent'] in rates

    drop = pl.struct(*where, 'adverseEvent', 'parentEvent', 'eventRole', 'frequencyPercent').map_elements(
        copied, return_dtype=pl.Boolean, skip_nulls=False
    )
    return contexts.with_columns(frequencyPercent=pl.when(drop).then(None).otherwise('frequencyPercent'))


_PROFILE = (
    'regimenType',
    'regimenPartners',
    'scopedTreatment',
    'treatmentFrom',
    'footnoteSays',
    'isMainRegimen',
    'attribution',
    'treatmentKey',
    'source',
    'sourceFrom',
    'columnText',
    'regimenAmbiguous',
)
"""What a table manifestation stating no rate takes from each of its parent's cells."""


def _parent_columns(contexts: pl.DataFrame) -> pl.DataFrame:
    """A table manifestation stating no rate takes its parent's regimens: one copy per regimen of the parent's cells.

    The manifestation (a footnote's member list, or an "including" in the cell) has a table key (see
    :py:func:`context_table_key`) and no band or percentage. Its parent's cells are the contexts of the parent event
    (by :py:func:`.terms.event_key`) in the same product, SmPC and table, any page, with an attribution, any role
    but such a manifestation (Sprycel's "cardiac dysfunction" of "Congestive heart failure/cardiac dysfunction"). Each
    distinct :py:data:`_PROFILE` of them gives the manifestation a copy; an ``unstated`` one only when no cell states
    a regimen. A copy keeps its own null band and takes its cell's as ``parentBand``, which the summary uses only for
    a row stating no band of the product's own, in words or as a percentage, that could head it, or with no headline
    of its own (see :py:func:`.layers.summary_frame`): Sprycel Table 5's footnote "^a includes decreased appetite" is
    common, not Table 7's combination very common.
    Tecentriq footnote z's members of "rash", very common in both columns, are the monotherapy column's and the
    combination column's. A manifestation without a table key whose regimen no row, footnote, column or caption
    states takes the table of its parent's nearest cell on its page or up to :py:data:`.structure.FOOTNOTE_REACH`
    pages before (Epcoritamab's Table 9 footnote members on p18, extracted without a table number, of cells on p17).
    A manifestation whose parent has no such cell keeps its own.
    """
    table = ['emaProductNumber', 'smpcId', '_place', '_parentKey']
    stated = pl.col('adverseEvent').map_elements(event_key, return_dtype=pl.String, skip_nulls=True)
    contexts = contexts.with_columns(parentBand=pl.lit(None, dtype=pl.String))
    indexed = contexts.with_row_index('_order').with_columns(_table=context_table_key())
    unscoped = ~pl.col('treatmentFrom').is_in(['row', 'footnote', 'column', 'caption']).fill_null(value=False)
    member = (
        (pl.col('eventRole') == 'manifestation')
        & pl.col('parentEvent').is_not_null()
        & (pl.col('_table').is_not_null() | unscoped)
        & pl.col('frequencyWord').is_null()
        & pl.col('frequencyPercent').is_null()
    ).fill_null(value=False)
    members = indexed.filter(member).with_columns(
        _parentKey=pl.col('parentEvent').map_elements(event_key, return_dtype=pl.String, skip_nulls=True)
    )
    if members.is_empty():
        return contexts
    parents = indexed.filter(~member, pl.col('attribution').is_not_null(), pl.col('_table').is_not_null()).with_columns(
        _parentKey=stated, _place=pl.col('_table')
    )
    parent = ['emaProductNumber', 'smpcId', '_parentKey']
    nearest = (
        members
        .filter(pl.col('_table').is_null())
        .select('_order', *parent, 'page')
        .join(
            parents.select(*parent, pl.col('page').alias('_cellPage'), pl.col('_table').alias('_cellTable')), on=parent
        )
        .filter(pl.col('_cellPage').is_between(pl.col('page') - FOOTNOTE_REACH, pl.col('page')))
        .sort('_cellPage', descending=True)
        .unique('_order', keep='first')
        .select('_order', '_cellTable')
    )
    members = (
        members
        .join(nearest, on='_order', how='left')
        .with_columns(_place=pl.coalesce('_table', '_cellTable'))
        .drop('_cellTable')
    )
    cells = (
        parents
        .select(*table, *_PROFILE, pl.col('frequencyWord').alias('parentBand'))
        .unique(maintain_order=True)
        .with_columns(_typed=(pl.col('regimenType') != 'unstated').any().over(table))
        .filter(~pl.col('_typed') | (pl.col('regimenType') != 'unstated'))
        .drop('_typed')
    )
    copied = members.drop(*_PROFILE, 'parentBand').join(cells, on=table, how='inner').select(indexed.columns)
    kept = members.join(cells.select(table).unique(), on=table, how='anti').select(indexed.columns)
    return (
        pl.concat([indexed.filter(~member), kept, copied]).sort('_order', maintain_order=True).drop('_order', '_table')
    )


def label_contexts(
    contexts: pl.DataFrame,
    products: pl.DataFrame,
    regimens: pl.DataFrame,
    typed: pl.DataFrame,
    defaults: pl.DataFrame | None = None,
) -> pl.DataFrame:
    """The contexts with the columns the summary votes on.

    Each context takes its treatment and source by precedence (see :py:func:`_precedence`): the nearest of
    :py:data:`.scopes.LEVELS` that states one wins, so a label default (``main_regimen``, ``indication``) fills only
    what nothing in 4.8 states.

    Args:
        contexts: The grounded contexts, with the level columns of :py:func:`.scopes.carry_scopes` and
            ``rowFootnotes`` when there are; a missing one states nothing.
        products: ``emaProductNumber`` and ``inn``, whose :py:func:`active_substances` type the regimens, and
            ``medicineName`` when there is, the product's own name (see :py:func:`.regimens.type_regimen`).
        regimens: The main-regimen reads, one row per product (``hasDrugAloneData``, ``studiedWithPartners``, and the
            4.1 read's ``indicationCombinationOnly`` and ``indicationPartners`` when there are).
        typed: The typing pass (:py:func:`.regimens.type_regimens`), one row per product and ``text``
            (``regimenType``, ``regimenPartners``), for the texts the rules leave undecided.
        defaults: The label defaults (:py:func:`.scopes.label_defaults`), ``mainRegimenText`` and ``indicationText``
            per product; none by default.

    Returns:
        pl.DataFrame: ``contexts`` with the level columns plus ``regimenType``, ``regimenPartners`` (canonical, see
        :py:func:`canonical_partners`), ``scopedTreatment`` (the winning text), ``treatmentFrom``, ``source`` and
        ``sourceFrom`` (by precedence), ``footnoteSays``, ``isMainRegimen``, ``severityScope``, ``isSubset``,
        ``isComparator``, ``attribution``, ``populationKey`` (see :py:func:`population_key`), ``treatmentKey`` (see
        :py:func:`treatment_key` of ``scopedTreatment``: without the product's own leading substances), ``study``
        (the study the quote names, see :py:func:`study_of`), ``sharedRate`` (see :py:func:`_shared_rate`),
        ``eventKey`` (the merge key of the canonical term, filled over every assertion, see
        :py:func:`filled_canonical`), ``variantKey`` (the row key it folds into within its final attribution, see
        :py:func:`variant_keys`, whose ``severe`` or ``serious`` prefix may scope ``severityScope``) and ``isShadowed``
        (see :py:func:`_shadowed`: such a context keeps its attribution but stays out of the summary), ``parentBand``
        (a bandless table member's parent cell band, see :py:func:`_parent_columns`); compound table
        terms re-tagged (see :py:func:`_compound_roles`); a grouping's percentage copied onto its manifestations dropped
        (see :py:func:`_grouping_rates`).
    """
    substances = _substances(products)
    reads = regimens.with_columns(
        pl.lit(None, dtype=dtype).alias(c) for c, dtype in _INDICATION_READS.items() if c not in regimens.columns
    ).select('emaProductNumber', 'hasDrugAloneData', 'studiedWithPartners', *_INDICATION_READS)
    brands = product_brands(products)
    main = {
        number: (alone, partners or [])
        for number, alone, partners in reads
        .select('emaProductNumber', 'hasDrugAloneData', 'studiedWithPartners')
        .unique('emaProductNumber')
        .iter_rows()
    }
    levelled = _with_levels(_compound_roles(_grouping_rates(contexts)), defaults).with_columns(
        _placebo_only_guard(substances, brands)
    )
    labelled = (
        levelled
        .pipe(_with_sentences)
        .with_columns(_precedence(substances, typed, brands, main))
        .drop('source', '_sentence')
        .unnest('precedence')
        .select(*levelled.columns, *[c for c in _PRECEDENCE.to_schema() if c not in levelled.columns])
        .join(reads, on='emaProductNumber', how='left', maintain_order='left')
        .with_columns(
            regimenPartners=_canonical_partners(substances),
            eventKey=canonical_event_key(filled_canonical()),
            mainIsOwn=_main_is_own(substances),
        )
        .with_columns(
            isMainRegimen=_main_regimen() & ~pl.col('componentAlone'),
            severityScope=pl.col('severity').map_elements(severity_scope, return_dtype=pl.String, skip_nulls=False),
            isSubset=subset(),
            isComparator=comparator() | (pl.col('regimenType') == 'comparator'),
            populationKey=pl.col('patientPopulation').map_elements(
                population_key, return_dtype=pl.String, skip_nulls=False
            ),
            treatmentKey=_treatment_key(substances),
            study=pl.col('evidenceQuote').map_elements(study_of, return_dtype=pl.String, skip_nulls=True),
            sharedRate=_shared_rate(),
        )
        .drop('hasDrugAloneData', 'studiedWithPartners', 'mainIsOwn', *_INDICATION_READS)
        .with_columns(_other_product_twin())
        .with_columns(attribution=_attribution(substances, brands))
        .drop('componentAlone', '_otherProduct', *DEFAULT_TEXTS)
    )
    return variant_keys(_parent_attribution(_parent_columns(labelled))).with_columns(isShadowed=_shadowed())
