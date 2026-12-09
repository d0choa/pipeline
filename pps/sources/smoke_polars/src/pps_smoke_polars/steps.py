"""Steps of the polars smoke test member."""

import polars as pl
from pps_polars.session import Session
from pydantic import BaseModel


class WriteSmokeSettings(BaseModel):
    """Settings of `write_smoke`."""

    destination: str
    """Path of the parquet file written by the step, local or `gs://`."""


def write_smoke(session: Session, settings: WriteSmokeSettings) -> None:
    """Write a two-row parquet file to `settings.destination`, replacing any file there."""
    pl.DataFrame({'id': [1, 2], 'name': ['pps', 'smoke']}).write_parquet(settings.destination, mkdir=True)
