"""Tests for the pps steps of a staging DAG, linked by name to the sibling `pps.yaml`."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest
import yaml
from airflow.sdk import DAG, BaseOperator

from orchestration.dags.config.staging_pipeline import StagingDagConfig
from orchestration.utils import strhash
from orchestration.utils.staging import build_staging_dag

if TYPE_CHECKING:
    from pathlib import Path

PPS_VERSION = '0.0.0.dev1.feat-pps.abc1234'
CONFIG = f"""
description: a staging dag with pps steps
env: test
environments:
  prod:
    input: {{source: gs://source_inputs}}
    output: gs://data_bucket/prod/20261209T100000
    scratchpad: {{pps_version: {PPS_VERSION}, rows: '100'}}
  test:
    input: {{source: gs://data_bucket/fixtures/20261209T090000/source_inputs}}
    output: gs://data_bucket/test/20261209T100000
    scratchpad: {{pps_version: {PPS_VERSION}, rows: '2'}}
setup:
  - from: https://example.com/v4.0.0-dev.1/install_dependencies_on_cluster.sh
    to: '{{{{output}}}}/bin/install_dependencies_on_cluster.sh'
  - from: https://example.com/v4.0.0-dev.1/cli.py
    to: '{{{{output}}}}/bin/cli.py'
infrastructure:
  clusters:
    main:
      num_workers: 2
      metadata: {{GENTROPY_REF: v4.0.0-dev.1}}
      init_actions_uris: ['{{{{output}}}}/bin/install_dependencies_on_cluster.sh']
steps:
  smoke:
    kind: dataproc
    definition:
      cluster: main
  smoke_again:
    depends_on: [smoke]
    kind: dataproc
    definition:
      cluster: main
  standalone:
    depends_on: [smoke_again]
    kind: dataproc
    definition:
      cluster: main
      main: '{{{{output}}}}/bin/cli.py'
      args: step=gentropy_standalone step.input_path={{{{output}}}}/output/smoke
"""
PPS = """
package: pps-smoke-spark
scratchpad:
  input.source: work/source
  output: work/output
  label: smoke
steps:
  smoke:
    - name: pyspark write smoke
      step: smoke_spark.write_smoke
      settings:
        destination: ${output}/output/smoke
        source: ${input.source}
      session: {write_mode: overwrite}
  smoke_again:
    - name: pyspark write smoke again
      step: smoke_spark.write_smoke
      settings:
        destination: ${output}/output/smoke_again
"""
RUN = 'gs://data_bucket/test/20261209T100000'
FILTERS = {'strhash': strhash}


def write_dag(tmp_path: Path, config: str = CONFIG, pps: str | None = PPS) -> Path:
    """Write a DAG folder with `config.yaml` and, unless `pps` is None, `pps.yaml`."""
    dag_dir = tmp_path / 'a_dag'
    dag_dir.mkdir()
    (dag_dir / 'config.yaml').write_text(config)
    if pps is not None:
        (dag_dir / 'pps.yaml').write_text(pps)
    return dag_dir


@pytest.fixture
def config(tmp_path: Path) -> StagingDagConfig:
    return StagingDagConfig(write_dag(tmp_path))


@pytest.fixture
def tasks(config: StagingDagConfig) -> dict[str, Any]:
    with DAG(dag_id=config.dag_id, schedule=None, user_defined_filters=FILTERS) as dag:
        build_staging_dag(config)
    return {task.task_id: task for task in dag.tasks if isinstance(task, BaseOperator)}


class TestPpsStepConfig:
    """The one-step config uploaded for each pps step."""

    def test_holds_only_its_step_and_the_merged_scratchpad(self, config: StagingDagConfig) -> None:
        """The environment overrides the defaults, and its keys absent from the defaults pass through."""
        uploaded = yaml.safe_load(config.pps_step_config('smoke'))
        assert uploaded == {
            'scratchpad': {
                'input.source': 'gs://data_bucket/fixtures/20261209T090000/source_inputs',
                'output': RUN,
                'label': 'smoke',
                'pps_version': PPS_VERSION,
                'rows': '2',
            },
            'steps': {
                'smoke': [
                    {
                        'name': 'pyspark write smoke',
                        'step': 'smoke_spark.write_smoke',
                        'settings': {'destination': '${output}/output/smoke', 'source': '${input.source}'},
                        'session': {'write_mode': 'overwrite'},
                    }
                ]
            },
        }

    def test_is_in_the_config_folder_of_the_run(self, config: StagingDagConfig) -> None:
        assert config.pps_step_config_uri('smoke') == f'{RUN}/config/pps/smoke.yaml'

    def test_needs_the_pps_version_of_the_environment(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match='pps_version'):
            StagingDagConfig(write_dag(tmp_path, CONFIG.replace(f'pps_version: {PPS_VERSION}, ', '')))

    def test_dag_without_pps_yaml_has_no_pps_steps(self, tmp_path: Path) -> None:
        standalone_only = CONFIG[: CONFIG.index('  smoke:')] + CONFIG[CONFIG.index('  standalone:') :].replace(
            '    depends_on: [smoke_again]\n', ''
        )
        config = StagingDagConfig(write_dag(tmp_path, standalone_only, pps=None))
        assert config.pps is None


class TestBuildPpsSteps:
    """The tasks of the pps steps and of their cluster."""

    def test_pps_step_runs_the_pps_entrypoint_with_its_config(self, tasks: dict[str, Any]) -> None:
        job = tasks['smoke.run'].py_spark_job
        assert job.main_python_file_uri == f'{RUN}/bin/pps/dataproc_pps_run.py'
        assert list(job.args) == ['-s', 'smoke', '-c', 'smoke.yaml']
        assert list(job.file_uris) == [f'{RUN}/config/pps/smoke.yaml']

    def test_standalone_step_keeps_its_definition(self, tasks: dict[str, Any]) -> None:
        job = tasks['standalone.run'].py_spark_job
        assert job.main_python_file_uri == f'{RUN}/bin/cli.py'
        assert list(job.args) == ['step=gentropy_standalone', f'step.input_path={RUN}/output/smoke']
        assert not list(job.file_uris)

    def test_uploads_the_step_configs_and_the_pps_files(self, config: StagingDagConfig, tasks: dict[str, Any]) -> None:
        for step in ('smoke', 'smoke_again'):
            upload = tasks[f'upload_pps_config_{step}']
            assert upload.contents == config.pps_step_config(step)
            assert str(upload.dst_uri) == f'{RUN}/config/pps/{step}.yaml'
        assert str(tasks['upload_pps_entrypoint'].src_path).endswith('assets/dataproc_pps_run.py')
        assert str(tasks['upload_pps_entrypoint'].dst_uri) == f'{RUN}/bin/pps/dataproc_pps_run.py'
        assert str(tasks['upload_pps_init_action'].src_path).endswith('assets/install_dependencies_on_cluster.sh')
        assert str(tasks['upload_pps_init_action'].dst_uri) == f'{RUN}/bin/pps/install_dependencies_on_cluster.sh'

    def test_cluster_waits_for_the_pps_uploads(self, tasks: dict[str, Any]) -> None:
        assert {
            'upload_pps_config_smoke',
            'upload_pps_config_smoke_again',
            'upload_pps_entrypoint',
            'upload_pps_init_action',
        } <= tasks['create_cluster_main'].upstream_task_ids

    def test_cluster_installs_the_member_at_the_pinned_version(self, tasks: dict[str, Any]) -> None:
        """The pps init action runs first, with the package ref and the member in the metadata."""
        cluster_config = tasks['create_cluster_main'].cluster_config
        init_actions = [action['executable_file'] for action in cluster_config['initialization_actions']]
        assert init_actions == [
            f'{RUN}/bin/pps/install_dependencies_on_cluster.sh',
            f'{RUN}/bin/install_dependencies_on_cluster.sh',
        ]
        assert cluster_config['gce_cluster_config']['metadata'] == {
            'GENTROPY_REF': 'v4.0.0-dev.1',
            'PACKAGE_REF': f'pps-smoke-spark%40v{PPS_VERSION}',
            'PACKAGE_MEMBER': 'pps-smoke-spark',
        }


def test_scratchpad_values_are_stringified(tmp_path: Path) -> None:
    """Scalar defaults and environment values become strings; lists keep their shape, with string items."""
    config = CONFIG.replace("rows: '100'", 'rows: 100').replace("rows: '2'", 'rows: 2')
    pps = PPS.replace('  label: smoke\n', '  label: smoke\n  workers: 4\n  sample: true\n  ids: [1, b]\n')
    scratchpad = yaml.safe_load(StagingDagConfig(write_dag(tmp_path, config, pps)).pps_step_config('smoke'))[
        'scratchpad'
    ]
    assert scratchpad['rows'] == '2'
    assert scratchpad['workers'] == '4'
    assert scratchpad['sample'] == 'true'
    assert scratchpad['ids'] == ['1', 'b']
