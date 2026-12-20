"""Response schemas of the side-effect extraction and its judge, and their packaged prompts."""

from importlib import resources
from typing import Literal

from pydantic import BaseModel, Field

ExtractPrompt = Literal[
    'extract_v2', 'extract_v3', 'extract_v4', 'extract_v5', 'extract_v6', 'extract_v7', 'extract_v8'
]
"""The packaged extraction prompts."""
PROMPTS_PACKAGE = 'pts.transformers.clinical_mira.side_effects.prompts'


class SideEffectContext(BaseModel):
    """One reported frequency, severity, dose or patient group of a side effect."""

    frequency_percent: str | None = Field(
        default=None,
        description=(
            'Explicit percentage frequency associated with this adverse event in this context, as a'
            "number without the '%' sign, for example '35', '12.7'. "
            "Use together with frequency_unit set to '%' and the frequency_prefix to set any "
            "comparator present such as '≥'."
            "Fraction notation (a '/' between two numbers, such as '≥ 1/10') is never valid here. "
            'Do not convert counts or patient totals into a percentage. Do not infer a percentage from a '
            'linguistic frequency category. Return null if no explicit percentage is stated.'
        ),
    )
    frequency_prefix: str | None = Field(
        default=None,
        description=(
            'Comparator qualifier for the frequency_percent, such as (≥, >, ≤, <) if explicitly statet.'
            "For example if '≥ 20' is present, the comparator prefixes (≥, >, ≤, <) goes in this field."
            'Return null if no explicit comparator prefix is stated'
        ),
    )
    frequency_unit: str | None = Field(
        default=None,
        description=("Unit for frequency_percent, for example '%'. Return null if frequency_percent is null."),
    )
    frequency_word: str | None = Field(
        default=None,
        description=(
            'Linguistic frequency category explicitly associated with this adverse event in this context, '
            "such as 'very common', 'common', 'uncommon', 'rare', 'very rare', or 'not known'. "
            "For phrases such as 'most commonly reported', or 'the most common', leave this field blank."
            'Only extract this if the wording appears explicitly in the source'
            'Do not infer a linguistic category from percentages, counts, thresholds, or regulatory conventions. '
            'Return null if no linguistic frequency category is explicitly stated.'
        ),
    )
    severity: str | None = Field(
        default=None,
        description=(
            'Severity explicitly associated with this adverse event in this context, '
            "such as 'any grade', 'all grades', 'grade 3', 'grade 4', 'serious', 'mild'"
            'Return null if severity is not explicitly stated.'
        ),
    )
    dose: str | None = Field(
        default=None,
        description=(
            'Numeric drug dose amount explicitly associated with this adverse event in this context, '
            "such as '10 mg/kg'. Do not include 'placebo' as dose. Return null if dose is not explicitly stated."
        ),
    )
    dose_unit: str | None = Field(
        default=None,
        description=(
            'Unit and/or dosing-frequency text accompanying the numeric dose value in this context, '
            "such as 'mg', 'mg/kg', or 'mg once daily'. Return null if dose is not explicitly stated or "
            'has no unit.'
        ),
    )
    treatment_description: str | None = Field(
        default=None,
        description=(
            'Optional description of the drug treatment context this adverse event (and its frequency) '
            'is explicitly reported against — a placebo or comparator group, a combination-therapy '
            'regimen involving the drug of interest, or a pooled/overall-population reference. '
            "Use exact wording from the source when possible, for example 'placebo', "
            "'Palbociclib plus letrozole or fulvestrant', 'Comparator arms (letrozole or fulvestrant)', "
            "'valproate combination therapy with olanzapine'"
            'Return null if no treatment context is explicitly stated.'
        ),
    )
    table_location: str | None = Field(
        default=None,
        description=(
            'Optional table provenance for this context, such as the row label, column header, '
            'table title, footnote marker, or a short row/column description. Use this when the '
            'source is a table and the context comes from a specific cell or row/column combination. '
            'Return null if the context is not from a table.'
        ),
    )
    evidence_quote: str | None = Field(
        default=None,
        description=(
            'Exact verbatim span copied from the input text that supports this adverse event context, '
            'including table cell text, row labels, column headers, and footnotes when relevant. '
            'Return null if no concise supporting quote is available.'
        ),
    )
    patient_population: str | None = Field(
        default=None,
        description=(
            'Patient group this context is reported for, using the source wording, for example '
            "'paediatric patients', 'patients with renal impairment', 'elderly'. "
            'Return null if no patient group is explicitly stated.'
        ),
    )
    source: Literal['clinical_trial', 'postmarketing', 'unspecified'] = Field(
        description=(
            "Where the source reports this context from: 'clinical_trial' for clinical-trial data, "
            "'postmarketing' for post-marketing experience or spontaneous reports, "
            "'unspecified' when the subsection does not say."
        ),
    )


