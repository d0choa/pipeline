"""Tests for the enrichment regression, checked against fitting each model with statsmodels."""

import numpy as np
import pytest
import statsmodels.api as sm
from scipy.stats import norm, spearmanr

from pts.transformers.enrichment import regression

N_GENES = 300
N_UNITS = 150


@pytest.fixture
def data() -> dict[str, np.ndarray]:
    """Outcomes that are mostly zero with a few large values, like L2G, and skewed predictors."""
    rng = np.random.default_rng(7)
    w = rng.normal(size=(N_GENES, 2))
    x = rng.gamma(0.5, size=(N_GENES, 4))
    y = np.where(rng.random((N_GENES, N_UNITS)) < 0.1, rng.random((N_GENES, N_UNITS)), 0.0)
    y[:, 0] += 0.3 * x[:, 1]
    labels = rng.integers(0, 40, size=N_GENES)
    return {'c': np.column_stack([np.ones(N_GENES), w]), 'x': x, 'y': y, 'labels': labels}


def _full_fit(data: dict[str, np.ndarray], unit: int, biosample: int, **fit_kwargs):
    design = np.column_stack([data['x'][:, biosample], data['c']])
    return sm.OLS(data['y'][:, unit], design).fit(**fit_kwargs)


def _fit(data: dict[str, np.ndarray], standard_errors: str, clusters=None, **kwargs) -> regression.Fit:
    return regression.Design(data['c'], data['x'], standard_errors, clusters, **kwargs).fit(data['y'])


def test_slopes_match_the_full_model_with_covariates(data) -> None:
    beta = _fit(data, 'gene').beta
    for unit, biosample in [(0, 1), (3, 0), (N_UNITS - 1, 3)]:
        assert beta[unit, biosample] == pytest.approx(_full_fit(data, unit, biosample).params[0])


def test_classical_se_matches_the_full_model(data) -> None:
    se = _fit(data, 'classical').standard_error
    for unit, biosample in [(0, 1), (5, 2)]:
        assert se[unit, biosample] == pytest.approx(_full_fit(data, unit, biosample).bse[0])


def test_per_gene_sandwich_matches_statsmodels_hc0(data) -> None:
    se = _fit(data, 'gene').standard_error
    for unit, biosample in [(0, 1), (7, 0), (N_UNITS - 1, 3)]:
        expected = _full_fit(data, unit, biosample, cov_type='HC0').bse[0]
        assert se[unit, biosample] == pytest.approx(expected)


def test_region_sandwich_matches_statsmodels_cluster_without_small_sample_correction(data) -> None:
    # 64 units per internal pass, fewer than N_UNITS, so pass boundaries are covered
    clusters = regression.Clusters.from_labels(data['labels'])
    batch = 64
    assert batch < N_UNITS
    se = _fit(data, 'region', clusters, max_bytes=batch * 8 * clusters.count * data['x'].shape[1]).standard_error
    for unit, biosample in [(0, 1), (batch, 2), (N_UNITS - 1, 3)]:
        expected = _full_fit(
            data, unit, biosample, cov_type='cluster', cov_kwds={'groups': data['labels'], 'use_correction': False}
        ).bse[0]
        assert se[unit, biosample] == pytest.approx(expected)


def test_region_sandwich_with_one_gene_per_cluster_is_hc0(data) -> None:
    per_gene = regression.Clusters.from_labels(np.arange(N_GENES))
    np.testing.assert_allclose(
        _fit(data, 'region', per_gene).standard_error, _fit(data, 'gene').standard_error, rtol=1e-10
    )


def test_region_standard_errors_need_clusters(data) -> None:
    with pytest.raises(ValueError, match='clusters'):
        regression.Design(data['c'], data['x'], 'region')


def test_without_covariates_t_ranks_biosamples_like_correlation(data) -> None:
    fit = regression.Design(np.ones((N_GENES, 1)), data['x'], 'classical').fit(data['y'][:, [0]])
    t = (fit.beta / fit.standard_error)[0]
    r = np.array([np.corrcoef(data['y'][:, 0], data['x'][:, k])[0, 1] for k in range(data['x'].shape[1])])
    assert spearmanr(t, r).statistic == pytest.approx(1.0)
    assert np.argsort(t).tolist() == np.argsort(r).tolist()


@pytest.mark.parametrize('standard_errors', ['region', 'gene', 'classical'])
def test_a_predictor_the_covariates_explain_gives_nan(data, standard_errors) -> None:
    x = np.column_stack([data['x'][:, 0], 2 * data['c'][:, 1] - data['c'][:, 2]])
    clusters = regression.Clusters.from_labels(data['labels'])
    fit = regression.Design(data['c'], x, standard_errors, clusters).fit(data['y'])
    assert np.isnan(fit.beta[:, 1]).all()
    assert np.isnan(fit.standard_error[:, 1]).all()
    assert np.isfinite(fit.beta[:, 0]).all()
    assert np.isfinite(fit.standard_error[:, 0]).all()


