"""Normalise adverse-event terms: a display label and a merge key that ignore marker and spelling variants."""

import re
import unicodedata

_SEE = re.compile(r'\s*\((?:see|refer to)[^)]*\)\s*$', re.IGNORECASE)
_MARKERS = re.compile(r'[*†‡§#¶¹²³⁴⁵⁶⁷⁸⁹⁰]+$')
_GLUED_DIGITS = re.compile(r'(?<=[a-z]{3})\d{1,2}$', re.IGNORECASE)
_ABBREVIATION_IN_PARENTHESES = re.compile(r'\s*\([A-Z0-9-]{2,8}\)$')
_PLURAL_SUFFIX = re.compile(r'\(s\)$')
_INCLUDING = re.compile(r'\s*\((?:including|incl\.?|includes?)\b[^)]*(?:\)|$)', re.IGNORECASE)
"""A bracketed list of member terms: "Rash (including rash maculopapular)" is rash."""
_SYNONYMS = ((re.compile(r'\btumour flare reaction\b'), 'tumour flare'),)
"""Terms one label writes two ways."""
_SITE = re.compile(r'^(.+?)\s+at\s+(?:the\s+)?(injection|infusion|application)\s+site$')
_LEADING_SITE = re.compile(r'^at\s+(?:the\s+)?(injection|infusion|application)\s+site:?\s+(.+)$')
_DIRECTION = {
    **dict.fromkeys(('increase', 'increased', 'elevated', 'elevation', 'elevations'), 'increased'),
    **dict.fromkeys(('decrease', 'decreased', 'reduced', 'reduction'), 'decreased'),
}
_FUNCTION_WORDS = frozenset(('in', 'of', 'the', 'at', 'on'))
_UK_SPELLING = (
    (re.compile(r'\bdiarrhea'), 'diarrhoea'),
    (re.compile(r'(?<!a)emia\b'), 'aemia'),
    (re.compile(r'\bedema'), 'oedema'),
    (re.compile(r'(?<![a-z])hem(?=at|or|ol|og|ang)'), 'haem'),
    (re.compile(r'(?<!o)esophag'), 'oesophag'),
    (re.compile(r'paresthes'), 'paraesthes'),
    (re.compile(r'leukemia'), 'leukaemia'),
    (re.compile(r'\bleuco(?=[a-z])'), 'leuko'),
    (re.compile(r'(?<=[a-z])poenia\b'), 'penia'),
    (re.compile(r'(?<!o)estrogen'), 'oestrogen'),
    (re.compile(r'\bfetal'), 'foetal'),
    (re.compile(r'gastro\s*o?e(?=sophag)'), 'gastrooe'),
)
ABBREVIATIONS = {
    'crs': 'cytokine release syndrome',
    'ards': 'acute respiratory distress syndrome',
    'onj': 'osteonecrosis of the jaw',
    'icans': 'immune effector cell associated neurotoxicity syndrome',
    'aml': 'acute myeloid leukaemia',
    'mds': 'myelodysplastic syndrome',
    'alt': 'alanine aminotransferase',
    'ast': 'aspartate aminotransferase',
    'ggt': 'gamma glutamyltransferase',
    'gvhd': 'graft versus host disease',
    'pres': 'posterior reversible encephalopathy syndrome',
    'dic': 'disseminated intravascular coagulation',
    'sjs': 'stevens johnson syndrome',
    'ten': 'toxic epidermal necrolysis',
    'prca': 'pure red cell aplasia',
    'pml': 'progressive multifocal leukoencephalopathy',
    'ild': 'interstitial lung disease',
    'uti': 'urinary tract infection',
    'urti': 'upper respiratory tract infection',
    'dvt': 'deep vein thrombosis',
    'pe': 'pulmonary embolism',
    'hfs': 'hand foot syndrome',
    'ppe': 'palmar plantar erythrodysaesthesia',
    'alat': 'alanine aminotransferase',
    'asat': 'aspartate aminotransferase',
}
_APOSTROPHES = str.maketrans('', '', "\u2019\u2018\u02bc'")
_ANALYTE = (
    r'(?:creatinine|bilirubin|alkaline phosphatase|creatine|glucose|cholesterol|triglycerides?|amylase|urea|'
    r'uric acid|potassium|sodium|calcium|phosphorus|magnesium)'
)
# One laboratory test written several ways: a specimen prefix, a plural, a spelling, a synonym enzyme name.
_LAB_VARIANTS = (
    (re.compile(rf'\b(?:blood|serum) (?={_ANALYTE}\b)'), ''),
    (re.compile(r'\bgamma ?glutamyl ?transferase'), 'gamma glutamyltransferase'),
    (re.compile(r'\bcreatine kinase'), 'creatine phosphokinase'),
    (re.compile(r'\bcreatinine renal clearance'), 'creatinine clearance'),
    (re.compile(r'\b(?:liver|hepatic) enzymes?'), 'hepatic enzyme'),
    (re.compile(r'\b(?:hepatic )?transaminases?'), 'transaminase'),
    (re.compile(r'\b(platelet|neutrophil|lymphocyte)s?(?: count)?(?= (?:increased|decreased)\b)'), r'\1 count'),
    (re.compile(r'\btriglycerides\b'), 'triglyceride'),
)
_NOT_PLURAL_ENDINGS = ('ss', 'us', 'is', 'es')
_PLURAL_ES = ('syndromes',)
"""Plurals in ``es`` merged with their singular, where ``es`` is not otherwise stripped (herpes, diabetes)."""
_SEVERITY_NOISE = re.compile(r'\b(?:nci|ctcae|ctc|cairo)\b|[()]|\bversion\b|\bv?\d\.\d\b')
_SEVERITY_WORDS = {
    **dict.fromkeys(
        ('all', 'all grades', 'any grade', 'any grades', 'all grade', 'any severity', 'all severities'), 'all'
    ),
    **{word: word for word in ('serious', 'severe', 'fatal')},
}
_SEVERITY_GRADE = re.compile(
    r'(?:(?P<ge2>(?:≥|>=)\s*)?(?:grades?|g))\s*(?P<ge>(?:≥|>=)\s*)?(?P<low>\d)'
    r'(?:\s*(?:[-\u2013\u2212/,&]|to|and|or)\s*(?:grades?\s*)?(?P<high>\d)'
    r'|\s*(?P<up>\+|(?:and|or) (?:above|higher|greater|more)))?'
)
_LABEL_TOKEN = re.compile(r'[<>≤≥]=?|\d+(?:[.,]\d+)?|[^\W\d_]+')
_LABEL_SIGN = re.compile(r'[<>≤≥]=?')
_LABEL_NUMBER = re.compile(r'\d')
_LABEL_TREATED = re.compile(r'\btreated with\b|-treated\b')
_LABEL_UNITS = frozenset((
    'mg',
    'kg',
    'g',
    'ml',
    'mcg',
    'ug',
    'µg',
    'iu',
    'mmol',
    'mm',
    'cm',
    'hours',
    'days',
    'weeks',
    'months',
))
_LABEL_STOP_WORDS = frozenset((
    *('patients', 'patient', 'people', 'subjects', 'individuals', 'in', 'with', 'the', 'of', 'and', 'a', 'an'),
    *('treatment', 'therapy', 'regimen', 'aged', 'years', 'year', 'age'),
))


