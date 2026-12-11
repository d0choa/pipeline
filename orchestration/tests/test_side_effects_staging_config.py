"""Tests for the side effects staging pipeline config."""

from datetime import timedelta

import pytest
from airflow.models import DagBag

from orchestration.dags.config.clinical_staging import ClinicalStagingConfig


@pytest.fixture(scope='module')
def config() -> ClinicalStagingConfig:
    """The shipped side effects config."""
    return ClinicalStagingConfig('side_effects_staging.yaml')


def test_side_effects_staging_steps(config: ClinicalStagingConfig) -> None:
    """Two steps in order; both run as the llm account and writes under the ema version directory."""
    assert config.steps() == ['pis_side_effects_ema', 'pts_side_effects_ema']
    assert config.bucket == 'gs://side_effects_staging'
    assert config.step_definition('pts_side_effects_ema')['depends_on'] == ['pis_side_effects_ema']
    uri = f'gs://side_effects_staging/ema/{config.staging_version}'
    for step in config.steps():
        assert config.release_uri(step) == uri
        assert config.step_config(step)['release_uri'] == uri
    assert list(config.step_config('pis_side_effects_ema')['steps']) == ['side_effects_ema']
    assert list(config.step_config('pts_side_effects_ema')['steps']) == ['side_effects_ema']
    step = 'pts_side_effects_ema'
    assert config.service_account_for(step) == 'clinical-staging-llm@open-targets-eu-dev.iam.gserviceaccount.com'
    assert config.machine_type_for(step) == 'n1-highmem-8'
    assert config.execution_timeout_for(step) == timedelta(hours=30)
    assert config.service_account_for('pis_side_effects_ema') == config.service_account_for(step)


def test_pts_step_sets_the_claude_workspace_env(config: ClinicalStagingConfig) -> None:
    """The extraction checks ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID by this exact name."""
    assert config.step_env_vars('pts_side_effects_ema') == {
        'PTS_STEP': 'side_effects_ema',
        'PTS_CONFIG_PATH': '/config.yaml',
        'ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID': 'wrkspc_01PEuYsbEifFUZBttcpwP49Q',
        'ANTHROPIC_GOOGLE_CLOUD_PROJECT': 'open-targets-eu-dev',
    }


def test_snapshot_is_the_staging_version(config: ClinicalStagingConfig) -> None:
    """The pts snapshot setting resolves to the run's version."""
    (task,) = config.step_config('pts_side_effects_ema')['steps']['side_effects_ema']
    assert task['settings']['snapshot'] == config.staging_version


def test_dag_is_registered(dag_bag: DagBag) -> None:
    """The DAG imports with its own id; the pts step waits for the pis step."""
    dag = dag_bag.dags['side_effects_staging']
    assert set(dag.task_group.children) == {'pis_side_effects_ema', 'pts_side_effects_ema'}
    start = dag.get_task('pts_side_effects_ema.upload_config_pts_side_effects_ema')
    assert start.upstream_task_ids == {'pis_side_effects_ema.end_pis_side_effects_ema'}


@pytest.mark.parametrize('dag_id', ['side_effects_staging', 'clinical_staging'])
def test_each_staging_file_registers_only_its_own_dag(dag_id: str) -> None:
    """Parsing one DAG file alone defines that DAG only, so the two files can share the builder."""
    bag = DagBag(dag_folder=f'src/orchestration/dags/{dag_id}.py')
    assert not bag.import_errors
    assert set(bag.dags) == {dag_id}
