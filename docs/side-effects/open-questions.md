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
- FDA scope: NDA/BLA original packagers only, or also ANDA where no NDA/BLA label exists?
- FDA frequencies as per-arm numbers, or reduced to EU categories?
- Billing path: `AnthropicGoogleCloud` (Anthropic list prices) assumed, not Vertex batch prediction.

Answered: MedDRA in evaluation (D11), gold (D13), HP via EFO (D27), FDA boxed warning (D28), SIDEKICK (D29).
