"""The session of a polars step."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Session:
    """The session of a step run by the polars task.

    Polars needs no shared engine, so it holds nothing yet; it keeps the `(session, settings)`
    signature of every step.
    """
