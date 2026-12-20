# Part C sample: gates, readers and the full-run request

2026-12-18 to 2026-12-20. Part C (plan `plans/2026-12-17-plan-c-table-structure-extraction.md`, design
`design/2026-12-17-part-c-table-structure-extraction-design.md`) extracts every label again with schema and prompt v8.
v8 keeps the table structure on each context: table number, caption, column header, row marks, footnotes and scope
statements. The summary then carries each regimen and source from the level of the label that states it.

The sample is 123 EMA labels. It was extracted once, then rescored three times from the stored records with rule
rounds, at no extraction cost. After the fourth round (R4) the reader gates pass. Some scored gates still fail, and
each is listed under "Gates still failing at R4" with the reason it is accepted or left open.

- **Final snapshot (logic 14):** `gs://side_effects_staging/ema/2026-12-18/side_effects_sample/3c6af1d4089c-p45779531`.
- **Baselines**, both restricted to the sample's products: Part A `efc671f659fa-p922902c3` and Part B v10
  `efc671f659fa-p14e16e13`.
- **Appendix:** `2026-12-18-part-c-sample/`:
  - gate scores per round: `gate-scores.md` (first run), `gate-scores-rescore.md` (12d), `gate-scores-r3.md` and
    `gate-scores-r4.md`;
  - `diagnosis.md`, the classification of the first run's regressions into rule-level and extraction-level;
  - `ines-questions.md`, the draws for Ines's questions;
  - the leak draws and scope packets of the first two rounds;
  - the final readings in `readers-r4/`;
  - the task ledger, `sdd-ledger.md`.
- **The R3 readings are lost.** A reboot wiped `/tmp` on 2026-12-20. The R3 record here comes from the controller's
  ledger and the vault note of 2026-12-18 to 2026-12-20. The R4 readings were rebuilt from the readers' session
  transcripts.

## Result

**The sample gates pass on the bar readings David approved, after four rule rounds. Some gates still fail as written;
each is listed below.**
- **Readers:** leak 0 of 40, scope on regimen 95.6%, Kaftrio and Kalydeco attribution 96.6%. All pass.
- **Rule-level gates:** they pass. These are `tableNumber` on numbered tables, captions, the unstated and
  unspecified shares, footnote marks, the 1,700-row set with a combination-scoped band, the output cap and Rybelsus.
