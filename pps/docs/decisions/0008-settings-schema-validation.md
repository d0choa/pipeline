---
id: 8
title: Each pin carries a settings schema that pps.yaml is validated against
status: accepted
date: 2026-12-09
supersedes: []
superseded_by: null
scope:
  paths:
  - pps/sources/*/steps.schema.json
  - orchestration/src/orchestration/dags/*/pps.yaml
  - .github/workflows/check.yaml
  - .github/workflows/bump.yaml
  members: []
evidence:
- id: spec-schema-stories
  source: 'vault: Projects/pre-pipeline-stage/PRD/2026-12-09-pps-foundations.md, User Stories 53-57'
  claim: Renamed settings, missing functions and bad pins in pps.yaml are to be caught before merge, and one member install failure must never block releases.
- id: spec-schema
  source: 'vault: Projects/pre-pipeline-stage/PRD/2026-12-09-pps-foundations.md, Implementation Decisions: Schema'
  claim: A core command writes and checks each member settings schema (its own functions plus those of its workspace dependencies) as JSON Schema from the pydantic settings models; member CI checks it is current; orchestration CI reads the schema at the pinned tag from git history and validates rendered pps.yaml per environment with a JSON Schema validator only.
- id: step-module
  source: pps/src/pps/step.py
  claim: Each step function takes a settings argument annotated with a pydantic model.
---

# Each pin carries a settings schema that pps.yaml is validated against

## Context

Each step function takes settings annotated with a pydantic model [step-module].
Renamed settings, missing functions and bad pins in `pps.yaml` are to be caught before merge, and an install failure of one member must not block releases [spec-schema-stories].

## Decision

`pps schema --package pps-<member>` writes `pps/sources/<member>/steps.schema.json`: the JSON Schema of the settings models of the member's functions and of its workspace dependencies' functions [spec-schema].
The schema is committed with the code change, so every tag carries the schema of its code.
Member CI fails when the committed schema is stale.
Orchestration CI reads the schema at a changed DAG's pin from git history and validates the rendered `pps.yaml` of each environment with a JSON Schema validator, without installing pps.
These checks run only when pps files, or a DAG's `pps.yaml` or `config.yaml`, change.
Schema generation stays out of the release workflow [spec-schema-stories].

## Consequences

A `pps.yaml` that does not match the code at its pin fails orchestration CI [spec-schema].
Orchestration CI needs no pps environment.
