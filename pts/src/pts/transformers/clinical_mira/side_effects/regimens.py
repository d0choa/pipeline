"""Type the free-text treatment of a context into a regimen type and canonical partners, by rules."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Literal

import polars as pl
from pydantic import BaseModel

from pts.transformers.clinical_mira.side_effects.extract import run_records
from pts.transformers.clinical_mira.side_effects.schemas import MainRegimen, RegimenType, load_prompt
from pts.transformers.clinical_mira.side_effects.terms import abbreviates, severity_scope
from pts.transformers.clinical_mira.side_effects.units import UNIT_RENDER_VERSION, Unit
from pts.transformers.clinical_mira.staged_outputs import schema_digest

if TYPE_CHECKING:
    from otter.config.model import Config

RegimenPrompt = Literal['main_regimen', 'regimen_type', 'regimen_type_v2']
TYPING_PROMPT: RegimenPrompt = 'regimen_type_v2'
"""The typing pass's prompt; its text is part of each record's text, so a new prompt retypes."""
COMPARATOR = re.compile(r'^(comparator|placebo|control|active comparator)\b')
SEQUENCE = re.compile(r'\bfollowed by\b|\b(before|after|following|prior to)\b.*\b(hsct|transplant\w*)\b')
PROCEDURE_STEP = re.compile(
    r'\b(?:use\s+)?(?:before|after|following|prior to|followed by)(?:\s+and\s+(?:before|after))?\s+'
    r'(?:an?\s+|the\s+)?(?:allogeneic\s+|autologous\s+)?'
    r'(?:hsct|asct|(?:haematopoietic\s+|hematopoietic\s+)?stem[- ]cell\s+transplant\w*|transplant\w*)\b'
    r'(?:\s*\([^)]*\))?|\bmaintenance\b'
)
"""A procedure or phase the medicine is given around: no partner, so no sequence."""
ALONE = re.compile(r'monotherap|\balone\b|single[- ]agent')
POOLED = re.compile(
    r'regardless of the combination|overall clinical programme|\bpooled\b|across (all )?(indications|studies|regimens)'
)
RECEIVING = re.compile(r'\bpatients receiving\b')
# the drug alone and with others as alternatives, to the end of the clause
ALTERNATIVES = re.compile(
    r'(?:\b(?:alone|monotherapy|single[- ]agent)\s+(?:or|and)\s+(?:in\s+)?(?:combination|with)\b|\bwith or without\b)'
    r'[^);,]*'
)
FILLER = re.compile(r'\b(?:as|a)\b|[(),]')
PATIENTS = re.compile(
    r'^(?:(?:adult|paediatric|pediatric) )?patients (?:receiving|treated with|who received)\s+', re.IGNORECASE
)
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
TREATED = re.compile(r'^([a-z0-9/+ -]+?)[\s-]+treated(?:\s+(?:patients|subjects|adults|children))?$')
REPEATED_CUE = re.compile(r'^\s*(?:in combination with|combined with|with)\s+', re.IGNORECASE)
_AROMATASE_INHIBITORS = frozenset({'letrozole', 'anastrozole', 'exemestane'})
_ENDOCRINE = _AROMATASE_INHIBITORS | {'fulvestrant', 'tamoxifen'}
PARTNER_CLASSES: dict[str, frozenset[str]] = {
    'endocrine therapy': _ENDOCRINE,
    'endocrine': _ENDOCRINE,
    'hormonal therapy': _ENDOCRINE,
    'aromatase inhibitor': _AROMATASE_INHIBITORS,
    'aromatase inhibitors': _AROMATASE_INHIBITORS,
}
"""Class words the labels write for a partner (Ibrance "endocrine therapy"), to their member drugs."""


NOT_A_REGIMEN = re.compile(
    r'\b(?:very common|common|uncommon|very rare|rare|not known|frequency|frequencies|categor(?:y|ies)'
    r'|system organ class(?:es)?|soc|meddra|adverse (?:drug )?reactions?|table\s*[a-z]?\d+[a-z]?|n\s*=\s*[\d.,\s]+'
    r'|of|and|or|in|the|by)\b|[\W\d_]',
    re.IGNORECASE,
)
"""What a table's structure writes where a treatment could stand: bands, headings, counts, numbers, punctuation."""


