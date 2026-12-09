import re
import sys
from pathlib import Path

import pytest
import yaml

from pps import core
from pps.local import step_config

REPO = Path(__file__).resolve().parents[2]
SMOKE_DAG = REPO / 'orchestration' / 'src' / 'orchestration' / 'dags' / 'pps_smoke'
STEP_CONFIGS = REPO / 'orchestration' / 'tests' / 'fixtures' / 'pps_step_configs'


def test_test_environment_config_is_the_one_the_builder_uploads() -> None:
    """The golden file is the builder's upload, pinned by orchestration/tests/test_staging_pps.py."""
    golden = yaml.safe_load((STEP_CONFIGS / 'pps_flattening.copy.yaml').read_text())
    assert step_config(STEP_CONFIGS / 'pps_flattening' / 'pps.yaml', 'copy', 'test') == golden


def test_smoke_dag_config_holds_its_step_and_test_environment() -> None:
    pps = yaml.safe_load((SMOKE_DAG / 'pps.yaml').read_text())
    test = yaml.safe_load((SMOKE_DAG / 'config.yaml').read_text())['environments']['test']
    config = step_config(SMOKE_DAG / 'pps.yaml', 'smoke', 'test')
    assert config['steps'] == {'smoke': pps['steps']['smoke']}
    assert config['scratchpad']['output'] == test['output']
    assert config['scratchpad']['pps_version'] == test['scratchpad']['pps_version']


def run_main(monkeypatch: pytest.MonkeyPatch, *args: str) -> list[str]:
    """Run `pps <args>` and return the arguments the Otter runner sees."""
    seen: list[str] = []
    monkeypatch.setattr(core, 'run_step', lambda: seen.extend(sys.argv[1:]))
    monkeypatch.setattr(sys, 'argv', ['pps', *args])
    core.main()
    return seen


def test_env_runs_the_step_with_the_merged_config(monkeypatch: pytest.MonkeyPatch) -> None:
    pps_yaml = str(SMOKE_DAG / 'pps.yaml')
    argv = run_main(monkeypatch, '-c', pps_yaml, '-s', 'smoke', '--env', 'test', '-w', 'work')

    assert '--env' not in argv
    assert argv[argv.index('-s') + 1] == 'smoke'
    assert argv[argv.index('-w') + 1] == 'work'
    written = yaml.safe_load(Path(argv[argv.index('-c') + 1]).read_text())
    expected = step_config(Path(pps_yaml), 'smoke', 'test')
    assert written['steps'] == expected['steps']
    assert {k: v for k, v in written['scratchpad'].items() if k != 'output'} == {
        k: v for k, v in expected['scratchpad'].items() if k != 'output'
    }


def test_env_writes_under_a_local_folder_of_the_environment_output(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A local run never overwrites the output of the DAG run it shares the environment with."""
    pps_yaml = SMOKE_DAG / 'pps.yaml'
    argv = run_main(monkeypatch, '-c', str(pps_yaml), '-s', 'smoke', '--env', 'test')

    output = yaml.safe_load(Path(argv[argv.index('-c') + 1]).read_text())['scratchpad']['output']
    env_output = step_config(pps_yaml, 'smoke', 'test')['scratchpad']['output']
    assert re.fullmatch(rf'{re.escape(env_output)}/local/\d{{8}}T\d{{6}}', output)
    assert output in capsys.readouterr().err


def test_without_env_the_arguments_pass_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    args = ('-c', str(SMOKE_DAG / 'pps.yaml'), '-s', 'smoke')
    assert run_main(monkeypatch, *args) == list(args)


def test_env_must_be_an_environment_of_the_dag(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(SystemExit, match=r"environment staging is not in .*config.yaml: \['prod', 'test'\]"):
        run_main(monkeypatch, '-c', str(SMOKE_DAG / 'pps.yaml'), '-s', 'smoke', '--env', 'staging')


def test_env_needs_the_pps_yaml(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(SystemExit, match=r'--env needs -c <dag folder>/pps.yaml'):
        run_main(monkeypatch, '-s', 'smoke', '--env', 'test')
