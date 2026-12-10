"""Tests for the agent guidance: `AGENTS.md` and the skills of the pps workspace.

Every backticked `pps …` or `make …` command in them must name an existing `pps`
subcommand and options, or an existing makefile target. A `make` command runs from the
repository root; `make -C pps …` runs the pps makefile.
"""

from __future__ import annotations

import re
import shlex
import subprocess
import sys
from functools import cache
from pathlib import Path

import pytest

from pps.local import ENV_OPTION
from pps.workspace import ROOT

REPO = ROOT.parent
AGENTS = ROOT / 'AGENTS.md'
SKILLS = ROOT / '.agents' / 'skills'
SKILL_NAMES = ('pps-subpackages', 'pps-dag-config', 'pps-dag-run', 'pps-tooling')
DOCS = (AGENTS, *(SKILLS / name / 'SKILL.md' for name in SKILL_NAMES))
REPORT = ('files changed', 'commands run', 'PR opened')

CODE = re.compile(r'```[^\n]*\n(.*?)```|`([^`\n]+)`', re.DOTALL)
COMMAND = re.compile(r'^(?:uv run(?: --\S+)* )?(pps|make)(?= |$)(.*)$')
PLACEHOLDER = re.compile(r'<[^>]*>|…')


def commands(path: Path) -> list[tuple[str, list[str]]]:
    """The `pps` and `make` commands of a document, as the program and its arguments.

    Each inline code span, and each line of a fenced block, is one candidate. A placeholder
    (`<name>`, `…`) is one argument; `[…]` marks optional arguments, kept; `a|b` keeps `a`.
    """
    found = []
    for block, inline in CODE.findall(path.read_text()):
        for line in block.splitlines() if block else [inline]:
            if not (m := COMMAND.match(line.strip())):
                continue
            text = PLACEHOLDER.sub('PLACEHOLDER', m[2]).replace('[', ' ').replace(']', ' ')
            found.append((m[1], [arg.split('|')[0] for arg in shlex.split(text, comments=True)]))
    return found


@cache
def pps_help(*words: str) -> tuple[int, str]:
    """The exit code and help of `pps <words> -h`."""
    cmd = [sys.executable, '-c', 'from pps.core import main; main()', *words, '-h']
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=False)
    return result.returncode, result.stdout + result.stderr


def pps_problem(args: list[str]) -> str | None:
    """Why `pps <args>` names no existing subcommand or option, or None."""
    words = []
    for arg in args:
        if arg.startswith('-') or arg == 'PLACEHOLDER':
            break
        words.append(arg)
    code, help_text = pps_help(*words)
    if code != 0:
        return f'`pps {" ".join(words)}` is no command: {help_text.strip().splitlines()[-1]}'
    options = {arg.split('=')[0] for arg in args if arg.startswith('-')} - {ENV_OPTION}
    if missing := sorted(o for o in options if not re.search(rf'(?<![\w-]){re.escape(o)}(?![\w-])', help_text)):
        return f'`pps {" ".join(words)}` has no option {", ".join(missing)}'
    return None


def make_problem(args: list[str]) -> str | None:
    """Why `make <args>` names no existing target, or None. Recursive makes run dry as well."""
    directory = REPO
    if args[:1] == ['-C']:
        directory, args = REPO / args[1], args[2:]
    args = [a.replace('PLACEHOLDER', 'smoke_polars') for a in args]
    result = subprocess.run(['make', '-n', *args], cwd=directory, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        return f'`make {" ".join(args)}` in {directory.relative_to(REPO)} fails: {result.stderr.strip()}'
    return None


def test_the_guidance_documents_exist():
    assert [d for d in DOCS if not d.is_file()] == []


def test_the_claude_skills_folder_links_to_the_agents_skills_folder():
    link = ROOT / '.claude' / 'skills'

    assert link.is_symlink()
    assert link.readlink() == Path('../.agents/skills')


@pytest.mark.parametrize('name', SKILL_NAMES)
def test_each_skill_links_to_the_process_and_ends_with_the_report(name: str):
    text = (SKILLS / name / 'SKILL.md').read_text()
    last_section = ' '.join(text.rsplit('\n## ', 1)[-1].split())

    assert '../../../AGENTS.md' in text, 'the skill links to pps/AGENTS.md for the process'
    assert last_section.startswith('Report')
    assert all(item in last_section for item in REPORT)


@pytest.mark.parametrize('path', DOCS, ids=lambda p: str(p.relative_to(ROOT)))
def test_every_command_exists(path: Path):
    problems = [
        problem
        for program, args in commands(path)
        if (problem := (pps_problem(args) if program == 'pps' else make_problem(args)))
    ]

    assert problems == []


def test_a_command_naming_no_subcommand_or_target_is_caught(tmp_path: Path):
    doc = tmp_path / 'doc.md'
    doc.write_text('Run `pps adr frobnicate`, `pps schema --bogus`, `make -C pps nothing`, `make test-pps`.\n')

    problems = [pps_problem(a) if p == 'pps' else make_problem(a) for p, a in commands(doc)]

    assert [problem is not None for problem in problems] == [True, True, True, False]
