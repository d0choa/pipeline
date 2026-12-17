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

- Ines: timing for the ~30 gold labels (D13), and whether she checks some of the 20 sample products (to discuss week of 2026-12-14).
- FDA scope: NDA/BLA original packagers only, or also ANDA where no NDA/BLA label exists? (FDA design, questions 2
  and 7.)
- FDA frequencies as per-arm numbers, or reduced to EU categories? (FDA design, question 5.)
- Billing path: `AnthropicGoogleCloud` (Anthropic list prices) assumed, not Vertex batch prediction.

## FDA extraction (design answered, 2026-12-17)

- Answered by David on 2026-12-17 (see the design's "David's answers"; discontinued products deferred).
- `design/2026-12-17-fda-extraction-design.md` ( evidence in
  `research/2026-12-17-fda-scoping.md`) ends with twelve questions for David, most important first: DailyMed SPL XML
  instead of openFDA as the text source (amends D7, D28), which labels (one per application vs every label), Adverse
  Reactions only in phase 1, order relative to Part C, frequencies, CBER products, ANDA scope, exclusions,
  discontinued products, evaluation, budget, and one FDA label intake shared with the indications work.

Answered: MedDRA in evaluation (D11), gold (D13), HP via EFO (D27), FDA boxed warning (D28), SIDEKICK (D29).
