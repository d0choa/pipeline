"""Regimen rules prototype: current summary vs scoped headline, from the stored contexts of one product.

usage: cd pts && uv run --frozen python ../experiments/side_effects/regimens/regimen_rules.py SNAP OUTDIR PRODUCT_NUMBER
"""

import json
import re
import sys

import polars as pl
from pts.transformers.clinical_mira.side_effects import layers

SNAP, OUT, PRODUCT = sys.argv[1], sys.argv[2], sys.argv[3]


def show(*args: object) -> None:
    print(*args)  # noqa: T201


ctx = pl.read_parquet(f'{SNAP}/contexts/data.parquet').filter(pl.col('emaProductNumber') == PRODUCT)
ctx = ctx.with_columns(termCanonical=layers._filled_canonical())
KEY = pl.coalesce('termCanonical', 'adverseEvent').map_elements(layers.event_key, return_dtype=pl.String)

KEYTRUDA = [  # label-specific grouping; production would canonicalise partners with a model pass
    ('enfortumab', 'with enfortumab vedotin'),
    ('axitinib|lenvatinib', 'with axitinib or lenvatinib'),
    (r'chemo|radiation|platinum|pemetrexed|5-fu|\brt\b|\bcrt\b', 'with chemotherapy, RT or CRT'),
]


def regimen(text: str | None) -> tuple[str, str | None]:
    """(type, canonical regimen) of a free-text treatment."""
    if text is None:
        return 'unstated', None
    t = text.lower().strip()
    if t.startswith('comparator'):
        return 'comparator', text
    if re.search(r'hsct|transplant', t):
        return 'sequence', 'before or after allogeneic HSCT'
    if re.search(r'monotherap|\balone\b|single agent', t):
        return 'alone', None
    if re.search(r'regardless of the combination|overall clinical programme|pooled|patients receiving', t):
        return 'pooled', None
    if re.search(r'combination|\bplus\b|\bwith\b', t):
        for pattern, name in KEYTRUDA:
            if re.search(pattern, t):
                return 'combination', name
        return 'combination', 'with ' + re.sub(r'^.*?(in combination with|\bplus\b|\bwith\b)\s+', '', t)
    return 'other', text


typed = ctx.with_columns(
    pl
    .col('treatmentDescription')
    .map_elements(
        lambda s: dict(zip(('regimenType', 'regimen'), regimen(s), strict=True)),
        return_dtype=pl.Struct({'regimenType': pl.String, 'regimen': pl.String}),
        skip_nulls=False,
    )
    .alias('r')
).unnest('r')
types = set(typed['regimenType'].unique())
structured = {'alone', 'combination'} <= types
studied: list[str] = []


def bands(frame: pl.DataFrame, label: str | None) -> pl.DataFrame:
    """Headline band per event computed from a subset of contexts, its treatment cleared."""
    if frame.height == 0:
        return pl.DataFrame(
            schema={'eventKey': pl.String, 'band': pl.String, 'agreement': pl.Float64, 'regimen': pl.String}
        )
    cleared = frame.drop('regimenType', 'regimen').with_columns(treatmentDescription=pl.lit(None, pl.String))
    s = layers.summary_frame(cleared)
    return (
        s
        .with_columns(eventKey=KEY)
        .filter(pl.col('frequencyCategory').is_not_null())
        .select('eventKey', pl.col('frequencyCategory').alias('band'), 'agreement', regimen=pl.lit(label))
    )


before = layers.summary_frame(ctx).with_columns(eventKey=KEY)
observed = typed.filter(pl.col('assertion') == 'observed').with_columns(eventKey=KEY)
seen = observed.group_by('eventKey').agg(pl.col('regimenType').unique().sort().alias('types'))

