"""The lead-variant rules of the manuscript's qualified credible sets: power and effect size.

A GWAS set is flagged when its lead variant has:

- LEAD_LOW_EXPECTED_MAC: an expected minor allele count `2 * MAF * N` below `MIN_EXPECTED_MAC`,
  or none, with the MAF from the lead's `effectAlleleFrequency`, and N the study `nSamples` for a
  measurement study, one with a `diseaseIds` term under the measurement therapeutic area, or its
  `nCases` otherwise;
- LEAD_LARGE_EFFECT: a rescaled effect size `rescaledAbsBeta` above `MAX_RESCALED_ABS_BETA`, or none.

A measurement study counts all its samples whatever its case and control counts: its trait is
quantitative, even when measured in a case-control cohort.
"""

from __future__ import annotations

import polars as pl

from pts.transformers.credible_set.flags import CredibleSetFlag
from pts.transformers.disease.coalescing import MEASUREMENT
from pts.transformers.utils.quality_flags import flag_matching_ids

MIN_EXPECTED_MAC = 20
"""The smallest expected minor allele count of the lead variant without LEAD_LOW_EXPECTED_MAC."""


MAX_RESCALED_ABS_BETA = 3
"""The largest rescaled effect size of the lead variant without LEAD_LARGE_EFFECT."""


def flag_weak_leads(
    credible_set: pl.LazyFrame, credible_set_variant: pl.LazyFrame, study: pl.LazyFrame, disease: pl.LazyFrame
) -> pl.LazyFrame:
    """Flag GWAS sets whose lead has a low expected minor allele count or a large effect, keeping rows and order.

    Examples:
        >>> credible_set = pl.LazyFrame({
        ...     'id': ['a', 'b', 'c', 'd', 'e'],
        ...     'studyId': ['disease', 'disease', 'disease', 'measurement', 'qtl'],
        ...     'studyType': ['gwas', 'gwas', 'gwas', 'gwas', 'eqtl'],
        ...     'leadVariantId': ['v', 'rare', 'large', 'rare', 'rare'],
        ...     'qualityControls': [[], [], [], [], []],
        ... })
        >>> credible_set_variant = pl.LazyFrame({
        ...     'credibleSetId': ['a', 'b', 'c', 'd', 'e'],
        ...     'variantId': ['v', 'rare', 'large', 'rare', 'rare'],
        ...     'effectAlleleFrequency': [0.6, 0.001, 0.2, 0.001, 0.001],
        ...     'rescaledAbsBeta': [0.1, 0.1, 3.5, 0.1, 0.1],
        ... })
        >>> study = pl.LazyFrame({
        ...     'studyId': ['disease', 'measurement', 'qtl'],
        ...     'diseaseIds': [['ibd'], ['bmi'], []],
        ...     'nCases': [5_000, 5_000, None],
        ...     'nSamples': [50_000, 50_000, 100],
        ... })
        >>> disease = pl.LazyFrame({'id': ['ibd', 'bmi'], 'therapeuticAreas': [['EFO_0000540'], [MEASUREMENT]]})
        >>> flagged = flag_weak_leads(credible_set, credible_set_variant, study, disease).collect()
        >>> for flags in flagged['qualityControls']:
        ...     print(flags.to_list())
        []
        ['Lead variant expected minor allele count is below 20 or unknown']
        ['Lead variant rescaled effect size is above 3 or unknown']
        []
        []
    """
    lead = credible_set_variant.select(
        pl.col('credibleSetId').alias('id'),
        pl.col('variantId').alias('leadVariantId'),
        pl.col('effectAlleleFrequency').cast(pl.Float64).alias('_eaf'),
        pl.col('rescaledAbsBeta').cast(pl.Float64).alias('_beta'),
    )
    measurement_term = disease.filter(pl.col('therapeuticAreas').list.contains(MEASUREMENT)).select('id')
    measurement_study = (
        study
        .select('studyId', pl.col('diseaseIds').alias('id'))
        .explode('id')
        .join(measurement_term, on='id', how='semi')
        .select('studyId', pl.lit(True).alias('_measurement'))
        .unique()
    )
    sample_size = study.join(measurement_study, on='studyId', how='left').select(
        'studyId',
        pl
        .when(pl.col('_measurement'))
        .then(pl.col('nSamples'))
        .otherwise(pl.col('nCases'))
        .cast(pl.Float64)
        .alias('_n'),
    )
    leads = (
        credible_set
        .filter(pl.col('studyType') == 'gwas')
        .select('id', 'studyId', 'leadVariantId')
        .join(lead, on=['id', 'leadVariantId'], how='left')
        .join(sample_size, on='studyId', how='left')
    )
    maf = pl.min_horizontal(pl.col('_eaf'), 1 - pl.col('_eaf'))
    low_mac = leads.filter((2 * maf * pl.col('_n') >= MIN_EXPECTED_MAC).fill_null(False).not_())
    large_effect = leads.filter((pl.col('_beta') <= MAX_RESCALED_ABS_BETA).fill_null(False).not_())
    return credible_set.pipe(flag_matching_ids, 'id', low_mac.select('id'), CredibleSetFlag.LEAD_LOW_EXPECTED_MAC).pipe(
        flag_matching_ids, 'id', large_effect.select('id'), CredibleSetFlag.LEAD_LARGE_EFFECT
    )
