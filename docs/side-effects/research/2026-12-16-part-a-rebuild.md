# Part A rebuild: scores and readings

2026-12-16. Part A (plan `plans/2026-12-15-plan-a-attribution-and-scoped-rates.md`, design
`design/2026-12-15-part-a-summary-design.md`) rebuilt the summary of the full EMA run from the stored extractions.
Each row now has an `attribution`, each rate entry a regimen, severity scope, source and dose, and each product a
main-regimen read. This note scores the rebuild against the run before Part A, sets the default view beside the
full table, and records the runs, the headline fix and the faster reading.

- Rebuilt snapshot (logic v8): `gs://side_effects_staging/ema/2026-12-10/side_effects/efc671f659fa-p922902c3`.
- Baseline (before Part A): `…/efc671f659fa-p2087b9a0` (`2026-12-14-full-ema-run.md`), rescored with the same scorers.
  It reproduces Task 7's baseline exactly.
- Appendix: `2026-12-16-part-a-rebuild/`. It holds the scorer outputs (`scores_onsides*.json`, `scores_gold*.json`,
  `attribution_views.json` and their logs), the judge figures and the headline accounting (`compare.txt`,
  `measure_full.txt`, `checks.txt`).

## Result

**Two gates FAIL, both narrowly, and both are accepted by David 2026-12-17 (D48). Every other acceptance row passes.**

- Judge precision is 0.979 against 0.982, with a fresh sample group of 350 rows judged (2026-12-17). The rerun alone
  gave 0.970.
- Gold full-table reactions-only precision is 0.8455 against 0.8505, 0.00503 below where 0.005 is allowed.

What the decomposition below shows:
- The judge gap of 0.003 is inside both estimates' intervals. The fresh 350 rows alone are as precise as the
  baseline's sample (0.994).
- The gold drop is D40's intended effect: class and other-product rows kept, where the baseline dropped them.

David accepted both gates on 2026-12-17 (D48).

- **OnSIDES:** the full table is at or above the baseline on every arm, measure and match (string and concept). The
  same holds with the newly read Lumigan left out.
- **Rows by attribution:**

  | Attribution | Rows |
  |---|---|
  | product | 110,585 |
  | combination | 2,417 |
  | other_product | 776 |
  | class | 546 |
  | component | 213 |

  The 114,537 rows include 215 rejected. No row of the baseline is lost.
- **Headlines lost against the baseline: 4,102.** Each has a reason, and most are by design:
  - 1,879 are combination-only;
  - 1,527 are D41 (severity-restricted only);
  - 342 are rates at another dose.
- **The default view (`attribution = product`) gives up 0.027 OnSIDES recall.** Every event it gives up is held by a
  `combination`, `component`, `other_product` or `class` row.
- **`confidence` is filled on every row,** and higher bins are more precise on OnSIDES and on the gold.

## Gates (full table)

Pooled over 135 OnSIDES labels in the baseline and 136 in the rebuild. Lumigan has a section 4.8 since the faster
reading; the "without Lumigan" columns pool the same 135. Iasibon is scored apart in both.

| Gate | Baseline | Rebuilt | Rebuilt without Lumigan | Result |
|---|---|---|---|---|
| OnSIDES two of three, concept R / P | 0.8395 / 0.8707 | 0.8464 / 0.8721 | 0.8461 / 0.8715 | PASS |
| OnSIDES two of three, string R / P | 0.8197 / 0.8535 | 0.8260 / 0.8542 | 0.8256 / 0.8537 | PASS |
| OnSIDES union, concept R / P | 0.8499 / 0.8546 | 0.8568 / 0.8559 | 0.8565 / 0.8554 | PASS |
| OnSIDES union, string R / P | 0.8302 / 0.8365 | 0.8364 / 0.8372 | 0.8360 / 0.8367 | PASS |
| Gold 8, events, reactions only R / P | 0.7914 / 0.8505 | 0.8245 / **0.8455** | n/a | **FAIL**, accepted by David 2026-12-17 (D48) (P −0.00503) |
| Gold 8, events, union R / P | 0.8212 / 0.7714 | 0.8576 / 0.7731 | n/a | PASS |
| Gold 8, category / percent (reactions) | 0.897 / 0.741; 0.890 / 0.950 | the same | n/a | PASS |
| Judge precision (stratum-weighted, `evaluate.weighted_precision`), with the fresh sample | 0.982 | **0.979** (95% 0.971–0.986) | n/a | **FAIL**, accepted by David 2026-12-17 (D48) (−0.003, inside the intervals) |
| Baseline rows without a rebuilt row | n/a | 0 | n/a | PASS |

