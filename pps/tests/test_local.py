import sys
from pathlib import Path

import pytest
import yaml

from pps import core
from pps.local import step_config

REPO = Path(__file__).resolve().parents[2]
SMOKE_DAG = REPO / 'orchestration' / 'src' / 'orchestration' / 'dags' / 'pps_smoke'
STEP_CONFIGS = REPO / 'orchestration' / 'tests' / 'fixtures' / 'pps_step_configs'


@pytest.mark.parametrize(('dag_dir', 'step'), [(SMOKE_DAG, 'smoke'), (STEP_CONFIGS / 'pps_flattening', 'copy')])
def test_test_environment_config_is_the_one_the_builder_uploads(dag_dir: Path, step: str) -> None:
    """The golden file is the builder's upload, pinned by orchestration/tests/test_staging_pps.py."""
    golden = yaml.safe_load((STEP_CONFIGS / f'{dag_dir.name}.{step}.yaml').read_text())
    assert step_config(dag_dir / 'pps.yaml', step, 'test') == golden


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
    config_path = Path(argv[argv.index('-c') + 1])
    assert yaml.safe_load(config_path.read_text()) == step_config(Path(pps_yaml), 'smoke', 'test')


def test_without_env_the_arguments_pass_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    args = ('-c', str(SMOKE_DAG / 'pps.yaml'), '-s', 'smoke')
    assert run_main(monkeypatch, *args) == list(args)


def test_env_must_be_an_environment_of_the_dag(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(SystemExit, match=r"environment staging is not in .*config.yaml: \['prod', 'test'\]"):
        run_main(monkeypatch, '-c', str(SMOKE_DAG / 'pps.yaml'), '-s', 'smoke', '--env', 'staging')


def test_env_needs_the_pps_yaml(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(SystemExit, match=r'--env needs -c <dag folder>/pps.yaml'):
        run_main(monkeypatch, '-s', 'smoke', '--env', 'test')
