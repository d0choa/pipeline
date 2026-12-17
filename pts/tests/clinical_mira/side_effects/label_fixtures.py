"""Context frames for the labelling and summary tests: a product ``P1`` and its regimen reads."""

import polars as pl

from pts.transformers.clinical_mira.side_effects.labels import label_contexts
from pts.transformers.clinical_mira.side_effects.layers import summary_frame

REGIMENS = {
    'emaProductNumber': pl.String,
    'hasDrugAloneData': pl.Boolean,
    'studiedWith': pl.String,
    'studiedWithPartners': pl.List(pl.String),
    'regimenColumns': pl.List(pl.String),
    'regimenReadError': pl.String,
}
TYPED = {
    'emaProductNumber': pl.String,
    'treatmentDescription': pl.String,
    'regimenType': pl.String,
    'regimenPartners': pl.List(pl.String),
    'regimenTypeError': pl.String,
}


def ctx(smpc: str, event_name: str = 'Nausea', **kw) -> dict:
    base = {
        'emaProductNumber': 'P1',
        'smpcId': f'P1#{smpc}',
        'page': int(smpc),
        'adverseEvent': event_name,
        'termCanonical': None,
        'assertion': 'observed',
        'frequencyWord': None,
        'frequencyPercent': None,
        'frequencyPrefix': None,
        'severity': None,
        'patientPopulation': None,
        'treatmentDescription': None,
        'tableLocation': None,
        'eventRole': 'reaction',
        'parentEvent': None,
        'source': 'unspecified',
        'evidenceQuote': f'quote {smpc}',
        'agreement': 1.0,
        'eventAgreement': 1.0,
        'documentUrl': 'u',
        'documentDate': '2026-01-02',
        'unitKeys': [f'key-P1-{smpc}'],
        'dose': None,
        'doseUnit': None,
    }
    return base | kw


def frame(rows: list[dict]) -> pl.DataFrame:
    return pl.DataFrame(
        rows,
        schema_overrides={
            'frequencyWord': pl.String,
            'frequencyPercent': pl.Float64,
            'termCanonical': pl.String,
            'patientPopulation': pl.String,
            'treatmentDescription': pl.String,
            'tableLocation': pl.String,
            'parentEvent': pl.String,
            'frequencyPrefix': pl.String,
            'severity': pl.String,
            'dose': pl.String,
            'doseUnit': pl.String,
        },
    )


def products(inn: str | None = None, alone: bool | None = None) -> pl.DataFrame:
    return pl.DataFrame(
        {'emaProductNumber': ['P1'], 'inn': [inn], 'hasDrugAloneData': [alone]},
        schema={'emaProductNumber': pl.String, 'inn': pl.String, 'hasDrugAloneData': pl.Boolean},
    )


def regimens(
    alone: bool | None = None,
    studied_with: str | None = None,
    partners: list[str] | None = None,
    error: str | None = None,
) -> pl.DataFrame:
    """The main-regimen read of ``P1``."""
    return pl.DataFrame(
        [
            {
                'emaProductNumber': 'P1',
                'hasDrugAloneData': alone,
                'studiedWith': studied_with,
                'studiedWithPartners': partners,
                'regimenColumns': None,
                'regimenReadError': error,
            }
        ],
        schema=REGIMENS,
    )


def typed(pairs: dict[str, tuple[str, list[str]]] | None = None) -> pl.DataFrame:
    """The typing pass of ``P1``: treatment to (regimenType, partners)."""
    rows = [
        {
            'emaProductNumber': 'P1',
            'treatmentDescription': t,
            'regimenType': k,
            'regimenPartners': p,
            'regimenTypeError': None,
        }
        for t, (k, p) in (pairs or {}).items()
    ]
    return pl.DataFrame(rows, schema=TYPED)


def labelled(
    rows: list[dict] | pl.DataFrame,
    *,
    inn: str | None = None,
    read: pl.DataFrame | None = None,
    types: dict[str, tuple[str, list[str]]] | None = None,
) -> pl.DataFrame:
    contexts = rows if isinstance(rows, pl.DataFrame) else frame(rows)
    return label_contexts(
        contexts, products(inn), read if read is not None else pl.DataFrame(schema=REGIMENS), typed(types)
    )


def summary(
    rows: list[dict] | pl.DataFrame,
    *,
    inn: str | None = None,
    read: pl.DataFrame | None = None,
    types: dict[str, tuple[str, list[str]]] | None = None,
    confidence_model: dict[str, float] | None = None,
) -> pl.DataFrame:
    """The summary of contexts labelled with the given read and typing pass (none by default)."""
    alone = None if read is None else read['hasDrugAloneData'][0]
    return summary_frame(labelled(rows, inn=inn, read=read, types=types), products(inn, alone), confidence_model)