def regimen_candidate(text: str | None) -> bool:
    """True for a text that may state a treatment.

    False for a frequency band or heading, a severity (see :py:func:`.terms.severity_scope`: ``Grade 3-4``,
    ``All grades``), a count (``N=909``), numbers or percentages, "System organ class", "Adverse reactions" or
    "MedDRA", and for text made only of those.
    """
    if text is None or severity_scope(text) != 'other':
        return False
    return NOT_A_REGIMEN.sub(' ', text).strip() != ''


ALONE_REACH = (6, 3)
"""How many words before and after ``alone``, ``monotherapy`` or ``single-agent`` the substance given alone may be."""


def _named(words: list[str], substance: str) -> bool:
    """True when ``words`` name the substance, or hold an abbreviation of it in capitals."""
    name = substance.lower().split()
    lower = [w.lower() for w in words]
    spelled = any(lower[i : i + len(name)] == name for i in range(len(lower)))
    return spelled or any(w.isupper() and abbreviates(w, substance) for w in words)


def component_alone(text: str, substances: list[str]) -> bool:
    """True when the text gives some but not all of a product's substances alone.

    The product has more than one substance. A substance is given alone when it is named, or abbreviated in capitals
    (see :py:func:`.terms.abbreviates`: Kaftrio "IVA"), within :py:data:`ALONE_REACH` words of ``alone``,
    ``monotherapy`` or ``single-agent``: Akynzeo "palonosetron alone", Orkambi "ivacaftor monotherapy", Kyinsu
    "monotherapy with subcutaneous semaglutide". The text must not name all the substances: Kaftrio's "IVA/TEZ/ELX in
    combination with IVA, … and IVA monotherapy" lists every regimen of the table.
    """
    if len(substances) < 2:
        return False
    words = re.findall(r'[^\W_]+', text)
    before, after = ALONE_REACH
    lower = [w.lower() for w in words]
    alone = [
        i
        for i, word in enumerate(lower)
        if word == 'alone' or word.startswith('monotherap') or (word == 'agent' and lower[i - 1 : i] == ['single'])
    ]
    given = {
        s
        for s in substances
        for i in alone
        if _named(words[max(0, i - before) : i], s) or _named(words[i + 1 : i + 1 + after], s)
    }
    named = {s for s in substances if _named(words, s)}
    return bool(given) and len(named | given) < len(substances)


_WHOLE_PRODUCT = re.compile(r'\b(?:the combination|fixed(?:-dose)? combination|combinate|this medicinal product)\b')


def names_a_component(text: str, substances: list[str], brands: list[str]) -> bool:
    """True when the text names some but not all of a fixed combination's substances, and not the product itself.

    The product has more than one substance; a brand, "the combination", "fixed combination", "combinate" or "this
    medicinal product" names the product. Akynzeo "Palonosetron:", "oral palonosetron", "intravenous palonosetron",
    "palonosetron 0.75 mg" are its component; "Netupitant and palonosetron combinate capsule" is the product.
    """
    if len(substances) < 2 or not text:
        return False
    lower = text.lower()
    branded = any(re.search(rf'(?<![\w-]){re.escape(b.lower())}(?![\w-])', lower) for b in brands if b)
    if branded or _WHOLE_PRODUCT.search(lower):
        return False
    words = re.findall(r'[^\W_]+', text)
    named = {s for s in substances if _named(words, s)}
    return 0 < len(named) < len(substances)


_LIST_SPLIT = re.compile(r',\s*(?:and\s+|or\s+)?|\s+(?:and|or)\s+')
_COMPARED = re.compile(r'\b(?:compared (?:to|with)|in addition to|than|versus|vs\.?)\b', re.IGNORECASE)
_LIST_CUE = re.compile(r'\b(?:in combination with|combined with|monotherapy|alone|single[- ]agent)\b', re.IGNORECASE)


def names_several_regimens(text: str | None) -> bool:
    """True when the text has two or more regimen cues and compares none (see :py:func:`listed_regimens`)."""
    return bool(text) and not _COMPARED.search(text or '') and len(_LIST_CUE.findall(text or '')) >= 2


