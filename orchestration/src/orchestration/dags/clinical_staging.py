"""DAG that stages every clinical_report input that needs a model or an LLM.

This runs outside the release. For each source — the AACT monthly archive and the
clinical mining inputs (TTD, EMA, PMDA) — it runs the LLM extraction and the NER
and stop-reason models, and publishes write-once, revision-tagged snapshots under
``gs://clinical_staging/<source>/<version>`` for ``unified_pipeline`` to copy in.

The handoff to the release is the same one every ingestion pipeline here uses:
a version-pinned path that a human names in ``pis/config.yaml``. There is no
Airflow dependency between the two, deliberately. If a release pins a version
that was never staged, its copy fails on a missing path.

Record stores under ``gs://clinical_staging/store`` are keyed on the text, model
and model revision, so a new version only runs the models over texts not seen
before. See ``orchestration/docs/datasources/clinical_staging/README.md``.
"""

from __future__ import annotations

from orchestration.dags.config.clinical_staging import ClinicalStagingConfig
from orchestration.utils.staging_dag import build_staging_dag

dag = build_staging_dag('clinical_staging', ClinicalStagingConfig(), ['clinical_staging', 'preprocessing'])

if __name__ == '__main__':
    dag.test()
