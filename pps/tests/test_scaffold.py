"""Tests for `pps scaffold <name> --kind one-time|incremental|shared`.

Each scaffold runs in a copy of the workspace, in a throwaway repository. Its relock reads
the package index: after `uv sync --frozen`, the uv cache holds the wheels of core but not
the index pages a resolution needs. The member's checks then run offline, from the wheels
core installed.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
import yaml

from pps import status
from pps.core import TOOLS
from pps.scaffold import main
from pps.workspace import ROOT, affected, members

REPO = ROOT.parent
NAME = 'example_source'
PACKAGE = 'pps-example-source'
IGNORED = shutil.ignore_patterns('.venv', '__pycache__', '.ruff_cache', '.pytest_cache', 'docs')


def git(repo: Path, *args: str) -> None:
    subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True, check=True)


def workspace_copy(repo: Path) -> Path:
    """A copy of the pps workspace, without its docs, in a git repository at `repo`."""
    shutil.copytree(ROOT, repo / 'pps', ignore=IGNORED)
    for path in ('ruff.toml', 'common.mk'):
        shutil.copy(REPO / path, repo / path)
    git(repo, 'init', '-q', '-b', 'main')
    return repo / 'pps'


def scaffold(root: Path, name: str, kind: str) -> int:
    return main([name, '--kind', kind, '--root', str(root)])


def make(root: Path, target: str, member: str) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k not in {'VIRTUAL_ENV', 'UV_PROJECT_ENVIRONMENT'}}
    return subprocess.run(
        ['make', '-C', str(root), target, f'MEMBER={member}'],
        capture_output=True,
        text=True,
        env={**env, 'UV_OFFLINE': '1'},
        check=False,
    )


def locked_packages(root: Path) -> set[str]:
    return {p['name'] for p in tomllib.loads((root / 'uv.lock').read_text())['package']}


@pytest.fixture(scope='module')
def datasource(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A workspace copy with the incremental datasource `example_source` scaffolded."""
    root = workspace_copy(tmp_path_factory.mktemp('repo'))
    assert scaffold(root, NAME, 'incremental') == 0
    return root


def test_scaffold_is_a_tool():
    assert 'scaffold' in TOOLS


@pytest.mark.parametrize('name', ['Example', 'example-source', '1source', 'example__source', 'source_'])
def test_a_name_that_is_no_snake_case_identifier_is_rejected(tmp_path: Path, name: str):
    (tmp_path / 'pps').mkdir()

    assert main([name, '--kind', 'shared', '--root', str(tmp_path / 'pps')]) == 1
    assert list((tmp_path / 'pps').iterdir()) == []


@pytest.mark.parametrize(
    ('existing', 'kind'),
    [('sources/example_source/pyproject.toml', 'shared'), ('docs/sources/example_source/status.yaml', 'one-time')],
)
def test_an_existing_member_or_datasource_is_kept(tmp_path: Path, existing: str, kind: str):
    root = tmp_path / 'pps'
    (root / existing).parent.mkdir(parents=True)
    (root / existing).write_text('kept\n')
    before = sorted(root.rglob('*'))

    assert main([NAME, '--kind', kind, '--root', str(root)]) == 1
    assert sorted(root.rglob('*')) == before
    assert (root / existing).read_text() == 'kept\n'


def test_the_member_depends_on_core_through_the_workspace(datasource: Path):
    pyproject = tomllib.loads((datasource / 'sources' / NAME / 'pyproject.toml').read_text())
    core = tomllib.loads((datasource / 'pyproject.toml').read_text())

    assert pyproject['project']['name'] == PACKAGE
    assert 'pps' in pyproject['project']['dependencies']
    assert pyproject['tool']['uv']['sources'] == {'pps': {'workspace': True}}
    assert pyproject['dependency-groups']['dev'] == core['dependency-groups']['dev']
    assert pyproject['build-system'] == core['build-system']
    assert pyproject['tool']['ruff'] == {'extend': '../../../ruff.toml'}
    assert 'test' in pyproject['dependency-groups']


def test_the_member_has_an_example_step_its_test_and_schema(datasource: Path):
    member = datasource / 'sources' / NAME

    assert (member / 'src' / 'pps_example_source' / '__init__.py').exists()
    assert 'def example(' in (member / 'src' / 'pps_example_source' / 'steps.py').read_text()
    assert list((member / 'tests').glob('test_*.py'))
    assert list(json.loads((member / 'steps.schema.json').read_text())) == [f'{NAME}.example']


def test_a_datasource_starts_verifying_with_an_empty_decisions_folder(datasource: Path):
    docs = datasource / 'docs' / 'sources' / NAME
    record = status.Status.model_validate(yaml.safe_load((docs / 'status.yaml').read_text()))

    expected = status.Status(source=NAME, kind=status.Kind.INCREMENTAL, phase=status.Phase.VERIFYING, member=PACKAGE)
    assert record == expected
    assert [p.name for p in (docs / 'decisions').iterdir()] == ['.gitkeep']
    assert status.check(datasource) == []


def test_no_dag_folder_is_created(datasource: Path):
    assert not (datasource.parent / status.DAGS).exists()


def test_the_member_enters_the_lockfile(datasource: Path):
    assert PACKAGE in locked_packages(datasource)


def test_ci_and_the_release_scripts_discover_the_member(datasource: Path):
    assert PACKAGE in {m.package for m in members(datasource)}
    changed = [f'pps/sources/{NAME}/src/pps_example_source/steps.py']
    assert [m.package for m in affected(datasource, changed)] == [PACKAGE]

    script = f'import sys; sys.path.insert(0, {str(REPO / "scripts")!r}); import tag; print(sorted(tag.member_dirs()))'
    found = subprocess.run(
        [sys.executable, '-c', script], cwd=datasource.parent, capture_output=True, text=True, check=True
    )
    assert PACKAGE in found.stdout


@pytest.mark.parametrize('target', ['test', 'lint', 'schema-check'])
def test_the_member_passes_its_own_checks(datasource: Path, target: str):
    result = make(datasource, target, NAME)

    assert result.returncode == 0, result.stdout + result.stderr


def test_a_shared_member_has_no_docs(tmp_path: Path):
    root = workspace_copy(tmp_path)

    assert scaffold(root, 'shared_io', 'shared') == 0
    assert (root / 'sources' / 'shared_io' / 'pyproject.toml').exists()
    assert not (root / 'docs').exists()
    assert 'pps-shared-io' in locked_packages(root)
