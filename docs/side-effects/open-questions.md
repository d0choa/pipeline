# Open questions

Move a question to `decision-log.md` once it is answered.

## Access (David)

- Done 2026-12-10: bucket, uploads, impersonation of `clinical-staging-llm`, read on
  `gs://clinical_staging`.

## Scope (for the design session)

- One label per drug, or every label (FDA has about 160k with many near-duplicates)?
- Effects and frequencies in one LLM pass or two?
- Which unit is a side-effect "report": label × effect, or label × effect × context?
- How confidence is defined: model self-report, judge agreement, or calibrated against the benchmarks?

## From the research phase (see the report)

- MedDRA inside evaluation only (concept-level scoring against TAC and SIDER)?
- Frequency gold: curator time for 30–50 more EMA SmPCs, or the 12 curated labels plus a judge?
- FDA scope: NDA/BLA original packagers only, or also ANDA where no NDA/BLA label exists?
- FDA frequencies as per-arm numbers, or reduced to EU categories?
- HP phenotypes into EFO, or map to HP ids where EFO lacks a term?
- Fetch Boxed Warning and W&P now, extract later?
- Look closer at SIDEKICK (LLM over 50k SPLs, HPO/MONDO, CC BY)?
- Billing path: `AnthropicGoogleCloud` (Anthropic list prices) assumed, not Vertex batch prediction.
