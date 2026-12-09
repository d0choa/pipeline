---
id: 9
title: Staging resources carry environment, member and pin labels
status: accepted
date: 2026-12-09
supersedes: []
superseded_by: null
scope:
  paths:
  - orchestration/src/orchestration/utils/staging.py
  - orchestration/src/orchestration/dags/config/staging_pipeline.py
  members: []
evidence:
- id: staging-labels
  source: orchestration/src/orchestration/utils/staging.py
  claim: 'staging_labels returns the labels of a resource of a staging DAG: the genetics labels, the DAG id and extra labels.'
- id: spec-labels
  source: 'vault: Projects/pre-pipeline-stage/PRD/2026-12-09-pps-foundations.md, User Stories 58-59; Implementation Decisions: Labels'
  claim: Every staging DAG resource is labelled with staging_env, and pps-step resources also with pps_package and pps_version, so that billing can be filtered by source, version and environment; the labels are passed only by the builder and cleaned by the existing label rules; existing label keys are unchanged.
---

# Staging resources carry environment, member and pin labels

## Context

`staging_labels` returns the labels of each resource of a staging DAG: the genetics labels, the DAG id and extra labels [staging-labels].
Billing reports are to be filtered by source, version and environment [spec-labels].

## Decision

`staging_labels` gains the label `staging_env` for every resource of a staging DAG, and the labels `pps_package` and `pps_version`, the member and its pin, for the resources of pps steps [spec-labels].
Only the builder passes these labels, and the existing label rules clean their values.
Existing label keys are unchanged.

## Consequences

Billing can be filtered by environment for every staging DAG, and by member and pin for pps steps.
Existing reports keep working [spec-labels].
