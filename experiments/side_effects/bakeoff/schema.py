# Copied unchanged from the safety2 prototype (src/safety2/adverse_event_schema.py), so the bake-off is scored
# like its baseline.
from pydantic import BaseModel, Field


class AdverseEventContext(BaseModel):
    frequency_percent: str | None = Field(
        default=None,
        description=(
            "Explicit percentage frequency associated with this adverse event in this context, as a"
            "number without the '%' sign, for example '35', '12.7'. "
            "Use together with frequency_unit set to '%' and the frequency_prefix to set any "
            "comparator present such as '≥'."
            "Fraction notation (a '/' between two numbers, such as '≥ 1/10') is never valid here. "
            "Do not convert counts or patient totals into a percentage. Do not infer a percentage from a "
            "linguistic frequency category. Return null if no explicit percentage is stated."
        )
    )
    frequency_prefix: str | None = Field(
        default=None,
        description=(
            "Comparator qualifier for the frequency_percent, such as (≥, >, ≤, <) if explicitly statet."
            "For example if '≥ 20' is present, the comparator prefixes (≥, >, ≤, <) goes in this field."
            "Return null if no explicit comparator prefix is stated"
        )
    )
    frequency_unit: str | None = Field(
        default=None,
        description=(
            "Unit for frequency_percent, for example '%'. Return null if frequency_percent is null."
        )
    )
    frequency_word: str | None = Field(
        default=None,
        description=(
            "Linguistic frequency category explicitly associated with this adverse event in this context, "
            "such as 'very common', 'common', 'uncommon', 'rare', 'very rare', or 'not known'. "
            "For phrases such as 'most commonly reported', or 'the most common', leave this field blank."
            "Only extract this if the wording appears explicitly in the source"
            "Do not infer a linguistic category from percentages, counts, thresholds, or regulatory conventions. "
            "Return null if no linguistic frequency category is explicitly stated."
        )
    )
    severity: str | None = Field(
        default=None,
        description=(
            "Severity explicitly associated with this adverse event in this context, "
            "such as 'any grade', 'all grades', 'grade 3', 'grade 4', 'serious', 'mild'"
            "Return null if severity is not explicitly stated."
        )
    )
    dose: str | None = Field(
        default=None,
        description=(
            "Numeric drug dose amount explicitly associated with this adverse event in this context, "
            "such as '10 mg/kg'. Do not include 'placebo' as dose. Return null if dose is not explicitly stated."
        )
    )
    dose_unit: str | None = Field(
        default=None,
        description=(
            "Unit and/or dosing-frequency text accompanying the numeric dose value in this context, "
            "such as 'mg', 'mg/kg', or 'mg once daily'. Return null if dose is not explicitly stated or "
            "has no unit."
        )
    )
    treatment_description: str | None = Field(
        default=None,
        description=(
            "Optional description of the drug treatment context this adverse event (and its frequency) "
            "is explicitly reported against — a placebo or comparator group, a combination-therapy "
            "regimen involving the drug of interest, or a pooled/overall-population reference. "
            "Use exact wording from the source when possible, for example 'placebo', "
            "'Palbociclib plus letrozole or fulvestrant', 'Comparator arms (letrozole or fulvestrant)', "
            "'valproate combination therapy with olanzapine'"
            "Return null if no treatment context is explicitly stated."
        )
    )
    table_location: str | None = Field(
        default=None,
        description=(
            'Optional table provenance for this context, such as the row label, column header, '
            'table title, footnote marker, or a short row/column description. Use this when the '
            'source is a table and the context comes from a specific cell or row/column combination. '
            'Return null if the context is not from a table.'
        )
    )
    evidence_quote: str | None = Field(
        default=None,
        description=(
            'Exact verbatim span copied from the input text that supports this adverse event context, '
            'including table cell text, row labels, column headers, and footnotes when relevant. '
            'Return null if no concise supporting quote is available.'
        )
    )


class AdverseEvent(BaseModel):
    adverse_event: str | None = Field(
        default=None,
        description='Name of the adverse side effect. Return null if not available.'
    )
    contexts: list[AdverseEventContext] | None = Field(
        default=None,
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
            'Include uncommon, rare, and very rare events when explicitly stated. '
            'Return null if no context is available.'
        )
    )


class AdverseEventExtraction(BaseModel):
    adverse_events: list[AdverseEvent] | None = Field(
        default=None,
        description='List of adverse events identified in the source text. Return null if not available.'
    )
