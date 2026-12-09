---
id: 11
title: Each datasource has one status file moved only by approval PRs
status: accepted
date: 2026-12-09
supersedes: []
superseded_by: null
scope:
  paths:
  - pps/docs/sources/*/status.yaml
  members: []
evidence:
- id: spec-problem
  source: 'vault: Projects/pre-pipeline-stage/PRD/2026-12-09-pps-foundations.md, Problem Statement'
  claim: No mechanism records decisions, approvals or the phase a datasource is in.
- id: spec-status
  source: 'vault: Projects/pre-pipeline-stage/PRD/2026-12-09-pps-foundations.md, User Stories 65-68; Implementation Decisions: Docs and decisions'
  claim: Each datasource has one status file (kind, phase, member, DAG, pin, approval history); the phase changes only by merged approval PRs, one step forward at a time, with append-only history; status files are validated for forward-only phases, append-only history and pin consistency once in production; a summary command lists every phase; each datasource has a GitHub label; the harness refuses the next step until the previous approval PR is merged.
---

# Each datasource has one status file moved only by approval PRs

## Context

No mechanism records approvals or the phase a datasource is in [spec-problem].
The phase of each datasource is to be readable from one file, and the record of approvals is to be trustworthy [spec-status].

## Decision

Each datasource has one status file, `pps/docs/sources/<name>/status.yaml`, naming its kind, phase, member, DAG, pin and approval history [spec-status].
The phase changes only through a merged approval PR, one step forward at a time, and the history only grows.
A core check rejects a backward phase move, a rewritten history and, once the datasource is in production, a pin that disagrees with its DAG.
`pps status` summarises the phase of every datasource, and each datasource has a GitHub label on its PRs and issues.
The harness refuses the next step of the ingestion process until the previous approval PR is merged.

## Consequences

The phase of every datasource is visible in the terminal and on GitHub [spec-status].
Approvals cannot be skipped, and their history stays in git.
