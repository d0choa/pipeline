"""Type the free-text treatment of a context into a regimen type and canonical partners, by rules."""

import re

COMPARATOR = re.compile(r'^(comparator|placebo|control|active comparator)\b')
SEQUENCE = re.compile(r'\bfollowed by\b|\b(before|after|following|prior to)\b.*\b(hsct|transplant\w*)\b')
ALONE = re.compile(r'monotherap|\balone\b|single[- ]agent')
POOLED = re.compile(
    r'regardless of the combination|overall clinical programme|\bpooled\b|across (all )?(indications|studies|regimens)'
)
RECEIVING = re.compile(r'\bpatients receiving\b')
COMBINATION = re.compile(
    r'\bcombination(?: therapy| treatment)?(?: with)?\b|\bcombined with\b|\bco-?administered with\b|\badded to\b'
    r'|\bplus\b|\s\+\s?|\bwith\b',
    re.IGNORECASE,
)
NOT_A_CUE = re.compile(
    r'\b(patients?|subjects?|children|adults|disease|cancer|leukaemia|infection|treated|treatment)\s+with\b',
    re.IGNORECASE,
)
CLASS_WORDS = re.compile(
    r'chemo|radio|\brt\b|\bcrt\b|endocrine|therapy|therapies|agents?\b|other|background|standard|inhibitors?|'
    r'dmards?|platinum|su?lphonylurea|sulfonylurea|combination|control|placebo|treatment|medicin'
)
DOSE = re.compile(
    r'\b\d[\d.,/-]*\s*(mg|µg|mcg|micrograms?|g|ml|iu|units?|mg/kg|mg/m²|mg/m2)(/[a-z0-9²]+)?\b'
    r'|\b(once|twice|three times)( a)? (daily|weekly)\b|\bevery \d+ (weeks?|days?|months?)\b'
    r'|\b(daily|weekly|orally|intravenous(ly)?|subcutaneous(ly)?)\b'
)
TRAILING = re.compile(r'\s+(arms?|groups?|regimens?|therapy|treatment|studys?|population|cohort)$')
CUT = re.compile(r';|:|\s(versus|vs\.?|compared|followed|during|for|in)\s', re.IGNORECASE)
NON_DRUG = frozenset({
    'food',
    'meal',
    'meals',
    'water',
    'alcohol',
    'breakfast',
    'juice',
    'milk',
    'low',
    'high',
    'higher',
    'conventional',
    'routine',
    'primary',
    'first',
    'second',
    'third',
    'severe',
    'oral',
    'seasonal',
    'latent',
    'combined',
    'adult',
    'advanced',
    'anti',
    'any',
    'basal',
    'induction',
    'concomitant',
    'concomitantly',
    'different',
    'cytotoxic',
    'chemotherapeutic',
    'taxane',
    'statin',
    'immunosuppressants',
    'calcineurin',
    'aromatase',
    'dose',
    'doses',
    'intravenous',
    'booster',
    'vaccine',
    'vaccines',
})
NAME = re.compile(
    r'^[a-z][a-z0-9-]{2,}( (vedotin|deruxtecan|tesirine|mafodotin|ozogamicin|tiuxetan|pegol|alfa|beta))?$'
)
SPLIT = re.compile(r',|/|\band\b|\bor\b|\bplus\b|\+')


def canonical_partner(name: str) -> str:
    """Lower-case a drug name, dropping parentheticals, doses and arm wording."""
    text = re.sub(r'\([^)]*\)', ' ', name.lower())
    text = DOSE.sub(' ', text)
    text = re.sub(r'\s+', ' ', text).strip(' .,')
    while (stripped := TRAILING.sub('', text)) != text:
        text = stripped
    return text


def _partners(treatment: str, substances: list[str]) -> list[str] | None:
    """Drug names after the first combination cue; None when any is not a plain drug name."""
    text = NOT_A_CUE.sub(' ', treatment)
    cue = COMBINATION.search(text)
    if cue is None:
        return None
    tail = CUT.split(text[cue.end() :])[0]
    names = []
    for piece in SPLIT.split(tail):
        original = re.sub(r'\([^)]*\)', ' ', piece).strip()
        name = canonical_partner(piece)
        if not name:
            continue
        if any(w.isupper() for w in original.split()) or CLASS_WORDS.search(name) or not NAME.match(name):
            return None
        if NON_DRUG & set(name.split()):
            return None
        names.append(name)
    own = {canonical_partner(s) for s in substances}
    partners = sorted({n for n in names if n not in own})
    return partners or None


def type_regimen(treatment: str | None, substances: list[str]) -> tuple[str, list[str]] | None:
    """(regimenType, sorted canonical partners) of a treatment, or None when the rules cannot decide."""
    if treatment is None:
        return 'unstated', []
    text = treatment.lower().strip()
    if COMPARATOR.search(text):
        return 'comparator', []
    if POOLED.search(text):
        return 'pooled', []
    if SEQUENCE.search(text):
        return 'sequence', []
    has_cue = COMBINATION.search(NOT_A_CUE.sub(' ', text)) is not None
    if ALONE.search(text):
        return None if has_cue else ('alone', [])
    own = {canonical_partner(s) for s in substances} - {''}
    pieces = [canonical_partner(piece) for piece in SPLIT.split(text)]
    if own and all(piece in own for piece in pieces):
        return 'alone', []
    if not has_cue:
        return ('pooled', []) if RECEIVING.search(text) else None
    partners = _partners(treatment, substances)
    return None if partners is None else ('combination', partners)
