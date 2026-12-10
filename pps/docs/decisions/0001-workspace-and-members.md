---
id: 1
title: pps is a uv workspace of member packages
status: accepted
date: 2026-12-09
supersedes: []
superseded_by: null
scope:
  paths:
  - pps/pyproject.toml
  - pps/uv.lock
  - pps/sources/**
  - pps/docs/sources/**
  members: []
evidence:
- id: spec-problem
  source: 'vault: Projects/pre-pipeline-stage/PRD/2026-12-09-pps-foundations.md, Problem Statement'
  claim: One shared environment carries pyspark, delta-spark, hail and polars, so adding a source means editing shared dependencies and the shared lockfile.
- id: fact-nested-extras
  source: 'vault: Projects/pre-pipeline-stage/PRD/2026-12-09-pps-foundations.md, Further Notes (fact verified in the design grill of 2026-12-09)'
  claim: With uv 0.13.4, extras nested more than one level lose dependencies under declared conflicts, while workspace members do not.
- id: pyproject-workspace
  source: pps/pyproject.toml
  claim: pps is a uv workspace whose members are the folders matching sources/*.
- id: spark-member
  source: pps/sources/spark/pyproject.toml
  claim: The member in pps/sources/spark/ has the distribution name pps-spark, its source package is src/pps_spark, and it depends on core through a workspace source with no version constraint.
- id: spec-workspace
  source: 'vault: Projects/pre-pipeline-stage/PRD/2026-12-09-pps-foundations.md, Implementation Decisions: Workspace; User Stories 1-6'
  claim: Members live in a sources area, each with its own project file, source package, tests and settings schema; they depend on each other through workspace sources with no version constraints; conflicts are pairwise and not inherited; one lockfile; a member that cannot co-resolve leaves the workspace with a path dependency on core.
- id: spec-isolation
  source: 'vault: Projects/pre-pipeline-stage/PRD/2026-12-09-pps-foundations.md, User Stories 19-21'
  claim: Each member is tested and linted in its own environment; CI runs the changed members and their dependants, and every member after a change to core, the lockfile or the Dockerfile.
- id: spec-touch
  source: 'vault: Projects/pre-pipeline-stage/PRD/2026-12-09-pps-foundations.md, User Story 11'
  claim: The folders a datasource may touch are its member, its tests, its docs and its DAG folder; any other change is a shared-code change that needs its own decision.
- id: agents-rules
  source: pps/AGENTS.md
  claim: 'A datasource changes only its member (with its tests), its docs folder and its DAG folder, plus its entries in uv.lock and its stage in Dockerfile; the hand-off PR also changes the pis or pts inputs; any other change is a separate PR.'
---

# pps is a uv workspace of member packages

## Context

Adding a datasource to one shared environment means editing shared dependencies and the shared lockfile [spec-problem].
With uv 0.13.4, extras nested more than one level lose dependencies under declared conflicts, while workspace members keep them [fact-nested-extras].
The pps folder is a uv workspace whose members are the folders in `sources/` [pyproject-workspace].

## Decision

pps is a uv workspace with core, the distribution `pps`, as its root package.
A member is a folder `pps/sources/<name>/` with its own `pyproject.toml`, the source package `pps_<name>` in `src/`, its tests and its committed settings schema.
Its distribution name is `pps-<name>`, as for `pps-spark` in `pps/sources/spark/` [spark-member].
Members depend on core and on each other through `{ workspace = true }` sources with no version constraints.
The workspace has one lockfile, `pps/uv.lock`.
A member whose dependencies conflict with another member's declares a pairwise conflict, which is not inherited through dependencies.
A member that cannot co-resolve even with declared conflicts leaves the workspace and keeps a path dependency on core [spec-workspace].
Each member is installed, tested and linted in an environment holding only its own dependency closure [spec-isolation].

A datasource may change four folders: its member, the tests inside its member, its docs folder `pps/docs/sources/<name>/` and its DAG folder [spec-touch].
It may also change its own entries in `pps/uv.lock` and its own stage in `pps/Dockerfile`, and its hand-off PR also changes the pis or pts inputs [agents-rules].
Any other change is a shared-code change and needs its own decision [spec-touch].

## Consequences

Adding a datasource adds one member and edits no other member.
A shared library resolves to one version in every member unless a conflict is declared.
CI checks the changed members and the members depending on them, and checks every member after a change to core, the lockfile or the Dockerfile [spec-isolation].
