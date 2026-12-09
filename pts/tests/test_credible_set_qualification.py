"""The weak-lead flags of credible sets, from the lead variant and the study's sample size."""

from typing import Any

import polars as pl
import pytest

from pts.transformers.credible_set.flags import CredibleSetFlag
from pts.transformers.credible_set.qualification import flag_weak_leads
from pts.transformers.disease.coalescing import MEASUREMENT

LOW_MAC = CredibleSetFlag.LEAD_LOW_EXPECTED_MAC
LARGE = CredibleSetFlag.LEAD_LARGE_EFFECT

DISEASE = pl.LazyFrame({'id': ['ibd', 'bmi'], 'therapeuticAreas': [['EFO_0000540'], [MEASUREMENT]]})
"""A disease and a measurement."""


def _flags(lead: dict[str, Any], study: dict[str, Any], study_type: str = 'gwas') -> list[str]:
    """The flags of one set, whose lead row and study default to a common lead of a disease study."""
    credible_set = pl.LazyFrame({
        'id': ['cs'],
        'studyId': ['s'],
        'studyType': [study_type],
        'leadVariantId': ['v'],
        'qualityControls': [['existing']],
    })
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
    study = {'studyId': 's', 'diseaseIds': ['ibd'], 'nCases': 1_000, 'nSamples': 10_000, **study}
    study_frame = pl.LazyFrame(
        [study],
        schema={'studyId': pl.String, 'diseaseIds': pl.List(pl.String), 'nCases': pl.Int32, 'nSamples': pl.Int32},
        orient='row',
    )
    return flag_weak_leads(credible_set, variant, study_frame, DISEASE).collect()['qualityControls'].to_list()[0]


@pytest.mark.parametrize(
    ('lead', 'study', 'flags'),
    [
        ({}, {}, []),
        ({'effectAlleleFrequency': 0.0101}, {}, []),
        ({'effectAlleleFrequency': 0.0099}, {}, [LOW_MAC]),
        ({'effectAlleleFrequency': 0.9899}, {}, []),
        ({'effectAlleleFrequency': 0.995}, {}, [LOW_MAC]),
        ({'effectAlleleFrequency': None}, {}, [LOW_MAC]),
        ({'rescaledAbsBeta': 3.0}, {}, []),
        ({'rescaledAbsBeta': 3.01}, {}, [LARGE]),
        ({'rescaledAbsBeta': None}, {}, [LARGE]),
        ({'variantId': 'other'}, {}, [LOW_MAC, LARGE]),
        ({}, {'nCases': None}, [LOW_MAC]),
        ({'effectAlleleFrequency': 0.00101}, {'diseaseIds': ['bmi'], 'nCases': None}, []),
        ({'effectAlleleFrequency': 0.0009}, {'diseaseIds': ['bmi'], 'nCases': None}, [LOW_MAC]),
        ({'effectAlleleFrequency': 0.00101}, {'diseaseIds': ['bmi']}, []),
        ({'effectAlleleFrequency': 0.00101}, {'diseaseIds': ['ibd', 'bmi']}, []),
        ({'effectAlleleFrequency': 0.001}, {'diseaseIds': ['bmi'], 'nSamples': None}, [LOW_MAC]),
    ],
    ids=[
        'common',
        'cases-mac-above-20',
        'cases-mac-below-20',
        'minor-allele-is-other-mac-above-20',
        'minor-allele-is-other-mac-below-20',
        'no-frequency',
        'beta-3',
        'beta-above-3',
        'no-beta',
        'no-lead-row',
        'disease-without-cases',
        'measurement-mac-above-20',
        'measurement-mac-below-20',
        'measurement-with-cases-uses-samples',
        'disease-and-measurement-uses-samples',
        'measurement-without-samples',
    ],
)
def test_flag_weak_leads(lead: dict[str, Any], study: dict[str, Any], flags: list[CredibleSetFlag]) -> None:
    """A GWAS set is flagged when its lead lacks the expected minor allele count or has a large effect."""
    assert _flags(lead, study) == sorted(['existing', *flags])


def test_flag_weak_leads_skips_qtl_sets() -> None:
    """Only GWAS sets are flagged."""
    assert _flags({'effectAlleleFrequency': None, 'rescaledAbsBeta': None}, {}, 'eqtl') == ['existing']
