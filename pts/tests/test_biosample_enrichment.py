"""Tests for the biosample_enrichment transformer."""

from pathlib import Path

import numpy as np
import polars as pl
import pytest
from ot_datamodels.outputs.biosample_enrichment import BiosampleEnrichment

from pts.schemas.biosample_enrichment import biosample_enrichment_schema
from pts.schemas.dataset.conform import conformed_schema
from pts.schemas.dataset.validate import format_report, validation_report
from pts.transformers.biosample_enrichment import (
    Panel,
    Settings,
    biosample_enrichment,
    biosample_sources,
    gene_covariates,
    gwas_studies,
    mean_expression,
    specificity_matrix,
    study_gene_scores,
)
from pts.transformers.credible_set.flags import CredibleSetFlag
from pts.transformers.credible_set.region import KnownGenomicRegion
from pts.transformers.enrichment.load_cellect_ldsc import load_cellect_ldsc
from tests.credible_set_fixtures import published_credible_set

N_GENES = 400
TISSUES = ['UBERON_A', 'UBERON_B', 'UBERON_HOT', 'UBERON_C', 'UBERON_D']
CELLTYPES = ['CL_1', 'CL_2', 'CL_3']
TABULA_PANELS = [
    {'datasourceId': 'tabula_sapiens', 'biosampleType': 'celltype'},
    {'datasourceId': 'tabula_sapiens', 'biosampleType': 'tissue_celltype'},
]


def _target(n: int = N_GENES) -> pl.DataFrame:
    """Genes 50 kb apart over two chromosomes, the last ten not protein coding."""
    half = n // 2
    starts = np.r_[np.arange(half), np.arange(n - half)] * 50_000 + 1_000
    rng = np.random.default_rng(3)
    lengths = rng.integers(1_000, 200_000, size=n)
    loeufs = rng.uniform(0.1, 1.8, size=n)
    return pl.DataFrame({
        'id': [f'ENSG{i:011d}' for i in range(n)],
        'biotype': ['protein_coding'] * (n - 10) + ['lncRNA'] * 10,
        'tss': starts,
        'genomicLocation': [
            {'chromosome': '1' if i < half else '2', 'start': int(s), 'end': int(s + ln), 'strand': 1}
            for i, (s, ln) in enumerate(zip(starts, lengths, strict=True))
        ],
        'constraint': [
            [{'constraintType': 'mis', 'oeUpper': 0.5}]
            if i % 20 == 0
            else [
                {'constraintType': 'mis', 'oeUpper': 0.8},
                {'constraintType': 'lof', 'oeUpper': None if i % 15 == 0 else float(loeufs[i])},
            ]
            for i in range(n)
        ],
    })


def _baseline_expression(genes: list[str], rng: np.random.Generator) -> tuple[pl.DataFrame, np.ndarray]:
    specificity = rng.beta(0.3, 3.0, size=(len(genes), len(TISSUES)))
    tissue_medians = rng.lognormal(mean=1.0, sigma=0.8, size=(len(genes), len(TISSUES)))
    rows = [
        {
            'targetId': gene,
            'datasourceId': 'gtex',
            'tissueBiosampleId': tissue,
            'celltypeBiosampleId': None,
            'tissueBiosampleFromSource': f'{tissue} source',
            'celltypeBiosampleFromSource': None,
            'median': float(tissue_medians[g, t]),
            'specificity_score': float(specificity[g, t]),
        }
        for g, gene in enumerate(genes)
        for t, tissue in enumerate(TISSUES)
    ]
    # rows a tissue panel must ignore: another datasource, and a tissue x cell type pair
    rows += [
        {
            'targetId': genes[0],
            'datasourceId': 'other',
            'tissueBiosampleId': 'UBERON_X',
            'celltypeBiosampleId': None,
            'tissueBiosampleFromSource': 'X',
            'celltypeBiosampleFromSource': None,
            'median': 10.0,
            'specificity_score': 1.0,
        },
        {
            'targetId': genes[0],
            'datasourceId': 'gtex',
            'tissueBiosampleId': 'UBERON_A',
            'celltypeBiosampleId': 'CL_1',
            'tissueBiosampleFromSource': 'A pair',
            'celltypeBiosampleFromSource': 'CL 1',
            'median': 10.0,
            'specificity_score': 1.0,
        },
    ]
    # a repeated gene and tissue, as several source ids mapping to one target produce
    rows.append(rows[0])
    # tabula_sapiens: cell types on their own, and CL_1 profiled in every tissue, each pair with its
    # tissue's specificity and median expression, so UBERON_HOT|CL_1 carries the planted signal
    cell_specificity = rng.beta(0.3, 3.0, size=(len(genes), len(CELLTYPES)))
    cell_medians = rng.lognormal(mean=1.0, sigma=0.8, size=(len(genes), len(CELLTYPES)))
    rows += [
        {
            'targetId': gene,
            'datasourceId': 'tabula_sapiens',
            'tissueBiosampleId': None,
            'celltypeBiosampleId': celltype,
            'tissueBiosampleFromSource': None,
            'celltypeBiosampleFromSource': f'{celltype} cell',
            'median': float(cell_medians[g, c]),
            'specificity_score': float(cell_specificity[g, c]),
        }
        for g, gene in enumerate(genes)
        for c, celltype in enumerate(CELLTYPES)
    ]
    rows += [
        {
            'targetId': gene,
            'datasourceId': 'tabula_sapiens',
            'tissueBiosampleId': tissue,
            'celltypeBiosampleId': 'CL_1',
            'tissueBiosampleFromSource': f'{tissue} organ',
            'celltypeBiosampleFromSource': 'CL_1 cell',
            'median': float(tissue_medians[g, t]),
            'specificity_score': float(specificity[g, t]),
        }
        for g, gene in enumerate(genes)
        for t, tissue in enumerate(TISSUES)
    ]
    return pl.DataFrame(rows, infer_schema_length=None), specificity


