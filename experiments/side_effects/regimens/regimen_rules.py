"""HISTORICAL (not run since the summary took labelled contexts: ``summary_frame(contexts, products)``).

Regimen rules prototype: current summary vs scoped headline, from the stored contexts of one product.

usage: cd pts && uv run --frozen python ../experiments/side_effects/regimens/regimen_rules.py \
    SNAP OUTDIR PRODUCT_NUMBER [MAIN_PATTERN MAIN_LABEL]

MAIN_PATTERN (a regex over the treatment text) and MAIN_LABEL stand in for the label's main regimen, which production
would read from the label (the 4.8 opening or the table caption): ``'letrozole|fulvestrant|endocrine'
'with letrozole or fulvestrant'`` for palbociclib, ``'melphalan|prednisone' 'with melphalan and prednisone'`` for
thalidomide. Without them every combination in a label without a drug-alone column counts as its main regimen.
"""

import json
import re
import sys

import polars as pl
from pts.transformers.clinical_mira.side_effects import layers
from pts.transformers.clinical_mira.side_effects.labels import filled_canonical
from pts.transformers.clinical_mira.side_effects.terms import event_key

SNAP, OUT, PRODUCT = sys.argv[1], sys.argv[2], sys.argv[3]
MAIN_PATTERN, MAIN_LABEL = (sys.argv[4], sys.argv[5]) if len(sys.argv) > 5 else (None, None)


def show(*args: object) -> None:
    print(*args)  # noqa: T201


ctx = pl.read_parquet(f'{SNAP}/contexts/data.parquet').filter(pl.col('emaProductNumber') == PRODUCT)
ctx = ctx.with_columns(termCanonical=filled_canonical())
KEY = pl.coalesce('termCanonical', 'adverseEvent').map_elements(event_key, return_dtype=pl.String)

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


ORDER = {'very common': 5, 'common': 4, 'uncommon': 3, 'rare': 2, 'very rare': 1, 'not known': 0}


def best_combination(frame: pl.DataFrame) -> pl.DataFrame:
    """Per event, the band and regimen of the most agreed combination regimen; ties to the higher band."""
    regimens = frame['regimen'].unique().to_list()
    if not regimens:
        return pl.DataFrame(
            schema={'eventKey': pl.String, 'band': pl.String, 'agreement': pl.Float64, 'regimen': pl.String}
        )
    return (
        pl
        .concat([bands(frame.filter(pl.col('regimen') == r), r) for r in regimens])
        .with_columns(o=pl.col('band').replace_strict(ORDER, default=-1))
        .sort('agreement', 'o', descending=True)
        .group_by('eventKey', maintain_order=True)
        .first()
        .drop('o')
    )


before = layers.summary_frame(ctx).with_columns(eventKey=KEY)
observed = typed.filter(pl.col('assertion') == 'observed').with_columns(eventKey=KEY)
seen = observed.group_by('eventKey').agg(pl.col('regimenType').unique().sort().alias('types'))

if structured:
    alone = bands(observed.filter(pl.col('regimenType') == 'alone'), 'drug alone')
    combo_best = best_combination(observed.filter(pl.col('regimenType') == 'combination'))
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
    # No drug-alone column: the label's main regimen is the drug's rate (with pooled rows and rows naming none);
    # any other regimen keeps its band, scoped by frequencyCategoryRegimen.
    text = pl.coalesce('regimen', 'treatmentDescription').fill_null('')
    is_main = pl.col('regimenType').is_in(['pooled']) | (
        pl.col('regimenType').is_in(['combination', 'other'])
        & (text.str.contains(f'(?i){MAIN_PATTERN}') if MAIN_PATTERN else pl.col('regimenType').eq('combination'))
    )
    typed = typed.with_columns(isMain=is_main)
    observed = typed.filter(pl.col('assertion') == 'observed').with_columns(eventKey=KEY)
    main_events = observed.filter(pl.col('isMain') | (pl.col('regimenType') == 'unstated'))['eventKey'].unique()
    main = (
        layers
        .summary_frame(
            typed
            .filter(pl.col('isMain') | (pl.col('regimenType') == 'unstated') | (pl.col('regimenType') == 'comparator'))
            .with_columns(
                treatmentDescription=pl.when('isMain').then(pl.lit(None, pl.String)).otherwise('treatmentDescription')
            )
            .drop('regimenType', 'regimen', 'isMain')
        )
        .with_columns(eventKey=KEY)
        .select('eventKey', pl.col('frequencyCategory').alias('mainBand'))
    )
    other = best_combination(observed.filter(~pl.col('isMain') & (pl.col('regimenType') == 'combination')))
    after = (
        before
        .select('eventKey', 'adverseEvent', pl.col('frequencyCategory').alias('current'))
        .join(seen, on='eventKey', how='left')
        .join(main, on='eventKey', how='left')
        .join(
            other.select('eventKey', pl.col('band').alias('otherBand'), pl.col('regimen').alias('otherRegimen')),
            on='eventKey',
            how='left',
        )
        .with_columns(onMain=pl.col('eventKey').is_in(main_events.implode()))
        .with_columns(
            # an event the main regimen names without a band takes another regimen's, scoped
            headline=pl
            .when(pl.col('onMain') & pl.col('mainBand').is_not_null())
            .then('mainBand')
            .otherwise('otherBand'),
            frequencyCategoryRegimen=pl
            .when(pl.col('onMain') & pl.col('mainBand').is_not_null())
            .then(pl.lit(None, pl.String))
            .otherwise('otherRegimen'),
        )
    )
    # Product-level note: the label's main regimen (from the label; every combination named when not given).
    studied = (
        [MAIN_LABEL] if MAIN_LABEL else sorted(typed.filter(pl.col('regimenType') == 'combination')['regimen'].unique())
    )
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