### Judge precision

The 0.982 of the full run is the stratum-weighted estimate of `experiments/side_effects/sample/evaluate.py`. Each judge
group is weighted by the summary rows it stands for. Taken as a plain yes share of judged rows, the same verdicts give
0.935 for the baseline and 0.927 for the rebuild. Summary and rejected rows are counted together:

| | sample (weight 0.83) | prose_only (0.08) | disagreement (0.09) | weighted |
|---|---|---|---|---|
| Baseline | 347 / 349 = 0.994 | 0.907 (n 463) | 0.932 (n 2,245) | **0.982** |
| First Part A run (v7) | 413 / 413 = 1.000 | 0.919 (n 614) | 0.927 (n 3,590) | 0.987 |
| Rebuild (v8) | **101 / 103 = 0.981** (95% Wilson 0.932–0.995) | 0.915 (n 460) | 0.926 (n 3,598) | **0.970** |
| Rebuild (v8), fresh sample | **449 / 453 = 0.991** (95% Wilson 0.978–0.997) | 0.915 (n 460) | 0.926 (n 3,598) | **0.979** |

**Why:**
- The rerun sent no judge requests (D47). Its sample group holds only the rows the current selection draws that
  already have a stored verdict: 103, of which 17 are among the baseline's 349.
- Two of the 103 are `no`, and neither was judged in the baseline:
  - Tecentriq "cystitis": "appears only within footnote a as a component of the urinary tract infection grouping";
  - Cabazitaxel Accord "Cardiac failure": described in prose, "not listed in the adverse reaction table".
- The 2,420 rows judged in both runs have the same verdict, every one.
- The rebuild's group weights with the baseline's group precisions give 0.9815. The baseline's weights with the
  rebuild's precisions give 0.9707.
- So the drop is the precision of a sample a third the size, inside its own interval, not rows that turned worse.
- The default view (product rows) gives 0.970. The rows the judge sees (product and combination) give 0.971.

**Fresh sample (2026-12-17).** `experiments/side_effects/partA/judge_fresh_sample.py` re-draws the run's selection
(`select_for_judging`, seed 0, shares 0.05 / 0.5). The re-draw gives 19,435 rows, as the run did, and puts each of the
run's 4,161 judged rows in the same group. Of the 4,707 sample rows, 103 have a stored verdict. 350 of the other 4,604
were drawn with seed 20261217 and judged by the pipeline's `judge`: Sonnet, the judge prompt, the rows' page units, and
batches. Their verdicts are in the record store (`gs://side_effects_staging/store/side_effects_judge`), so later runs
reuse them. All 350 got a verdict. The figures are in `2026-12-16-part-a-rebuild/judge_fresh.txt`.

- **Fresh 350:** 348 yes, 2 no (0.994). The baseline's sample group was 347 / 349 (0.994).
- **Sample group, stored and fresh:** 449 / 453 (0.991). The weighted precision is **0.979**, 95% 0.971–0.986
  (stratified normal interval). The baseline's is 0.982 (0.975–0.989). The difference is −0.003, 95% −0.013 to +0.007.
- **Weighting stored and fresh by the rows they stand for** (103 and 4,604 of the group) gives 0.994 for the sample
  group and 0.981 overall.
