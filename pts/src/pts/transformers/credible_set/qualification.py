"""The QUALIFIED rule: GWAS sets fit for analysis, after the manuscript's qualified studies and CSs.

A GWAS set is QUALIFIED when every condition is known and holds:

- its study is qualified: a QUANTITATIVE_TRAIT_STUDY_DESIGN, with N its `nSamples`, or a
  CASE_CONTROL_STUDY_DESIGN with neither CASES_NOT_FEWER_THAN_CONTROLS nor LOW_CASE_FRACTION, with
  N its `nCases`;
- its lead variant has an expected minor allele count `2 * MAF * N` of at least
  `MIN_EXPECTED_MAC`, with the MAF from the lead's `effectAlleleFrequency`;
- its lead variant has a rescaled effect size `rescaledAbsBeta` of at most `MAX_RESCALED_ABS_BETA`.

A set whose lead lacks a frequency or a rescaled effect is not qualified.
"""

from __future__ import annotations

import polars as pl

from pts.transformers.study import QualityFlag as StudyQualityFlag

MIN_EXPECTED_MAC = 20
"""The smallest expected minor allele count of the lead variant of a qualified set."""


MAX_RESCALED_ABS_BETA = 3
"""The largest rescaled effect size of the lead variant of a qualified set."""


def qualified_sets(credible_set: pl.LazyFrame, credible_set_variant: pl.LazyFrame, study: pl.LazyFrame) -> pl.LazyFrame:
    """The `id` of the GWAS sets that are QUALIFIED.

    Examples:
        >>> credible_set = pl.LazyFrame({
        ...     'id': ['a', 'b', 'c', 'd', 'e', 'f'],
        ...     'studyId': ['disease', 'disease', 'disease', 'measurement', 'more cases', 'qtl'],
        ...     'studyType': ['gwas', 'gwas', 'gwas', 'gwas', 'gwas', 'eqtl'],
        ...     'leadVariantId': ['v', 'rare', 'large', 'rare', 'v', 'v'],
        ... })
        >>> credible_set_variant = pl.LazyFrame({
        ...     'credibleSetId': ['a', 'b', 'c', 'd', 'e', 'f'],
        ...     'variantId': ['v', 'rare', 'large', 'rare', 'v', 'v'],
        ...     'effectAlleleFrequency': [0.6, 0.001, 0.2, 0.001, 0.6, 0.6],
        ...     'rescaledAbsBeta': [0.1, 0.1, 3.5, 0.1, 0.1, 0.1],
        ... })
        >>> case_control = StudyQualityFlag.CASE_CONTROL_STUDY_DESIGN.value
        >>> quantitative = StudyQualityFlag.QUANTITATIVE_TRAIT_STUDY_DESIGN.value
        >>> more_cases = StudyQualityFlag.CASES_NOT_FEWER_THAN_CONTROLS.value
        >>> study = pl.LazyFrame({
        ...     'studyId': ['disease', 'measurement', 'more cases', 'qtl'],
        ...     'nCases': [5_000, None, 6_000, None],
        ...     'nSamples': [50_000, 50_000, 10_000, 100],
        ...     'qualityControls': [[case_control], [quantitative], [case_control, more_cases], [quantitative]],
        ... })
        >>> qualified_sets(credible_set, credible_set_variant, study).collect()['id'].sort().to_list()
        ['a', 'd']
    """
    design = pl.col('qualityControls')
    case_control = design.list.contains(StudyQualityFlag.CASE_CONTROL_STUDY_DESIGN.value)
    balanced = ~design.list.contains(StudyQualityFlag.CASES_NOT_FEWER_THAN_CONTROLS.value) & ~design.list.contains(
        StudyQualityFlag.LOW_CASE_FRACTION.value
    )
    sample_size = study.select(
        'studyId',
        pl
        .when(design.list.contains(StudyQualityFlag.QUANTITATIVE_TRAIT_STUDY_DESIGN.value))
        .then(pl.col('nSamples'))
        .when(case_control & balanced)
        .then(pl.col('nCases'))
        .cast(pl.Float64)
        .alias('_n'),
    )
    lead = credible_set_variant.select(
        pl.col('credibleSetId').alias('id'),
        pl.col('variantId').alias('leadVariantId'),
        pl.col('effectAlleleFrequency').cast(pl.Float64).alias('_eaf'),
        pl.col('rescaledAbsBeta').cast(pl.Float64).alias('_beta'),
    )
    maf = pl.min_horizontal(pl.col('_eaf'), 1 - pl.col('_eaf'))
    return (
        credible_set
        .filter(pl.col('studyType') == 'gwas')
        .select('id', 'studyId', 'leadVariantId')
        .join(lead, on=['id', 'leadVariantId'])
        .join(sample_size, on='studyId')
        .filter(
            ((2 * maf * pl.col('_n') >= MIN_EXPECTED_MAC) & (pl.col('_beta') <= MAX_RESCALED_ABS_BETA)).fill_null(False)
        )
        .select('id')
        .unique()
    )