def _write(frame: pl.DataFrame, path: Path) -> str:
    path.mkdir(parents=True)
    frame.write_parquet(path / 'part-0.parquet')
    return str(path)


@pytest.fixture
def workspace(tmp_path: Path) -> dict[str, str]:
    """Input datasets for four GWAS studies and one eQTL study.

    GCST_HOT prioritises the genes most specific to UBERON_HOT. GCST_TWIN has the same single
    disease and one gene of its own. GCST_LNC prioritises only non-coding genes. GCST_EMPTY has the
    same disease as GCST_HOT but no credible sets. QTL is not a GWAS study.
    """
    rng = np.random.default_rng(11)
    target = _target()
    genes = target['id'].to_list()
    coding = genes[:-10]
    expression, specificity = _baseline_expression(coding, rng)
    hot = np.argsort(-specificity[:, TISSUES.index('UBERON_HOT')])[:40]

    l2g = pl.DataFrame({
        'credibleSetId': [f'hot{i}' for i in range(len(hot))] + ['twin0', 'lnc0', 'lnc1', 'qtl0'],
        'geneId': [coding[g] for g in hot] + [coding[5], genes[-1], genes[-2], coding[0]],
        'score': [*list(rng.uniform(0.3, 0.95, size=len(hot))), 0.4, 0.9, 0.8, 0.99],
    })
    credible_set = published_credible_set(*[
        {'id': set_id, 'studyId': study_id}
        for set_id, study_id in zip(
            l2g['credibleSetId'],
            ['GCST_HOT'] * len(hot) + ['GCST_TWIN', 'GCST_LNC', 'GCST_LNC', 'QTL'],
            strict=True,
        )
    ])
    study = pl.DataFrame({
        'studyId': ['GCST_HOT', 'GCST_TWIN', 'GCST_LNC', 'QTL', 'GCST_EMPTY'],
        'studyType': ['gwas', 'gwas', 'gwas', 'eqtl', 'gwas'],
        'diseaseIds': [['EFO_1'], ['EFO_1', 'EFO_1'], ['EFO_3'], [], ['EFO_1']],
    })
    return {
        'l2g_prediction': _write(l2g, tmp_path / 'l2g'),
        'credible_set': _write(credible_set, tmp_path / 'cs'),
        'study': _write(study, tmp_path / 'study'),
        'target': _write(target, tmp_path / 'target'),
        'baseline_expression': _write(expression, tmp_path / 'be'),
        'out': str(tmp_path / 'out'),
    }


def _run(workspace: dict[str, str], **settings) -> pl.DataFrame:
    source = {k: v for k, v in workspace.items() if k != 'out'}
    settings = {'panels': [{'datasourceId': 'gtex', 'biosampleType': 'tissue'}], **settings}
    biosample_enrichment(source, workspace['out'], settings, None)
    return pl.read_parquet(f'{workspace["out"]}/*.parquet')


def test_output_has_the_pinned_schema(workspace) -> None:
    out = _run(workspace)
    assert out.schema == conformed_schema(biosample_enrichment_schema, BiosampleEnrichment)


@pytest.mark.parametrize('pool_by_disease', [False, True], ids=['by_study', 'pooled'])
def test_output_passes_its_dataset_model(workspace, pool_by_disease: bool) -> None:
    _run(workspace, pool_by_disease=pool_by_disease)
    report = validation_report(workspace['out'], BiosampleEnrichment)
    assert report.is_empty(), format_report(report)


def test_the_planted_biosample_gets_the_top_p(workspace) -> None:
    hot = _run(workspace).filter(pl.col('studyId') == 'GCST_HOT').sort('pValue')
    assert hot['biosampleId'][0] == 'UBERON_HOT'
    assert (hot['beta'][0] / hot['betaError'][0]) > 3
    assert hot['pValue'][0] < 0.05 / len(TISSUES)


