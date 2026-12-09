---
id: 5
title: Environments are flattened into dotted scratchpad keys
status: accepted
date: 2026-12-09
supersedes: []
superseded_by: null
scope:
  paths:
  - orchestration/src/orchestration/dags/*/config.yaml
  - orchestration/src/orchestration/dags/*/pps.yaml
  - orchestration/src/orchestration/dags/config/staging_pipeline.py
  - orchestration/src/orchestration/utils/staging.py
  - orchestration/src/orchestration/models/staging_dag/**
  members: []
evidence:
- id: top-hits-config
  source: orchestration/src/orchestration/dags/gwas_catalog_top_hits/config.yaml
  claim: An environment of a staging DAG config names its inputs under input, its output and its scratchpad keys.
- id: fact-otter-scratchpad
  source: 'vault: Projects/pre-pipeline-stage/PRD/2026-12-09-pps-foundations.md, Further Notes (fact verified in the design grill of 2026-12-09)'
  claim: Otter scratchpad placeholders support dotted keys and only string or list values.
- id: spec-flatten
  source: 'vault: Projects/pre-pipeline-stage/PRD/2026-12-09-pps-foundations.md, User Stories 33-36'
  claim: The selected environment inputs, output and scratchpad are flattened into dotted keys with the names used in config.yaml; environment values override pps.yaml defaults and environment-only keys pass through; {{...}} is allowed only in config.yaml and ${...} only in pps.yaml; import fails for a ${...} with no value after the merge or no local default.
- id: spec-local
  source: 'vault: Projects/pre-pipeline-stage/PRD/2026-12-09-pps-foundations.md, User Story 37'
  claim: A DAG's pps step runs locally with pps.yaml defaults, or with test-environment values read from the sibling config.yaml.
---

# Environments are flattened into dotted scratchpad keys

## Context

An environment in `config.yaml` names its inputs under `input`, its `output` and its `scratchpad` keys [top-hits-config].
Otter scratchpad placeholders support dotted keys and only string or list values [fact-otter-scratchpad].
The `{{…}}` renderer of `config.yaml` and the `${…}` renderer of Otter each damage the other's placeholders [spec-flatten].

## Decision

The selected environment is flattened into scratchpad keys with the names used in `config.yaml` [spec-flatten]:
each `input.<name>` becomes the key `input.<name>`, `output` becomes the key `output`, and each environment `scratchpad` key keeps its name.
Each flattened value is a string or a list of strings, the value types that Otter scratchpad placeholders support [fact-otter-scratchpad]; other scalars, such as numbers, are converted to strings.
Environment values override the scratchpad defaults in `pps.yaml`, and keys that only the environment defines are passed through.
`{{…}}` is allowed only in `config.yaml`, and `${…}` only in `pps.yaml`.
DAG import fails when a `${…}` used by a step has no value after the merge, or has no default in `pps.yaml`.

## Consequences

`config.yaml` and `pps.yaml` share one vocabulary, and one `pps.yaml` serves prod, test and local runs.
A local run uses the defaults of `pps.yaml`, or the test-environment values read from the sibling `config.yaml` [spec-local].
