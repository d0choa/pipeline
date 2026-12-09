---
id: 7
title: Core keeps the rc and final release cycle
status: accepted
date: 2026-12-09
supersedes: []
superseded_by: null
scope:
  paths:
  - pps/pyproject.toml
  - scripts/pr.py
  - scripts/tag.py
  - .github/workflows/bump.yaml
  members: []
evidence:
- id: agents-releases
  source: AGENTS.md, Releases
  claim: Versions are per package and tags name the package (pts@v26.12.0rc48); rc versions come from CI on every push to main for each package changed since its last tag.
- id: fact-finals
  source: 'vault: Projects/pre-pipeline-stage/PRD/2026-12-09-pps-foundations.md, Further Notes (fact verified in the design grill of 2026-12-09)'
  claim: Existing final releases are cut by hand for every package together on a release day.
- id: core-version
  source: pps/pyproject.toml
  claim: The core distribution pps has the version 27.3.0rc0.
- id: spec-core-versions
  source: 'vault: Projects/pre-pipeline-stage/PRD/2026-12-09-pps-foundations.md, User Story 48; Implementation Decisions: Release scripts'
  claim: Core keeps the pis/pts rc and final cycle and is bumped only for core changes, judged the same way as member changes.
---

# Core keeps the rc and final release cycle

## Context

Each package of the repository has its own version and tags named after it, and CI cuts an rc for each package changed since its last tag [agents-releases].
Final releases are cut by hand for every package together on a release day [fact-finals].
Core carries an rc version like the other packages [core-version].

## Decision

Core, the distribution `pps`, keeps the rc and final cycle of pis and pts [spec-core-versions].
Core is bumped only for a core change, judged by core's own files and its own lockfile export in the way member changes are judged.

## Consequences

Core takes part in the release train with the other packages [agents-releases].
A change confined to members bumps no core version.
