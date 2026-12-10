"""Airflow DAG that stages the side effects of the 100-product EMA sample.

This runs outside the release, over the EMA download of the ``side_effects_staging`` DAG
(``gs://side_effects_staging/ema/<staging_version>/input/ema``). It extracts the side effects
from the products listed in ``sample-100.jsonl`` (see ``experiments/side_effects/sample``) and
publishes a write-once snapshot as the ``side_effects_sample`` dataset.

It is the clinical staging DAG, run over its own config: see
:py:func:`orchestration.utils.staging_dag.build_staging_dag`.
"""

from __future__ import annotations

from orchestration.dags.config.clinical_staging import ClinicalStagingConfig
from orchestration.utils.staging_dag import build_staging_dag

dag = build_staging_dag(
    'side_effects_sample',
    ClinicalStagingConfig('side_effects_sample.yaml'),
    ['side_effects_staging', 'preprocessing'],
)

if __name__ == '__main__':
    dag.test()
