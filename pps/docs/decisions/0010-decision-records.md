---
id: 10
title: Decisions are versioned records with cited evidence
status: accepted
date: 2026-12-09
supersedes: []
superseded_by: null
scope:
  paths:
  - pps/docs/decisions/**
  - pps/docs/sources/*/decisions/**
  - pps/src/pps/decisions.py
  - .github/workflows/check.yaml
  members: []
evidence:
- id: spec-problem
  source: 'vault: Projects/pre-pipeline-stage/PRD/2026-12-09-pps-foundations.md, Problem Statement'
  claim: No mechanism records decisions, approvals or the phase a datasource is in.
- id: spec-decisions
  source: 'vault: Projects/pre-pipeline-stage/PRD/2026-12-09-pps-foundations.md, User Stories 60-64; Implementation Decisions: Docs and decisions'
  claim: Each decision is one Markdown file with schema-validated frontmatter and fixed sections; pps-wide and per-datasource decisions sit in separate folders with one schema; every claim in the context cites evidence; a decision is accepted only by merging its PR and a changed decision is a new file superseding the old one; accepted decisions covering a path can be listed; the checks run in CI only when those docs change.
- id: adr-cli
  source: pps/src/pps/decisions.py
  claim: pps adr check validates frontmatter, file names, sections, two-way supersede links and evidence references; pps adr for lists the accepted records covering a path; pps adr export prints all frontmatter as JSON.
---

# Decisions are versioned records with cited evidence

## Context

No mechanism records decisions, approvals or the phase a datasource is in [spec-problem].
Decisions written by agents are to make no claim without evidence, and the reasons behind the design are to stay readable after it changes [spec-decisions].

## Decision

A decision record is a Markdown file `NNNN-<kebab-slug>.md` with frontmatter and the sections Context, Decision and Consequences [spec-decisions].
The frontmatter holds `id`, `title`, `status`, `date`, `supersedes`, `superseded_by`, `scope` (repository path globs and member packages) and `evidence` (entries of `id`, `source` and `claim`).
pps-wide records live in `pps/docs/decisions/`, and the records of one datasource in `pps/docs/sources/<name>/decisions/`; both folders use one schema and number their records separately.
Each claim in the Context section cites an evidence entry as `[<id>]`.
A record is accepted only by merging its PR.
A changed decision is a new record that supersedes the old one, and each of the two names the other.
`pps adr check` validates the records, `pps adr for <path>` lists the accepted records covering a path, and `pps adr export` prints all frontmatter as JSON [adr-cli].
CI runs the check only when a record changes.

## Consequences

The history of the design stays in git, readable by people and parsable by tools [spec-decisions].
`pps adr for <path>` gives the constraints on a path before it is changed.