- The rows the judge sees (product and combination) give 0.980. The default view (product rows) gives 0.980.
- **The four `no` rows of the sample group:**
  - Tecentriq "cystitis" (stored): only "cystitis noninfective" is a reaction. Plain cystitis appears only in the
    footnote of the urinary tract infection grouping.
  - Cabazitaxel Accord "Cardiac failure" (stored): it is described in prose and is not in the adverse reaction table.
  - Pravafenix "Deep vein thrombosis" (fresh): it appears only in the table of the individual active substances, under
    fenofibrate's thromboembolism. It is a component's reaction, so it is attributed `product` where it should be
    `component`.
  - Dimethyl fumarate Neuraxpharm "Respiratory, thoracic and mediastinal disorders" (fresh): a system organ class
    heading was extracted as an event.

### Gold reactions-only precision

Counts are true positives, false positives and false negatives over the 8 medicines:

| | TP | FP | FN |
|---|---|---|---|
| Baseline | 478 | 84 | 126 |
| Rebuild | 498 | 91 | 106 |

All of the change is in three documents:

| Document | New true positives | New false positives |
|---|---|---|
| WC500034925 (EMEA/H/C/000746) | 9: QT prolongation, torsade de pointes, sudden unexplained death, cardiac arrest, venous thromboembolism, ventricular arrhythmias, cerebrovascular accident and disorder, rales | 5: death, floppy iris syndrome, sleep-related eating disorder, Stevens-Johnson syndrome, toxic epidermal necrolysis |
| Xerava | 7: pseudotumor cerebri, photosensitivity, pseudomembranous colitis, acidosis, azotaemia, hyperphosphataemia, increased blood urea nitrogen | 2: the two "overgrowth of nonsusceptible organisms" wordings |
| WC500108581 (EMEA/H/C/002036) | 7 | none |

- **Lost true positives:** two, "blood triglyceride increased", and "Parkinson's disease (worsening)", which is now
  under its canonical name.
- **What the new rows are:** the class and other-product statements that the baseline dropped as `class_effect` or
  `other_product` assertions. Since D40 they stay as `class` and `other_product` rows. They match the gold 16 times
  and miss it 7 times.
- **The trade:** recall rises by 0.033 in both arms, and union precision rises (0.7714 → 0.7731).
- The default view hides these rows. The next section shows what that does to the gold.

## Default view beside the full table

Each view keeps the listed attributions. "Full without class and other_product" is the full table less the two
attributions D40 added from dropped assertions. The 8 gold medicines have no `component` rows, so that view equals
product + combination on the gold.

| View | OnSIDES two of three, concept | OnSIDES union, concept | Gold reactions only | Gold union |
|---|---|---|---|---|
| Baseline | 0.8395 / 0.8707 | 0.8499 / 0.8546 | 0.7914 / 0.8505 | 0.8212 / 0.7714 |
| Full | 0.8464 / 0.8721 | 0.8568 / 0.8558 | 0.8245 / 0.8455 | 0.8576 / 0.7731 |
| **Default (product)** | **0.8194 / 0.8748** | **0.8292 / 0.8591** | **0.7632 / 0.8459** | **0.7914 / 0.7673** |
| Product + combination | 0.8378 / 0.8718 | 0.8478 / 0.8561 | 0.7864 / 0.8497 | 0.8146 / 0.7724 |
| Product + component | 0.8203 / 0.8748 | 0.8302 / 0.8591 | 0.7632 / 0.8459 | 0.7914 / 0.7673 |
| Product + other_product | 0.8248 / 0.8752 | 0.8349 / 0.8595 | 0.7798 / 0.8411 | 0.8079 / 0.7649 |
| Product + class | 0.8217 / 0.8747 | 0.8316 / 0.8585 | 0.7848 / 0.8464 | 0.8179 / 0.7707 |
| Full without class and other_product | 0.8387 / 0.8718 | 0.8488 / 0.8561 | 0.7864 / **0.8497** | 0.8146 / 0.7724 |

### Does dropping class and other_product restore the gold precision?

