# Progress

Findings report (claude.ai artifact, slug `4b21ff42-38e2-4557-b913-186ba6fe293b`): https://claude.ai/artifact/AH7FER6X5vnX7gEBcxTYxA — source `report.html`

## 2026-12-10 — Kickoff

- Brief, decision log and this log set up in `docs/side-effects/`.
- Read the vault: Safety 2.0 meetings (May–June 2026), the OnSIDES licence note, the FDA
  label indications design.
- Read the clinical staging DAG and the clinical_mira Claude batch helpers, the precedent
  for this work.
- Research phase started: prior art and benchmarks, label sources, LLM extraction and
  ontology mapping. Notes go to `research/`.
- Blocked: the proposal PDF, `safety2.zip` and `sider2.zip` are on David's Mac; the devbox
  cannot use the LLM service account or read `gs://clinical_staging`. See `open-questions.md`.

## 2026-12-10 — Research phase done

Notes: `research/prior-art-and-benchmarks.md`, `research/label-sources.md`,
`research/llm-extraction-and-mapping.md`. Main findings:

- No public frequency benchmark; TAC 2017 (CC0) is the effect-presence gold, OnSIDES
  (CC BY) a comparator. Earlier scores on TAC unique strings: SIDER 74.4, TAC best 82.2,
  OnSIDES 89.9 (84.7 on 30 newer labels).
- Scope candidates: 4,829 openFDA Rx NDA/BLA labels (CC0, tables as HTML); 1,540 EMA
  authorised products (PDF only, several SmPCs per PDF; pymupdf/pdfplumber recover 4.8
  tables but need page stitching).
- Exact EFO lookup covers 38% of distinct SIDER PTs (70% use-weighted); with HP 47% (75%).
  OLS publishes EFO/HP embeddings.
- `clinical_mira` batch runner, record store, snapshot tags, quote grounding and judge
  are reusable as they are.
- Estimated cost: Haiku 5.5 about $0.001 per label, Sonnet 5.5 about $0.02.
- Findings report published. Bucket `gs://side_effects_staging` requested (D6).

## 2026-12-10 — Inputs in the bucket

- `gs://side_effects_staging/inputs/` holds the proposal, `safety.tar.gz` (prototype,
  960 MB, mostly cached PDFs) and `sider2.zip`. Devbox can read it, impersonate
  `clinical-staging-llm` and read `gs://clinical_staging`.
- Read the prototype and the proposal: `research/prior-prototype-and-proposal.md`.
  Baseline on the 12 EMA gold labels (gpt-5.6-luna, pooled): AE R 0.86 / P 0.79,
  frequency R 0.55 / P 0.60. The gold has frequencies, severity, dose and treatment.
