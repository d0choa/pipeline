"""Regress every unit's L2G scores on every biosample's specificity, adjusting for covariates.

`enrichment` is the entry point: one ordinary least squares slope, standard error and one-sided
p-value per unit and biosample, with cluster-robust errors over genomic regions by default.
`Design` holds what does not depend on the outcome, so it is computed once per panel.

Arrays are genes x columns: outcomes are genes x units (a unit is a study, or a pooled group
of studies), predictors genes x biosamples, and results units x biosamples.
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

import numpy as np

DEFAULT_MAX_BYTES = 128 * 2**20
"""Default size of the largest array a batch of units holds."""

_NO_VARIANCE = 1e-10
"""Residual sum of squares, relative to the predictor's own, below which it counts as zero."""

StandardErrors = Literal['region', 'gene', 'classical']
ConditionalStatus = Literal['independent', 'indistinguishable', 'explained']


@dataclass(frozen=True)
class ConditionalHit:
    """Conditional classification and statistics for one marginally significant (unit, biosample) pair."""

    unit: int
    biosample: int
    status: ConditionalStatus
    round: int | None
    beta: float
    standard_error: float
    p_value: float
    lead_biosample: int
    reverse_p_value: float | None


def _cluster_or_gene_se(
    x_star: np.ndarray,
    residuals: np.ndarray,
    sxx: np.ndarray,
    standard_errors: StandardErrors,
    clusters: Clusters | None,
    df: int,
) -> np.ndarray:
    """Standard errors for pre-residualised predictors `x_star` (G x m) and residuals `residuals` (G x m)."""
    if standard_errors == 'classical':
        rss = np.maximum((residuals**2).sum(0), 0.0)
        with np.errstate(divide='ignore', invalid='ignore'):
            return np.where(sxx > 0, np.sqrt(rss / df / sxx), np.nan)
    prod = x_star * residuals
    noise = (clusters.sum(prod) ** 2).sum(0) if clusters is not None else (prod**2).sum(0)
    with np.errstate(divide='ignore', invalid='ignore'):
        return np.where(sxx > 0, np.sqrt(np.maximum(noise, 0.0)) / sxx, np.nan)


