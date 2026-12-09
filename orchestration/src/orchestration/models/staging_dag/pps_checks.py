"""Import-time checks of a staging DAG with pps steps, and the placeholder rules of its two files.

A DAG step runs the pps step of the same name in `pps.yaml`, or else its own definition.
The checks fail when the DAG file is parsed, naming the DAG, the step and the rule.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from string import Template
from typing import TYPE_CHECKING, Any

from orchestration.models.staging_dag.placeholders import nested_strings

if TYPE_CHECKING:
    from orchestration.models.staging_dag.environment import StagingEnvironment
    from orchestration.models.staging_dag.pps import PpsConfig

PPS_ROOT = Path(__file__).resolve().parents[5] / 'pps'
"""The pps workspace in the repository checkout, holding a member in each `sources/<name>/`."""


class OtterTemplate(Template):
    """The placeholders Otter's scratchpad substitutes: `${name}` and `$name`, dots allowed, `$$` escaped."""

    idpattern = r'(?a:[_a-z][._a-z0-9\s]*[_a-z0-9])'  # as otter.scratchpad.model.ScratchpadTemplate


OWN_DEFINITION = {'dataproc': ('main', 'args'), 'batch': ('index', 'job'), 'vm': ('image', 'command')}
"""The definition fields of a step that runs its own program, by step kind."""
PPS_STEP_INFRASTRUCTURE = {
    'dataproc': ('cluster',),
    'batch': ('instance', 'instance_resource_spec', 'max_run_duration', 'max_retry_count'),
}
"""The definition fields of a step linked to `pps.yaml`, by step kind: where it runs; the builder sets the rest."""


class PpsCheckError(ValueError):
    """A DAG breaks a rule linking its steps to `pps.yaml`."""

    def __init__(self, dag_id: str, message: str) -> None:
        super().__init__(f'dag {dag_id}: {message}')


def canonical_name(name: str) -> str:
    """Return the canonical form of a distribution name, as in `pps.workspace`."""
    return re.sub(r'[-_.]+', '-', name).lower()


def workspace_dependencies(package: str, root: Path = PPS_ROOT) -> frozenset[str] | None:
    """Return the workspace members `package` declares in `[tool.uv.sources]`, or None if it is no member."""
    for pyproject_path in sorted(root.glob('sources/*/pyproject.toml')):
        pyproject = tomllib.loads(pyproject_path.read_text())
        if canonical_name(pyproject['project']['name']) != package:
            continue
        sources = pyproject.get('tool', {}).get('uv', {}).get('sources', {})
        return frozenset(canonical_name(n) for n, s in sources.items() if s.get('workspace'))
    return None


def check_placeholder_syntax(dag_id: str, config_text: str, pps_text: str) -> None:
    """Check that `{{…}}` is only in `config.yaml` and `${…}` only in `pps.yaml`, comments included.

    Raises:
        PpsCheckError: If a file contains the placeholders of the other.
    """
    if '{{' in pps_text:
        raise PpsCheckError(dag_id, 'pps.yaml contains {{…}}: its placeholders are ${…}, {{…}} is for config.yaml')
    if '${' in config_text:
        raise PpsCheckError(dag_id, 'config.yaml contains ${…}: its placeholders are {{…}}, ${…} is for pps.yaml')


def check_steps(dag_id: str, steps: dict[str, Any], pps: PpsConfig | None) -> None:
    """Check that each DAG step has exactly one definition, and that each pps step is used.

    Raises:
        PpsCheckError: If a step is in `pps.yaml` and has its own definition, is in neither,
            or if a step of `pps.yaml` is used by no DAG step.
    """
    pps_steps = set(pps.steps) if pps else set()
    for name, step in steps.items():
        if not isinstance(step, dict) or step.get('kind') not in OWN_DEFINITION:
            continue  # reported by the validation of the steps
        definition = step.get('definition') or {}
        own = [field for field in OWN_DEFINITION[step['kind']] if field in definition]
        allowed = set(PPS_STEP_INFRASTRUCTURE.get(step['kind'], ()))
        if name in pps_steps and (extra := sorted(set(definition) - allowed)):
            raise PpsCheckError(
                dag_id, f'step {name} is in pps.yaml and also has its own definition ({", ".join(extra)})'
            )
        if name not in pps_steps and not own:
            raise PpsCheckError(dag_id, f'step {name} is neither in pps.yaml nor defined itself')
    if unused := sorted(pps_steps - set(steps)):
        raise PpsCheckError(dag_id, f'step {unused[0]} of pps.yaml is used by no DAG step')


def check_pps(dag_id: str, pps: PpsConfig, environment: StagingEnvironment, root: Path = PPS_ROOT) -> None:
    """Check the functions and the placeholders of the steps of `pps.yaml`.

    Raises:
        PpsCheckError: If a function is outside `package` and its workspace dependencies, or a
            `${…}` has no value after merging the environment over the defaults, or no default.
    """
    dependencies = workspace_dependencies(pps.package, root)
    if dependencies is None:
        raise PpsCheckError(dag_id, f'package {pps.package} of pps.yaml is not a pps workspace member in {root}')
    allowed = {pps.package, *dependencies}
    for name, tasks in pps.steps.items():
        for task in tasks:
            reference = task.get('step')
            if isinstance(reference, str) and f'pps-{canonical_name(reference.rpartition(".")[0])}' not in allowed:
                raise PpsCheckError(
                    dag_id,
                    f'step {name}: {reference} is outside {pps.package} '
                    f'and its workspace dependencies [{", ".join(sorted(dependencies))}]',
                )
        merged = pps.step_config(name, environment)['scratchpad']
        used = sorted({p for s in nested_strings(tasks) for p in OtterTemplate(s).get_identifiers()})
        if missing := [p for p in used if p not in merged]:
            raise PpsCheckError(dag_id, f'step {name}: ${{{missing[0]}}} has no value after the merge')
        if no_default := [p for p in used if p not in pps.scratchpad]:
            raise PpsCheckError(dag_id, f'step {name}: ${{{no_default[0]}}} has no default in the pps.yaml scratchpad')