class SideEffect(BaseModel):
    """One adverse event named in the section, with its assertion and contexts."""

    adverse_event: str = Field(
        description='Name of the adverse side effect, using the wording of the source.',
    )
    term_canonical: str | None = Field(
        default=None,
        description=(
            'Plain standard name of the adverse event when the source wording is an abbreviation, '
            "a variant spelling or a longer phrase, for example 'Nausea' for 'nausea (feeling sick)'. "
            'Return null if the source wording is already the standard name.'
        ),
    )
    assertion: Literal[
        'observed', 'negated', 'hypothetical', 'class_effect', 'animal', 'placebo_only', 'other_product'
    ] = Field(
        description=(
            'How the source asserts this event for this medicine. '
            "'observed': stated as an adverse reaction seen with this medicine. "
            "'negated': stated as not occurring. "
            "'hypothetical': a possible or theoretical risk, or one to watch for, without observed cases. "
            "'class_effect': attributed to the pharmacological class, not to this medicine. "
            "'animal': seen only in animal studies. "
            "'placebo_only': seen only in the placebo or comparator group. "
            "'other_product': stated about another medicine, formulation or product."
        ),
    )
    role: Literal['reaction', 'manifestation', 'grouping'] = Field(
        default='reaction',
        description=(
            "'reaction': an adverse reaction of the medicine. "
            "'manifestation': a sign or symptom the text lists as a manifestation of another reaction; "
            'name that reaction in parent_event. '
            "'grouping': a grouping phrase the text presents as a reaction of the medicine, such as "
            "'infections' or 'haematologic adverse reactions'."
        ),
    )
    parent_event: str | None = Field(
        default=None,
        description=(
            "For role 'manifestation', the adverse reaction the text lists this sign or symptom under, "
            'using its wording in the source; the reaction itself is extracted too with role reaction. '
            'Return null for any other role.'
        ),
    )
    contexts: list[SideEffectContext] = Field(
        description=(
            'One or more contexts for this adverse event. Use multiple entries when the same event '
            'has different numeric frequencies, linguistic frequencies, severities, doses, patient '
            'groups, evidence quotes, or table locations. When the source is a table, '
            'preserve each relevant row/column combination as its own context rather than merging columns, '
            'and populate table_location with the row label, column header, or other table provenance if available. '
            'Record frequency only when explicitly stated. '
            'Do not infer frequency categories from numeric values. '
            'Do not extract side effects that are only mentioned as unknown, not studied, not measured, unavailable, '
            'unassessed, or not reported as adverse reactions. '
            'Include uncommon, rare, and very rare events when explicitly stated.'
        ),
    )


class SideEffectExtraction(BaseModel):
    """The side effects extracted from one page unit."""

    adverse_events: list[SideEffect] = Field(
        description='List of adverse events identified in the source text. Return an empty list if there are none.',
    )


class SideEffectContextV8(SideEffectContext):
    """A context of schema v8: v7's, with the table structure the page writes around it."""

    treatment_description: str | None = Field(
        default=None,
        description=(
            'The drug treatment this adverse event (and its frequency) is reported for, as the page writes it: the '
            'drug given alone, a combination-therapy regimen involving the drug of interest, a placebo or comparator '
            'group, or a pooled/overall-population reference. Take it from the context itself, else from the table '
            'caption, the column header, the section heading or the sentence that introduces the table or list; it '
            'applies to every row of that table on every page. '
            "For example 'capecitabine monotherapy', 'SPRYCEL used as single-agent therapy', "
            "'lenalidomide maintenance therapy', 'Atezolizumab monotherapy', 'Nivolumab monotherapy', 'placebo', "
            "'Palbociclib plus letrozole or fulvestrant', 'Comparator arms (letrozole or fulvestrant)'. "
            "One component of a fixed combination given alone, such as 'palonosetron alone', is not the product "
            'alone. Return null if no treatment is stated.'
        ),
    )
    table_number: str | None = Field(
        default=None,
        description=(
            "The number of the table the context comes from, as the page writes it, for example 'Table 2'. "
            "For a table continued from the context page, that page's number. Return null if the table has no "
            'number or the context is not from a table.'
        ),
    )
    table_caption: str | None = Field(
        default=None,
        description=(
            "The table's title as the page writes it, else the sentence or heading that introduces the table or "
            'list. For a continued table, take it from the context page. Return null if there is none.'
        ),
    )
    column_header: str | None = Field(
        default=None,
        description=(
            'The heading of the column the value sits in (the arm, dose, population or grade), as the page writes '
            'it. Return null if the context is not from a table column.'
        ),
    )
    row_marks: list[str] = Field(
        default=[],
        description=(
            "The footnote markers attached to the row or term ('*', '†', 'a', '1', superscripts), as the page "
            'writes them. Empty when there are none.'
        ),
    )
    term_as_written: str | None = Field(
        default=None,
        description=(
            'The term as the page prints it, whenever adverse_event differs from it: the term was split from a '
            "joined term (for example 'nausea/vomiting') or a condition was moved to another field. Null otherwise."
        ),
    )