def display_term(term: str) -> str:
    """The term as a label: footnote markers and cross-references removed, case kept."""
    text = _SEE.sub('', unicodedata.normalize('NFKC', term))
    text = _GLUED_DIGITS.sub('', _MARKERS.sub('', text.strip()))
    return text.strip()


def _expanded(token: str) -> str:
    """An abbreviation spelled out, its plural too: MDSs is myelodysplastic syndrome."""
    if token in ABBREVIATIONS:
        return ABBREVIATIONS[token]
    return ABBREVIATIONS.get(token[:-1], token) if token.endswith('s') and len(token) > 2 else token


def event_key(term: str) -> str:
    """The merge key of a term: its sorted content words, so spelling, order and plural variants share it.

    A bracketed member list is left out ("Rash (including rash maculopapular)" is rash; ``termAsWritten`` keeps it),
    leuco/leuko and oe/e spellings merge (leucopenia, leukopenia, leucopoenia), an abbreviation's plural is the
    abbreviation (MDS, MDSs).
    """
    text = _ABBREVIATION_IN_PARENTHESES.sub('', _INCLUDING.sub('', display_term(term)))
    text = _PLURAL_SUFFIX.sub('', text.casefold().translate(_APOSTROPHES).replace('-', ' '))
    for pattern, replacement in (*_UK_SPELLING, *_SYNONYMS):
        text = pattern.sub(replacement, text)
    text = ' '.join(_expanded(token) for token in text.split())
    for pattern, replacement in _LAB_VARIANTS:
        text = pattern.sub(replacement, text)
    text = _LEADING_SITE.sub(r'\1 site \2', _SITE.sub(r'\2 site \1', text))
    tokens = [token.rstrip(':') or token for token in text.split()]
    if tokens and len(tokens[-1]) > 4 and tokens[-1].endswith('s') and not tokens[-1].endswith(_NOT_PLURAL_ENDINGS):
        tokens[-1] = tokens[-1][:-1]
    elif tokens and tokens[-1].endswith(_PLURAL_ES):
        tokens[-1] = tokens[-1][:-1]
    words = (_DIRECTION.get(token, token) for token in tokens if token not in _FUNCTION_WORDS)
    return ' '.join(sorted(words))