def listed_regimens(text: str | None, substances: list[str]) -> list[str]:
    """The regimens a text lists, when it lists two or more; else empty.

    The text is split at commas and at ``and`` / ``or``; a regimen is a piece with a regimen cue (``in combination
    with``, ``monotherapy``, ``alone``, ``single-agent``) that names one of the product's substances, or abbreviates
    it in capitals. Kaftrio's Table 4 lead-in lists "IVA/TEZ/ELX in combination with IVA", "TEZ/IVA in combination
    with IVA" and "IVA monotherapy"; Revlimid's "lenalidomide in combination with melphalan and prednisone" is one.
    Each regimen has one cue, and a text comparing regimens lists none: Capecitabine's "capecitabine in combination
    treatment in addition to those seen with capecitabine monotherapy" is a table of combination reactions.
    """
    if not text or len(substances) == 0:
        return []
    if _COMPARED.search(text):
        return []
    pieces = [piece.strip(' .;:') for piece in _LIST_SPLIT.split(text)]
    listed = [
        piece
        for piece in pieces
        if len(_LIST_CUE.findall(piece)) == 1 and any(_named(re.findall(r'[^\W_]+', piece), s) for s in substances)
    ]
    return listed if len(listed) >= 2 else []


def canonical_partner(name: str) -> str:
    """Lower-case a drug name, dropping parentheticals, doses and arm wording."""
    text = re.sub(r'\([^)]*\)', ' ', name.lower())
    text = DOSE.sub(' ', text)
    text = re.sub(r'\s+', ' ', text).strip(' .,')
    while (stripped := TRAILING.sub('', text)) != text:
        text = stripped
    return text


def acronym_of(token: str, name: str) -> bool:
    """True when ``token`` is the initials of ``name``'s two or more words, a plural ``s`` ignored on both.

    Sustiva's NRTIs are nucleoside reverse transcriptase inhibitors; case is ignored.
    """
    words = [w for w in re.split(r'[\s-]+', name) if w]
    initials = ''.join(w[0] for w in words).casefold().removesuffix('s')
    return len(words) > 1 and token.casefold().removesuffix('s') == initials


def canonical_partners(partners: list[str], substances: list[str], main: list[str] | None) -> list[str]:
    """Sorted, unique partners, matched against the product's substances and its main regimen's partners ``main``.

    A token that :py:func:`abbreviates` exactly one of ``substances`` becomes it (Kaftrio IVA is ivacaftor); a class
    word of :py:data:`PARTNER_CLASSES` becomes the members it shares with ``main``, or stays when it shares none; an
    :py:func:`acronym_of` exactly one of ``main`` becomes it (Sustiva "PIs and/or NRTIs"). Any other partner is
    unchanged.
    """
    names: set[str] = set()
    for partner in partners:
        own = [s for s in substances if abbreviates(partner, s)]
        members = PARTNER_CLASSES.get(partner, frozenset()) & set(main or [])
        spelled = [m for m in main or [] if acronym_of(partner, m)]
        if len(own) == 1:
            names.add(own[0])
        elif members:
            names |= members
        elif len(spelled) == 1:
            names.add(spelled[0])
        else:
            names.add(partner)
    return sorted(names)


def brand_names(name: str | None) -> list[str]:
    """The names a product goes by besides its substances: its medicine name and its first word, lower case.

    "Trixeo Aerosphere" is ``['trixeo aerosphere', 'trixeo']``; a parenthesis is left out ("Myocet liposomal (previously
    Myocet)").
    """
    words = re.sub(r'\([^)]*\)', ' ', name or '').lower().split()
    return list(dict.fromkeys([' '.join(words), *words[:1]])) if words else []


def _partners(treatment: str, substances: list[str]) -> list[str] | None:
    """Drug names after the first combination cue; None when any is not a plain drug name.

    An alternative repeating the cue is a partner too: Revlimid "in combination with dexamethasone, or with melphalan
    and prednisone".
    """
    text = NOT_A_CUE.sub(' ', treatment)
    cue = COMBINATION.search(text)
    if cue is None:
        return None
    tail = CUT.split(text[cue.end() :])[0]
    names = []
    for part in SPLIT.split(tail):
        piece = REPEATED_CUE.sub('', part)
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