- **Still failing:**
  - OnSIDES default-arm recall with Revlimid (0.692 against A's 0.765). Without Revlimid it is 0.808, level with A.
  - The concept arms without Revlimid (−0.016 and −0.012).
  - Gold events and percent precision.
  - `tableNumber` over all table contexts, and the 1,700-row set as written.
- **Not measured:** the judge (about $4.2), and Tecentriq recall since the first run.
- **Spend:** $9.89 of the $15 budget, almost all of it the first run.

## Rounds

| Round | Task | Snapshot | Logic | What changed | Cost |
|---|---|---|---|---|---|
| Sample | 11, 12a | `3c6af1d4089c-pee3513f2` | 11 | v8 extraction of 123 labels | $9.80 + $0.06 Tecentriq recall |
| Rescore (R1 + R2) | 12c, 12d | `3c6af1d4089c-pdbc233ab` | 12 | diagnosis rules P1–P8, P10, P11; table-number carry; footnote fixes; cut cells; Ines I1–I3 | $0.0034 |
| R3 | 12f, 12g | `3c6af1d4089c-pb1de4111` | 13 | rules Q1–Q8 and typing prompt `regimen_type_v2` (every text retyped) | $0.026 |
| R4 | 12h, 12i | `3c6af1d4089c-p45779531` | 14 | rules S1–S6 and a fix round | $0.00012 |

The sample has 123 labels, not the plan's 124. Docetaxel Mylan 002317 has no document of its own in EMA's report, so
it was left out (Task 11 ruling; see "Prerequisites" in the request).

## Gates per round

David's bar readings (2026-12-18 and 2026-12-19) are in **bold** where they replace the gate as written:
- `tableNumber` counts numbered tables only;
- in the 1,700-row set a combination-scoped band counts as recovered;
- Revlimid's combination tables are accepted under D46 if the readers confirm them;
- the scope gate is scored on the regimen, with the level reported but not gated (R3).

| Gate | Bar | A | Sample | 12d | R3 | R4 | R4 result |
|---|---|---|---|---|---|---|---|
| **`tableNumber`, numbered tables** | ≥ 0.95 | n/a | 0.851 | 0.980 | 0.981 | 0.981 | PASS |
| `tableNumber`, every table context (as written) | ≥ 0.95 | n/a | 0.629 | 0.756 | 0.776 | 0.777 | FAIL |
| Caption on numbered tables | ≥ 0.90 | n/a | 1.000 | 1.000 | 1.000 | 1.000 | PASS |
| Table contexts with an unstated treatment | < 0.83 | 0.732 | 0.0007 | 0.000 | 0.003 | 0.003 | PASS |
| Table contexts with `unspecified` source | < 0.53 | 0.542 | 0.199 | 0.190 | 0.189 | 0.188 | PASS |
| Footnote marks resolved | ≥ 0.90 | n/a | 0.609 | 0.936 | 0.938 | 0.938 | PASS |
| **1,700-row set, a combination band counts** | ≥ 0.80 | 0 / 131 | 0.817 | 0.855 | 0.870 | 0.869 | PASS |
| 1,700-row set, product headline only (as written) | ≥ 0.80 | 0 / 131 | 0.435 | 0.443 | 0.473 | 0.454 | FAIL |
| OnSIDES, 24 measures | R ≥ A, P ≥ A − 0.005 | | 11 of 12 recall arms down | 13 fail | 13 fail | 13 fail | FAIL |
| OnSIDES default union, string R / P | same | 0.765 / 0.879 | 0.594 / 0.902 | 0.703 / 0.886 | 0.732 / 0.885 | 0.692 / 0.883 | FAIL (R) |
| **The same, without Revlimid** | same | 0.808 / 0.851 | | 0.819 / 0.872 | 0.806 / 0.869 | 0.808 / 0.869 | PASS |
| Gold full union, category R / P | same | 0.897 / 0.718 | 0.690 / | 0.910 / 0.727 | 0.910 / 0.727 | 0.910 / 0.727 | PASS |
| Gold full union, events R / P | same | 0.858 / 0.773 | / 0.736 | 0.884 / 0.735 | 0.879 / 0.730 | 0.879 / 0.731 | FAIL (P) |
| Gold full union, percent R / P | same | 0.902 / 0.935 | / 0.862 | 0.859 / 0.876 | 0.859 / 0.876 | 0.859 / 0.876 | FAIL |
| Gold percent, comparators dropped (D58) | same | 0.718 / 0.953 | / 0.885 | 0.725 / 0.902 | 0.733 / 0.890 | 0.733 / 0.890 | FAIL (P) |
| Judge weighted precision | ≥ 0.979 | 0.967 | 0.9787 | 0.972 (stored verdicts only) | not measured | not measured | open |
| Output cap: no failed product | none | | 0 failed, 2.7% capped | same records | same | same | PASS |
| Rybelsus hypoglycaemia: separate entries, `common` kept | both | | 7 entries | 9 / 9 named checks | 9 / 9 | 9 / 9 | PASS |
| Tecentriq recall per page | ≥ 0.95 | | 0.778 | not remeasured | not remeasured | not remeasured | open |
| Leak: combination bands taken as the drug's own | ≤ 2 of 40 | | not read | **0 / 40** | **4 / 40** | **0 / 40** | PASS |
| Kaftrio and Kalydeco attribution | ≥ 90% | ~61% (Kalydeco) | not read | 76.4% | 96.6% | 96.6% | PASS |
| **Scope chain, on regimen** | ≥ 95% | | not read | 83% (strict 74%) | ~86.5% | 395 / 413 = 95.6% | PASS |

The first run stopped at Task 12a. Its gates were widely off, so no reader ran. A read-only diagnosis
(`diagnosis.md`) found most regressions rule-level, and David approved the rule fixes and a $0 rescore.

## The leak reads

Each read is 40 product-headlined rows from the 1,700-row set, checked by an Opus reader against the rendered page. The
bar is at most 2 combination bands taken as the drug's own.
- **12d: 0 of 40.**
- **R3: 4 of 40 (FAIL).**
  - 3 are Revlimid rows from Table 2's continuation pages, filed under Table 1 with no caption. R3's rule that a heading
    reaches a table only through its lead-in removed the scope that had hidden this wrong carry in 12d.
  - 1 is a Sprycel headline derived from a combination percent.
- **R4: 0 of 40.** Two own bands carry flags, neither of them a leak:
  - Olanzapine increased GGT takes the adolescent "very common" while the adult table says "common";
  - Qarziba's context is typed `combination` for a pooled population.

  `treatmentFrom` names the stating level on 24 rows, partly on 13 and not on 3 (`readers-r4/leak-reading.md`).

## The readers on R4

Four Opus readers read the R4 snapshot (`readers-r4/`).

**Part A's labels, batch A** (Keytruda, Thalidomide BMS, Kyinsu, Onbrez, Afstyla; `reading-batch-a.md`):
- 464 rows: 444 correct and 10 wrong or duplicate. Attribution is right on all 464 rows.
- Headlines are right on 454 (97.8%). The 10 wrong are all on Thalidomide p14: a post-marketing source scope runs past
  its own sentence, and its bandless contexts become "not known".
- If S3's parent band is not accepted for grouped-term members, 117 more headlines are wrong: Keytruda 115 and Kyinsu 2
  (see D67).
- Scope: 198 of 203 right on regimen.

**Part A's labels, batch B** (Ibrance, Kaftrio, Ultibro, Kalydeco, Rybelsus; `reading-batch-b.md`):
- 230 rows: 215 correct. Attribution is right on 227 (98.7%) and headlines on 221 (96.1%).
- **Kaftrio and Kalydeco attribution is 86 of 89 (96.6%), against a bar of 90%.** Part A had Kaftrio at 27 of 47.
- Scope: 197 of 210 right on regimen. Strictly, with the level, it is about 138 of 210. The model writes the sentence
  that states a regimen into `headingText`, so `treatmentFrom` says `heading` where it should say `row`. Ultibro's
  section is read as a heading, 0 of 40 strict. This costs nothing in the summary.
- **Pooled scope gate: 395 of 413 = 95.6% on regimen.**

**Example labels** (reader E; `examples-reading.md`):
- **Revlimid.**
  - Pages 30–32: 147 of 148 right (89 combination, 58 product). The wrong one is Rigors.
  - Product headlines: 109 of 111 right, and 0 from a combination band. The 2 wrong are Herpes zoster and GI
    perforation, each headlined from a grade 3–4 band.
  - The 13 product rows whose drug-alone rates are grade 3–4 only are right.
  - Table 3's MDS block (6 terms, 20 contexts) is typed `combination` from Table 2's ◊ footnote on the same page. The
    rows are unchanged.
- **Opdivo** 188 of 188 and **Sprycel** 273 of 273 headlines are right.
- **Kivexa and Ganfort** `component` against `product`: 172 of 174 right.
- **Rows moved to `product` on product-named scopes:** 323 of 323 right. These are Qarziba 290, Oyavas 15, Biopoin 7
  and Paxlovid 11. Oyavas still has 30 rows that should have moved.

Each reading ends with "Patterns, ranked by cost". The patterns not fixed in R4 are in the backlog, under "Part C sample
leaves to the full run".

## Ines's four questions

Reader L read draws of 20 rows each, drawn on the R4 snapshot (`readers-r4/ines-reading.md`). The R4 draw file was lost
with `/tmp`; the first run's draw, built the same way, is `ines-questions.md`. Counts are the reader's.

| Question | Right | Wrong | Unclear | Rows concerned on R4 |
|---|---|---|---|---|
| 1. Pure symptom descriptions as manifestations (#4) | 19 | 1 | 0 | 1,895 headlined manifestation rows |
| 2. `placebo_only` without placebo named | 0 | 11 | 0 | 32 contexts |
| 3. `grouping` rows with a headline | 16 | 1 | 0 | 53 headlined groupings |
| 4. Mixed-source rows | 8 | 11 | 1 | 589 rows |

1. **Manifestations.** 19 of the 20 drawn terms are members of a composite or "includes" term. They are subtypes the
   label names, so keeping them as manifestations of the parent is right. 18 of the 19 carry the parent's band as their
   headline, and the label never gives the member a band.
   - Proposals:
     - tell a syndrome description ("may present as") from a member list (1 row in 20 changes);
     - for David: whether a member may headline its parent's band, or show it as the parent's (D67).
2. **`placebo_only`.** All 11 are wrong. 5 are comparator rates (Mepact, Rybelsus). 6 are drug observations
   "numerically higher, but not statistically significantly different from placebo" (Olanzapine).
   - Proposal: retype after extraction. A comparator treatment becomes a comparator context. A drug-named or null
     treatment with "similar" or "not significantly different" becomes an observation of the drug.
   - No headline changes, because `placebo_only` contexts do not vote.
3. **Groupings.** 16 of 17 are right.
   - Proposal: a grouping keeps a headline only when a context whose own term is the grouping carries the band. A band
     never flows up from members.
4. **Mixed sources.** A source is wrong in 10 rows and a headline is missing in 4 (Revlimid). Three causes:
   - descriptive sentences that state no source are given one;
   - a mixed-source caption overrides the row markers (Thalidomide †);
   - a "post-marketing event" footnote does not drop the table's trial source (Opdivo).

   Proposal: take the source from the row marker first, and give a sentence that states none `unspecified`. Headline
   a product row whose only drug-alone band is post-marketing, with the source stated.

R3's rule Q8 built Ines 1a (strip a leading "PT"), 4a (a row marker, then the column, outranks the model's row source)
and 4c (a `not known` headline gives way to the product's derived band). The proposals above are in the backlog. Each
is rules-only and rescorable on the stored records.

## The rule rounds and their rulings

**R1 + R2** (12c, approved by David 2026-12-18). These are the diagnosis's rule-level causes:
- a partnerless combination is the main regimen on a label without drug-alone data;
- acronyms;
- the brand is the product's own name;
- the Kalydeco row shield;
- Revlimid Table 1's shared page;
- placebo-controlled captions are not comparators;
- Trecondi 4.1 against D54;
- header band order on continuation pages;
- unfound quotes placed by `page_text_alt`;
- the `tableNumber` carry;
- footnote keys off the page;
- "includes" members expanded;
- cut-cell dedupe.

P9 (dropping a "≥ N%" threshold) was excluded because it also removes real rates. Ines's I1–I3 rode along:
- `manifestationOf`;
- a scope naming only the product states no regimen;
- cut cells joined across pages.

**R3** (12f, approved by David 2026-12-19, "Go again with your recommendation"):
- Q1: a numbered table takes a heading only from its lead-in.
- Q2: footnote regimens come from the parent cells.
- Q3: Kaftrio's listing lead-in, with `regimenAmbiguous` (D66).
- Q4: comparator arms do not vote.
- Q5: a `combination_only` footnote replaces an `alone` reading.
- Q6: a text naming some substances is that component.
- Q7: typing prompt `regimen_type_v2` and rule guards.
- Q8: Ines 1a, 4a and 4c. 4c's severity part (a grade 3–4 band as a floor for a "not known" headline) contradicted
  this round's own ruling below and D41; the final review withdrew it (D75, logic_version 16).

Rulings:
- the severity-column exclusion holds;
- the band legend (Ines 4a) has no context carrier and goes to the backlog;
- the scope gate is scored on regimen.

**R4** (12h, approved by David 2026-12-19, "go for your recommendation"):
- S1: a caption-less page continues the last table opened (D69).
- S2: the combination-vote guard (D70).
- S3: no headline from a combination band when the row has a drug-alone context (D71), and `parentBand` (D67).
- S4: scope rules:
  - product-name scopes take the main regimen (D68);
  - a sentence naming another trial scopes at row level;
  - a footnote wins only when it states a regimen;
  - a pooled text with partners is `combination`;
  - a caption outranks a copied section scope.
- S5: term variants merged on `termCanonical` (D72).
- S6: a sentence about one substance of a fixed combination is that component.

The fix round stopped a parent band from overriding a row's own percentage, and made a product-only row yield to a
combination caption or column.

## Cost

| Item | Cost |
|---|---|
| Sample run (Task 11): Haiku first-pass extraction, 2,181 requests | $7.12 |
| Sample run: halves and quarters, 118 requests | $0.57 |
| Sample run: indication, regimen and typing reads, 1,364 requests | $0.03 |
| Sample run: Sonnet judge, 300 requests | $2.08 |
| Tecentriq recall check | $0.06 |
| Diagnosis | $0 |
| Rescore 12d: 213 typings and 1 indication read | $0.0034 |
| Rescore R3 (12g): 1,628 typings under `regimen_type_v2` | $0.026 |
| Rescore R4 (12i): 3 typings | $0.00012 |
| **Plan C to Task 12** | **about $9.89 of $15** |

The measured v8 rate is **$0.00327 per first-pass unit-run**, or $0.00352 with splits. That is 1.42 times v7's
$0.0023. Readers ran as Claude Code agents and are outside the budget.

## Gates still failing at R4

| Gate | R4 against A | Status | Why |
|---|---|---|---|
| OnSIDES default arm, with Revlimid | string union R 0.692 against 0.765 | **Accepted** (David's condition of 2026-12-18 is met) | Revlimid's combination tables are attributed as printed (D46), and the default arm drops combination rows. Reader E confirmed 147 of 148 rows on p30–32 and 68 of 69 at 12d. Without Revlimid the arm is 0.808 / 0.869 against A's 0.808 / 0.851. Revlimid's full arm finds 255 events against A's 258. |
| OnSIDES concept arms, without Revlimid | default union 0.831 against 0.847; default majority 0.827 against 0.839 | **Open, for David** (controller ruled the string default union the gate arm, 12i) | The cause is Akynzeo's palonosetron rows, which went to `component` in R3. Reader E confirmed them right, and OnSIDES lists them as the product's. |
| Gold events and percent precision | events P 0.731 against 0.773; percent P 0.876 against 0.935 (0.890 against 0.953 with comparators dropped) | **Open, extraction-level** (David deferred the v9 prompt, 2026-12-18) | Invega's extrapyramidal member terms (events), Palbociclib's ILD/pneumonitis split and its "≥ 2%" threshold, Rivastigmine's placebo rates, and Exelon's prose. Category passes (0.910 / 0.727). |
| `tableNumber` over all table contexts | 0.777 against 0.95 | **Accepted** (David's reading: numbered tables only, 0.981) | About 5,750 of the 6,161 contexts without a number are on labels that print no numbered table. The numbered-table denominator comes from the extracted numbers (12d caveat). |
| 1,700-row set, product headline only | 0.454 | **Accepted** (David's reading: 0.869) | The rows whose contexts sit in a combination table now carry that table's band, scoped, as D46 intended. |
| Judge weighted precision | not measured | **Open** | Judging 600 rows costs about $4.2, over the sample's remaining budget once the rounds began. It goes into the full run, under `max_judge` 2000. The first run measured 0.9787, inside the noise. |
| Tecentriq recall per page | 0.778 on the first run | **Open** | It needs requests. The diagnosis estimated 0.991 with the footnote members that R2 now expands. The full run's recall check measures it. |

## Request for the full run

Also written to `~/vault-outbox/2026-12-18-side-effects-part-c-full-run-request.md`.

**Task 13 checklist.** The run config at `6b39da4e` is not the full run's: `side_effects_staging.yaml` still names the
sample's images (pts `27.3.0rc10.dev19.se-plan-c.b05f5f1`, logic 11; pis `dev2.b05f5f1`, before the intake rule). Each
step below fails quietly if missed. Do them in order:
1. **pis `previous` → 2026-12-18.** Done (`edf668d5`). `previous` is baked into the pis image, so it is set before the
   image is built. The intake copies from the 2026-12-18 input, which holds the 484 PDFs fetched since 2026-12-10.
2. **A pis `dev3` image**, with the intake rule (`f8c9e49d`) and step 1.
3. **A pts `dev23` image at logic_version 16**: 12j (`be07946e`, logic 15) and the final-review fixes (I1, I2, M1;
   logic 16).
4. **A new `staging_version`** in `side_effects_staging.yaml`, with both new versions. Snapshots and intakes are
   write-once, so 2026-12-10 and 2026-12-18 cannot be reused.
5. **`max_compute` from the measured pending count, plus 25%.**
6. **After the intake, read the pis move log.** It must show exactly 2 moves, Docetaxel Mylan 002317 (from 001193)
   and Vibativ 001240 (from 000864), and the manifest must have 1,960 rows.

**David: I ask for about $110 of Claude for the Part C full run (D21).** The two prerequisites are done (below). The
run needs the new images and intake of the Task 13 checklist first.

**Labels.** The Task 13 intake will have **1,960 labels**. The 2026-12-18 intake had 1,958:
- 1,574 authorised;
- 384 formerly authorised: Withdrawn 330, Lapsed 26, Expired 17, Revoked 10, Suspended 1.

The intake rule (`f8c9e49d`) adds 2 formerly authorised labels: Docetaxel Mylan 002317 (Lapsed) and Vibativ 001240
(Withdrawn). Run against the 2026-12-18 manifest, it gives 1,958 → 1,960 rows, with no row removed and no document URL
changed. The 1,960 include the 31 products the old join dropped.

**Cost**, projected from the sample's measured rate. The 2 added labels move it by about $0.05.
- **Units:** Part A had 7,407 units for 1,536 labels, 4.82 per label. That gives about 9,450 for 1,960 labels. The
  sample's units grew 2.4% against v10 on the same labels (727 against an estimated 710), so about 9,450–9,700.
- **Pending unit-runs:** units × 3, less the sample's 2,181 stored v8 records. That is about **26,200–26,900**. They
  carry over only while the v8 extraction revision is `3c6af1d4089c…`, which `test_v8_revision_unchanged` now pins
  (final review I2).
- **Extraction:** at $0.00352 per unit-run with splits, **$92–95**.
- **Typing, the 4.1 read and the indication read:** under $1. The sample's were $0.03 for 123 labels, and the R3
  retype was $0.026.
- **Judge:** at most 2,000 requests at the sample's $0.0069 each, **at most $14**. Measuring the gate needs about 600
  rows (about $4.2).
- **Total: about $107–110.** The design's $70–80 was scaled from v7's $55 for 1,543 labels. It left out v8's longer
  output (1.42×) and the 417 new labels.
- **Tecentriq recall check:** about $0.1.

**Guards:**
- `side_effects_ema` `max_compute` is set from the pending count measured before the run, plus 25%. At the projection
  that is about 32,700–33,600. The standing 38,000 is above it, and it is lowered to the measured figure.
- `max_judge` 2000.
- Stop and ask if the spend passes the approved amount (Task 13).

**Expect the summary to take a while.** The 12h rebuild took 4m17s for 123 labels, so the full run's summary should
take about 70 minutes, possibly up to 2 hours (final review M3). That is well inside the 30 h timeout; it is not a hang.

**Gates the full run faces** (plan Task 14). Part A's full-table gates, against `efc671f659fa-p922902c3`, on the
products both runs share, with Part B beside them:
- OnSIDES two-of-three and union, string and concept: recall ≥ A and precision ≥ A − 0.005. The sample's full
  union already meets A, at 0.845 / 0.896 against 0.839 / 0.882. The default view is reported, and Revlimid-like
  labels are explained per label, as on the sample.
- **Expect the concept arms to fail as written.** The 12i ruling made the string default union the sample's gate arm,
  but Task 14 gates the concept arms too, and the sample projects them at −0.016 / −0.012 (Akynzeo's components,
  which reader E confirmed right). Unless David rules on them, with D58, the full run fails that gate.
- Gold (8 authorised labels): events, category and percent. Events and percent precision are expected to miss, as on
  the sample, for the deferred v9 items.
- Judge weighted precision ≥ 0.979, measured on a fresh sample.
- No Part A row lost without a rebuilt row.
- The withdrawn medicines and the 31 recovered products are scored on their own.
- The sample's fill-rate and footnote measures on the whole run:
  - `tableNumber` on numbered tables ≥ 0.95;
  - captions ≥ 0.90;
  - unstated < 0.83 and unspecified < 0.53;
  - footnote marks ≥ 0.90.
- Two measures of rule reach the sample could not size (final review M2, M4), reported, not gated:
  - copied members whose `_table` is null and whose quote is not a footnote text, with a 10-row spot read;
  - the share of footnote marks resolved off-page with a null key on either side.
- Any gate that fails goes to David with the numbers.

**D58 needs David's confirmation.** Part B was accepted with gold percent-union precision 0.007 below Part A, by the
controller's ruling under "don't stop unless widely off". David has not confirmed it. The full run's gold gates are
scored both as scored and with comparators dropped (preflight F27), so the reading should be settled first.

**Prerequisites, done:**
1. **The Docetaxel Mylan 002317 intake rule** (`f8c9e49d`, Task 12j). An eligible row with no document, whose slug
   is a base slug plus `-N`, takes the label of the one ineligible row with that base slug. It recovers 002317 and
   Vibativ 001240. It needs the pis image and intake of the Task 13 checklist.
2. **The `names_another_trial` false triggers** (`be07946e`, logic 15). NSCLC, NAION and an upper-case brand no longer
   cut a pool's scope. On the sample, 14 contexts regain their section scope, and 2 Tecentriq rows change only in
   provenance.

**The final review's fixes** (this wave, logic_version 16):
- **I1: D41 stands.** R3's Q8 4c let a grade 3–4 band head a row whose own headline was "not known". That floor is
  withdrawn: a severity-restricted band never sets the headline. Only a band derived from the product's own all-grade
  percentage replaces "not known". On the sample rebuild (rules only, no requests) 10 of
  10,532 summary rows change, each from a severity-restricted band to "not known": Revlimid herpes zoster (was common,
  grade 3–4 column), Irbesartan Teva hyperkalaemia (very common, "≥ 5.5 mEq/L" rates), Trecondi fatigue (common, grade
  3–4), Febuxostat Krka anaphylactic reaction/shock and hypersensitivity reaction (rare, "serious"), and five Degevma
  members of severe symptomatic hypocalcaemia (very common, copied to severe-scoped members). Revlimid GI perforation
  does not change: its "not known" comes from the all-grade post-marketing sentence on p41, not from the floor, so
  reader E's objection to it stays open in the backlog.
- **I2:** `test_v8_revision_unchanged` pins the v8 extraction revision, so a schema description edit cannot silently
  re-extract the sample's 2,181 records.
- **M1:** `trial_names` catches "In STEP 2,", "In ZUMA-5," and hyphenated names with 1–2 digits (KEYNOTE-10,
  SUSTAIN-6), without NSCLC, NAION, GLP-1 or the brand. A test pins the manifest reaching `carry_scopes` (Ibrance).
- **Commits:** `edf668d5` (pis `previous`), `a6598013` (pts: I1, I2, M1, logic_version 16) and the docs commit that
  updates this request.

**After the run.** The R4 leftovers in the backlog are summary rules. A rescore from the stored records (`max_compute`
0, cents of typing) applies them after the full run, so none of them blocks it.
