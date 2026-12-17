"""The full and default arms of a full-run snapshot's tables."""

from __future__ import annotations

import polars as pl

DEFAULT_ATTRIBUTION = 'product'


def default_arm(frame: pl.DataFrame) -> pl.DataFrame:
    """The default rows (``attribution = product``); a frame without the column reads as all product."""
    if 'attribution' not in frame.columns:
        return frame
    return frame.filter(pl.col('attribution') == DEFAULT_ATTRIBUTION)


def arm_frames(frame: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame]:
    """The ``(full, default)`` arms of ``frame``."""
    return frame, default_arm(frame)
