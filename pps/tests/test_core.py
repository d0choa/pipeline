import subprocess
import sys

from pps.core import main, task_packages

SPARK_MODULES = ('pyspark', 'delta', 'hail')


def test_main_is_importable():
    assert callable(main)


def test_core_alone_declares_no_task_packages():
    """Task packages come from the `pps.tasks` entry points of installed members only."""
    assert task_packages() == []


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