def pooled_partners(text: str, substances: list[str]) -> list[str]:
    """The partners a pool of studies names beside the product: every name a plain drug name, one the product's own.

    Revlimid "lenalidomide and dexamethasone (pooled MM-009 and MM-010)" is a pool of lenalidomide with
    dexamethasone; a parenthesis (the studies pooled) and the pool words are left out. Empty when the text names no
    other drug, or names anything but drugs ("pooled dataset from 3 randomised studies").
    """
    own = {canonical_partner(s) for s in substances} - {''}
    rest = POOLED.sub(' ', re.sub(r'\([^)]*\)', ' ', text.lower()))
    names = [canonical_partner(piece) for piece in SPLIT.split(PATIENTS.sub('', rest.strip())) if piece.strip()]
    plain = all(NAME.match(n) and not CLASS_WORDS.search(n) and not NON_DRUG & set(n.split()) for n in names)
    if not names or not plain or not set(names) & own:
        return []
    return sorted({n for n in names if n not in own})


def _treated_with_partners(text: str, own: set[str]) -> list[str] | None:
    """The partners of a "<drug>/<drug>-treated patients" text naming the product and other drugs, else None.

    Kalydeco "ivacaftor/tezacaftor/elexacaftor-treated patients" is ivacaftor with tezacaftor and elexacaftor. Every
    name must be a plain drug name, one of them the product's own; the product alone ("lenalidomide-treated
    patients") is left to the typing pass.
    """
    found = TREATED.match(text)
    if found is None:
        return None
    names = [canonical_partner(piece) for piece in SPLIT.split(found.group(1)) if piece.strip()]
    if not names or not all(NAME.match(n) and not CLASS_WORDS.search(n) for n in names) or not set(names) & own:
        return None
    partners = sorted({n for n in names if n not in own})
    return partners or None


def _alone_or_combination(text: str, own: set[str]) -> bool:
    """True when the treatment joins the drug alone and with others as alternatives, and names no other drug.

    Isentress "Raltegravir (alone or in combination with other ART)", "with or without dexamethasone". Outside the
    alternative, only the product's own substances may be named: "Combination with ipilimumab (with or without
    chemotherapy)" stays a combination.
    """
    if ALTERNATIVES.search(text) is None:
        return False
    rest = FILLER.sub(' ', PATIENTS.sub('', ALTERNATIVES.sub(' ', text)))
    if COMBINATION.search(NOT_A_CUE.sub(' ', rest)):
        return False
    return all(piece in own for piece in (canonical_partner(p) for p in SPLIT.split(rest)) if piece)


def type_regimen(
    treatment: str | None, substances: list[str], brands: Sequence[str] = ()
) -> tuple[str, list[str]] | None:
    """(regimenType, sorted canonical partners) of a treatment, or None when the rules cannot decide.

    ``brands`` are the product's medicine names (see :py:func:`brand_names`): a combination whose only partners are
    the product's own name names the product, not a regimen, so it is ``unstated`` (Tecartus "Adverse drug reactions
    identified with Tecartus").
    """
    decided = _type_regimen(treatment, substances)
    own_names = {n for b in brands for n in brand_names(b)}
    if decided is not None and decided[0] == 'combination' and own_names and set(decided[1]) <= own_names:
        return 'unstated', []
    return decided


def _type_regimen(treatment: str | None, substances: list[str]) -> tuple[str, list[str]] | None:
    if treatment is None:
        return 'unstated', []
    text = treatment.lower().strip()
    if COMPARATOR.search(text):
        return 'comparator', []
    if POOLED.search(text):
        return 'pooled', []
    own = {canonical_partner(s) for s in substances} - {''}
    if SEQUENCE.search(text):
        return _sequence(text, own)
    if _alone_or_combination(text, own):
        return 'pooled', []
    if (treated := _treated_with_partners(text, own)) is not None:
        return 'combination', treated
    has_cue = COMBINATION.search(NOT_A_CUE.sub(' ', text)) is not None
    if ALONE.search(text):
        return None if has_cue else ('alone', [])
    pieces = [canonical_partner(piece) for piece in SPLIT.split(PATIENTS.sub('', text))]
    if own and all(piece in own for piece in pieces):
        return 'alone', []
    if not has_cue:
        return ('pooled', []) if RECEIVING.search(text) else None
    partners = _partners(treatment, substances)
    return None if partners is None else ('combination', partners)