**Mostly.** Without those two attributions, reactions-only precision is 0.8497, 0.0008 under the baseline and inside
the gate. Recall falls back to 0.7864, 0.005 under the baseline. The other-product rows cost the most precision:
adding them alone to the product rows lowers it to 0.8411.

The default view's precision is 0.8459, 0.0046 under the baseline. It is lower than the full table without class and
other_product because it also hides the combination rows, which the gold counts as true: all 14 are Thalidomide
BMS's dexamethasone events.

### Default view against the full table (design row)

| Score | Default precision | Full precision | Not worse? |
|---|---|---|---|
| OnSIDES, every arm | e.g. 0.8748 two of three, concept | 0.8721 | yes |
| Gold reactions only | 0.8459 | 0.8455 | yes |
| Gold union | 0.7673 | 0.7731 | **no** |

The gold-union shortfall comes from Thalidomide BMS's 14 dexamethasone events. They are `combination` rows that the
gold counts as true, so hiding them lowers union precision as well as recall.

### The recall the default view gives up, by attribution

An event is counted once, under the non-product attributions of the rows that found it. Measured on OnSIDES (union,
concept, first SmPC) and on the gold (union events). No lost event lacks a non-product row.

| Attribution | OnSIDES annotated events | Gold events |
|---|---|---|
| combination | 200 | 14 |
| other_product | 61 | 10 |
| class | 25 | 16 |
| component | 10 | 0 |
| **all** | **296** (−0.027 recall) | **40** (−0.066 recall) |

**False positives the full table adds on the gold** (events no product row holds): other_product 5, class 2,
combination 0.

### `confidence` bins

`confidence` is filled on all 114,322 summary rows. Bins of first-SmPC summary rows (every attribution) give the
share that matches an OnSIDES annotation (concept) or a gold event:

| confidence | OnSIDES rows | OnSIDES matched | Gold rows | Gold matched |
|---|---|---|---|---|
| < 0.50 | 447 | 0.416 | 34 | 0.118 |
| 0.50–0.75 | 671 | 0.657 | 27 | 0.556 |
| 0.75–0.88 | 1,335 | 0.778 | 81 | 0.630 |
| ≥ 0.88 | 8,153 | 0.909 | 528 | 0.848 |

Higher bins are more precise in both, as the design asks. 70% of all rows sit at about 0.90, the model's top.

## Other acceptance rows

| Check | Expect | Rebuilt |
|---|---|---|
| Keytruda headlines against the monotherapy column | 106 of 106 | 106 of 106 |
| Ibrance WBC, neutrophils, platelets decreased | very common | very common (all three) |
| Thalidomide BMS and Lipomed | MPT bands unchanged; 15 dexamethasone events scoped "with dexamethasone"; `studiedWith` "with melphalan and prednisone" | as expected. Stored bands accounted for: BMS 82 same and 14 scoped, of 96; Lipomed 85 same, 14 scoped and 2 severity-only, of 101 |
| Kyinsu's five semaglutide-alone rows | present, `component` | present, `component`, no headline |
| Keytruda lymphocytes decreased | no headline; Grade 3–4 9.9% alone, 31.7% with chemotherapy | as expected |
| Sjogren's syndrome in Keytruda | one row | one row, `product`, rare |
| Baseline summary rows | each still a row | yes (below) |

Every baseline row is still a row. 11 baseline keys have no rebuilt key of the same spelling, and each is present
under its canonical name:
- Parkinson's disease (worsening), ×2;
- Sweet's syndrome, ×3;
- Fournier's gangrene, ×2;
- Hodgkin's disease;
- Kaposi's sarcoma;
- Non-Hodgkin's lymphoma;
- GGT increase.

## Headlines

Product rows with no headline number 24,029 of 110,585. The baseline had 21,220 of 112,592.

**Headlines lost against the baseline:** the event had a headline and now has none. There are 4,102: 3,932 product
and 170 combination. The reasons are exclusive, and the first that matches is taken (`postrun_measure.py compare`):

