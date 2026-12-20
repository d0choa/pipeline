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

## 2026-12-10 — Design session and bake-off

- Decided: EMA first (D7), two-layer output (D8), PRs to fork `main` (D9), shipping bar
  0.85 / 0.85 (D10), MedDRA in evaluation only (D11), mapping coverage not a gate (D12),
  gold expansion by Ines (D13), build in pts after a bake-off (D14).
- Bake-off (about $6.40): PDF pages + Haiku 5.5 wins (D15). Events 0.85 / 0.91,
  categories 0.89 / 0.89, percentages 0.79 / 0.86, against the prototype's 0.86 / 0.79,
  0.59 / 0.64 and 0.82 / 0.80. Two spike parser bugs found and fixed on the way.
  `research/2026-12-10-input-bakeoff.md`.
- Next: the written design, a builder check, then the implementation plan.

## 2026-12-14 — Full EMA run

- All 1,543 EMA products on pts dev8: 1,530 extracted, 112,451 summary rows, judge precision 0.982, recall 0.962
  (0.98 without Tecentriq). Claude spend $55.19 plus $1.49 recall. Two failed attempts first (pis re-download, a 401
  on an expiring metadata token, fixed in `6406872b`). `research/2026-12-14-full-ema-run.md`.

## 2026-12-16 — Part A rebuilt and scored

- Part A (attribution, regimens, scoped rates, `confidence`) rebuilt the full run from the stored extractions: sample
  run $4.67, first full run $12.84, rerun after the headline fix (D46) and the faster reading $0.44, about $18.2 in
  all. Rerun snapshot `efc671f659fa-p922902c3`: 114,322 summary rows (product 110,585, combination 2,417,
  other_product 776, class 546, component 213, with 215 rejected); 1 h 12 min against 7 h 46 min on 2026-12-14.
- OnSIDES full table at or above the baseline on every arm (two of three, concept 0.846 / 0.872). Two gates fail
  narrowly and wait for David: judge precision 0.970 against 0.982 (the sample group shrank to 103 rows with no new
  judge requests, D47) and gold reactions-only precision 0.8455 against 0.8505 (class and other-product rows D40
  keeps). Default view: OnSIDES recall −0.027, all of it held by non-product rows. 4,102 headlines lost against the
  baseline, each with a reason. `research/2026-12-16-part-a-rebuild.md`.
- Readers for 10 labels prepared; their reports are pending.

## 2026-12-17 — Part B rebuilt and scored

- **Part B rebuilt the full run from the stored extractions, with no extraction computed.** It added:
  - widened quotes;
  - the readers' voting rules;
  - a 4.1 indication read;
  - PDF version fields;
  - entry keys with rate, study and `outvoted`;
  - term variants folded within a label.
- **Result: snapshot `efc671f659fa-p14e16e13` (logic v10).** It has 114,056 summary rows plus 255 rejected (product
  110,177, combination 2,576, other_product 785, class 553, component 220).
- **Run 1 (v9, `pffc5462b`) failed four gates:** lost rates on severe and serious folds, cross-attribution folds,
  Thiotepa Riemser moved by a minority typed reading, and the judge at 0.9776. The four 12a fixes and the agreement
  rule for shadowing followed. A rerun at v9 was refused by the write-once check, so logic_version became 10 (D57).
- **Gates on v10:**
  - rows and entries pass (no Part A rate lost);
  - OnSIDES recall is at most −0.0009, within a −0.005 tolerance;
  - the judge is 0.9827 like for like (95% 0.978–0.987);
  - the widened read has 0 failures in 40;
  - gold percent-union precision is −0.0070 (2 false positives among about 150), accepted by the controller's ruling
    under David's "don't stop unless widely off" (D58). David has not yet confirmed this.
- **Readers:**
  - Keytruda and Afstyla: 99.3% of rows have the right attribution and headline;
  - Ibrance: 60 of 60 right;
  - Kalydeco attribution: 39 of 44 right, against about 61% in Part A;
  - Rybelsus attribution: 45 of 45 right.
  - The findings not fixed are in the backlog for plan C.
- **Claude:** $7.31 of the $12 budget.
- **Decisions:** D49–D58. Note: `research/2026-12-17-part-b-rebuild.md`.

## 2026-12-18 to 2026-12-20 — Part C sample: v8 extraction, four rule rounds, gates pass

- **Intake (2026-12-18):** 1,958 labels, 1,574 authorised and 384 formerly authorised (D64). The 31 products the
  old join dropped are in. The run took 71 minutes, with 1,474 PDFs copied and 484 fetched. Docetaxel Mylan 002317
  is missing: its label is filed under a never-authorised sibling.
- **Sample:** 123 labels extracted with v8 (D59). Snapshot `3c6af1d4089c-pee3513f2`.
  - 0 products failed; 2.7% of unit-runs were capped.
  - The run cost $9.80, plus $0.06 for Tecentriq recall.
  - Measured v8 rate: $0.00327 per unit-run.
- **First gates widely off.** OnSIDES default recall fell by 0.17–0.20, and gold category recall fell to 0.690. A
  read-only diagnosis found most causes rule-level.
- **Rule rounds,** each rescored from the stored records for cents:
  - R1 + R2, logic 12;
  - R3, logic 13;
  - R4, logic 14, snapshot `3c6af1d4089c-p45779531`.

  David approved each round.
- **R4 readers: all sample reader gates pass.**
  - Leak: 0 of 40.
  - Scope on regimen: 95.6%.
  - Kaftrio and Kalydeco attribution: 96.6%.
  - Revlimid p30–32: 147 of 148 right.
  - The rule-level gates pass on David's bar readings.
- **Still failing:**
  - OnSIDES default recall with Revlimid: 0.692 against 0.765. Without Revlimid it is 0.808, level with A.
  - The concept arms without Revlimid.
  - Gold events and percent precision, which wait for v9.
- **Not measured:** the judge and Tecentriq recall.
- **Claude:** about $9.89 of the $15 budget.
- **Decisions:** D59–D74. Note: `research/2026-12-18-part-c-sample.md`.
- **Full run requested:** about $110 for 1,958 labels, `max_judge` 2000. Two prerequisites come first: the Docetaxel
  Mylan intake rule and the `names_another_trial` fix. D58 still needs David's confirmation. The request is the last
  section of the note.