def _sequence(text: str, own: set[str]) -> tuple[str, list[str]] | None:
    """A ``sequence``, unless what comes before or after the medicine is a procedure or a phase, not a drug.

    "followed by docetaxel" is a sequence. A procedure (ASCT, allogeneic HSCT) or a phase ("maintenance") is no
    partner: Opdivo "nivolumab use before and after allogeneic HSCT" and Revlimid "lenalidomide maintenance after
    ASCT" name the medicine alone; a text left naming nothing is left to the typing pass.
    """
    rest = PROCEDURE_STEP.sub(' ', text)
    if rest == text:
        return 'sequence', []
    if SEQUENCE.search(rest):
        return 'sequence', []
    pieces = [canonical_partner(piece) for piece in SPLIT.split(PATIENTS.sub('', rest)) if piece.strip()]
    if own and pieces and all(piece in own for piece in pieces):
        return 'alone', []
    return None


REGIMEN_MODEL = 'side_effects_regimen'

TYPING_MODEL = 'side_effects_regtype'
# names of the models in the record store
REGIMEN_EFFORT = 'low'
REGIMEN_MAX_TOKENS = 1000
HAIKU = 'claude-haiku-5-5'
MAX_TABLE_UNITS = 5
INN_SPLIT = re.compile(r';| / ')


def product_brands(products: pl.DataFrame) -> dict[str, list[str]]:
    """Each product's ``medicineName`` as a list; empty when ``products`` has no such column."""
    if 'medicineName' not in products.columns:
        return {}
    return {n: [name] if name else [] for n, name in products.select('emaProductNumber', 'medicineName').iter_rows()}


def _substances(inn: str | None) -> list[str]:
    return [s.strip().lower() for s in INN_SPLIT.split(inn or '') if s.strip()]


def regimen_revision(
    model: str,
    system_prompt: str,
    response_model: type[BaseModel],
    *,
    effort: str = REGIMEN_EFFORT,
    max_tokens: int = REGIMEN_MAX_TOKENS,
) -> str:
    """The sha256 hex of what shapes an answer: the schema digest, prompt, model, effort and token cap."""
    document = json.dumps(
        {
            'schema': schema_digest(response_model),
            'prompt': system_prompt,
            'model': model,
            'render_version': UNIT_RENDER_VERSION,
            'effort': effort,
            'max_tokens': max_tokens,
        },
        sort_keys=True,
    )
    return hashlib.sha256(document.encode('utf-8')).hexdigest()


def _main_regimen_inputs(units: list[Unit], contexts: pl.DataFrame) -> dict[str, list[Unit]]:
    """Per product with a treatment context, its first unit and up to five table units, in page order."""
    treated = set(contexts.filter(pl.col('treatmentDescription').is_not_null())['emaProductNumber'])
    table_pages = {
        (row['emaProductNumber'], row['smpcId'], row['page'])
        for row in contexts
        .filter(pl.col('tableLocation').is_not_null())
        .select('emaProductNumber', 'smpcId', 'page')
        .unique()
        .to_dicts()
    }
    by_product: dict[str, list[Unit]] = {}
    for unit in sorted(units, key=lambda u: (u.smpc_id, u.page)):
        by_product.setdefault(unit.ema_product_number, []).append(unit)
    inputs: dict[str, list[Unit]] = {}
    for product, product_units in by_product.items():
        if product not in treated:
            continue
        first = product_units[0]
        tables = [u for u in product_units[1:] if (product, u.smpc_id, u.page) in table_pages][:MAX_TABLE_UNITS]
        inputs[product] = [first, *tables]
    return inputs


def _main_regimen_content(substances: list[str], pages: list[Unit]) -> list[dict]:
    parts = [f'Active substances: {"; ".join(substances) or "unknown"}']
    parts.extend(f'--- Page {unit.page} ---\n{unit.page_text}' for unit in pages)
    return [{'type': 'text', 'text': '\n\n'.join(parts)}]


