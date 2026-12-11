"""Airflow DAG that stages the side effects the EMA product information states.

This runs outside the release. It fetches the EMA product information, has Claude extract
the side effects from section 4.8 of each SmPC, and publishes a write-once snapshot under
``gs://side_effects_staging/ema/<staging_version>``.

It is the clinical staging DAG, run over its own config: see
:py:func:`orchestration.utils.staging_dag.build_staging_dag`.

Snapshots are write-once, so a rerun after a partial failure needs a new ``staging_version``.
The record store under ``gs://side_effects_staging/store`` is reused, so nothing is paid twice.
"""

from __future__ import annotations

from orchestration.dags.config.clinical_staging import ClinicalStagingConfig
from orchestration.utils.staging_dag import build_staging_dag

dag = build_staging_dag(
    'side_effects_staging',
    ClinicalStagingConfig('side_effects_staging.yaml'),
    ['side_effects_staging', 'preprocessing'],
)

if __name__ == '__main__':
    dag.test()