def test_rows_carry_the_panel_and_approach(workspace) -> None:
    out = _run(workspace)
    assert out['biosampleDataset'].unique().to_list() == ['gtex']
    assert out['enrichmentApproach'].unique().to_list() == ['l2g_regression']
    assert out['biosampleFromSource'].to_list() == [f'{b} source' for b in out['biosampleId']]


def test_only_gwas_studies_with_a_scored_gene_in_the_universe_get_rows(workspace) -> None:
    out = _run(workspace)
    assert sorted(out['studyId'].unique()) == ['GCST_HOT', 'GCST_TWIN']
    assert out.group_by('studyId').len()['len'].to_list() == [len(TISSUES)] * 2
    assert out['diseaseId'].null_count() == out.height


def test_rows_are_unique_on_the_key(workspace) -> None:
    panels = [{'datasourceId': 'gtex', 'biosampleType': 'tissue'}, *TABULA_PANELS]
    for settings in ({}, {'pool_by_disease': True}):
        workspace['out'] += '_x'
        out = _run(workspace, panels=panels, **settings)
        key = out.select('diseaseId', 'studyId', 'biosampleId', 'tissueBiosampleId', 'biosampleDataset')
        assert not key.is_duplicated().any()


def test_tissue_celltype_pairs_report_the_cell_type_and_its_tissue(workspace) -> None:
    out = _run(workspace, panels=TABULA_PANELS)
    pairs = out.filter(pl.col('tissueBiosampleId').is_not_null())
    assert pairs['biosampleDataset'].unique().to_list() == ['tabula_sapiens']
    assert sorted(pairs.filter(pl.col('studyId') == 'GCST_HOT')['tissueBiosampleId']) == sorted(TISSUES)
    assert pairs['biosampleId'].unique().to_list() == ['CL_1']
    assert pairs['biosampleFromSource'].to_list() == [f'{t} organ | CL_1 cell' for t in pairs['tissueBiosampleId']]
    # the cell type panel's rows have no tissue, so CL_1 on its own is a separate row
    cells = out.filter(pl.col('tissueBiosampleId').is_null(), pl.col('studyId') == 'GCST_HOT')
    assert sorted(cells['biosampleId']) == CELLTYPES


def test_the_planted_tissue_celltype_pair_gets_the_top_p(workspace) -> None:
    hot = _run(workspace, panels=TABULA_PANELS[1:]).filter(pl.col('studyId') == 'GCST_HOT').sort('pValue')
    assert hot.row(0, named=True)['tissueBiosampleId'] == 'UBERON_HOT'
    # a pair with its tissue's specificity gives exactly that tissue's fit
    workspace['out'] += '_gtex'
    gtex = _run(workspace).filter(pl.col('studyId') == 'GCST_HOT').sort('biosampleId')
    np.testing.assert_allclose(hot.sort('tissueBiosampleId')['beta'].to_numpy(), gtex['beta'].to_numpy())
    np.testing.assert_allclose(hot.sort('tissueBiosampleId')['pValue'].to_numpy(), gtex['pValue'].to_numpy())


def test_pooling_reports_one_disease_once(workspace) -> None:
    single = _run(workspace).filter(pl.col('studyId') == 'GCST_HOT').sort('biosampleId')
    workspace['out'] += '_pooled'
    pooled = _run(workspace, pool_by_disease=True)
    # exactly one of studyId and diseaseId is set
    assert (pooled['studyId'].is_null() ^ pooled['diseaseId'].is_null()).all()
    disease = pooled.filter(pl.col('diseaseId') == 'EFO_1').sort('biosampleId')
    assert disease.height == len(TISSUES)
    assert pooled['diseaseId'].drop_nulls().unique().to_list() == ['EFO_1']
    # GCST_LNC's only genes are non-coding, so EFO_3 has no rows; no study is reported on its own
    assert pooled['studyId'].null_count() == pooled.height
    # GCST_TWIN's own gene joins the 40, so the pooled fit differs from GCST_HOT's alone
    assert not np.allclose(disease['beta'].to_numpy(), single['beta'].to_numpy())


def test_standard_error_kinds_change_only_the_uncertainty(workspace) -> None:
    region = _run(workspace).sort('studyId', 'biosampleId')
    workspace['out'] += '_gene'
    gene = _run(workspace, standard_errors='gene').sort('studyId', 'biosampleId')
    np.testing.assert_allclose(region['beta'].to_numpy(), gene['beta'].to_numpy())
    assert not np.allclose(region['betaError'].to_numpy(), gene['betaError'].to_numpy())


def test_an_unknown_standard_error_kind_is_rejected(workspace) -> None:
    with pytest.raises(ValueError, match='standard_errors'):
        _run(workspace, standard_errors='hc3')


def test_specificity_matrix_reads_one_panel_and_collapses_repeats(workspace) -> None:
    matrix = specificity_matrix(
        pl.scan_parquet(f'{workspace["baseline_expression"]}/*.parquet'), Panel('gtex', 'tissue')
    )
    assert matrix.columns == ['geneId', *sorted(TISSUES)]
    assert matrix.height == N_GENES - 10
    assert matrix['geneId'].is_unique().all()