def test_clusters_sum_rows_within_each_label() -> None:
    labels = np.array(['b', 'a', 'b', 'c', 'a'])
    values = np.arange(10, dtype=float).reshape(5, 2)
    clusters = regression.Clusters.from_labels(labels)
    assert clusters.count == 3
    np.testing.assert_array_equal(clusters.sum(values), [[2 + 8, 3 + 9], [0 + 4, 1 + 5], [6, 7]])


def test_region_labels_use_fixed_windows() -> None:
    labels = regression.region_labels(np.array(['1', '1', '1', 'X']), np.array([999_999, 1_000_000, 0, 5]), 1_000_000)
    assert labels.tolist() == ['1:0', '1:1', '1:0', 'X:0']


def test_upper_tail_p_matches_the_normal_survival_function() -> None:
    z = np.array([[-2.0, 0.0, 1.5], [9.0, np.nan, 10.0]])
    p = regression.upper_tail_p(z)
    np.testing.assert_allclose(p[np.isfinite(z)], norm.sf(z[np.isfinite(z)]), rtol=1e-12)
    assert np.isnan(p[1, 1])
    assert p[1, 2] > 0  # 1 - cdf(10) would round to exactly 0


@pytest.mark.parametrize('standard_errors', ['region', 'gene', 'classical'])
def test_enrichment_batches_units_and_matches_the_design(data, standard_errors) -> None:
    genes, units = np.nonzero(data['y'])
    outcomes = regression.Outcomes(genes, units, data['y'][genes, units], N_UNITS)
    # covariates without an intercept, on their own scale; enrichment adds one and standardises
    raw = data['c'][:, 1:] * [3.0, 0.01] + 5.0
    # fewer than N_UNITS units per batch, so batch boundaries are covered
    max_bytes = 8 * N_GENES * 40
    batches = list(
        regression.enrichment(raw, data['x'], outcomes, standard_errors, data['labels'], max_bytes=max_bytes)
    )
    assert [b.start for b in batches] == [0, 40, 80, 120]
    beta = np.vstack([b.beta for b in batches])
    se = np.vstack([b.standard_error for b in batches])
    p = np.vstack([b.p_value for b in batches])
    clusters = regression.Clusters.from_labels(data['labels'])
    expected = _fit(data, standard_errors, clusters)
    np.testing.assert_allclose(beta, expected.beta, rtol=1e-10)
    np.testing.assert_allclose(se, expected.standard_error, rtol=1e-10)
    np.testing.assert_allclose(p, regression.upper_tail_p(expected.beta / expected.standard_error), rtol=1e-10)


def test_standardise_centres_and_scales_columns_and_only_centres_a_constant_one() -> None:
    values = np.column_stack([np.array([1.0, 2.0, 3.0, 6.0]), np.full(4, 7.0)])
    out = regression.standardise(values)
    np.testing.assert_allclose(out.mean(0), 0.0, atol=1e-12)
    np.testing.assert_allclose(out[:, 0].std(), 1.0)
    np.testing.assert_array_equal(out[:, 1], 0.0)


def test_enrichment_ignores_constant_covariate_columns(data) -> None:
    genes, units = np.nonzero(data['y'])
    outcomes = regression.Outcomes(genes, units, data['y'][genes, units], N_UNITS)
    base_cov = data['c'][:, 1:]
    with_const = np.column_stack([base_cov, np.full(N_GENES, 3.5), np.zeros(N_GENES)])
    expected = list(regression.enrichment(base_cov, data['x'], outcomes, 'region', data['labels']))[0]
    actual = list(regression.enrichment(with_const, data['x'], outcomes, 'region', data['labels']))[0]
    np.testing.assert_allclose(actual.beta, expected.beta, rtol=1e-12)
    np.testing.assert_allclose(actual.standard_error, expected.standard_error, rtol=1e-12)
    np.testing.assert_allclose(actual.p_value, expected.p_value, rtol=1e-12)


