import pkgutil
import subprocess
import sys
from collections import Counter
from importlib import resources

from pps.core import main, task_packages

SPARK_MODULES = ('pyspark', 'delta', 'hail')


def test_main_is_importable():
    assert callable(main)


def test_core_alone_declares_no_task_packages():
    """Task packages come from the `pps.tasks` entry points of installed members only."""
    assert task_packages() == []


def test_task_types_are_unique():
    """Otter keys tasks by module name, so a duplicate would silently override another task."""
    task_types = Counter(
        m.name
        for package in task_packages()
        for m in pkgutil.iter_modules([str(resources.files(package))])
        if not m.ispkg
    )
    assert [t for t, n in task_types.items() if n > 1] == []


def test_core_imports_without_spark():
    script = f"""
import importlib, pkgutil, sys
import pps
for m in pkgutil.walk_packages(pps.__path__, 'pps.'):
    importlib.import_module(m.name)
loaded = sorted(n for n in sys.modules if n.split('.')[0] in {SPARK_MODULES!r})
assert not loaded, loaded
"""
    result = subprocess.run([sys.executable, '-c', script], capture_output=True, text=True, check=False)

    assert result.returncode == 0, result.stderr