| Reason | Post-run fix (measured) | Rebuild |
|---|---|---|
| combination-only: the event's own contexts are unstated, in a combination block | 1,930 | 1,879 |
| severity-only (D41) | 1,180 | 1,181 |
| every band at another dose (Onbrez rule) | 339 | 342 |
| combination-only, drug-alone rates severity-restricted (D41) | 211 | 203 |
| `combination` row whose combination contexts state no band | 174 | 170 |
| all-grade rates bandless, only a severity-restricted band (D41) | 152 | 143 |
| no band stated, no fallback band | 119 | 109 |
| comparator-only | 51 | 58 |
| no eligible own context | 12 | 13 |
| not primary | 4 | 3 |
| unexplained | 1 | 1 |
| **total** | **4,173** | **4,102** |

**Why the rebuild differs from the post-run measure by 71** (151 recovered, 80 newly lost):
- The post-run measure relabelled the first run's contexts with the stored treatment typing. The rerun re-typed 3,507
  wordings with the new prompt.
- Of 7,089 treatment wordings, 581 are now typed differently:

  | Old type → new type | Wordings | Examples |
  |---|---|---|
  | alone → unstated | 279 | "infliximab-treated patients", "denosumab treatment at 10 years" |
  | combination → pooled | 73 | "Pegasys alone or in combination with ribavirin", "Vectibix monotherapy and in combination with chemotherapy" |
  | combination → unstated | 46 | |

- All 231 changed rows lie in a block (SmPC and table, or page) whose typing changed. None comes from the
  main-regimen reads or from the six newly read labels.
- Recovered: Riximyo 44, Rixathon 44, Alyftrek 27, Strimvelis 21, Trecondi 9.
- Newly lost: Kanjinti 19, Rybelsus 9, Azilect 7, Herwenda 7, Odefsey 6.

The dose gate leaves 2,613 rows without a headline that would have one if no context stated a dose: product 2,563,
combination 50.

## The headline fix (post-run)

The first full Part A run (v7) lost 5,355 headlines against the baseline. On 879 drug-alone labels, an unstated
context could not vote when the event had a combination context anywhere in the label (Isentress 9 → 199 rows without
a headline, Capecitabine Accord 6 → 145). David asked for this to be fixed next.

**The fix (D46):**
- The unstated vote is decided per table block. A block is the "Table N" named in `tableLocation` on its SmPC, else
  the page.
- An unstated context votes unless its block holds a won combination context of the product and no drug-alone
  context.
- "X alone or in combination with …" wordings are typed `pooled` by rule and in the typing prompt.
- Isentress went from 199 to 8 rows without a headline.

**Leak sample.** Two looser block rules were measured: a majority rule (2,495 lost) and a pages-only rule (2,777
lost). In 40 rows each (seed 11), both leaked a combination band as the drug's own 4 times (10%, 95% CI 4–23%):
Lenalidomide Mylan, Revlimid and Lenalidomide Krka Table 2, Cabometyx Table 3, and Vyxeos with gemtuzumab. That is
twice the 1-in-20 bar.

**The committed rule stays.** A wrong headline is worse than a missing one, and the band stays in
`frequencyByPopulation`. About 1,700 rows, about 85% of them right by the sample, wait for table captions (backlog).

## Runs and cost

| Run | Image | When (UTC) | Snapshot | Claude |
|---|---|---|---|---|
| Sample DAG (Part A v7) | pts `27.3.0rc10.dev10.se-plan-1.bfd3533` | 2026-12-16 01:41–02:29 | sample | **$4.67** (Sonnet judge $4.66 for 600 rows; Haiku $0.015) |
| First full run (v7) | pts `27.3.0rc10.dev11.se-plan-1.473e5b6` | 2026-12-16 09:11–14:38 | `efc671f659fa-p6b979e00` | **$12.84** (Sonnet judge $12.64 for 2,000 new rows; Haiku $0.20 for 4,158 reads and typings) |
| Rerun (v8, headline fix, faster reading) | pts `27.3.0rc10.dev14.se-plan-1.db4a7a7` | 2026-12-16 21:59–23:11 | `efc671f659fa-p922902c3` | **$0.44** (Haiku 3,683: re-typing 3,507 wordings after the prompt change, the reads, the six new labels) |