def test_biosample_sources_read_one_panel(workspace) -> None:
    sources = biosample_sources(
        pl.scan_parquet(f'{workspace["baseline_expression"]}/*.parquet'), Panel('gtex', 'tissue')
    ).sort('biosampleId')
    assert sources['biosampleId'].to_list() == sorted(TISSUES)
    # UBERON_A's tissue x cell type row is not part of the tissue panel
    assert sources['biosampleFromSource'].to_list() == [f'{t} source' for t in sorted(TISSUES)]


def test_several_source_biosamples_are_joined() -> None:
    expression = pl.DataFrame(
        {
            'datasourceId': ['gtex'] * 3,
            'tissueBiosampleId': ['U1', 'U1', 'U2'],
            'celltypeBiosampleId': [None, None, None],
            'tissueBiosampleFromSource': ['Skin b', 'Skin a', 'Liver'],
            'celltypeBiosampleFromSource': [None, None, None],
        },
        schema_overrides={'celltypeBiosampleId': pl.String, 'celltypeBiosampleFromSource': pl.String},
    )
    sources = biosample_sources(expression.lazy(), Panel('gtex', 'tissue'))
    assert dict(sources.select('biosampleId', 'biosampleFromSource').iter_rows()) == {
        'U1': 'Skin a; Skin b',
        'U2': 'Liver',
    }


def test_specificity_matrix_names_a_pair_by_its_tissue_and_cell_type(workspace) -> None:
    expression = pl.scan_parquet(f'{workspace["baseline_expression"]}/*.parquet')
    matrix = specificity_matrix(expression, Panel('tabula_sapiens', 'tissue_celltype'))
    assert matrix.columns == ['geneId', *sorted(f'{t}|CL_1' for t in TISSUES)]
    # the gtex panel's lone UBERON_A x CL_1 row belongs to another datasource
    assert matrix.height == N_GENES - 10


def test_the_tissue_panel_has_no_tissue_context(workspace) -> None:
    out = _run(workspace)
    assert out['tissueBiosampleId'].null_count() == out.height


def test_an_empty_panel_is_an_error(workspace) -> None:
    expression = pl.scan_parquet(f'{workspace["baseline_expression"]}/*.parquet')
    with pytest.raises(ValueError, match='no specificity scores'):
        specificity_matrix(expression, Panel('gtex', 'celltype'))


@pytest.mark.parametrize(
    ('settings', 'message'),
    [
        ({'standard_errors': 'gene', 'region_window': 500_000}, 'region_window'),
        ({'pool_by_studies': True}, 'unknown settings'),
    ],
)
def test_settings_reject_what_would_be_ignored(settings, message) -> None:
    with pytest.raises(ValueError, match=message):
        Settings.from_settings({'panels': [{'datasourceId': 'gtex', 'biosampleType': 'tissue'}], **settings})


def test_settings_defaults() -> None:
    options = Settings.from_settings({'panels': [{'datasourceId': 'gtex', 'biosampleType': 'tissue'}]})
    assert options == Settings(panels=(Panel('gtex', 'tissue'),))
    assert (options.standard_errors, options.region_window, options.density_window) == ('region', 1_000_000, 1_000_000)


def test_a_panel_needs_a_known_biosample_type() -> None:
    with pytest.raises(ValueError, match='biosampleType'):
        Panel.from_settings({'datasourceId': 'gtex', 'biosampleType': 'organ'})


def test_gene_covariates_count_tsss_within_the_window() -> None:
    target = pl.DataFrame({
        'id': ['a', 'b', 'c', 'd', 'e'],
        'biotype': ['protein_coding'] * 5,
        'tss': [100, 600_000, 1_100_101, 50, 7],
        'genomicLocation': [
            {'chromosome': '1', 'start': 100, 'end': 1_100, 'strand': 1},
            {'chromosome': '1', 'start': 600_000, 'end': 600_010, 'strand': 1},
            {'chromosome': '1', 'start': 1_100_101, 'end': 1_100_201, 'strand': 1},
            {'chromosome': '2', 'start': 50, 'end': 150, 'strand': 1},
            {'chromosome': '2', 'start': 7, 'end': 7, 'strand': 1},  # zero length: dropped
        ],
    })
    cov = gene_covariates(target.lazy(), density_window=1_000_000).sort('geneId')
    assert cov['geneId'].to_list() == ['a', 'b', 'c', 'd']
    # a and c are 1,000,001 apart, just outside each other's window; b sees both
    assert cov['density'].to_list() == [2, 3, 2, 1]
    np.testing.assert_allclose(cov['logLength'].to_numpy(), np.log10([1_000, 10, 100, 100]))