def _run(
    contents: dict[str, list[dict]],
    *,
    response_model: type[BaseModel],
    prompt: RegimenPrompt,
    record_model: str,
    batch_tag: str,
    store_uri: str,
    snapshot: str,
    config: Config,
    client: Any,
) -> tuple[dict[str, str], dict[str, str]]:
    system_prompt = load_prompt(prompt)
    revision = regimen_revision(HAIKU, system_prompt, response_model)
    if not contents:
        return {}, {}
    return run_records(
        contents,
        response_model=response_model,
        system_prompt=system_prompt,
        revision=revision,
        model=HAIKU,
        effort=REGIMEN_EFFORT,
        max_tokens=REGIMEN_MAX_TOKENS,
        record_model=record_model,
        batch_name=f'{batch_tag}-{snapshot}-{revision[:16]}',
        run_tag=f'{snapshot}-{batch_tag.removeprefix("side_effects_")}',
        store_uri=store_uri,
        config=config,
        client=client,
    )


def _revision_of(prompt: RegimenPrompt, response_model: type[BaseModel]) -> str:
    return regimen_revision(HAIKU, load_prompt(prompt), response_model)


def read_main_regimens(
    units: list[Unit],
    products: pl.DataFrame,
    contexts: pl.DataFrame,
    *,
    store_uri: str,
    snapshot: str,
    config: Config,
    client: Any = None,
) -> pl.DataFrame:
    """Read, per product with a treatment context, what the rates of its section 4.8 are for.

    Claude reads the product's first unit and up to five of its units with a table (``tableLocation`` on one of the
    page's contexts), by ``page_text``.

    Returns:
        pl.DataFrame: One row per product read, with ``emaProductNumber``, ``hasDrugAloneData``, ``studiedWith``
        (null when there are drug-alone data), ``studiedWithPartners``, ``regimenColumns`` and ``regimenReadError``
        (null on success; the fields are null on error).

    Raises:
        ComputeAborted: If there is something to read, no client is given and the workspace id variable is unset.
    """
    inputs = _main_regimen_inputs(units, contexts)
    inn = dict(zip(products['emaProductNumber'], products['inn'], strict=True))
    revision = _revision_of('main_regimen', MainRegimen)
    contents: dict[str, list[dict]] = {}
    texts: dict[str, str] = {}
    for product, pages in inputs.items():
        content = _main_regimen_content(_substances(inn.get(product)), pages)
        where = ','.join(sorted(unit.unit_key for unit in pages))
        digest = hashlib.sha256(content[0]['text'].encode('utf-8')).hexdigest()[:16]
        texts[product] = f'{product}|{where}|{digest}|main_regimen={revision[:16]}'
        contents[texts[product]] = content
    outputs, errors = _run(
        contents,
        response_model=MainRegimen,
        prompt='main_regimen',
        record_model=REGIMEN_MODEL,
        batch_tag='side_effects_regimen',
        store_uri=store_uri,
        snapshot=snapshot,
        config=config,
        client=client,
    )
    rows = []
    for product in inputs:
        text = texts[product]
        read = MainRegimen.model_validate_json(outputs[text]) if text in outputs else None
        rows.append({
            'emaProductNumber': product,
            'hasDrugAloneData': read.has_drug_alone_data if read else None,
            'studiedWith': None if read is None or read.has_drug_alone_data else read.main_regimen,
            'studiedWithPartners': [canonical_partner(p) for p in read.partners] if read else None,
            'regimenColumns': read.regimen_columns if read else None,
            'regimenReadError': None if read else errors.get(text, 'failed'),
        })
    return pl.DataFrame(
        rows,
        schema={
            'emaProductNumber': pl.String,
            'hasDrugAloneData': pl.Boolean,
            'studiedWith': pl.String,
            'studiedWithPartners': pl.List(pl.String),
            'regimenColumns': pl.List(pl.String),
            'regimenReadError': pl.String,
        },
    )


LEVEL_TEXTS = ('treatmentDescription', 'footnoteText', 'columnText', 'captionText', 'headingText', 'sectionText')
"""The context columns holding the text each level states, nearest first (``row`` is ``treatmentDescription``)."""
DEFAULT_TEXTS = ('mainRegimenText', 'indicationText')
"""The label defaults' texts (see :py:func:`.scopes.label_defaults`)."""
TEXTS_SCHEMA = pl.Schema({'emaProductNumber': pl.String, 'text': pl.String})


