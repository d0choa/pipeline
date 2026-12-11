"""Tests for the side effects sample pipeline config."""

from datetime import timedelta

import pytest
from airflow.models import DagBag

from orchestration.dags.config.clinical_staging import ClinicalStagingConfig


@pytest.fixture(scope='module')
def config() -> ClinicalStagingConfig:
    """The shipped side effects sample config."""
    return ClinicalStagingConfig('side_effects_sample.yaml')


def test_side_effects_sample_step(config: ClinicalStagingConfig) -> None:
    """One pts step, running as the llm account over the EMA download's version directory."""
    step = 'pts_side_effects_ema_sample'
    assert config.steps() == [step]
    assert 'depends_on' not in config.step_definition(step)
    uri = 'gs://side_effects_staging/ema/2026-12-10'
    assert config.release_uri(step) == uri
    assert config.step_config(step)['release_uri'] == uri
    assert list(config.step_config(step)['steps']) == ['side_effects_ema_sample']
    assert config.service_account_for(step) == 'clinical-staging-llm@open-targets-eu-dev.iam.gserviceaccount.com'
    assert config.machine_type_for(step) == 'n1-highmem-8'
    assert config.execution_timeout_for(step) == timedelta(hours=30)
    assert config.step_env_vars(step) == {
        'PTS_STEP': 'side_effects_ema_sample',
        'PTS_CONFIG_PATH': '/config.yaml',
        'ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID': 'wrkspc_01PEuYsbEifFUZBttcpwP49Q',
        'ANTHROPIC_GOOGLE_CLOUD_PROJECT': 'open-targets-eu-dev',
    }


def test_dag_registers_only_its_own_dag() -> None:
    """Parsing the file alone defines the sample DAG only."""
    bag = DagBag(dag_folder='src/orchestration/dags/side_effects_sample.py')
    assert not bag.import_errors
    assert set(bag.dags) == {'side_effects_sample'}
