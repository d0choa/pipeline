import os
import subprocess
import sys
from pathlib import Path

import yaml
from pps.core import task_packages

STEPS = """
from pathlib import Path

from pydantic import BaseModel

from pps_polars.session import Session


class TouchSettings(BaseModel):
    path: str


def touch(session: Session, settings: TouchSettings) -> None:
    assert isinstance(session, Session)
    Path(settings.path).write_text('ran')
"""


def run_pps(tmp_path: Path, settings: dict[str, str]) -> subprocess.CompletedProcess[str]:
    """Run `pps -s touch` with a step of a member `pps_fake` found on PYTHONPATH."""
    (tmp_path / 'pps_fake').mkdir()
    (tmp_path / 'pps_fake' / '__init__.py').write_text('')
    (tmp_path / 'pps_fake' / 'steps.py').write_text(STEPS)
    config = {'steps': {'touch': [{'name': 'polars touch a file', 'step': 'fake.touch', 'settings': settings}]}}
    (tmp_path / 'touch.yaml').write_text(yaml.safe_dump(config))
    env = {**os.environ, 'PYTHONPATH': str(tmp_path)}
    cmd = [str(Path(sys.executable).parent / 'pps'), '-s', 'touch', '-c', 'touch.yaml', '-w', 'work']
    return subprocess.run(cmd, cwd=tmp_path, env=env, capture_output=True, text=True, check=False)


def test_polars_task_is_registered_through_the_entry_point():
    assert 'pps_polars.tasks' in task_packages()


def test_polars_task_runs_the_step_with_its_settings(tmp_path: Path):
    result = run_pps(tmp_path, {'path': str(tmp_path / 'touched')})

    assert result.returncode == 0, result.stderr
    assert (tmp_path / 'touched').read_text() == 'ran'


def test_polars_task_fails_on_invalid_settings_before_running_the_step(tmp_path: Path):
    result = run_pps(tmp_path, {'paht': str(tmp_path / 'touched')})

    assert result.returncode != 0
    assert not (tmp_path / 'touched').exists()