- **Fresh judge sample (2026-12-17 07:45–07:56):** 350 Sonnet requests in three batches, **$2.55**.
- **Plan total:** about $20.8 of the $20 budget, with the fresh sample David approved. It was about $18.2 before. That includes David's approval of the full run beyond the $2 sample
  limit.
- **Rerun judge:** `max_judge` 0 (D47). It judged 4,161 rows from stored verdicts and dropped 15,274 at the cap.
- **Faster reading:** it landed after the v8 bump without a further bump, which was harmless only because no v8
  snapshot was published before dev14; not a precedent.
- **dev12 and dev13:** image publishing failed three times at `docker/setup-buildx` (an anonymous docker.io pull) on
  20:27–20:52. dev14 carried the faster reading.
- **Rerun output:**
  - Units: 7,407, which is 7,351 plus the six labels' 56. Only the six labels' 56 units were extracted.
  - No product without a section 4.8.
  - 1,536 products extracted, 7 failed.
  - Rows: 114,322 in the summary, 215 rejected, 27,316 dropped.

## Faster PDF reading

**What changed:**
- Section 4.8 is located from pypdfium2 text, and pdfplumber reads only the chosen pages. It falls back to every page
  when they locate less.
- Products are read in a process pool.
- pdfium locates the six labels pdfplumber could not read (Norvir, Kaletra, Lumigan, Humira, Ganfort) or whose
  heading starts mid-line (Waylivra).

**Equivalence:**
- On the 100-product sample, 98 products are identical field by field (533 units, as stored). The other two are
  Ganfort and Humira, which gain sections.
- In the full rerun, unit counts changed only for the six (+56). The `max_compute` 400 guard did not trip.
- One product outside the six, Pomalidomide Teva (EMEA/H/C/006302), has identical pages, unit keys and 512 contexts,
  but its `smpcId` moved from #1 to #0: pdfium missed the SmPC start before its first 4.8. This is parked (below).

**Time:** the full run of 2026-12-14 took 7 h 46 min, about 4.5 h of it reading PDFs. The rerun took **1 h 12 min**
(DAG 4,301 s, step 4,155 s), including the batches.

**Not built:** a unit cache by PDF hash (ruling: the pool and the pdfium locate bring reading to minutes).

## What Part A did not fix

These stay in the backlog:
- **Population and treatment normalisation before merging.** Kalydeco's Rash has 27 entries (22 before). The mean
  entries per row went from 1.08 to 1.32 (maximum 45 → 59), partly because rates once set aside (severity-restricted,
  other regimens) are now entries.
- **Term variants beyond punctuation:** NAION twice in a label; Kalydeco ALT, AST and transaminase wordings.
- **Compound terms (D44).**

## Readers

Two Opus readers checked the 10 labels against their PDFs on 2026-12-17. They read the tables from rendered pages.
Their full reports are in this note's folder: `reading-batch-a.md` and `reading-batch-b.md`.

| Labels | Rows | Attribution right | Headline right |
|---|---|---|---|
| Reader A: Keytruda, Thalidomide BMS, Kyinsu, Onbrez, Afstyla | 472 | 466 (98.7%) | 468 (99.2%) |
| Reader B: Ibrance, Kaftrio, Ultibro, Kalydeco, Rybelsus | 236 | 200 (85%) | 187 (79%) |
| Reader B without Kaftrio and Kalydeco | 144 | 144 | 132 |

Ultibro and Ibrance are clean on attribution and headline: one regimen, or a pooled main regimen. All 36 of Reader B's
wrong attributions, and 37 of its 45 wrong headlines, are on the two CFTR labels. Their tables mix regimens row by
row with footnote marks, and the extraction loses those marks. This is the known extraction-side backlog item.

What the readers found, by cost:

