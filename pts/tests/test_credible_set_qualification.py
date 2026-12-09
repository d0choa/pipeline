"""The QUALIFIED flag of credible sets, from the study's qualification and the lead variant."""

from typing import Any

import polars as pl
import pytest

from pts.transformers.credible_set.qualification import qualified_sets
from pts.transformers.study import QualityFlag as StudyQualityFlag

CASE_CONTROL = StudyQualityFlag.CASE_CONTROL_STUDY_DESIGN.value
QUANTITATIVE = StudyQualityFlag.QUANTITATIVE_TRAIT_STUDY_DESIGN.value
MORE_CASES = StudyQualityFlag.CASES_NOT_FEWER_THAN_CONTROLS.value
LOW_FRACTION = StudyQualityFlag.LOW_CASE_FRACTION.value


def _qualified(lead: dict[str, Any], study: dict[str, Any], study_type: str = 'gwas') -> bool:
    """Whether one set qualifies, whose lead row and study default to a common lead of a qualified disease study."""
    credible_set = pl.LazyFrame({'id': ['cs'], 'studyId': ['s'], 'studyType': [study_type], 'leadVariantId': ['v']})
    lead = {'credibleSetId': 'cs', 'variantId': 'v', 'effectAlleleFrequency': 0.2, 'rescaledAbsBeta': 0.1, **lead}
    variant = pl.LazyFrame(
        [lead],
        schema={
            'credibleSetId': pl.String,
            'variantId': pl.String,
            'effectAlleleFrequency': pl.Float32,
            'rescaledAbsBeta': pl.Float32,
        },
        orient='row',
    )
    study = {'studyId': 's', 'qualityControls': [CASE_CONTROL], 'nCases': 1_000, 'nSamples': 10_000, **study}
    study_frame = pl.LazyFrame(
        [study],
        schema={
            'studyId': pl.String,
            'qualityControls': pl.List(pl.String),
            'nCases': pl.Int32,
            'nSamples': pl.Int32,
        },
        orient='row',
    )
    return qualified_sets(credible_set, variant, study_frame).collect().height == 1


@pytest.mark.parametrize(
    ('lead', 'study', 'qualified'),
    [
        ({}, {}, True),
        ({'effectAlleleFrequency': 0.0101}, {}, True),
        ({'effectAlleleFrequency': 0.0099}, {}, False),
        ({'effectAlleleFrequency': 0.9899}, {}, True),
        ({'effectAlleleFrequency': 0.995}, {}, False),
        ({'effectAlleleFrequency': None}, {}, False),
        ({'rescaledAbsBeta': 3.0}, {}, True),
        ({'rescaledAbsBeta': 3.01}, {}, False),
        ({'rescaledAbsBeta': None}, {}, False),
        ({'variantId': 'other'}, {}, False),
        ({}, {'nCases': None}, False),
        ({}, {'qualityControls': [CASE_CONTROL, MORE_CASES]}, False),
        ({}, {'qualityControls': [CASE_CONTROL, LOW_FRACTION]}, False),
        ({}, {'qualityControls': []}, False),
        ({'effectAlleleFrequency': 0.00101}, {'qualityControls': [QUANTITATIVE], 'nCases': None}, True),
        ({'effectAlleleFrequency': 0.0009}, {'qualityControls': [QUANTITATIVE], 'nCases': None}, False),
        ({'effectAlleleFrequency': 0.00101}, {'qualityControls': [QUANTITATIVE, MORE_CASES]}, True),
        ({}, {'qualityControls': [QUANTITATIVE], 'nSamples': None}, False),
    ],
    ids=[
        'qualified',
        'cases-mac-above-20',
        'cases-mac-below-20',
        'minor-allele-is-other-mac-above-20',
        'minor-allele-is-other-mac-below-20',
        'no-frequency',
        'beta-3',
        'beta-above-3',
        'no-beta',
        'no-lead-row',
        'case-control-without-cases',
        'cases-not-fewer-than-controls',
        'low-case-fraction',
        'no-design-flag',
        'quantitative-mac-above-20',
        'quantitative-mac-below-20',
        'quantitative-ignores-case-flags',
        'quantitative-without-samples',
    ],
)
def test_qualified_sets(lead: dict[str, Any], study: dict[str, Any], qualified: bool) -> None:
    """A GWAS set qualifies when its study qualifies and its lead has the power and a plausible effect."""
    assert _qualified(lead, study) is qualified


def test_qualified_sets_skips_qtl_sets() -> None:
    """Only GWAS sets qualify."""
    assert not _qualified({}, {'qualityControls': [QUANTITATIVE]}, 'eqtl')