def test_gene_covariates_fall_back_to_the_stranded_location_for_a_missing_tss() -> None:
    target = pl.DataFrame(
        {
            'id': ['plus', 'minus', 'unstranded'],
            'biotype': ['protein_coding'] * 3,
            'tss': [None, None, None],
            'genomicLocation': [
                {'chromosome': '1', 'start': 100, 'end': 900, 'strand': 1},
                {'chromosome': '1', 'start': 2_000, 'end': 5_000, 'strand': -1},
                {'chromosome': '1', 'start': 7_000, 'end': 8_000, 'strand': 0},
            ],
        },
        schema_overrides={'tss': pl.Int64},
    )
    cov = gene_covariates(target.lazy(), density_window=1_000).sort('geneId')
    assert dict(cov.select('geneId', 'tss').iter_rows()) == {'minus': 5_000, 'plus': 100}


def test_gwas_studies_pool_only_single_disease_studies() -> None:
    study = pl.DataFrame({
        'studyId': ['s1', 's2', 's3', 's4', 's5', 'q'],
        'studyType': ['gwas', 'gwas', 'gwas', 'gwas', 'gwas', 'eqtl'],
        'diseaseIds': [['A'], ['A', 'A'], ['A', 'B'], [], None, ['A']],
    })
    pooled = gwas_studies(study.lazy(), pool_by_disease=True)
    # each study's unit, as it is released: (diseaseId, studyId)
    assert {r[0]: r[1:] for r in pooled.select('studyId', 'unitDiseaseId', 'unitStudyId').iter_rows()} == {
        's1': ('A', None),
        's2': ('A', None),
        's3': (None, 's3'),
        's4': (None, 's4'),
        's5': (None, 's5'),
    }
    # s1 and s2 are scored together; every other study on its own
    assert pooled.group_by('unitId').agg('studyId')['studyId'].list.len().sort().to_list() == [1, 1, 1, 2]
    unpooled = gwas_studies(study.lazy(), pool_by_disease=False)
    assert {r[0]: r[1:] for r in unpooled.select('studyId', 'unitDiseaseId', 'unitStudyId').iter_rows()} == {
        s: (None, s) for s in ['s1', 's2', 's3', 's4', 's5']
    }
    assert unpooled['unitId'].is_unique().all()


def _cellect_results(directory: Path, rows: dict[str, list[tuple[str, float]]]) -> str:
    """One CELLECT-LDSC result file per `<panel>__<studyId>`, with annotations and their p-values."""
    directory.mkdir()
    for name, annotations in rows.items():
        panel = name.split('__')[0]
        lines = [f'{panel}__{annotation}\t0.5\t0.25\t{p}' for annotation, p in annotations]
        (directory / f'{name}.cell_type_results.txt').write_text(
            'Name\tCoefficient\tCoefficient_std_error\tCoefficient_P_value\n' + '\n'.join(lines) + '\n'
        )
    # CELLECT's partial results and logs, never read
    (directory / 'gtex-tissue__GCST_HOT.cell_type_results.tmp.txt').write_text('not a result\n')
    (directory / 'gtex-tissue__GCST_HOT.log').write_text('not a result\n')
    return str(directory)


@pytest.fixture
def cellect(workspace, tmp_path: Path) -> dict[str, str]:
    """CELLECT-LDSC results for GCST_HOT and for GCST_GONE, a study missing from the study index."""
    results = _cellect_results(
        tmp_path / 'cellect',
        {
            'gtex-tissue__GCST_HOT': [('UBERON_A', 0.01), ('UBERON_MISSING', float('nan'))],
            'tabula_sapiens-tissue_celltype__GCST_HOT': [('CL_1__UBERON_HOT', 0.2)],
            'gtex-tissue__GCST_GONE': [('UBERON_B', 0.3)],
        },
    )
    destination = str(tmp_path / 'cellect_out')
    load_cellect_ldsc(
        {'cellect_ldsc': results, 'baseline_expression': workspace['baseline_expression']}, destination, {}, None
    )
    return {**workspace, 'cellect_ldsc': destination}


def test_cellect_ldsc_results_are_labelled_from_baseline_expression(cellect) -> None:
    out = pl.read_parquet(f'{cellect["cellect_ldsc"]}/*.parquet')
    assert out.schema == conformed_schema(biosample_enrichment_schema, BiosampleEnrichment)
    assert out.select(
        'studyId', 'biosampleDataset', 'biosampleId', 'tissueBiosampleId', 'biosampleFromSource', 'pValue'
    ).rows() == [
        ('GCST_GONE', 'gtex', 'UBERON_B', None, 'UBERON_B source', 0.3),
        ('GCST_HOT', 'gtex', 'UBERON_A', None, 'UBERON_A source', 0.01),
        # not in baseline expression: kept under CELLECT's id, unlabelled, its NaN p-value null
        ('GCST_HOT', 'gtex', 'UBERON_MISSING', None, None, None),
        ('GCST_HOT', 'tabula_sapiens', 'CL_1', 'UBERON_HOT', 'UBERON_HOT organ | CL_1 cell', 0.2),
    ]
    assert out['enrichmentApproach'].unique().to_list() == ['cellect_ldsc']
    assert out['diseaseId'].null_count() == out.height
    report = validation_report(cellect['cellect_ldsc'], BiosampleEnrichment)
    assert report.is_empty(), format_report(report)