1. **CFTR footnote marks are lost (Kaftrio 20, Kalydeco 16 attributions).**
   - Kalydeco's marked rows are combination-only, yet read as `product`.
   - Kaftrio's unmarked rows are not its own, yet read as `product`.
   - The real fix needs the next extraction. Until then: flag the label, and keep a caption-derived `unstated`
     context from voting `product` for marked rows.
2. **Stated table bands do not set the headline on some drug-alone pages (Kalydeco 16, Rybelsus p9 6).**
   - The headline comes from a prose percentage, or there is none.
   - This needs a check against D46's block rule, and the table captions in plan B. A stated band should outrank a
     derived one.
3. **Main regimen typed `combination` in entries (Kaftrio ~46, Ibrance 10).** "In combination with IVA" and "with
   endocrine therapy" should match `studiedWith` after canonicalising.
4. **Scoped entries carry the row's all-grades band (Ibrance ~30 entries).** For example, "very common 0.1%
   (grade 4)". A scoped entry's band should come from its own percentage, or be null.
5. **A second SmPC that repeats a table without its columns turns a combination-only event into `product`.** Keytruda
   UTI, febrile neutropenia and injection-site reactions: 3 headlines in the default view.
6. **A row whose only entries are `class`, `component` or `other_product` is still voted `product`.** Afstyla
   anaphylaxis; Kyinsu anaphylactic reaction (footnote 7, component).
7. **Duplicate rows and entries from term and treatment variants.**
   - About 10 rows: "X including Y", "A or B", slash aliases, a cell cut at a page break.
   - About 45 rows with unmerged entries, from "(n=…)" and drug-name variants.
   - These are in the backlog already (D44, normalising population and treatment).
8. **Small:**
   - Rybelsus conditional hypoglycaemia rows are merged.
   - A Rybelsus footnote citing subcutaneous semaglutide is taken as the headline.
   - A Keytruda ALT rate is taken from the neighbouring term.
   - Ibrance creatinine reads 97.4, where the label says 95.5.
   - "Adverse event" sentences produce non-ADR rows.

Decisions they raise:
- Should a frequency footnote citing the class ("based on studies with all FVIII products") make the band `class`?
- For combination-only rows, a scoped headline (design) or null (the reading rubric)?

Items 2–6 are summary-level and go to plan B. Item 1 and the extraction parts of 7 go to the next extraction plan.

## Parked

- **Pomalidomide Teva (EMEA/H/C/006302):** `smpcId` #1 → #0 because pdfium missed its SmPC start. It is cosmetic: one
  product and no rate changes. Backlog: count SmPC starts.
- **About 1,700 rows that need table captions:** unstated contexts in an unnamed combination table, which falls back
  to a page block. They keep no headline until the block is read from the table caption on the page text (D46).

## Decision for David

1. **Gold reactions-only precision, −0.00503.** Accept it as D40's intended effect: the full table keeps class and
   other-product statements the label makes. They add 16 gold events and 7 non-events (recall +0.033). Without them
   precision is 0.8497, inside the gate, and the default view hides them anyway. *Accepted by David 2026-12-17 (D48).*
2. **Judge precision.** David approved the fresh sample (2026-12-17). It judged 350 rows for $2.55 and gives **0.979**
   against 0.982. That is still below the gate by 0.003, but well inside both intervals (difference 95% −0.013 to
   +0.007). The fresh rows alone match the baseline's sample (0.994). Weighting stored and fresh rows by what they
   stand for gives 0.981.
   - **Accept 0.979:** the gate's point estimate misses by less than its own noise, and no verdict changed on a shared
     row.
   - **Hold the gate:** a larger sample would not settle it cheaply. 1,000 more sample rows (about $7 at $0.0073 a
     row) narrow the interval from ±0.008 to about ±0.005, still wider than the gap.

   The two fresh `no` rows point at backlog items: component reactions attributed `product` (Pravafenix) and organ
   class headings taken as events (Dimethyl fumarate Neuraxpharm).
   *Accepted by David 2026-12-17 (D48).*