def abbreviates(token: str, substance: str) -> bool:
    """True when ``token`` of 2-4 letters starts with the substance's first letter and has its letters in order in it.

    IVA abbreviates ivacaftor, ELX elexacaftor; case is ignored.
    """
    letters, name = token.casefold(), substance.casefold()
    if not (2 <= len(letters) <= 4 and letters.isalpha() and name.startswith(letters[0])):
        return False
    rest = iter(name[1:])
    return all(letter in rest for letter in letters[1:])


def severity_scope(severity: str | None) -> str:
    """The scope of a rate from its severity wording: ``all``, a grade band, a severity word or ``other``."""
    if severity is None:
        return 'all'
    text = _SEVERITY_NOISE.sub(' ', unicodedata.normalize('NFKC', severity).casefold())
    text = ' '.join(text.split())
    if text in _SEVERITY_WORDS:
        return _SEVERITY_WORDS[text]
    match = _SEVERITY_GRADE.fullmatch(text)
    if match is None:
        return 'other'
    low, high, open_ended = match['low'], match['high'], match['ge'] or match['ge2'] or match['up']
    if open_ended and low == '3' and not high:
        return 'grade ≥3'
    if high:
        return 'grade 3-4' if (low, high) == ('3', '4') else 'other'
    return f'grade {low}' if low in ('3', '4') else 'other'


def label_key(text: str | None) -> str:
    """The merge key of a population or regimen label: its sorted content words, so wording variants share it.

    A number, with its comparison sign and unit, is bound to the content word before it (``nivolumab 1 mg/kg`` gives
    ``nivolumab1mg/kg``), so regimens that differ in which drug gets which dose do not share a key.
    """
    if text is None:
        return ''
    tokens = _LABEL_TOKEN.findall(_LABEL_TREATED.sub(' ', unicodedata.normalize('NFKC', text).casefold()))
    words: set[str] = set()
    last, i = '', 0
    while i < len(tokens):
        token = tokens[i]
        sign = ''
        if _LABEL_SIGN.fullmatch(token) and i + 1 < len(tokens) and _LABEL_NUMBER.match(tokens[i + 1]):
            sign, i = token, i + 1
            token = tokens[i]
        if _LABEL_NUMBER.match(token):
            unit = ''
            while i + 1 < len(tokens) and tokens[i + 1] in _LABEL_UNITS:
                unit, i = f'{unit}/{tokens[i + 1]}' if unit else tokens[i + 1], i + 1
            words.add(f'{last}{sign}{token}{unit}')
        elif token not in _LABEL_STOP_WORDS:
            last = token[:-1] if len(token) > 3 and token.endswith('s') and not _LABEL_SIGN.fullmatch(token) else token
            words.add(last)
        i += 1
    return ' '.join(sorted(words))


_COUNT = re.compile(r'\(\s*n\s*=\s*[\d.,\s]+\)', re.IGNORECASE)
_STUDY = re.compile(r'(?i)\b(?:study|trial)\s+([A-Z]{0,8}-?\d[\w-]*)')
_JOINER = re.compile(r'\s*(?:/|\+|,|\band\b)\s*')
_WORD = re.compile(r'[^\W\d_]+')


def population_key(text: str | None) -> str:
    """:py:func:`label_key` of a population or treatment with its patient count ``(n=…)`` removed."""
    return label_key(None if text is None else _COUNT.sub(' ', text))


def _own_name(text: str, at: int, substances: list[str]) -> tuple[str, int] | None:
    """The substance named or abbreviated (see :py:func:`abbreviates`) at ``at`` in ``text``, and where it ends."""
    for substance in sorted(substances, key=len, reverse=True):
        end = at + len(substance)
        if text.startswith(substance, at) and not text[end : end + 1].isalnum():
            return substance, end
    word = _WORD.match(text, at)
    own = [s for s in substances if word and abbreviates(word[0], s)]
    return (own[0], word.end()) if word and len(own) == 1 else None


def treatment_key(text: str | None, substances: list[str]) -> str:
    """:py:func:`population_key` of a treatment without the product's own substances that lead it.

    The leading run of own substance names or abbreviations, joined by ``/``, ``+``, ``,`` or ``and``, is dropped, so
    "pembrolizumab in combination with axitinib" keys as "In combination with axitinib". A wording made only of them
    ("IVA/TEZ/ELX-treated patients") keys as the substances it names. An own name later in the wording stays.
    """
    if text is None:
        return ''
    text = _COUNT.sub(' ', unicodedata.normalize('NFKC', text)).casefold().lstrip()
    named: set[str] = set()
    end, at = 0, 0
    while (name := _own_name(text, at, substances)) is not None:
        named.add(name[0])
        end = name[1]
        joiner = _JOINER.match(text, end)
        if joiner is None:
            break
        at = joiner.end()
    if not named:
        return label_key(text)
    return label_key(text[end:]) or ' '.join(sorted(named))


def study_of(quote: str | None) -> str | None:
    """The study or trial id the quote names ("study 445-102"), upper-cased, else None."""
    match = _STUDY.search(quote or '')
    return match[1].upper() if match else None
