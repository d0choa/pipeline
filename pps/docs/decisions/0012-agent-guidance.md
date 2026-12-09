---
id: 12
title: pps/AGENTS.md holds the process and four skills hold the mechanics
status: accepted
date: 2026-12-09
supersedes: []
superseded_by: null
scope:
  paths:
  - pps/AGENTS.md
  - pps/.agents/skills/**
  - pps/.claude/skills
  - AGENTS.md
  members: []
evidence:
- id: spec-problem
  source: 'vault: Projects/pre-pipeline-stage/PRD/2026-12-09-pps-foundations.md, Problem Statement'
  claim: The goal is for agents to maintain pps, carrying a datasource from publication to unified-pipeline input, with people approving only at defined checkpoints.
- id: spec-guidance
  source: 'vault: Projects/pre-pipeline-stage/PRD/2026-12-09-pps-foundations.md, User Stories 69-72; Implementation Decisions: Agent guidance'
  claim: pps/AGENTS.md describes the six-step ingestion process; four short skills explain members, DAG configuration, dev versions with DAG runs and monitoring, and the make targets and pps commands; the DAG-run skill builds on the existing staging-DAG run skill; skills point at tested commands; the repo-wide AGENTS.md lists pps.
- id: staging-dag-run-skill
  source: .agents/skills/staging-dag-run/SKILL.md
  claim: A skill for test-running a staging DAG on Dataproc exists at the repository root.
---

# pps/AGENTS.md holds the process and four skills hold the mechanics

## Context

Agents are to carry a datasource from publication to unified-pipeline input, with people approving only at defined checkpoints [spec-problem].
A repository skill already describes test-running a staging DAG on Dataproc [staging-dag-run-skill].

## Decision

`pps/AGENTS.md` describes the six-step ingestion process and the rules of the package [spec-guidance].
The six steps are verify, approval, develop, test run with approval, production run, and hand-off on request.
Four short skills in the pps skills folder explain the mechanics: working with members, configuring a DAG, building a dev version and running and monitoring a DAG, and using the make targets and pps commands.
The DAG-run skill builds on the repository's `staging-dag-run` skill.
Skills point at tested commands and do not restate logic in prose.
The repository `AGENTS.md` lists pps among the packages.

## Consequences

The process sits in one file, and the mechanics in skills that stay correct as long as their commands are tested [spec-guidance].