def _conditional_fixture(seed: int = 42) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    n = 400
    cov = rng.normal(size=(n, 2))
    b0 = rng.gamma(0.5, size=n)
    b1 = b0 + rng.normal(0.0, 0.05, size=n)  # near-duplicate of b0 (indistinguishable)
    b2 = 0.55 * b0 + rng.normal(0.0, 0.6, size=n)  # attenuated proxy of b0 (explained)
    b3 = rng.gamma(0.5, size=n)  # orthogonal independent signal 2
    x = np.column_stack([b0, b1, b2, b3])
    y = 0.8 * b0 + 0.6 * b3 + 0.3 * cov[:, 0] + rng.normal(0.0, 0.7, size=n)
    labels = rng.integers(0, 60, size=n)
    return cov, x, y, labels


def _ols_one_sided_p(
    y: np.ndarray, target: np.ndarray, controls: np.ndarray, se_kind: str, labels: np.ndarray
) -> tuple[float, float, float]:
    fit_kwargs: dict = {}
    if se_kind == 'gene':
        fit_kwargs = {'cov_type': 'HC0'}
    elif se_kind == 'region':
        fit_kwargs = {'cov_type': 'cluster', 'cov_kwds': {'groups': labels, 'use_correction': False}}
    res = sm.OLS(y, np.column_stack([target, controls])).fit(**fit_kwargs)
    beta = float(res.params[0])
    se = float(res.bse[0])
    p = float(norm.sf(beta / se))
    return beta, se, p


@pytest.mark.parametrize('standard_errors', ['region', 'gene', 'classical'])
def test_conditional_unit_matches_statsmodels_for_all_se_kinds(standard_errors) -> None:
    cov, x, y, labels = _conditional_fixture()
    base_c = np.column_stack([np.ones(len(y)), regression.standardise(cov)])
    clusters = regression.Clusters.from_labels(labels)
    fit = regression.Design(base_c, x, standard_errors, clusters).fit(y[:, None])
    marg_z = fit.beta[0] / fit.standard_error[0]
    marg_p = regression.upper_tail_p(marg_z)
    alpha = 0.01
    hits = regression.Design(base_c, x, standard_errors, clusters).conditional_unit(
        0, y, np.flatnonzero(marg_p < alpha), fit.beta[0], fit.standard_error[0], marg_p, alpha
    )
    by_bio = {h.biosample: h for h in hits}
    assert len(by_bio) == 4
    # Near-duplicates {0, 1} split into round-1 independent lead + indistinguishable twin; 3 enters round 2
    lead_01 = 0 if by_bio[0].status == 'independent' else 1
    twin_01 = 1 - lead_01
    b_lead, b3 = by_bio[lead_01], by_bio[3]
    assert (b_lead.status, b_lead.round) == ('independent', 1)
    assert (b3.status, b3.round) == ('independent', 2)
    np.testing.assert_allclose(
        [b3.beta, b3.standard_error, b3.p_value],
        _ols_one_sided_p(y, x[:, 3], np.column_stack([base_c, x[:, [lead_01]]]), standard_errors, labels),
        rtol=1e-10,
    )
    # Non-leads conditioned on both leads [lead_01, 3], and reverse pairwise test p(lead | non_lead)
    both_leads = np.column_stack([base_c, x[:, [lead_01, 3]]])
    for nl in (twin_01, 2):
        h = by_bio[nl]
        np.testing.assert_allclose(
            [h.beta, h.standard_error, h.p_value],
            _ols_one_sided_p(y, x[:, nl], both_leads, standard_errors, labels),
            rtol=1e-10,
        )
        _, _, exp_rev_p = _ols_one_sided_p(
            y, x[:, h.lead_biosample], np.column_stack([base_c, x[:, [nl]]]), standard_errors, labels
        )
        assert h.reverse_p_value == pytest.approx(exp_rev_p, rel=1e-10)


def test_conditional_unit_distinguishes_independent_indistinguishable_and_explained() -> None:
    cov, x, y, labels = _conditional_fixture()
    outcomes = regression.Outcomes(np.arange(len(y)), np.zeros(len(y), dtype=int), y, n_units=1)
    batch = list(regression.enrichment(cov, x, outcomes, 'region', labels, conditional_alpha=0.01))[0]
    by_bio = {h.biosample: h for h in batch.conditional}
    lead_01 = 0 if by_bio[0].status == 'independent' else 1
    twin_01 = 1 - lead_01
    assert by_bio[lead_01].round == 1
    assert by_bio[3].status == 'independent' and by_bio[3].round == 2
    assert by_bio[twin_01].status == 'indistinguishable' and by_bio[twin_01].lead_biosample == lead_01
    rev_twin = by_bio[twin_01].reverse_p_value
    assert rev_twin is not None and rev_twin >= 0.01
    rev_expl = by_bio[2].reverse_p_value
    assert by_bio[2].status == 'explained' and by_bio[2].lead_biosample == lead_01
    assert rev_expl is not None and rev_expl < 0.01