def _conditional_fit_given_basis(
    y_tilde: np.ndarray,
    x_cand_tilde: np.ndarray,
    q_cond: np.ndarray,
    orig_x2_cand: np.ndarray,
    standard_errors: StandardErrors,
    clusters: Clusters | None,
    base_p: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Fit `y_tilde` on each column of `x_cand_tilde`, additionally conditioning on orthonormal `q_cond`."""
    y_star = y_tilde - q_cond @ (q_cond.T @ y_tilde)
    x_star = x_cand_tilde - q_cond @ (q_cond.T @ x_cand_tilde)
    sxx_raw = (x_star**2).sum(0)
    sxx = np.where(sxx_raw > _NO_VARIANCE * orig_x2_cand, sxx_raw, 0.0)
    with np.errstate(divide='ignore', invalid='ignore'):
        beta = np.where(sxx > 0, (x_star.T @ y_star) / sxx, np.nan)
    residuals = y_star[:, None] - x_star * np.nan_to_num(beta)[None, :]
    df = y_tilde.shape[0] - (base_p + q_cond.shape[1]) - 1
    se = np.where(np.isnan(beta), np.nan, _cluster_or_gene_se(x_star, residuals, sxx, standard_errors, clusters, df))
    with np.errstate(divide='ignore', invalid='ignore'):
        z = beta / se
    z = np.where(np.isfinite(z), z, np.nan)
    return beta, se, z, upper_tail_p(z), sxx


def _conditional_fit_pairwise(
    y_tilde: np.ndarray,
    x_target_tilde: np.ndarray,
    x_cond_tilde: np.ndarray,
    orig_x2_target: np.ndarray,
    standard_errors: StandardErrors,
    clusters: Clusters | None,
    base_p: int,
) -> np.ndarray:
    """Vectorized 1-vs-1 reverse conditional fits of `x_target_tilde[:, j]` given `x_cond_tilde[:, j]`."""
    c_norm = np.linalg.norm(x_cond_tilde, axis=0)
    q_col = x_cond_tilde / np.where(c_norm > 0, c_norm, 1.0)
    has_cond = c_norm > 0
    x_star = np.where(
        has_cond[None, :], x_target_tilde - q_col * (q_col * x_target_tilde).sum(0)[None, :], x_target_tilde
    )
    y_star = np.where(has_cond[None, :], y_tilde[:, None] - q_col * (q_col.T @ y_tilde)[None, :], y_tilde[:, None])
    sxx_raw = (x_star**2).sum(0)
    sxx = np.where(sxx_raw > _NO_VARIANCE * orig_x2_target, sxx_raw, 0.0)
    with np.errstate(divide='ignore', invalid='ignore'):
        beta = np.where(sxx > 0, (y_star * x_star).sum(0) / sxx, np.nan)
    residuals = y_star - x_star * np.nan_to_num(beta)[None, :]
    df = y_tilde.shape[0] - (base_p + 1) - 1
    se = np.where(np.isnan(beta), np.nan, _cluster_or_gene_se(x_star, residuals, sxx, standard_errors, clusters, df))
    with np.errstate(divide='ignore', invalid='ignore'):
        z = beta / se
    z = np.where(np.isfinite(z), z, np.nan)
    return upper_tail_p(z)


def residualise(covariates: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    """Project the columns of `matrix` off the column space of `covariates`.

    Args:
        covariates: genes x p, including the intercept column.
        matrix: genes x k.

    Returns:
        genes x k residuals.
    """
    q, _ = np.linalg.qr(covariates)
    return matrix - q @ (q.T @ matrix)


@dataclass(frozen=True)
class Clusters:
    """A grouping of genes, kept as a sort order so a cluster sum is one `reduceat`."""

    codes: np.ndarray
    """Index of each gene's cluster, in the order `sum` returns clusters."""
    order: np.ndarray
    """Gene indices sorted so that each cluster's genes are contiguous."""
    starts: np.ndarray
    """Offset into `order` at which each cluster begins."""

    @classmethod
    def from_labels(cls, labels: np.ndarray) -> Clusters:
        """Group genes that share a label.

        Args:
            labels: one label per gene, of any sortable type.

        Returns:
            The clusters.
        """
        codes = np.unique(labels, return_inverse=True)[1].ravel()
        order = np.argsort(codes, kind='stable')
        boundaries = np.diff(codes[order]) != 0
        starts = np.flatnonzero(np.concatenate([[True], boundaries]))
        return cls(codes=codes, order=order, starts=starts)

    @property
    def count(self) -> int:
        """Number of clusters."""
        return len(self.starts)

    def sum(self, matrix: np.ndarray) -> np.ndarray:
        """Add up the rows of `matrix` within each cluster.

        Args:
            matrix: genes x ..., summed along the first axis.

        Returns:
            clusters x ... sums, in the order of `codes`.
        """
        return np.add.reduceat(matrix[self.order], self.starts, axis=0)


def region_labels(chromosome: np.ndarray, position: np.ndarray, window: int) -> np.ndarray:
    """Label each gene with the fixed genomic window its position falls in.

    Windows are fixed, not sliding: `chromosome:floor(position / window)`.

    Args:
        chromosome: chromosome per gene.
        position: position per gene, normally the TSS.
        window: window size in base pairs.

    Returns:
        A string label per gene.
    """
    bins = (np.asarray(position, dtype=np.int64) // window).astype(str)
    return np.char.add(np.char.add(np.asarray(chromosome, dtype=str), ':'), bins)


@dataclass(frozen=True)
class Fit:
    """Slopes and their standard errors, units x biosamples.

    Both are NaN where a predictor has no variance left after the covariates.
    """

    beta: np.ndarray
    standard_error: np.ndarray


class Design:
    """A fixed set of covariates, predictors and clusters, to fit many outcomes against.

    Everything that does not depend on the outcome is computed here, once per panel, and
    reused for every unit passed to `fit`.
    """

    def __init__(
        self,
        covariates: np.ndarray,
        predictors: np.ndarray,
        standard_errors: StandardErrors,
        clusters: Clusters | None = None,
        *,
        max_bytes: int = DEFAULT_MAX_BYTES,
    ) -> None:
        """Prepare the design.

        Args:
            covariates: genes x p, including the intercept column.
            predictors: genes x biosamples.
            standard_errors: `region` for cluster-robust errors over `clusters`; `gene` for one
                cluster per gene (HC0); `classical` for one common noise variance.
            clusters: the gene clusters; required for, and only used by, `region`.
            max_bytes: size of the largest array `fit` holds when summing by region.

        Raises:
            ValueError: if `standard_errors` is `region` and no clusters are given.
        """
        if standard_errors == 'region' and clusters is None:
            raise ValueError('region standard errors need clusters')
        self.standard_errors = standard_errors
        self._max_bytes = max_bytes
        self._q, _ = np.linalg.qr(covariates)
        # Covariate adjustment, once per biosample: keep the part of each biosample's
        # specificity that gene length and density do not explain. Frisch-Waugh-Lovell: a
        # regression on this residual gives exactly the full model's slope.
        self._xr = residualise(covariates, predictors)
        # a predictor the covariates explain leaves rounding noise, not zero; treat it as none
        sxx = (self._xr**2).sum(0)
        self._orig_x2 = (predictors**2).sum(0)
        self._sxx = np.where(sxx > _NO_VARIANCE * self._orig_x2, sxx, 0.0)
        self._base_p = covariates.shape[1]
        self._df = covariates.shape[0] - self._base_p - 1
        self._clusters = clusters if standard_errors == 'region' else None
        if self._clusters is not None:
            # per-region totals that `_noise_by_region` reuses for every unit
            self._xx = self._clusters.sum(self._xr**2)
            self._xq = self._clusters.sum(self._xr[:, :, None] * self._q[:, None, :])

    def fit(self, y: np.ndarray) -> Fit:
        """Fit every outcome column against every predictor column.

        Args:
            y: genes x units outcomes, not residualised.

        Returns:
            The fit, units x biosamples.
        """
        qy = self._q.T @ y
        # The slope can use the raw outcome: the adjusted specificity is already independent of
        # the covariates, so adjusting y too would not change it. One matrix product per batch.
        with np.errstate(divide='ignore', invalid='ignore'):
            beta = np.where(self._sxx > 0, (y.T @ self._xr) / self._sxx, np.nan)
        if self.standard_errors == 'classical':
            # one noise variance for every gene: the textbook OLS standard error
            syy = (y**2).sum(0) - (qy**2).sum(0)
            rss = np.maximum(syy[:, None] - beta**2 * self._sxx, 0.0)
            with np.errstate(divide='ignore', invalid='ignore'):
                return Fit(beta, np.where(np.isnan(beta), np.nan, np.sqrt(rss / self._df / self._sxx)))
        # Sandwich standard errors: built from the residuals themselves rather than assuming
        # every gene is equally noisy, which L2G (mostly 0, a few large scores) is not.
        beta0 = np.nan_to_num(beta)
        noise = self._noise_by_region(y, qy, beta0) if self._clusters is not None else self._noise_by_gene(y, qy, beta0)
        with np.errstate(divide='ignore', invalid='ignore'):
            return Fit(beta, np.where(np.isnan(beta), np.nan, np.sqrt(np.maximum(noise, 0.0)) / self._sxx))

    def _noise_by_gene(self, y: np.ndarray, qy: np.ndarray, beta0: np.ndarray) -> np.ndarray:
        """How much the slope could wobble from noise, letting each gene be as noisy as it is (HC0).

        Computes, per unit and biosample, sum over genes of (x~_g * e_g)^2: each gene's adjusted
        specificity times its residual, squared. This is the middle term of the sandwich variance,
        so the standard error is sqrt(this) / sum(x~^2).
        """
        yr = y - self._q @ qy
        x2 = self._xr**2
        return (yr**2).T @ x2 - 2 * beta0 * (yr.T @ (x2 * self._xr)) + beta0**2 * (x2**2).sum(0)

    def _noise_by_region(self, y: np.ndarray, qy: np.ndarray, beta0: np.ndarray) -> np.ndarray:
        """As `_noise_by_gene`, but genes in one region pool their residuals and count as one.

        Nearby tissue-specific genes can all be picked up by one association, so a per-gene error
        would count that one signal several times and overstate the evidence.

        Computes, per unit and biosample, sum over regions of (sum over the region's genes of
        x~_g * e_g)^2: the products are added up within each region first, then squared.
        """
        clusters = self._clusters
        assert clusters is not None  # only called with clusters
        n_clusters, n_biosamples, p = self._xq.shape
        xq = self._xq.reshape(n_clusters * n_biosamples, p)
        noise = np.empty_like(beta0)
        batch = max(1, self._max_bytes // (8 * n_clusters * n_biosamples))
        for start in range(0, y.shape[1], batch):
            stop = min(start + batch, y.shape[1])
            genes, units = np.nonzero(y[:, start:stop])
            scores = np.zeros((n_clusters, stop - start, n_biosamples))
            # sum over each unit's scored genes only; its other scores are zero
            np.add.at(scores, (clusters.codes[genes], units), y[genes, start + units][:, None] * self._xr[genes])
            # then subtract what the covariates and the slope explain, using the per-region totals
            dense = (xq @ qy[:, start:stop]).reshape(n_clusters, n_biosamples, stop - start)
            scores -= dense.transpose(0, 2, 1)
            scores -= beta0[None, start:stop, :] * self._xx[:, None, :]
            noise[start:stop] = (scores**2).sum(0)
        return noise

    def conditional_unit(
        self,
        unit: int,
        y: np.ndarray,
        sig_indices: np.ndarray,
        marg_beta: np.ndarray,
        marg_se: np.ndarray,
        marg_p: np.ndarray,
        alpha: float,
        *,
        max_steps: int = 20,
    ) -> list[ConditionalHit]:
        """Run forward stepwise selection and reverse pairwise checks over one unit's significant biosamples.

        Reuses `self._q`, `self._xr`, and `self._clusters` via Frisch-Waugh-Lovell rather than
        rebuilding the full covariate design at every step.

        Args:
            unit: global unit index for the returned `ConditionalHit` records.
            y: genes outcome vector for this unit.
            sig_indices: indices of marginally significant biosamples (`marg_p < alpha`).
            marg_beta: marginal slopes (length biosamples).
            marg_se: marginal standard errors (length biosamples).
            marg_p: marginal p-values (length biosamples).
            alpha: one-sided significance threshold for selecting and retaining conditional leads.
            max_steps: maximum number of forward stepwise leads to select.

        Returns:
            One `ConditionalHit` per biosample in `sig_indices`.
        """
        if len(sig_indices) == 0:
            return []
        marg_z = np.where(marg_se[sig_indices] > 0, marg_beta[sig_indices] / marg_se[sig_indices], -np.inf)
        # Deterministic ordering: lowest p-value first, breaking float64 underflow ties by highest z.
        order = np.lexsort((-marg_z, marg_p[sig_indices]))
        sig = sig_indices[order]
        if len(sig) == 1:
            b = int(sig[0])
            return [
                ConditionalHit(
                    unit=unit,
                    biosample=b,
                    status='independent',
                    round=1,
                    beta=float(marg_beta[b]),
                    standard_error=float(marg_se[b]),
                    p_value=float(marg_p[b]),
                    lead_biosample=b,
                    reverse_p_value=None,
                )
            ]

        y_tilde = y - self._q @ (self._q.T @ y)
        u = self._xr[:, sig]
        orig_x2 = self._orig_x2[sig]
        k = len(sig)

        leads_local = [0]
        lead_stats: dict[int, tuple[int, float, float, float]] = {
            0: (1, float(marg_beta[sig[0]]), float(marg_se[sig[0]]), float(marg_p[sig[0]]))
        }
        v0 = u[:, 0]
        q_cond = (v0 / np.linalg.norm(v0))[:, None]

        for step in range(2, min(max_steps, k) + 1):
            rem = [i for i in range(k) if i not in leads_local]
            if not rem:
                break
            beta_r, se_r, z_r, p_r, _ = _conditional_fit_given_basis(
                y_tilde, u[:, rem], q_cond, orig_x2[rem], self.standard_errors, self._clusters, self._base_p
            )
            passing = np.flatnonzero(np.isfinite(p_r) & (p_r < alpha))
            if len(passing) == 0:
                break
            best_pos = int(passing[np.argmax(z_r[passing])])
            chosen = rem[best_pos]
            leads_local.append(chosen)
            lead_stats[chosen] = (step, float(beta_r[best_pos]), float(se_r[best_pos]), float(p_r[best_pos]))
            # Two-pass modified Gram-Schmidt keeps q_cond orthonormal as leads are appended.
            v = u[:, chosen].copy()
            v -= q_cond @ (q_cond.T @ v)
            v -= q_cond @ (q_cond.T @ v)
            norm = float(np.linalg.norm(v))
            if norm > 0.0:
                q_cond = np.column_stack([q_cond, v / norm])

        hits: dict[int, ConditionalHit] = {}
        for idx in leads_local:
            rnd, cb, cse, cp = lead_stats[idx]
            b = int(sig[idx])
            hits[idx] = ConditionalHit(
                unit=unit,
                biosample=b,
                status='independent',
                round=rnd,
                beta=cb,
                standard_error=cse,
                p_value=cp,
                lead_biosample=b,
                reverse_p_value=None,
            )

        non_leads = [i for i in range(k) if i not in leads_local]
        if non_leads:
            nl_arr = np.asarray(non_leads, dtype=np.int64)
            beta_nl, se_nl, _, p_nl, _ = _conditional_fit_given_basis(
                y_tilde, u[:, nl_arr], q_cond, orig_x2[nl_arr], self.standard_errors, self._clusters, self._base_p
            )
            if len(leads_local) == 1:
                best_lead_pos = np.zeros(len(non_leads), dtype=np.int64)
            else:
                z_given_lead = np.empty((len(leads_local), len(non_leads)), dtype=np.float64)
                sxx_given_lead = np.empty((len(leads_local), len(non_leads)), dtype=np.float64)
                for li, lead_loc in enumerate(leads_local):
                    vl = u[:, lead_loc]
                    ql = (vl / np.linalg.norm(vl))[:, None]
                    _, _, zl, _, sxxl = _conditional_fit_given_basis(
                        y_tilde, u[:, nl_arr], ql, orig_x2[nl_arr], self.standard_errors, self._clusters, self._base_p
                    )
                    z_given_lead[li] = zl
                    sxx_given_lead[li] = sxxl
                # If collinear with a lead (sxx == 0), treat that lead as completely explaining it; else lowest z.
                score_for_lead = np.where(sxx_given_lead == 0.0, -np.inf, z_given_lead)
                best_lead_pos = np.array(
                    [
                        0 if np.all(np.isnan(score_for_lead[:, ni])) else int(np.nanargmin(score_for_lead[:, ni]))
                        for ni in range(len(non_leads))
                    ],
                    dtype=np.int64,
                )

            explaining_leads = np.asarray([leads_local[pos] for pos in best_lead_pos], dtype=np.int64)
            rev_p = _conditional_fit_pairwise(
                y_tilde,
                u[:, explaining_leads],
                u[:, nl_arr],
                orig_x2[explaining_leads],
                self.standard_errors,
                self._clusters,
                self._base_p,
            )
            for ni, nl_loc in enumerate(non_leads):
                rp = float(rev_p[ni])
                status: ConditionalStatus = 'indistinguishable' if (np.isnan(rp) or rp >= alpha) else 'explained'
                hits[nl_loc] = ConditionalHit(
                    unit=unit,
                    biosample=int(sig[nl_loc]),
                    status=status,
                    round=None,
                    beta=float(beta_nl[ni]),
                    standard_error=float(se_nl[ni]),
                    p_value=float(p_nl[ni]),
                    lead_biosample=int(sig[explaining_leads[ni]]),
                    reverse_p_value=rp,
                )

        return [hits[i] for i in range(k)]


_ERFC = np.vectorize(math.erfc, otypes=[float])


def upper_tail_p(z: np.ndarray) -> np.ndarray:
    """One-sided p-value `P(Z >= z)` under a standard normal, keeping NaN as NaN.

    Computed with `erfc`, so it stays above zero far into the tail.

    Args:
        z: z-statistics of any shape.

    Returns:
        p-values of the same shape.
    """
    out = np.full(z.shape, np.nan)
    finite = np.isfinite(z)
    out[finite] = 0.5 * _ERFC(z[finite] / math.sqrt(2.0))
    return out


def standardise(values: np.ndarray) -> np.ndarray:
    """Centre each column and scale it to unit variance; a constant column is only centred."""
    spread = values.std(0)
    return (values - values.mean(0)) / np.where(spread > 0, spread, 1.0)


@dataclass(frozen=True)
class Outcomes:
    """A genes x units outcome matrix, given by its nonzero entries."""

    genes: np.ndarray
    units: np.ndarray
    values: np.ndarray
    n_units: int


@dataclass(frozen=True)
class Enrichment:
    """The results for units `start` to `start + len(beta)`, units x biosamples, NaN where undefined."""

    start: int
    beta: np.ndarray
    standard_error: np.ndarray
    p_value: np.ndarray
    conditional: tuple[ConditionalHit, ...] = ()


def enrichment(
    covariates: np.ndarray,
    predictors: np.ndarray,
    outcomes: Outcomes,
    standard_errors: StandardErrors,
    regions: np.ndarray | None = None,
    *,
    max_bytes: int = DEFAULT_MAX_BYTES,
    conditional_alpha: float | None = None,
    max_conditional_steps: int = 20,
) -> Iterator[Enrichment]:
    """Regress every unit's outcomes on each predictor, with an intercept and the standardised covariates.

    Args:
        covariates: genes x k, without an intercept column.
        predictors: genes x biosamples.
        outcomes: the genes x units outcomes.
        standard_errors: as for `Design`.
        regions: one label per gene, the clusters for `region` standard errors.
        max_bytes: size of the largest array a batch of units holds.
        conditional_alpha: when set, run stepwise + pairwise conditional analysis over marginally
            significant biosamples (`p_value < conditional_alpha`) in each unit.
        max_conditional_steps: maximum forward selection steps per unit when `conditional_alpha` is set.

    Yields:
        The results, a batch of units at a time, in unit order.
    """
    n_genes = predictors.shape[0]
    clusters = None if regions is None else Clusters.from_labels(regions)
    # Drop constant covariates before QR: qr() gives an arbitrary orthonormal column for a zero column.
    varying = covariates[:, covariates.std(0) > 0] if covariates.shape[1] else covariates
    design_covariates = (
        np.column_stack([np.ones(n_genes), standardise(varying)]) if varying.shape[1] else np.ones((n_genes, 1))
    )
    design = Design(
        design_covariates,
        predictors,
        standard_errors,
        clusters,
        max_bytes=max_bytes,
    )
    batch = max(1, max_bytes // (8 * n_genes))
    order = np.argsort(outcomes.units, kind='stable')
    genes, units, values = outcomes.genes[order], outcomes.units[order], outcomes.values[order]
    bounds = np.searchsorted(units, np.arange(0, outcomes.n_units + batch, batch))
    for i, start in enumerate(range(0, outcomes.n_units, batch)):
        stop = min(start + batch, outcomes.n_units)
        rows = slice(bounds[i], bounds[i + 1])
        y = np.zeros((n_genes, stop - start))
        y[genes[rows], units[rows] - start] = values[rows]
        fit = design.fit(y)
        with np.errstate(divide='ignore', invalid='ignore'):
            z = fit.beta / fit.standard_error
        z = np.where(np.isfinite(z), z, np.nan)
        p = upper_tail_p(z)
        conditional_hits: list[ConditionalHit] = []
        if conditional_alpha is not None:
            for u_local in range(stop - start):
                sig = np.flatnonzero(np.isfinite(p[u_local]) & (p[u_local] < conditional_alpha))
                if len(sig):
                    conditional_hits.extend(
                        design.conditional_unit(
                            start + u_local,
                            y[:, u_local],
                            sig,
                            fit.beta[u_local],
                            fit.standard_error[u_local],
                            p[u_local],
                            conditional_alpha,
                            max_steps=max_conditional_steps,
                        )
                    )
        yield Enrichment(start, fit.beta, fit.standard_error, p, tuple(conditional_hits))
