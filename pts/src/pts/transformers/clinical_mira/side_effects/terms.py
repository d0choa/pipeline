"""Normalise adverse-event terms: a display label and a merge key that ignore marker and spelling variants."""

import re
import unicodedata

_SEE = re.compile(r'\s*\((?:see|refer to)[^)]*\)\s*$', re.IGNORECASE)
_MARKERS = re.compile(r'[*†‡§#¶¹²³⁴⁵⁶⁷⁸⁹⁰]+$')
_GLUED_DIGITS = re.compile(r'(?<=[a-z]{3})\d{1,2}$', re.IGNORECASE)
_ABBREVIATION_IN_PARENTHESES = re.compile(r'\s*\([A-Z0-9-]{2,8}\)$')
_PLURAL_SUFFIX = re.compile(r'\(s\)$')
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
}
_NOT_PLURAL_ENDINGS = ('ss', 'us', 'is', 'es')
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


def event_key(term: str) -> str:
    """The merge key of a term: its sorted content words, so spelling, order and plural variants share it."""
    text = _ABBREVIATION_IN_PARENTHESES.sub('', display_term(term))
    text = _PLURAL_SUFFIX.sub('', text.casefold().replace('-', ' '))
    for pattern, replacement in _UK_SPELLING:
        text = pattern.sub(replacement, text)
    text = ' '.join(ABBREVIATIONS.get(token, token) for token in text.split())
    text = _LEADING_SITE.sub(r'\1 site \2', _SITE.sub(r'\2 site \1', text))
    tokens = [token.rstrip(':') or token for token in text.split()]
    if tokens and len(tokens[-1]) > 4 and tokens[-1].endswith('s') and not tokens[-1].endswith(_NOT_PLURAL_ENDINGS):
        tokens[-1] = tokens[-1][:-1]
    words = (_DIRECTION.get(token, token) for token in tokens if token not in _FUNCTION_WORDS)
    return ' '.join(sorted(words))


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
