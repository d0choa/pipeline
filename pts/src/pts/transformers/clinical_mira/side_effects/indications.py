"""Read a label's section 4.1 for a medicine indicated only in combination, and the regimen it names."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Any

import polars as pl

from pts.transformers.clinical_mira.side_effects.extract import run_records
from pts.transformers.clinical_mira.side_effects.regimens import (
    HAIKU,
    _substances,
    canonical_partner,
    canonical_partners,
    regimen_revision,
)
from pts.transformers.clinical_mira.side_effects.schemas import Indication, load_prompt

if TYPE_CHECKING:
    from otter.config.model import Config

INDICATION_MODEL = 'side_effects_indication'
# name of the model in the record store
INDICATION_EFFORT = 'low'
INDICATION_MAX_TOKENS = 1000
INDICATION_SCHEMA = {
    'emaProductNumber': pl.String,
    'indicationCombinationOnly': pl.Boolean,
    'indicationMonotherapyOnly': pl.Boolean,
    'indicationRegimen': pl.String,
    'indicationPartners': pl.List(pl.String),
    'indicationReadError': pl.String,
}


def indication_revision() -> str:
    """The revision of the 4.1 read: see :py:func:`regimen_revision`."""
    return regimen_revision(
        HAIKU,
        load_prompt('indication'),
        Indication,
        effort=INDICATION_EFFORT,
        max_tokens=INDICATION_MAX_TOKENS,
    )


def _partners(partners: list[str], substances: list[str]) -> list[str]:
    """Canonical partners (see :py:func:`canonical_partners`), without the product's own substances."""
    own = {canonical_partner(s) for s in substances}
    names = [c for p in partners if (c := canonical_partner(p))]
    return [p for p in canonical_partners(names, substances, None) if p not in own]


def read_indications(
    texts: dict[str, str | None],
    products: pl.DataFrame,
    *,
    store_uri: str,
    snapshot: str,
    config: Config,
    client: Any = None,
) -> pl.DataFrame:
    """Read, per product with a section 4.1 text, whether every indication is in combination with named drugs or alone.

    ``texts`` holds per product the text of its section 4.1 (:py:func:`.units.pdf_indication`); a None text sends
    nothing. ``products`` gives each product's ``inn``.

    Returns:
        pl.DataFrame: One row per product with a text, with ``emaProductNumber``, ``indicationCombinationOnly``,
        ``indicationMonotherapyOnly``, ``indicationRegimen``, ``indicationPartners`` (canonical, without the
        product's substances) and ``indicationReadError`` (null on success; the fields are null on error).

    Raises:
        ComputeAborted: If there is something to read, no client is given and the workspace id variable is unset.
    """
    inn = dict(zip(products['emaProductNumber'], products['inn'], strict=True))
    system_prompt = load_prompt('indication')
    revision = indication_revision()
    records: dict[str, str] = {}
    contents: dict[str, list[dict]] = {}
    for product, text in texts.items():
        if not text:
            continue
        digest = hashlib.sha256(text.encode('utf-8')).hexdigest()[:16]
        records[product] = f'{product}|{digest}|indication={revision[:16]}'
        substances = '; '.join(_substances(inn.get(product))) or 'unknown'
        contents[records[product]] = [
            {'type': 'text', 'text': f'Active substances: {substances}\n\nSection 4.1:\n{text}'}
        ]
    outputs: dict[str, str] = {}
    errors: dict[str, str] = {}
    if contents:
        outputs, errors = run_records(
            contents,
            response_model=Indication,
            system_prompt=system_prompt,
            revision=revision,
            model=HAIKU,
            effort=INDICATION_EFFORT,
            max_tokens=INDICATION_MAX_TOKENS,
            record_model=INDICATION_MODEL,
            batch_name=f'{INDICATION_MODEL}-{snapshot}-{revision[:16]}',
            run_tag=f'{snapshot}-indication',
            store_uri=store_uri,
            config=config,
            client=client,
        )
    rows = []
    for product, record in records.items():
        read = Indication.model_validate_json(outputs[record]) if record in outputs else None
        rows.append({
            'emaProductNumber': product,
            'indicationCombinationOnly': read.combination_only if read else None,
            'indicationMonotherapyOnly': read.monotherapy_only if read else None,
            'indicationRegimen': read.regimen if read else None,
            'indicationPartners': _partners(read.partners, _substances(inn.get(product))) if read else None,
            'indicationReadError': None if read else errors.get(record, 'failed'),
        })
    return pl.DataFrame(rows, schema=INDICATION_SCHEMA)