class SideEffectV8(SideEffect):
    """An adverse event of schema v8."""

    contexts: list[SideEffectContextV8] = Field(  # ty: ignore[incompatible-attribute-override] -- v8 contexts are v7's
        description=SideEffect.model_fields['contexts'].description
    )


class Footnote(BaseModel):
    """A footnote on the page, as the page writes it."""

    marker: str = Field(description="The footnote's marker, for example '*', '†', 'a' or '1'.")
    text: str = Field(description="The footnote's text, without its marker.")
    table_number: str | None = Field(
        default=None, description="The number of the table the footnote belongs to, for example 'Table 2'; else null."
    )


class ScopeStatement(BaseModel):
    """A sentence, heading or caption that says which treatment or source a part of the section comes from."""

    text: str = Field(description='The sentence, heading or caption as the page writes it.')
    treatment: str | None = Field(description='The treatment it names, as the page writes it; else null.')
    source: Literal['clinical_trial', 'postmarketing'] | None = Field(
        description="'clinical_trial' or 'postmarketing' when it names where the data come from; else null."
    )
    applies_to: str = Field(
        description=(
            "What it covers: a table number ('Table 2'), 'following text' (until the next heading of the same "
            "level) or 'section' (the whole section)."
        )
    )


class SideEffectExtractionV8(BaseModel):
    """The side effects, footnotes and scope statements extracted from one page unit."""

    adverse_events: list[SideEffectV8] = Field(
        description='List of adverse events identified in the source text. Return an empty list if there are none.',
    )
    footnotes: list[Footnote] = Field(
        default=[],
        description='Every footnote on the page, whether or not a row on the page carries its marker, in page order.',
    )
    scope_statements: list[ScopeStatement] = Field(
        default=[],
        description=(
            'Every sentence, heading or caption on the page that says which treatment or source the text after it, '
            'or a named table, comes from, in page order.'
        ),
    )


def extraction_schema(prompt: ExtractPrompt) -> type[BaseModel]:
    """The response schema of the extraction ``prompt``."""
    schemas: dict[str, type[BaseModel]] = {
        **dict.fromkeys(
            ('extract_v2', 'extract_v3', 'extract_v4', 'extract_v5', 'extract_v6', 'extract_v7'), SideEffectExtraction
        ),
        'extract_v8': SideEffectExtractionV8,
    }
    if prompt not in schemas:
        raise ValueError(f'unknown extraction prompt: {prompt!r}')
    return schemas[prompt]


class JudgeVerdict(BaseModel):
    """A judge's answer on whether one event is stated as an adverse reaction on a page."""

    verdict: Literal['yes', 'no', 'unclear']
    reason: str = Field(description='One sentence justifying the verdict.')


RegimenTypeName = Literal['alone', 'combination', 'sequence', 'pooled', 'comparator', 'unstated']


class MainRegimen(BaseModel):
    """What the rates of a label's section 4.8 are for: the drug alone, or a regimen."""

    has_drug_alone_data: bool = Field(description='True when the label gives rates for the drug given alone.')
    main_regimen: str | None = Field(
        description='Without drug-alone rates, the regimen the rates are for, as "with" and its partners; else null.'
    )
    partners: list[str] = Field(description='Names of the other drugs in that regimen; empty when none.')
    regimen_columns: list[str] = Field(
        description='The table column headings or captions that name a regimen; empty when there are none.'
    )


class RegimenType(BaseModel):
    """The type of one treatment string and the partner drugs it names."""

    regimen_type: RegimenTypeName
    partners: list[str] = Field(description='Lower-case names of the other drugs given with the product; else empty.')


class Indication(BaseModel):
    """Whether a label's section 4.1 indicates the medicine only in combination, and with what, or only alone."""

    combination_only: bool = Field(
        description='True when every indication is in combination with other named drugs; false when any is not.'
    )
    regimen: str | None = Field(description='When combination_only, the regimen as "with" and its partners; else null.')
    partners: list[str] = Field(description='When combination_only, the names of the partner drugs; else empty.')
    monotherapy_only: bool = Field(
        default=False, description='True when every indication is for the medicine given alone; false otherwise.'
    )


def load_prompt(
    name: ExtractPrompt | Literal['judge', 'main_regimen', 'regimen_type', 'regimen_type_v2', 'indication'],
) -> str:
    """Return a packaged system prompt."""
    return (resources.files(PROMPTS_PACKAGE) / f'{name}.txt').read_text(encoding='utf-8')