if structured:
    alone = bands(observed.filter(pl.col('regimenType') == 'alone'), 'drug alone')
    combos = pl.concat([
        bands(observed.filter(pl.col('regimen') == r), r)
        for r in observed.filter(pl.col('regimenType') == 'combination')['regimen'].unique()
    ])
    order = {'very common': 5, 'common': 4, 'uncommon': 3, 'rare': 2, 'very rare': 1, 'not known': 0}
    combo_best = (
        combos
        .with_columns(o=pl.col('band').replace_strict(order, default=-1))
        .sort('agreement', 'o', descending=True)
        .group_by('eventKey', maintain_order=True)
        .first()
        .drop('o')
    )
    after = (
        before
        .select('eventKey', 'adverseEvent', pl.col('frequencyCategory').alias('current'))
        .join(seen, on='eventKey', how='left')
        .join(alone.select('eventKey', pl.col('band').alias('aloneBand')), on='eventKey', how='left')
        .join(
            combo_best.select('eventKey', pl.col('band').alias('comboBand'), pl.col('regimen').alias('comboRegimen')),
            on='eventKey',
            how='left',
        )
        .with_columns(
            has_alone=pl.col('types').list.contains('alone'),
            has_combo=pl.col('types').list.contains('combination'),
        )
        .with_columns(
            headline=pl.when('has_alone').then('aloneBand').when('has_combo').then('comboBand').otherwise('current'),
            frequencyCategoryRegimen=pl
            .when('has_alone')
            .then(pl.lit('drug alone'))
            .when('has_combo')
            .then('comboRegimen'),
        )
    )
elif 'combination' in types:
    # No drug-alone column: the label's own regimen is the drug's rate; combination and pooled rows count as main.
    main = (
        layers
        .summary_frame(
            typed.with_columns(
                treatmentDescription=pl
                .when(pl.col('regimenType').is_in(['combination', 'pooled']))
                .then(pl.lit(None, pl.String))
                .otherwise('treatmentDescription')
            ).drop('regimenType', 'regimen')
        )
        .with_columns(eventKey=KEY)
        .select('eventKey', pl.col('frequencyCategory').alias('headline'))
    )
    after = (
        before
        .select('eventKey', 'adverseEvent', pl.col('frequencyCategory').alias('current'))
        .join(seen, on='eventKey', how='left')
        .join(main, on='eventKey', how='left')
        .with_columns(frequencyCategoryRegimen=pl.lit(None, pl.String))
    )
    # Product-level note: the regimens the label's safety data come from (partners need a canonical merge).
    studied = sorted(typed.filter(pl.col('regimenType') == 'combination')['regimen'].unique())
    show('product studiedWith:', studied)
else:
    after = (
        before
        .select('eventKey', 'adverseEvent', pl.col('frequencyCategory').alias('current'))
        .join(seen, on='eventKey', how='left')
        .with_columns(headline=pl.col('current'), frequencyCategoryRegimen=pl.lit(None, pl.String))
    )

entries = (
    layers
    .summary_frame(
        typed.with_columns(
            treatmentDescription=pl
            .when(pl.col('regimenType') == 'alone')
            .then(pl.lit('drug alone'))
            .when(pl.col('regimenType').is_in(['combination', 'sequence']))
            .then('regimen')
            .when(pl.col('regimenType') == 'pooled')
            .then(pl.lit('pooled across regimens'))
            .otherwise('treatmentDescription')
        ).drop('regimenType', 'regimen')
    )
    .with_columns(eventKey=KEY)
    .select('eventKey', pl.col('frequencyByPopulation').alias('entriesAfter'))
)
after = after.join(entries, on='eventKey', how='left').join(
    before.select('eventKey', pl.col('frequencyByPopulation').alias('entriesBefore')), on='eventKey', how='left'
)

show(PRODUCT, 'events', after.height, '| label has drug-alone and combination columns:', structured)
show(typed.group_by('regimenType', 'regimen').len().sort('len', descending=True))
show(
    'headline before',
    after['current'].is_not_null().sum(),
    'after',
    after['headline'].is_not_null().sum(),
    '| changed',
    after.filter(pl.col('current').ne_missing(pl.col('headline'))).height,
)
show(
    'population entries before',
    after['entriesBefore'].list.len().sum(),
    'after',
    after['entriesAfter'].list.len().sum(),
)
show(
    after.filter(pl.col('current').ne_missing(pl.col('headline'))).select(
        'adverseEvent', 'current', 'headline', 'frequencyCategoryRegimen'
    )
)
after.write_parquet(f'{OUT}/{PRODUCT.replace("/", "_")}.parquet')
with open(f'{OUT}/{PRODUCT.replace("/", "_")}.product.json', 'w') as out:
    json.dump({'emaProductNumber': PRODUCT, 'studiedWith': studied, 'regimenColumns': structured}, out)