def merge_indications(regimens: pl.DataFrame, indications: pl.DataFrame) -> pl.DataFrame:
    """The main-regimen reads joined outer with the 4.1 reads on the product.

    Only a ``combination_only`` read of a product without drug-alone data changes it: ``studiedWith`` falls back to
    its regimen, ``studiedWithPartners`` takes the sorted union with its partners and a null ``hasDrugAloneData``
    becomes false. A product with drug-alone data keeps its main-regimen read whatever 4.1 says (Thiotepa Riemser
    "with other chemotherapy medicinal products"). Every other value is kept.
    """
    combination = pl.col('indicationCombinationOnly').fill_null(value=False) & ~pl.col('hasDrugAloneData').fill_null(
        value=False
    )
    union = (
        pl
        .concat_list(pl.col('studiedWithPartners').fill_null([]), pl.col('indicationPartners').fill_null([]))
        .list.unique()
        .list.sort()
    )
    return regimens.join(indications, on='emaProductNumber', how='full', coalesce=True).with_columns(
        _combination_reads(combination, union)
    )


def _combination_reads(combination: pl.Expr, union: pl.Expr) -> list[pl.Expr]:
    return [
        pl.when(combination).then(pl.coalesce('studiedWith', 'indicationRegimen')).otherwise(pl.col('studiedWith')),
        pl.when(combination).then(union).otherwise(pl.col('studiedWithPartners')).alias('studiedWithPartners'),
        pl.when(combination).then(pl.lit(value=False)).otherwise(pl.col('hasDrugAloneData')).alias('hasDrugAloneData'),
    ]


def unbacked_drug_alone(merged: pl.DataFrame, labelled: pl.DataFrame) -> pl.DataFrame:
    """The merged reads, with a drug-alone read no context backs dropped for a 4.1 combination-only read with partners.

    A product whose main-regimen read finds drug-alone data, whose 4.1 read is ``combination_only`` and names
    partners, and none of whose ``labelled`` contexts states the drug alone (``regimenType`` ``alone`` from a 4.8
    level, not a label default, nor a text naming only the product: it takes the main regimen the read gives,
    ``productOnly``, so it never raises the read itself) takes the 4.1 read as :py:func:`merge_indications` does
    without drug-alone data: Myocet liposomal "in combination with cyclophosphamide", whose 4.8 only names the
    product. A 4.1 read without partners never does (D54, Thiotepa Riemser "with other chemotherapy medicinal
    products").
    """
    if 'indicationCombinationOnly' not in merged.columns:
        return merged
    named = pl.col('productOnly').fill_null(value=False) if 'productOnly' in labelled.columns else pl.lit(value=False)
    backed = (
        labelled
        .filter(
            (pl.col('regimenType') == 'alone') & ~pl.col('treatmentFrom').is_in(['main_regimen', 'indication']) & ~named
        )
        .select('emaProductNumber')
        .unique()
        .with_columns(backed=pl.lit(value=True))
    )
    unbacked = (
        pl.col('hasDrugAloneData').fill_null(value=False)
        & pl.col('indicationCombinationOnly').fill_null(value=False)
        & (pl.col('indicationPartners').fill_null([]).list.len() > 0)
        & ~pl.col('backed').fill_null(value=False)
    )
    union = (
        pl
        .concat_list(pl.col('studiedWithPartners').fill_null([]), pl.col('indicationPartners').fill_null([]))
        .list.unique()
        .list.sort()
    )
    return (
        merged
        .join(backed, on='emaProductNumber', how='left', maintain_order='left')
        .with_columns(unbacked.alias('unbacked'))
        .with_columns(
            pl
            .when('unbacked')
            .then(pl.lit(None, dtype=pl.String))
            .otherwise(pl.col('studiedWith'))
            .alias('studiedWith')
        )
        .with_columns(_combination_reads(pl.col('unbacked'), union))
        .drop('backed', 'unbacked')
    )
