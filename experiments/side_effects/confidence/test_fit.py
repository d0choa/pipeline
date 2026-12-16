import importlib.util
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location('confidence_fit', Path(__file__).with_name('fit.py'))
fit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fit)


def test_fit_groups_folds_by_label():
    groups = [f'P{i % 23}' for i in range(300)]
    fold = fit.grouped_folds(groups)
    assert set(fold) == set(range(fit.FOLDS))
    for product in set(groups):
        assert len({f for g, f in zip(groups, fold, strict=True) if g == product}) == 1


def test_fit_recovers_the_direction_of_a_feature():
    rng = np.random.default_rng(1)
    x = np.column_stack([rng.random(2000), rng.random(2000)])
    y = (rng.random(2000) < 1 / (1 + np.exp(-(4 * x[:, 0] - 2)))).astype(float)
    intercept, coefficients = fit.fit_logistic(x, y)
    assert coefficients[0] > 2
    assert abs(coefficients[1]) < 1
    assert fit.auc(y, fit.predict(x, intercept, coefficients)) > 0.7


def test_auc_ties_count_half():
    assert fit.auc(np.array([1.0, 0.0, 1.0, 0.0]), np.array([0.5, 0.5, 0.5, 0.5])) == 0.5
    assert fit.auc(np.array([1.0, 0.0]), np.array([0.9, 0.1])) == 1.0
