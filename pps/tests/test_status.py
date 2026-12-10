"""Tests for the datasource status files: `pps status [check [--base <rev>]]`."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import yaml

from pps.core import TOOLS
from pps.status import check, main, summary

DAGS = 'orchestration/src/orchestration/dags'
PPS_VERSION = '2026.12.9'


def history(*phases: str) -> list[dict]:
    return [{'phase': p, 'pr': 100 + i, 'merged': f'2026-12-{10 + i:02d}'} for i, p in enumerate(phases)]


def status(source: str = 'gwas_catalog', **fields) -> dict:
    return {
        'source': source,
        'kind': 'incremental',
        'phase': 'verifying',
        'member': 'pps-gwas-catalog',
        'dag': None,
        'pin': None,
        'history': [],
        **fields,
    }


def at(phase_list: tuple[str, ...], **fields) -> dict:
    """A status at the last of `phase_list`, reached through each of them."""
    return status(phase=phase_list[-1], history=history(*phase_list), **fields)


THROUGH_TESTED = ('approved', 'developing', 'tested')
THROUGH_PRODUCTION = (*THROUGH_TESTED, 'production')
NEW_FILE = 'is new since {base}, so it starts at verifying with no history, or at approved by its own PR'


def write_status(root: Path, fields: dict, folder: str | None = None) -> Path:
    path = root / 'docs' / 'sources' / (folder or fields['source']) / 'status.yaml'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(fields, sort_keys=False))
    return path


def write_dag(root: Path, dag: str, prod_pin: str) -> None:
    folder = root.parent / DAGS / dag
    folder.mkdir(parents=True, exist_ok=True)
    prod = {'input': {}, 'output': 'gs://bucket/prod/20261209T000000', 'scratchpad': {'pps_version': prod_pin}}
    config = {
        'description': 'GWAS Catalog curated associations',
        'env': 'prod',
        'environments': {
            'prod': prod,
            'test': {'input': {}, 'output': 'gs://bucket/test/20261209T000000', 'scratchpad': {'pps_version': 'x'}},
        },
        'steps': {'ingest': {'kind': 'batch', 'definition': {}}},
    }
    (folder / 'config.yaml').write_text(yaml.safe_dump(config, sort_keys=False))


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """A pps workspace with the member pps-gwas-catalog, inside a repository root (`tmp_path`)."""
    root = tmp_path / 'pps'
    for folder, name in (('.', 'PPS'), ('sources/gwas_catalog', 'pps-gwas-catalog')):
        (root / folder).mkdir(parents=True, exist_ok=True)
        (root / folder / 'pyproject.toml').write_text(f'[project]\nname = "{name}"\nversion = "0.0.0"\n')
    return root


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True, check=True)
    return result.stdout.strip()


@pytest.fixture
def repo(root: Path) -> Path:
    """`root` in a git repository with one commit, `base`."""
    repo = root.parent
    git(repo, 'init', '-q', '-b', 'main')
    git(repo, 'config', 'user.name', 'test')
    git(repo, 'config', 'user.email', 'test@example.com')
    git(repo, 'commit', '-q', '--allow-empty', '-m', 'empty')
    return repo


def commit_base(repo: Path) -> str:
    git(repo, 'add', '-A')
    git(repo, 'commit', '-q', '-m', 'base')
    return git(repo, 'rev-parse', 'HEAD')


def test_status_is_a_tool():
    assert 'status' in TOOLS


def test_no_status_files_pass(root: Path):
    assert check(root) == []


def test_the_repository_status_files_pass():
    assert main(['check']) == 0


@pytest.mark.parametrize(
    'fields',
    [
        status(),
        at(('approved',)),
        at(THROUGH_TESTED, member='pps-gwas-catalog', dag='gwas_catalog'),
        status(member=None),
    ],
)
def test_a_consistent_status_passes(root: Path, fields: dict):
    (root.parent / DAGS / 'gwas_catalog').mkdir(parents=True)
    write_status(root, fields)

    assert check(root) == []


def test_a_one_time_source_freezes_after_integration(root: Path):
    write_dag(root, 'gwas_catalog', PPS_VERSION)
    phases = (*THROUGH_PRODUCTION, 'integrated', 'frozen')
    write_status(root, at(phases, kind='one-time', dag='gwas_catalog', pin=PPS_VERSION))

    assert check(root) == []


@pytest.mark.parametrize(
    ('fields', 'message'),
    [
        (status(kind='weekly'), 'kind'),
        (status(phase='done'), 'phase'),
        (status(owner='me'), 'owner'),
        (status(history=[{'phase': 'approved', 'pr': 'x', 'merged': '2026-12-10'}]), 'pr'),
        (status(history=[{'phase': 'approved', 'pr': 1, 'merged': 'yesterday'}]), 'merged'),
        (status(member='gwas-catalog'), 'member'),
    ],
)
def test_a_status_breaking_the_schema_is_rejected(root: Path, fields: dict, message: str):
    path = write_status(root, fields)

    problems = check(root)

    assert len(problems) == 1
    assert problems[0].startswith(f'{path.relative_to(root.parent)}: ')
    assert message in problems[0]


@pytest.mark.parametrize(
    ('fields', 'message'),
    [
        (at(('approved', 'developing', 'approved')), 'developing to approved'),
        (at(('approved', 'tested')), 'approved to tested'),
        (at(('developing',)), 'verifying to developing'),
        (status(phase='approved'), 'phase approved'),
        (status(phase='developing', history=history('approved')), 'phase developing'),
        (
            at((*THROUGH_PRODUCTION, 'integrated', 'frozen'), dag='gwas_catalog', pin=PPS_VERSION),
            'only a one-time source',
        ),
    ],
)
def test_a_backward_skipped_or_inconsistent_phase_is_rejected(root: Path, fields: dict, message: str):
    write_dag(root, 'gwas_catalog', PPS_VERSION)
    write_status(root, fields)

    problems = check(root)

    assert len(problems) == 1
    assert message in problems[0]


def test_a_status_in_the_wrong_folder_is_rejected(root: Path):
    write_status(root, status(), folder='other')

    assert check(root) == ['pps/docs/sources/other/status.yaml: source gwas_catalog does not match the folder other']


def test_an_unknown_member_or_dag_is_rejected(root: Path):
    write_status(root, at(THROUGH_TESTED, member='pps-unknown', dag='unknown'))

    problems = check(root)

    assert len(problems) == 2
    assert 'pps-unknown is not a workspace member' in problems[0]
    assert f'{DAGS}/unknown' in problems[1]


def test_a_production_pin_matching_the_dag_passes(root: Path):
    write_dag(root, 'gwas_catalog', PPS_VERSION)
    write_status(root, at(THROUGH_PRODUCTION, dag='gwas_catalog', pin=PPS_VERSION))

    assert check(root) == []


def test_a_production_pin_mismatch_is_rejected(root: Path):
    write_dag(root, 'gwas_catalog', '2026.12.1')
    write_status(root, at((*THROUGH_PRODUCTION, 'integrated'), dag='gwas_catalog', pin=PPS_VERSION))

    problems = check(root)

    assert len(problems) == 1
    assert f'pin {PPS_VERSION}' in problems[0]
    assert '2026.12.1' in problems[0]


@pytest.mark.parametrize('missing', ['dag', 'pin', 'member'])
def test_production_needs_member_dag_and_pin(root: Path, missing: str):
    write_dag(root, 'gwas_catalog', PPS_VERSION)
    write_status(root, at(THROUGH_PRODUCTION, **{'dag': 'gwas_catalog', 'pin': PPS_VERSION, missing: None}))

    problems = check(root)

    assert len(problems) == 1
    assert missing in problems[0]


def test_unchanged_or_one_step_forward_from_the_base_passes(repo: Path, root: Path):
    write_status(root, at(('approved',)))
    base = commit_base(repo)

    assert check(root, base=base) == []
    write_status(root, at(('approved', 'developing')))
    assert check(root, base=base) == []


def test_a_new_status_file_at_verifying_passes_against_the_base(repo: Path, root: Path):
    base = commit_base(repo)
    write_status(root, status())

    assert check(root, base=base) == []


def test_a_new_status_file_approved_by_its_own_pr_passes_against_the_base(repo: Path, root: Path):
    base = commit_base(repo)
    write_status(root, at(('approved',)))

    assert check(root, base=base) == []


@pytest.mark.parametrize('phases', [('approved', 'developing'), ('approved', 'developing', 'tested')])
def test_a_new_status_file_past_approved_is_rejected_against_the_base(repo: Path, root: Path, phases: tuple):
    base = commit_base(repo)
    write_status(root, at(phases))

    assert check(root) == []
    assert check(root, base=base) == [f'pps/docs/sources/gwas_catalog/status.yaml: {NEW_FILE.format(base=base)}']


def test_a_deleted_status_file_is_rejected_against_the_base(repo: Path, root: Path):
    path = write_status(root, at(('approved',)))
    base = commit_base(repo)
    path.unlink()

    assert check(root) == []
    assert check(root, base=base) == [
        f'pps/docs/sources/gwas_catalog/status.yaml: exists at {base} but is gone: a status file is never removed'
    ]


def test_a_renamed_status_file_is_rejected_against_the_base(repo: Path, root: Path):
    path = write_status(root, at(('approved',)))
    base = commit_base(repo)
    path.unlink()
    write_status(root, at(('approved', 'developing'), source='gwas'))

    problems = check(root, base=base)

    assert problems == [
        f'pps/docs/sources/gwas/status.yaml: {NEW_FILE.format(base=base)}',
        f'pps/docs/sources/gwas_catalog/status.yaml: exists at {base} but is gone: a status file is never removed',
    ]


@pytest.mark.parametrize(
    ('after', 'message'),
    [
        (at(('approved', 'developing', 'tested')), 'more than one step'),
        (status(phase='approved', history=[{'phase': 'approved', 'pr': 1, 'merged': '2026-12-10'}]), 'rewrites'),
        (status(), 'rewrites'),
    ],
)
def test_a_rewritten_history_or_a_jump_from_the_base_is_rejected(repo: Path, root: Path, after: dict, message: str):
    write_status(root, at(('approved',)))
    base = commit_base(repo)
    write_status(root, after)

    assert check(root) == []
    problems = check(root, base=base)
    assert len(problems) == 1
    assert message in problems[0]


def test_an_unknown_base_is_rejected(repo: Path, root: Path):
    write_status(root, status())
    commit_base(repo)

    assert check(root, base='no-such-revision') == ['base revision no-such-revision not found']


def test_check_exits_with_the_problems(repo: Path, root: Path, capsys: pytest.CaptureFixture[str]):
    write_status(root, at(('approved',)))
    base = commit_base(repo)
    write_status(root, at(('approved', 'developing', 'tested')))

    assert main(['--root', str(root), 'check']) == 0
    assert main(['--root', str(root), 'check', '--base', base]) == 1
    assert 'more than one step' in capsys.readouterr().err


def test_summary_lists_every_datasource(root: Path, capsys: pytest.CaptureFixture[str]):
    write_dag(root, 'gwas_catalog', PPS_VERSION)
    write_status(root, at(THROUGH_PRODUCTION, dag='gwas_catalog', pin=PPS_VERSION))
    write_status(root, status('finngen', kind='one-time', member=None))

    assert main(['--root', str(root)]) == 0
    lines = capsys.readouterr().out.splitlines()

    assert lines[0].split() == ['source', 'kind', 'phase', 'member', 'dag', 'pin']
    assert [line.split() for line in lines[1:]] == [
        ['finngen', 'one-time', 'verifying', '-', '-', '-'],
        ['gwas_catalog', 'incremental', 'production', 'pps-gwas-catalog', 'gwas_catalog', PPS_VERSION],
    ]
    assert summary(root) == '\n'.join(lines)
