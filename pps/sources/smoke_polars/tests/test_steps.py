import os
import subprocess
import sys
from pathlib import Path

import polars as pl
import pytest
import yaml
from pps.step import resolve_step
from pydantic import ValidationError


def test_write_smoke_resolves_with_its_settings():
    _, settings_model = resolve_step('smoke_polars.write_smoke')

    assert settings_model.model_validate({'destination': 'gs://bucket/smoke'}).destination == 'gs://bucket/smoke'
    with pytest.raises(ValidationError):
        settings_model.model_validate({})


def test_pps_runs_write_smoke_with_the_polars_task(tmp_path: Path):
    """The one-step config of a Batch run, run as the image runs it: `pps -s <step> -c <step>.yaml`."""
    destination = tmp_path / 'output' / 'smoke'
    config = {
        'scratchpad': {'output': str(tmp_path / 'output')},
        'steps': {
            'smoke': [
                {
                    'name': 'polars write smoke',
                    'step': 'smoke_polars.write_smoke',
                    'settings': {'destination': '${output}/smoke'},
                }
            ]
        },
    }
    (tmp_path / 'smoke.yaml').write_text(yaml.safe_dump(config))
    cmd = [str(Path(sys.executable).parent / 'pps'), '-s', 'smoke', '-c', 'smoke.yaml', '-w', 'work']
    result = subprocess.run(cmd, cwd=tmp_path, env=os.environ, capture_output=True, text=True, check=False)

    assert result.returncode == 0, result.stderr
    assert pl.read_parquet(destination).to_dicts() == [{'id': 1, 'name': 'pps'}, {'id': 2, 'name': 'smoke'}]