def test_cellect_ldsc_rejects_an_annotation_of_another_panel(workspace, tmp_path: Path) -> None:
    results = _cellect_results(tmp_path / 'cellect', {'gtex-tissue__GCST_HOT': [('UBERON_A', 0.1)]})
    (tmp_path / 'cellect' / 'gtex-tissue__GCST_TWIN.cell_type_results.txt').write_text(
        'Name\tCoefficient\tCoefficient_std_error\tCoefficient_P_value\ntabula_sapiens-tissue__UBERON_A\t1\t1\t0.5\n'
    )
    with pytest.raises(ValueError, match='unexpected CELLECT-LDSC result names'):
        load_cellect_ldsc(
            {'cellect_ldsc': results, 'baseline_expression': workspace['baseline_expression']},
            str(tmp_path / 'out'),
            {},
            None,
        )


def test_cellect_ldsc_results_join_the_regression_for_released_studies(cellect) -> None:
    out = _run(cellect)
    regression = out.filter(pl.col('enrichmentApproach') == 'l2g_regression')
    loaded = out.filter(pl.col('enrichmentApproach') == 'cellect_ldsc')
    assert sorted(regression['studyId'].unique()) == ['GCST_HOT', 'GCST_TWIN']
    assert loaded['studyId'].unique().to_list() == ['GCST_HOT']
    assert loaded.height == 3
    report = validation_report(cellect['out'], BiosampleEnrichment)
    assert report.is_empty(), format_report(report)


def test_gene_covariates_extract_loeuf_constraint() -> None:
    target = pl.DataFrame({
        'id': ['g_lof', 'g_mis_only', 'g_null', 'g_empty'],
        'biotype': ['protein_coding'] * 4,
        'tss': [100, 200, 300, 400],
        'genomicLocation': [
            {'chromosome': '1', 'start': 100, 'end': 500, 'strand': 1},
            {'chromosome': '1', 'start': 200, 'end': 600, 'strand': 1},
            {'chromosome': '1', 'start': 300, 'end': 700, 'strand': 1},
            {'chromosome': '1', 'start': 400, 'end': 800, 'strand': 1},
        ],
        'constraint': [
            [{'constraintType': 'mis', 'oeUpper': 0.9}, {'constraintType': 'lof', 'oeUpper': 0.35}],
            [{'constraintType': 'mis', 'oeUpper': 0.4}],
            [{'constraintType': 'lof', 'oeUpper': None}],
            [],
        ],
    })
    cov = gene_covariates(target.lazy(), density_window=1_000).sort('geneId')
    assert dict(cov.select('geneId', 'loeuf').iter_rows()) == {
        'g_empty': None,
        'g_lof': pytest.approx(0.35),
        'g_mis_only': None,
        'g_null': None,
    }


def test_mean_expression_averages_across_panel_including_null_specificity() -> None:
    expression = pl.DataFrame(
        {
            'targetId': ['g1', 'g1', 'g1', 'g2'],
            'datasourceId': ['gtex'] * 4,
            'tissueBiosampleId': ['U1', 'U1', 'U2', 'U1'],
            'celltypeBiosampleId': [None, None, None, None],
            'median': [3.0, 3.0, 5.0, 7.0],
            'specificity_score': [0.5, 0.5, None, None],
        },
        schema_overrides={'celltypeBiosampleId': pl.String},
    )
    out = mean_expression(expression.lazy(), Panel('gtex', 'tissue'), n_biosamples=2).sort('geneId')
    assert out['geneId'].to_list() == ['g1', 'g2']
    np.testing.assert_allclose(out['logMeanExpression'].to_numpy(), np.log1p([(3.0 + 5.0) / 2, 7.0 / 2]))


