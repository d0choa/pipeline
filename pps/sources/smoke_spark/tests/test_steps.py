from pathlib import Path

import pytest
from pps.step import resolve_step
from pydantic import ValidationError


def test_write_smoke_resolves_with_its_settings():
    _, settings_model = resolve_step('smoke_spark.write_smoke')

    assert settings_model.model_validate({'destination': 'gs://bucket/smoke'}).destination == 'gs://bucket/smoke'
    with pytest.raises(ValidationError):
        settings_model.model_validate({})


@pytest.mark.spark
def test_write_smoke_writes_a_parquet_dataset(tmp_path: Path):
    from pps_spark.session import Session

    step, settings_model = resolve_step('smoke_spark.write_smoke')
    session = Session(spark_uri='local[1]', write_mode='overwrite', dynamic_allocation=False)
    destination = tmp_path / 'smoke'

    step(session, settings_model(destination=str(destination)))

    assert session.spark.read.parquet(str(destination)).count() > 0
