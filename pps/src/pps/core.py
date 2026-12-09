"""Core module for the PPS application."""

import asyncio
from importlib.metadata import entry_points

from loguru import logger
from otter import Runner
from otter.manifest.model import Result

from pps.workspace import TASKS_ENTRY_POINT_GROUP


def task_packages() -> list[str]:
    """List the packages holding otter tasks.

    Each installed member can declare one in the ``pps.tasks`` entry point group, e.g.
    ``spark = "pps_spark.tasks"``.
    """
    return sorted(ep.value for ep in entry_points(group=TASKS_ENTRY_POINT_GROUP))


def main() -> None:
    """Main entry point for the PPS application."""
    runner = Runner('pps')
    runner.start()
    for package in task_packages():
        runner.register_tasks(package)
    s = asyncio.run(runner.run())

    if s.manifest.result not in [Result.PENDING, Result.SUCCESS]:
        logger.error(f'step {s.name} failed')
        raise SystemExit(1)
