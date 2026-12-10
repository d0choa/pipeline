# Decision log

Newest last. Each entry: date, decision, who, why. Reversing a decision adds a new entry
that names the one it replaces.

## D1 — Project memory lives in `docs/side-effects/` on the fork

2026-12-10 · David · The fork's `mvp/side-effects` branch carries the brief, decisions,
progress and designs, so humans and agents work from one record. Not for upstream.

## D2 — Extraction and ontology mapping are separate steps

2026-06-02 · Safety 2.0 team · The LLM extracts free-text effects; mapping to EFO runs
afterwards, in the unified pipeline, with Open Targets' existing mapping. Keeps MedDRA
out, keeps mappings current, and lets each step be measured on its own.

## D3 — No MedDRA

2026-06-02 · Safety 2.0 team · MedDRA is licensed and labels are mostly free text.
Side effects map to EFO, with no separate adverse-event branch; terms EFO lacks stay
unmapped until added (synonyms, cross-references or new terms).

## D4 — LLM calls go through Claude on Google Cloud, in batches

2026-12-10 · David · Same path as the clinical indication extraction:
`AnthropicGoogleCloud`, Message Batches only, service account
`clinical-staging-llm@open-targets-eu-dev`. Runs under $20 need no approval.

## D5 — Staging DAG feeds the unified pipeline

2026-12-10 · David · LLM extraction runs in a staging DAG, outside the release, like
`clinical_staging`. The release copies a pinned staged snapshot, maps it and builds the
side-effects dataset.

## D6 — Project data lives in `gs://side_effects_staging`

2026-12-10 · David · Inputs (proposal, earlier prototype, SIDER code) and all project data
go in a dedicated bucket, not on the devbox. `inputs/` holds source material; staged
snapshots and record stores sit beside it. The devbox keeps only small working copies.

## D7 — EMA labels first; FDA second

2026-12-10 · David · The MVP extracts from EMA product information (section 4.8). The
only frequency gold (12 curated EMA labels) and the baseline to beat (prototype: AE
R 0.86 / P 0.79, frequency R 0.55 / P 0.60) are EMA. Frequency errors are mostly table
parsing, so EMA table handling is the main early work. TAC 2017 label text is scored as
a second, effect-only benchmark without building an FDA intake. FDA (openFDA, CC0)
follows as the second source.

## D8 — Two-layer output: summary and contexts

2026-12-10 · David · The dataset has two layers. **Summary:** one row per drug × side
effect × label, with the label's frequency category (from the 4.8 tabulated list),
confidence, EFO mapping and evidence pointers; this is what the Platform shows.
**Contexts:** one row per reported figure (frequency %, category, grade, dose, arm or
combination, population), each with its own quote and confidence. The summary layer
sets the MVP's quality bar; the contexts layer ships once its frequency scores pass an
agreed threshold, so it cannot hold up the summary. The 12-label gold supports both.

## D9 — PRs go to the fork's `main`

2026-12-10 · David · Project PRs target `d0choa/pipeline` `main` and are merged
straight away. (`mvp/side-effects` was the starting branch, at the same commit.)

## D10 — Shipping bar for the summary layer: recall ≥ 0.85, precision ≥ 0.85

2026-12-10 · David · On the benchmarks, the summary layer must find at least 85% of
gold effects (minimum) and at least 85% of extracted effects must be correct (baseline
for shipping). Every benchmark is imperfect (no true gold), so the bar is measured
against adjudicated gold: extractions the gold lacks go to a judge, and a human checks
a sample of the judge's calls (proposal, `moa/judge.py` pattern; to confirm in design).
Prototype today: recall 0.86, precision 0.79 on the 12 EMA labels.