def test_global_specificity_and_expression_confounders_do_not_produce_enrichment(tmp_path: Path) -> None:
    rng = np.random.default_rng(19)
    n = 300
    target = _target(n)
    genes = target['id'].to_list()
    coding = genes[:-10]
    # Plant a strong gene-level baseline offset shared across all tissues + random per-tissue noise:
    # the top shared genes have high specificity everywhere and high expression.
    shared_gene_offset = rng.uniform(0.0, 0.8, size=len(coding))
    spec = np.clip(shared_gene_offset[:, None] + rng.normal(0.0, 0.08, size=(len(coding), len(TISSUES))), 0.0, 1.0)
    medians = np.exp(3.0 * shared_gene_offset) - 1.0
    rows = [
        {
            'targetId': gene,
            'datasourceId': 'gtex',
            'tissueBiosampleId': tissue,
            'celltypeBiosampleId': None,
            'tissueBiosampleFromSource': f'{tissue} source',
            'celltypeBiosampleFromSource': None,
            'median': float(medians[g]),
            'specificity_score': float(spec[g, t]),
        }
        for g, gene in enumerate(coding)
        for t, tissue in enumerate(TISSUES)
    ]
    # Study prioritises genes strictly by the global shared offset, with no tissue preference
    top = np.argsort(-shared_gene_offset)[:50]
    l2g = pl.DataFrame({
        'credibleSetId': [f'cs{i}' for i in range(len(top))],
        'geneId': [coding[g] for g in top],
        'score': [0.8] * len(top),
    })
    cs = published_credible_set(*[{'id': f'cs{i}', 'studyId': 'GCST_CONF'} for i in range(len(top))])
    study = pl.DataFrame({'studyId': ['GCST_CONF'], 'studyType': ['gwas'], 'diseaseIds': [['EFO_CONF']]})
    source = {
        'l2g_prediction': _write(l2g, tmp_path / 'l2g'),
        'credible_set': _write(cs, tmp_path / 'cs'),
        'study': _write(study, tmp_path / 'study'),
        'target': _write(target, tmp_path / 'target'),
        'baseline_expression': _write(pl.DataFrame(rows, infer_schema_length=None), tmp_path / 'be'),
    }
    out_dir = str(tmp_path / 'out')
    biosample_enrichment(source, out_dir, {'panels': [{'datasourceId': 'gtex', 'biosampleType': 'tissue'}]}, None)
    out = pl.read_parquet(f'{out_dir}/*.parquet')
    assert (out['pValue'] > 0.05 / len(TISSUES)).all()


def test_study_gene_scores_excludes_unresolved_ld_and_harmonisation_flags() -> None:
    l2g = pl.DataFrame({
        'credibleSetId': ['cs_unres', 'cs_palin', 'cs_nopop', 'cs_outld', 'cs_clean'],
        'geneId': ['g_unres', 'g_palin', 'g_nopop', 'g_outld', 'g_clean'],
        'score': [0.9, 0.8, 0.7, 0.6, 0.5],
    })
    credible_set = published_credible_set(
        {
            'id': 'cs_unres',
            'studyId': 'GCST_1',
            'qualityControls': [CredibleSetFlag.OUT_OF_SAMPLE_LD.value, CredibleSetFlag.UNRESOLVED_LD.value],
        },
        {'id': 'cs_palin', 'studyId': 'GCST_1', 'qualityControls': [CredibleSetFlag.PALINDROMIC_ALLELE_FLAG.value]},
        {'id': 'cs_nopop', 'studyId': 'GCST_1', 'qualityControls': [CredibleSetFlag.NO_POPULATION.value]},
        {
            'id': 'cs_outld',
            'studyId': 'GCST_1',
            'qualityControls': [CredibleSetFlag.OUT_OF_SAMPLE_LD.value, CredibleSetFlag.REPLICATED.value],
        },
        {'id': 'cs_clean', 'studyId': 'GCST_1', 'qualityControls': []},
    )
    units = pl.DataFrame({'studyId': ['GCST_1'], 'unitId': [0]})
    scores = study_gene_scores(l2g.lazy(), credible_set.lazy(), units.lazy()).collect().sort('geneId')
    assert scores['geneId'].to_list() == ['g_clean', 'g_outld']


