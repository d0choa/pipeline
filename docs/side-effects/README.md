# Side effects from drug labels (OTAR3098 Safety 2.0, WP1)

Working memory for the project: brief, decisions, progress, research and designs.
It lives on the fork (`d0choa/pipeline`, PRs into `main`) and is
not meant for upstream `opentargets/pipeline`.

| File | Holds |
| --- | --- |
| `README.md` | the brief (this file) |
| `decision-log.md` | numbered decisions, with date, who and why |
| `progress.md` | dated log of what was done and found |
| `open-questions.md` | questions waiting on an answer, and who holds them |
| `research/` | research notes, one per topic |
| `design/` | designs and implementation plans |

The running findings report is an artifact on claude.ai; its link is in `progress.md`.

## Goal

A new Open Targets side-effects resource built from drug labels: drug → side effect
links with metadata (frequency, population, dose, dosage form, severity), each with a
confidence and full provenance (document, section, sentence or table cell).

## Why not SIDER or OnSIDES

- SIDER (MedDRA dictionary + rules) has not been updated since 2015 and is licensed.
- OnSIDES (MedDRA dictionary + BERT classifier) has no frequencies and errs in places.
  Its data has been CC-BY and its model MIT since August 2026.
- Both are bound to MedDRA, which is licensed.
- We expect LLMs to extract better, and to give frequencies and context.

## Requirements

- Ontologies: EFO for side effects and ChEMBL for drugs, not MedDRA. The mapping runs in
  the unified pipeline, so it is always up to date.
- Frequencies (and severity if feasible). If extracting effects and frequencies together
  hurts quality, split them into two rounds, or drop frequencies from the MVP.
- Licence open for commercial use.
- A confidence for every extraction.
- Traceability to the label, section and sentence or table.
- Metadata that changes the effect: drug, dose, dosage form, indication, population.

## Sources

- EMA product information (EPAR documents JSON report).
- FDA labels (openFDA, DailyMed SPL, Drugs@FDA), not yet assessed.
- Sections: Adverse Reactions / Undesirable Effects first. Warnings and Precautions and
  Boxed Warnings later, with their own benchmark. Tables matter: much of the frequency
  information is in them.
- Process all labels by default, unless duplicates cost too much or harm data or model quality.

## Benchmarks

SIDER, OnSIDES releases, TAC 2017 ADR, and 12 manually curated EMA labels from the
earlier prototype (`safety2.zip`), with an LLM judge where these fall short. Besides
agreement with these datasets, we measure the share of extracted effects that map to
EFO (target at least 70%, June 2026).

## Pipeline shape

A staging DAG extracts side effects from labels, as `clinical_staging` does for
indications. The unified pipeline maps the staged output to EFO and ChEMBL. Qualifying
reports become a new side-effects dataset.

## Ways of working

- LLM calls: Claude on Google Cloud through Message Batches, as the
  `clinical-staging-llm` service account. Batches under $20 need no approval; larger
  ones do. Models sized to the task.
- Compute: this devbox is for code and small checks; bigger jobs run on separate VMs.
- Prior prototype (`safety2.zip`) is inspiration only; everything is re-evaluated.