def regimen_texts(contexts: pl.DataFrame, defaults: pl.DataFrame | None = None) -> pl.DataFrame:
    """The distinct ``(emaProductNumber, text)`` pairs of every level's text that pass :py:func:`regimen_candidate`.

    The levels are :py:data:`LEVEL_TEXTS` and every text of ``rowFootnotes`` on ``contexts``, and the
    :py:data:`DEFAULT_TEXTS` of ``defaults``; a column either lacks is skipped. Pairs keep their first order: level by
    level, then row by row.
    """
    columns = [contexts.select('emaProductNumber', pl.col(c).alias('text')) for c in LEVEL_TEXTS if c in contexts]
    if 'rowFootnotes' in contexts.columns:
        notes = contexts.select('emaProductNumber', pl.col('rowFootnotes').list.eval(pl.element().struct.field('text')))
        columns.insert(min(1, len(columns)), notes.explode('rowFootnotes').rename({'rowFootnotes': 'text'}))
    if defaults is not None:
        columns += [
            defaults.select('emaProductNumber', pl.col(c).alias('text')) for c in DEFAULT_TEXTS if c in defaults
        ]
    if not columns:
        return pl.DataFrame(schema=TEXTS_SCHEMA)
    texts = pl.concat([c.cast(dict(TEXTS_SCHEMA)) for c in columns]).filter(pl.col('text').is_not_null())
    return texts.filter(
        pl.col('text').map_elements(regimen_candidate, return_dtype=pl.Boolean, skip_nulls=True)
    ).unique(maintain_order=True)


def type_regimens(
    pairs: pl.DataFrame,
    products: pl.DataFrame,
    *,
    store_uri: str,
    snapshot: str,
    config: Config,
    client: Any = None,
) -> pl.DataFrame:
    """Type each ``(emaProductNumber, text)`` of ``pairs``: by the rules where they decide, else by Claude.

    ``pairs`` come from :py:func:`regimen_texts`. A text is typed as a context's treatment was before, with the same
    record text, so a stored typing is reused whatever level states the text.

    Returns:
        pl.DataFrame: One row per pair, with ``regimenType`` and ``regimenPartners``; null when the rules miss and the
        request failed, then ``regimenTypeError`` is the error.

    Raises:
        ComputeAborted: If there is something to type, no client is given and the workspace id variable is unset.
    """
    pairs = pairs.filter(pl.col('text').is_not_null()).select('emaProductNumber', 'text').unique(maintain_order=True)
    inn = dict(zip(products['emaProductNumber'], products['inn'], strict=True))
    brands = product_brands(products)
    revision = _revision_of(TYPING_PROMPT, RegimenType)
    decided: dict[tuple[str, str], tuple[str, list[str]]] = {}
    contents: dict[str, list[dict]] = {}
    texts: dict[tuple[str, str], str] = {}
    for product, treatment in pairs.iter_rows():
        substances = _substances(inn.get(product))
        if (result := type_regimen(treatment, substances, brands.get(product, []))) is not None:
            decided[product, treatment] = result
            continue
        text = f'{product}|{"; ".join(substances)}|{treatment}|regtype={revision[:16]}'
        texts[product, treatment] = text
        contents[text] = [
            {
                'type': 'text',
                'text': f'Active substances: {"; ".join(substances) or "unknown"}\nTreatment: {treatment}',
            }
        ]
    outputs, errors = _run(
        contents,
        response_model=RegimenType,
        prompt=TYPING_PROMPT,
        record_model=TYPING_MODEL,
        batch_tag='side_effects_regtype',
        store_uri=store_uri,
        snapshot=snapshot,
        config=config,
        client=client,
    )
    rows = []
    for key in pairs.iter_rows():
        error = None
        if key in decided:
            kind, partners = decided[key]
        elif texts[key] in outputs:
            answer = RegimenType.model_validate_json(outputs[texts[key]])
            own = {canonical_partner(s) for s in _substances(inn.get(key[0]))}
            kind = answer.regimen_type
            partners = sorted({c for p in answer.partners if (c := canonical_partner(p)) and c not in own})
        else:
            kind, partners = None, None
            error = errors.get(texts[key], 'failed')
        rows.append({
            'emaProductNumber': key[0],
            'text': key[1],
            'regimenType': kind,
            'regimenPartners': partners,
            'regimenTypeError': error,
        })
    return pl.DataFrame(
        rows,
        schema={
            'emaProductNumber': pl.String,
            'text': pl.String,
            'regimenType': pl.String,
            'regimenPartners': pl.List(pl.String),
            'regimenTypeError': pl.String,
        },
    )
