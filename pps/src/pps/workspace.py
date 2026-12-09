"""Members of the pps workspace and the members a change affects.

Standard library only, so CI can run it before installing anything:

    git diff --name-only HEAD^1 HEAD | PYTHONPATH=pps/src python -m pps.workspace affected
    PYTHONPATH=pps/src python -m pps.workspace members

Both print a JSON list of ``{"member": <name>, "package": <distribution>}``, with an
empty name for core.
"""

from __future__ import annotations

import json
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCES = 'sources'
REPO_TRIGGERS = frozenset({'ruff.toml', '.github/workflows/check.yaml'})
"""Repository files outside the workspace whose change affects every member."""


def canonical_name(name: str) -> str:
    return re.sub(r'[-_.]+', '-', name).lower()


@dataclass(frozen=True)
class Member:
    name: str
    """Folder name under `sources/`, empty for core."""
    package: str
    """Canonical distribution name, e.g. `pps-spark`."""
    path: Path
    """Folder relative to the workspace root."""
    requirements: tuple[str, ...]
    """Declared dependencies, as in `project.dependencies`."""
    workspace_dependencies: frozenset[str]
    """Packages of the members it depends on."""


def _member(root: Path, path: Path) -> Member:
    pyproject = tomllib.loads((root / path / 'pyproject.toml').read_text())
    sources = pyproject.get('tool', {}).get('uv', {}).get('sources', {})
    return Member(
        name=path.name if path != Path() else '',
        package=canonical_name(pyproject['project']['name']),
        path=path,
        requirements=tuple(pyproject['project'].get('dependencies', [])),
        workspace_dependencies=frozenset(canonical_name(n) for n, s in sources.items() if s.get('workspace')),
    )


def members(root: Path = ROOT) -> list[Member]:
    """Core, then every folder in `sources/` holding a `pyproject.toml`, by name."""
    paths = sorted(p.parent.relative_to(root) for p in (root / SOURCES).glob('*/pyproject.toml'))
    return [_member(root, Path()), *(_member(root, p) for p in paths)]


def affected(root: Path, changed: list[str]) -> list[Member]:
    """Members to check after a change to `changed`, paths relative to the repository root.

    A change in a member's folder affects the member and every member depending on it,
    directly or not. Any other change in the workspace (core, lockfile, Dockerfile) or to
    a file in `REPO_TRIGGERS` affects every member. The workspace sits at the top of the
    repository.
    """
    all_members = members(root)
    prefix = f'{root.name}/'
    by_name = {m.name: m for m in all_members if m.name}
    selected: set[str] = set()
    for path in changed:
        if path in REPO_TRIGGERS:
            return all_members
        if not path.startswith(prefix):
            continue
        parts = Path(path.removeprefix(prefix)).parts
        if parts[0] != SOURCES:
            return all_members
        if len(parts) > 1 and parts[1] in by_name:
            selected.add(by_name[parts[1]].package)

    grew = True
    while grew:
        dependants = {m.package for m in all_members if m.workspace_dependencies & selected}
        grew = not dependants <= selected
        selected |= dependants
    return [m for m in all_members if m.package in selected]


def _print(selected: list[Member]) -> None:
    print(json.dumps([{'member': m.name, 'package': m.package} for m in selected]))  # noqa: T201


def main(argv: list[str]) -> int:
    match argv:
        case ['affected']:
            _print(affected(ROOT, [line.strip() for line in sys.stdin if line.strip()]))
        case ['members']:
            _print(members())
        case _:
            print('usage: python -m pps.workspace {affected|members}', file=sys.stderr)  # noqa: T201
            return 2
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