def test_score_panel_excludes_mhc_genes_from_universe(tmp_path: Path) -> None:
    rng = np.random.default_rng(23)
    base_target = _target(100)
    mhc = KnownGenomicRegion.MHC.value
    chr6_positions = [
        ('MHC_BEFORE', mhc.start - 1),
        ('MHC_START', mhc.start),
        ('MHC_MID', (mhc.start + mhc.end) // 2),
        ('MHC_END', mhc.end),
        ('MHC_AFTER', mhc.end + 1),
    ]
    chr6_target = pl.DataFrame(
        {
            'id': [gid for gid, _ in chr6_positions],
            'biotype': ['protein_coding'] * len(chr6_positions),
            'tss': [pos for _, pos in chr6_positions],
            'genomicLocation': [
                {'chromosome': mhc.chromosome, 'start': pos, 'end': pos + 10_000, 'strand': 1}
                for _, pos in chr6_positions
            ],
            'constraint': [[{'constraintType': 'lof', 'oeUpper': 0.5}] for _ in chr6_positions],
        },
        schema=base_target.schema,
    )
    target = pl.concat([base_target, chr6_target])
    coding = base_target.filter(pl.col('biotype') == 'protein_coding')['id'].to_list()
    all_coding = [*coding, *(gid for gid, _ in chr6_positions)]
    expression, _ = _baseline_expression(all_coding, rng)

    l2g = pl.DataFrame({
        'credibleSetId': [f'bg{i}' for i in range(10)] + ['mhc0', 'mhc1', 'edge0', 'edge1'],
        'geneId': [*coding[:10], 'MHC_START', 'MHC_END', 'MHC_BEFORE', 'MHC_AFTER'],
        'score': [0.7] * 14,
    })
    cs = published_credible_set(*[
        {'id': sid, 'studyId': st}
        for sid, st in zip(
            l2g['credibleSetId'],
            ['GCST_BG'] * 10 + ['GCST_MHC_ONLY', 'GCST_MHC_ONLY', 'GCST_EDGE', 'GCST_EDGE'],
            strict=True,
        )
    ])
    study = pl.DataFrame({
        'studyId': ['GCST_BG', 'GCST_MHC_ONLY', 'GCST_EDGE'],
        'studyType': ['gwas', 'gwas', 'gwas'],
        'diseaseIds': [['EFO_BG'], ['EFO_MHC'], ['EFO_EDGE']],
    })
    panels = [{'datasourceId': 'gtex', 'biosampleType': 'tissue'}]

    with_mhc_source = {
        'l2g_prediction': _write(l2g, tmp_path / 'l2g'),
        'credible_set': _write(cs, tmp_path / 'cs'),
        'study': _write(study, tmp_path / 'study'),
        'target': _write(target, tmp_path / 'target'),
        'baseline_expression': _write(expression, tmp_path / 'be'),
    }
    with_mhc_out = str(tmp_path / 'out_with_mhc')
    biosample_enrichment(with_mhc_source, with_mhc_out, {'panels': panels}, None)
    res_with_mhc = pl.read_parquet(f'{with_mhc_out}/*.parquet')

    # Genes inside MHC (including boundaries) are excluded; boundary neighbours stay in universe
    assert sorted(res_with_mhc['studyId'].unique()) == ['GCST_BG', 'GCST_EDGE']

    # Removing an interior MHC gene (> density_window from edges) leaves GCST_BG's statistics identical
    mhc_ids = ['MHC_MID']
    no_mhc_source = {
        **with_mhc_source,
        'target': _write(target.filter(~pl.col('id').is_in(mhc_ids)), tmp_path / 'target_no_mhc'),
        'baseline_expression': _write(expression.filter(~pl.col('targetId').is_in(mhc_ids)), tmp_path / 'be_no_mhc'),
    }
    no_mhc_out = str(tmp_path / 'out_no_mhc')
    biosample_enrichment(no_mhc_source, no_mhc_out, {'panels': panels}, None)
    res_no_mhc = pl.read_parquet(f'{no_mhc_out}/*.parquet')

    bg_with = res_with_mhc.filter(pl.col('studyId') == 'GCST_BG').sort('biosampleId')
    bg_without = res_no_mhc.filter(pl.col('studyId') == 'GCST_BG').sort('biosampleId')
    np.testing.assert_allclose(bg_with['beta'].to_numpy(), bg_without['beta'].to_numpy())
    np.testing.assert_allclose(bg_with['betaError'].to_numpy(), bg_without['betaError'].to_numpy())
    np.testing.assert_allclose(bg_with['pValue'].to_numpy(), bg_without['pValue'].to_numpy())


def test_conditional_columns_distinguish_leads_and_populate_tissue_context(workspace) -> None:
    panels = [{'datasourceId': 'gtex', 'biosampleType': 'tissue'}, TABULA_PANELS[1]]
    out = _run(workspace, panels=panels)
    hot = out.filter(pl.col('studyId') == 'GCST_HOT')

    gtex_hot = hot.filter(pl.col('biosampleDataset') == 'gtex', pl.col('biosampleId') == 'UBERON_HOT').row(
        0, named=True
    )
    assert gtex_hot['conditionalStatus'] == 'independent'
    assert gtex_hot['conditionalRound'] == 1
    assert gtex_hot['conditionalLeadBiosampleId'] == 'UBERON_HOT'
    assert gtex_hot['conditionalLeadTissueBiosampleId'] is None

    pair_hot = hot.filter(
        pl.col('biosampleDataset') == 'tabula_sapiens', pl.col('tissueBiosampleId') == 'UBERON_HOT'
    ).row(0, named=True)
    assert pair_hot['conditionalStatus'] == 'independent'
    assert pair_hot['conditionalRound'] == 1
    assert pair_hot['conditionalLeadBiosampleId'] == 'CL_1'
    assert pair_hot['conditionalLeadTissueBiosampleId'] == 'UBERON_HOT'

    # Non-significant rows leave all conditional columns null; significant rows always carry status + lead
    for dataset, n_bio in [('gtex', len(TISSUES)), ('tabula_sapiens', len(TISSUES))]:
        sub = out.filter(pl.col('biosampleDataset') == dataset)
        sig = sub.filter(pl.col('pValue') < 0.05 / n_bio)
        nonsig = sub.filter(pl.col('pValue') >= 0.05 / n_bio)
        assert sig['conditionalStatus'].null_count() == 0
        assert sig['conditionalLeadBiosampleId'].null_count() == 0
        assert nonsig['conditionalStatus'].null_count() == nonsig.height
        assert nonsig['conditionalLeadBiosampleId'].null_count() == nonsig.height

    report = validation_report(workspace['out'], BiosampleEnrichment)
    assert report.is_empty(), format_report(report)
