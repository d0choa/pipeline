"""Rebuild the labelled contexts and the summary of a stored snapshot, for some products or all.

Reads the grounded contexts and products of a stored full-run snapshot, reads each product's main regimen from its
PDF units and types its regimens (Haiku batches through the record store), then writes ``contexts.parquet`` and
``summary.parquet``. With ``--no-claude`` it makes no calls: empty main-regimen reads, regimens typed by rules only.

Usage (from ``pts``): uv run --frozen --extra llm python -I ../experiments/side_effects/partA/rebuild_local.py
       SNAP OUT [--products NUMBER ...] [--pdf-dir DIR] [--store-uri URI] [--snapshot NAME] [--no-claude]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import polars as pl
from otter.config.model import Config
from pts.transformers.clinical_mira.side_effects.labels import label_contexts
from pts.transformers.clinical_mira.side_effects.layers import summary_frame
from pts.transformers.clinical_mira.side_effects.regimens import (
    _substances,
    read_main_regimens,
    type_regimen,
    type_regimens,
)
from pts.transformers.clinical_mira.side_effects.units import build_units

MAX_CLAUDE_PRODUCTS = 20
"""The most products one run may send to Claude (the cost cap of the check runs)."""
STORE_URI = 'gs://side_effects_staging/store'
SNAPSHOT = 'partA-local'
READ_SCHEMA = {
    'emaProductNumber': pl.String,
    'hasDrugAloneData': pl.Boolean,
    'studiedWith': pl.String,
    'studiedWithPartners': pl.List(pl.String),
    'regimenColumns': pl.List(pl.String),
    'regimenReadError': pl.String,
}


def rule_typed(contexts: pl.DataFrame, products: pl.DataFrame) -> pl.DataFrame:
    """Type each ``(product, treatmentDescription)`` by the rules alone; undecided pairs get null types."""
    inn = dict(zip(products['emaProductNumber'], products['inn'], strict=True))
    rows = []
    pairs = contexts.filter(pl.col('treatmentDescription').is_not_null()).select(
        'emaProductNumber', 'treatmentDescription'
    )
    for product, treatment in pairs.unique(maintain_order=True).iter_rows():
        result = type_regimen(treatment, _substances(inn.get(product)))
        rows.append({
            'emaProductNumber': product,
            'treatmentDescription': treatment,
            'regimenType': result[0] if result else None,
            'regimenPartners': result[1] if result else None,
            'regimenTypeError': None if result else 'rules undecided',
        })
    return pl.DataFrame(
        rows,
        schema={
            'emaProductNumber': pl.String,
            'treatmentDescription': pl.String,
            'regimenType': pl.String,
            'regimenPartners': pl.List(pl.String),
            'regimenTypeError': pl.String,
        },
    )


def client() -> object:
    import google.auth
    from anthropic import AnthropicGoogleCloud
    from google.auth import impersonated_credentials

    source, _ = google.auth.default(scopes=['https://www.googleapis.com/auth/cloud-platform'])
    credentials = impersonated_credentials.Credentials(
        source_credentials=source,
        target_principal='clinical-staging-llm@open-targets-eu-dev.iam.gserviceaccount.com',
        target_scopes=['https://www.googleapis.com/auth/cloud-platform'],
    )
    return AnthropicGoogleCloud(
        project='open-targets-eu-dev', workspace_id='wrkspc_01PEuYsbEifFUZBttcpwP49Q', credentials=credentials
    )


def rebuild(
    snap: Path,
    out: Path,
    *,
    products: list[str] | None = None,
    pdf_dir: Path | None = None,
    store_uri: str = STORE_URI,
    snapshot: str = SNAPSHOT,
    no_claude: bool = False,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Write ``contexts.parquet`` and ``summary.parquet`` to ``out``; return them."""
    all_products = pl.read_parquet(snap / 'products' / 'data.parquet')
    contexts = pl.read_parquet(snap / 'contexts' / 'data.parquet')
    if products:
        all_products = all_products.filter(pl.col('emaProductNumber').is_in(products))
        contexts = contexts.filter(pl.col('emaProductNumber').is_in(products))
    config = Config(step='partA_local', steps=['partA_local'], work_path=out / 'work')
    if no_claude:
        reads = pl.DataFrame(schema=READ_SCHEMA)
        typed = rule_typed(contexts, all_products)
    else:
        if not products or len(products) > MAX_CLAUDE_PRODUCTS:
            msg = f'Claude calls need --products with at most {MAX_CLAUDE_PRODUCTS} products; use --no-claude for all'
            raise SystemExit(msg)
        if pdf_dir is None:
            msg = '--pdf-dir is required unless --no-claude'
            raise SystemExit(msg)
        units = []
        for number, path in all_products.select('emaProductNumber', 'pdfPath').iter_rows():
            units += build_units((pdf_dir / path.rpartition('/')[2]).read_bytes(), number)
        api = client()
        reads = read_main_regimens(
            units, all_products, contexts, store_uri=store_uri, snapshot=snapshot, config=config, client=api
        )
        typed = type_regimens(contexts, all_products, store_uri=store_uri, snapshot=snapshot, config=config, client=api)
    labelled = label_contexts(contexts, all_products, reads, typed)
    summary = summary_frame(
        labelled, all_products.select('emaProductNumber').join(reads, on='emaProductNumber', how='left')
    )
    out.mkdir(parents=True, exist_ok=True)
    labelled.write_parquet(out / 'contexts.parquet')
    summary.write_parquet(out / 'summary.parquet')
    reads.write_parquet(out / 'reads.parquet')
    typed.write_parquet(out / 'typed.parquet')
    return labelled, summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snap', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--products', nargs='*')
    parser.add_argument('--pdf-dir', type=Path)
    parser.add_argument('--store-uri', default=STORE_URI)
    parser.add_argument('--snapshot', default=SNAPSHOT)
    parser.add_argument('--no-claude', action='store_true')
    args = parser.parse_args()
    labelled, summary = rebuild(
        args.snap,
        args.out,
        products=args.products,
        pdf_dir=args.pdf_dir,
        store_uri=args.store_uri,
        snapshot=args.snapshot,
        no_claude=args.no_claude,
    )
    sys.stdout.write(f'{labelled.height} contexts, {summary.height} summary rows\n')


if __name__ == '__main__':
    main()
