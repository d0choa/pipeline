# Part B, Task 9: the rules on the stored run (ledger)

2026-12-17, branch `se/plan-b` at `22ade24d` plus this task's scripts. No Claude calls. The sections up to "Also
found" are the first run, at `424ff7c3`. "Fix round 1" has the re-run after rulings C1-C5, and "Fix round 2" the re-run after
the leak ruling. `checks_rules.txt` and `checks_widening.txt` are from fix round 2. `leak_sample.md` is the fix round 1
draw that `leak-reading.md` read.

- Part A snapshot: `efc671f659fa-p922902c3`, read from a local copy.
- Scripts: `experiments/side_effects/partB/rebuild_local.py` and `checks.py`. Both import from `partA/`.
- Full outputs in this folder: `checks_rules.txt` (Step 1), `checks_widening.txt` (Step 3) and `leak_sample.md` (Step 2's
  40 rows).

The rules-only rebuild keeps Part A's main-regimen reads (snapshot `products`) and the typing pass (the stored contexts'
`regimenType` and `regimenPartners`), per preflight F18. Only the Part B rules move rows. Task 5's 4.1 read is a Claude
read, so it is not in this rebuild.

## Step 1: rules on the whole stored run

```sh
uv run --frozen python -I ../experiments/side_effects/partB/rebuild_local.py SNAP OUT --rules-only   # 42 s
uv run --frozen python -I ../experiments/side_effects/partB/checks.py rules SNAP OUT                 # 20 s
```

### Rows

| Attribution | Part A (summary + rejected) | Part B |
|---|---|---|
| product | 110,585 | 109,382 |
| combination | 2,417 | 3,127 |
| other_product | 776 | 784 |
| class | 546 | 551 |
| component | 213 | 279 |
| **all** | **114,537** | **114,123** |

**Every Part A row is accounted for:**
- 114,123 are kept under some attribution.
- 411 are folded into another row of the same product (variant merges, all listed in `checks_rules.txt`). Most are
  `severe X` / `serious X` into X, then the transaminase forms and the immune-mediated forms.
- 3 are shadowed: every one of their contexts is an `unstated` context beside a typed column.
  - Libtayo "immune-mediated pancreatitis" (EMEA/H/C/004844);
  - "Severe hypersensitivity" on Apexelsin (EMEA/H/C/005997) and on Naveruclif (EMEA/H/C/006173).

No row is unexplained.

**Attribution moves of kept rows, by rule:**

| Rule | Move | Rows |
|---|---|---|
| shadowed (T3) | product → combination | 755 |
| shadowed (T3) | product → component | 63 |
| shadowed (T3) | product → other_product | 3 |
| shadowed (T3) | combination → product | 1 |
| canonical partners (T3) | combination → product | 29 |
| entries-only (T4) | product → other_product / class / component | 10 / 6 / 3 |
| variant fold (T7) | combination → product | 1 |

The shadowing rule moves the most rows by far: 822 rows leave `product`.

### Entries

On the 10 reader labels, entries fall from 1,168 to 1,068 over 708 → 697 rows.

| Label | Rows A → B | Entries A → B | Per row A → B |
|---|---|---|---|
| Afstyla | 28 → 28 | 31 → 30 | 1.11 → 1.07 |
| Ibrance | 58 → 58 | 136 → 130 | 2.34 → 2.24 |
| Kaftrio | 48 → 47 | 108 → 60 | 2.25 → 1.28 |
| Kalydeco | 44 → 44 | 106 → 93 | 2.41 → 2.11 |
| Keytruda | 284 → 274 | 519 → 501 | 1.83 → 1.83 |
| Kyinsu | 37 → 37 | 50 → 44 | 1.35 → 1.19 |
| Onbrez | 27 → 27 | 27 → 27 | 1.00 → 1.00 |
| Rybelsus | 45 → 45 | 52 → 51 | 1.16 → 1.13 |
| Thalidomide BMS | 96 → 96 | 98 → 91 | 1.02 → 0.95 |
| Ultibro | 41 → 41 | 41 → 41 | 1.00 → 1.00 |

Over the whole run, entries per row fall from 1.315 to 1.224.

**No-rate-lost check.** Each `(frequencyPercent, frequencyCategory, severityScope)` of a Part A entry is looked up in
the entries of the row its event maps to. The table gives the result for 150,595 Part A entries; the next table gives
the 10 reader labels.

| Status | Entries |
|---|---|
| kept | 139,901 |
| scoped word-only entry dropped (T4, listed apart) | 5,926 |
| scoped band from its own percent (T4, listed apart) | 4,037 |
| shadowed context's entry, exempt (F9, listed apart) | 450 |
| 0%: no band, entry dropped (T4 `_percent_rank`) | 133 |
| a `severe`/`serious` fold scoped a word-only rate, then T4 dropped it (T7 + T4) | 63 |
| percent kept, band re-voted in a merged entry (T6) | 22 |
| scope set by a `severe`/`serious` fold (T7) | 16 |
| word-only rate joined a same-band entry with a percent (T6) | 13 |
| row not mapped (the 3 shadowed rows' entries) | 2 |
| **LOST** | **32** |

On the 10 reader labels: kept 1,105; T4 scoped 56 + 3; F9 3; band re-voted 1; **LOST 0**.

**The 32 lost entries: two rates under one merged entry key, one kept.**
- The entry merge groups contexts by population, study, regimen, scope, attribution, dose and vote, and takes the
  **maximum** percentage. A Task 6 wording merge or a Task 7 fold can put two different rates under one key, and the
  lower one is dropped.
- Rybrevant (EMEA/H/C/005454): 15 entries. Rash 87% "Rybrevant (either intravenous or subcutaneous form) in
  combination with lazertinib" joins 89% "in combination with lazertinib"; 89% is kept.
- Fulvestrant Mylan (EMEA/H/C/004649): 7 entries. The 20% "in combination with palbociclib" joins 35.9% "+ Palbociclib (N=345)".
- Folds, for example:
  - Libtayo nephritis: immune-mediated 0.7% folds into nephritis;
  - Korjuny (EMEA/H/C/005697): "increased transaminase" uncommon folds into AST, which is common.
- 7 of the 32 were checked by hand. The full list is in `checks_rules.txt`.

**Others:**
- Entry groups split only by study: 6, each with a study-less entry, so 6 extra entries (T6 concern 1).
- Kaftrio `unstated` treatment keys holding more than one wording: 0 (T6 concern 3).

### Headlines (against Part A, by rule)

Rules are taken in the order entries-only, shadowed, block split, stated table band, canonical partners, variant fold,
0%.

| Change | Rule | Rows |
|---|---|---|
| gained | block split (T4) | 741 |
| gained | shadowed (T3: the row turns `combination` and takes a combination band) | 468 |
| gained | variant fold (T7) | 81 |
| gained | stated table band (T4) | 50 |
| band changed | shadowed | 69 |
| band changed | stated table band | 36 |
| band changed | block split | 20 |
| band changed | variant fold | 16 |
| lost | shadowed (T3) | 358 |
| lost | block split (T4) | 15 |
| lost | variant fold (T7) | 12 |
| lost | 0% has no band (T4) | 1 (Genvoya, EMEA/H/C/004042 "reductions in BMD of the TBLH ≥ 4%", 0%) |

Every lost headline has a reason. 386 were lost and 1,340 gained.

**Ledger follow-ups:**
- Derived → "not known" moves: 0.
- Rybelsus p9 flatulence: null → common, stated (stated table band), as the test says.
- Kalydeco dizziness: derived common → very common, stated, as the test says.
- 19 rows leave `product` because every rated context is class, component or other_product (listed). Afstyla
  anaphylaxis → `class` is among them.
- **Immune-mediated folds:** 41 headline changes, listed in `checks_rules.txt`.
  - 26 are gained.
  - 15 change band: 8 down (all-cause band to the immune-mediated band, as the ruling expected), 6 up, and Tevimbra
    encephalitis not known → rare.
- **Shadowed contexts:** 10,512.
  - 165 state a band that no typed context of their page states. Most are on EMEA/H/C/004124, 005124, 004143, 005681
    and 005763.
  - 4 are shadowed only by typed contexts that state no side effect (hypothetical or negated): Erbitux epistaxis
    (p10) and three Libtayo pancreatitis contexts (p15). One of them is the Libtayo "immune-mediated pancreatitis" row
    that is lost as shadowed (Rows, above): a negated typed context took it out.

### The 16 rows of Part A's headline table

| Product | Event | Part A reason | After |
|---|---|---|---|
| EMEA/H/C/000073 | amenorrhoea | no eligible own context | `combination`, very common (derived): shadowed |
| EMEA/H/C/002539, 002325 (×2), 002539 | lymphoedema, lymphoedema, amenorrhoea, amenorrhoea | no eligible own context | unchanged: comparator-only |
| EMEA/H/C/001075 (×2), 004857, 005306, 002324, 005483 (×2), 002325 | ALT, AST, basal cell carcinoma, squamous skin cancer, oedema, thrombocytopenia, lymphopenia, peripheral sensory neuropathy | no eligible own context | unchanged: no eligible own context |
| EMEA/H/C/000558 (×2) | mucositis, interstitial lung disease | not primary: alone | unchanged: not primary (alone) |
| EMEA/H/C/005734 | acute myeloid leukaemia | not primary: pooled | unchanged: not primary (pooled) |

One of the 16 gains a headline, from the shadowing rule. The Part B rules do not reach the other 15. Four of those now
read "comparator-only" where Part A read "no eligible own context"; it is the same reasons function on the relabelled
contexts.

### Kaftrio and Ibrance

- **Kaftrio "IVA/TEZ/ELX in combination with IVA":** 49 entries, product **0 of 49 before and after**. The rule
  cannot fire on this data:
  - `type_regimens` drops the product's own substances from the typed partners;
  - so the stored typing for this wording is `combination` with partners `[]`;
  - `studiedWithPartners` is `["ivacaftor"]`, an own substance;
  - `_main_regimen` needs partners, so T3's "IVA is ivacaftor" never sees a token.
  - The full DAG would give the same result: the typing record says `["ivacaftor"]`, and `type_regimens` strips it.
- **Ibrance "endocrine":**
  - contexts: 10, main regimen in 0 before and 10 now;
  - entries: 10 → 9, `product` 0 → 9.

## Step 2: the leak sample

There are 775 rows that gained a headline from the block split (727) or the stated table band (48). The 40 drawn with
seed 11 are in `leak_sample.md`, with their contexts and pages.

**The reader check is not done.** The implementer does not dispatch subagents. An Opus reader still has to check the
40 rows against the rendered pages (gate: at most 2 combination bands taken as the drug's own).

## Step 3: widening on the named products

```sh
uv run --frozen python -I ../experiments/side_effects/partB/rebuild_local.py SNAP OUT \
    --products EMEA/H/C/003820 EMEA/H/C/003853 EMEA/H/C/002494 EMEA/H/C/004953 EMEA/H/C/004075 EMEA/H/C/005269 \
    EMEA/H/C/000297                                                                                    # 71 s
uv run --frozen python -I ../experiments/side_effects/partB/checks.py widening SNAP RULES OUT
```

The 7 PDFs and their stored extractions (retries and half pages included) were read. Every record pass said "0 to
compute".

| Label | `event_not_in_quote` A → B | Recovered | Widened contexts | Rows (rules-only → widened) |
|---|---|---|---|---|
| Afstyla | 2 → 0 | 2 | 1 | 28 → 28 |
| Ibrance | 13 → 0 | 13 | 11 | 58 → 60 |
| Kaftrio | 66 → 30 | 36 | 29 | 47 → 47 |
| Kalydeco | 275 → 116 | 159 | 103 | 44 → 44 |
| Keytruda | 224 → 25 | 199 | 72 | 274 → 274 |
| Myocet | 0 → 0 | 0 | 0 | 69 → 69 |
| Rybelsus | 22 → 11 | 11 | 2 | 45 → 45 |
| **all** | **602 → 182** | **420** | **218** | **496 → 498** |

- **New rows (2), both Ibrance:** "Anaemia (laboratory)" and "Blood creatinine increased (laboratory)", both
  `product`, very common.
- **Holding is loose for short numeric quotes.** 35 widened quotes match a Part A drop. 22 hold the model's quote as
  one run of text; 13 hold it only word for word. Two of the 10 shown are wrong passages:
  - Keytruda "Immune-mediated pneumonitis": "10 (0.3%), respectively" widens to the cHL sentence "…ranged from 5.2% to
    10.8%…";
  - Keytruda "Immune-mediated colitis": "6 (0.1%) patients, respectively" widens to the CRC sentence "…6.5%…".
  - Ibrance blood creatinine widens to a table header run.
  - Task 12's 40-row widened sample should catch these. The word-set branch of `_holds` is the cause.
  - **Corrected in Fix round 1.** The two Keytruda cases above were not real. `checks.py` paired each widened context
    with an arbitrary Part A drop of the same event and page. The quotes "10 (0.3%), respectively" and "6 (0.1%)
    patients, respectively" had widened to the sentences that hold them. The real word-set failures are listed under
    Fix round 1.

## Also found

- **`max_compute: 0` will abort the DAG runs.** `_pending` counts first-attempt texts without an `ok` record. The store
  holds 42 first-attempt unit-runs that failed at `max_tokens` and were replaced by half-page records, among them
  Keytruda p21 runs 1 and 3. Each counts as pending, so a run over a product holding one raises `ComputeTooLarge` at
  `max_compute` 0, before any request.
- **Stale experiments callers (ledger ruling, Task 3 minors):**
  - `regimens/regimen_rules.py` imports `filled_canonical` and `event_key` from their modules now. It still calls the
    one-argument `summary_frame` of the pre-Part A code it was written for.
  - `partA/measure_full.py`: contexts without `isShadowed` (a rebuild before Part B) get `isShadowed` false, the
    labelled `eventKey` and a null `study`. It ran on both the Part A and the Part B rebuild.

## Fix round 1 (rulings C1-C5)

Commits `b8a3cbcf` (C1), `aaec9500` (C2), `d4f2dab7` (C3), `345ce545` (C4), `8e166bf6` (C5), plus the experiments
commit. Same snapshot and commands as above. `rebuild_local.py --products` checks `_pending` again before reading the
store, and it passes: the Keytruda p21 runs that stopped at `max_tokens` count as done through their stored halves. Every
record pass said "0 to compute". The rules-only rebuild took 49 s, its checks 23 s, and the widening rebuild 73 s.

**The rulings:**
- **C1:** an entry key carries its rate (the percent, else the band), so only equal rates merge.
- **C2:** on a label whose `studiedWithPartners` are all its own substances, a combination with no partners left
  after stripping own substances is the main regimen.
- **C3:** `_holds` only accepts the quote's words as one contiguous run.
- **C4:** `_pending` does not count a capped unit-run whose two halves are stored `ok`.
- **C5:** only a rated, side-effect typed table context shadows.

### Rows

| Attribution | Part A | First run | Fix round 1 |
|---|---|---|---|
| product | 110,585 | 109,382 | 109,484 |
| combination | 2,417 | 3,127 | 3,025 |
| other_product | 776 | 784 | 784 |
| class | 546 | 551 | 551 |
| component | 213 | 279 | 279 |
| **all** | **114,537** | **114,123** | **114,123** |

- **Fates:** 114,123 kept, 412 folded, 2 shadowed (Apexelsin and Naveruclif "Severe hypersensitivity").
- **Libtayo "immune-mediated pancreatitis" stays (C5).** Its contexts are no longer shadowed, and it folds into the
  pancreatitis row, which is `product`.
- **Moves:**
  - shadowed: product → combination 669 (was 755), → component 63, → other_product 3, combination → product 1;
  - canonical partners: combination → product 45 (was 29; the Kaftrio rows, C2);
  - entries-only 19; variant fold 1.

### Entries

- **10 reader labels:** 1,168 → 1,085 entries (first run 1,068). Changes against the first run: Kalydeco 93 → 101,
  Kyinsu 44 → 47, Ibrance 130 → 132, Rybelsus 51 → 53, Afstyla 30 → 31, Keytruda 501 → 502. Rates the first run had merged now stand apart.
- **Whole run:** 1.315 → 1.267 entries per row (first run 1.224).

**No-rate-lost check, over 150,595 Part A entries: LOST 0** (first run 32).

| Status | Entries |
|---|---|
| kept | 139,626 |
| scoped word-only entry dropped (T4) | 5,926 |
| scoped band from own percent (T4) | 4,048 |
| percent and band kept, in entries of their own (C1) | 386 |
| shadowed context, exempt (F9) | 385 |
| 0% has no band, entry dropped (T4) | 132 |
| severe/serious fold scoped a word-only rate, dropped (T7 + T4) | 62 |
| scope from a severe/serious fold (T7) | 16 |
| word-only rate joined a same-band entry with a percent (T6) | 12 |
| row not mapped | 2 |
| **LOST** | **0** |

- **The new status (386).** These Part A entries had a band from one context and a percent from another: EMEA/H/C/000115
  somnolence "very common, ≥1%" joined "very common" with "seen in ≥ 1%". Under C1 the band and
  the percent are two entries, and both are in Part B. `checks.py` now tests for both. The first run's 22 "band
  re-voted" entries are among these; no entry is re-voted now.
- **Reader labels:** kept 1,104, T4 56 + 3, F9 3, C1 2, LOST 0.

### Headlines

| Change | Rule | Rows (first run) |
|---|---|---|
| gained | block split | 742 (741) |
| gained | shadowed | 468 (468) |
| gained | variant fold | 81 (81) |
| gained | stated table band | 50 (50) |
| band changed | shadowed / stated / block split / fold | 69 / 36 / 20 / 16 (same) |
| lost | shadowed | 356 (358) |
| lost | block split / fold / 0% | 15 / 12 / 1 (same) |

1,341 gained, 384 lost, 141 band changed. Every lost headline has a rule. The 16 rows are as before: only Taxotere
amenorrhoea changes (shadowed).

### Kaftrio and Ibrance

- **Kaftrio "IVA/TEZ/ELX in combination with IVA":** 49 entries, `product` 0 → **49** (C2).
- **Ibrance "endocrine":** main regimen in 0 → 10 contexts; entries 10, `product` 0 → 10.

### Shadowing (C5)

- **9,990 shadowed contexts** (first run 10,512).
- 160 state a band no typed context of their page states.
- **0 are shadowed only by typed contexts that state no side effect** (first run 4: Erbitux epistaxis p10, Libtayo
  pancreatitis p15 ×3).

### Leak sample

776 rows gained a headline from the block split (728) or the stated table band (48). The seed-11 draw of 40 is in
`leak_sample.md`; 29 of its rows were in the first draw. The reader check is still not done.

### Widening (C3)

| Label | Drops A → B | Recovered (first run) | Widened contexts (first run) | Rows (rules-only → widened) |
|---|---|---|---|---|
| Afstyla | 2 → 2 | 0 (2) | 0 (1) | 28 → 28 |
| Ibrance | 13 → 0 | 13 (13) | 11 (11) | 58 → 60 |
| Kaftrio | 66 → 30 | 36 (36) | 29 (29) | 47 → 47 |
| Kalydeco | 275 → 138 | 137 (159) | 93 (103) | 44 → 44 |
| Keytruda | 224 → 25 | 199 (199) | 72 (72) | 274 → 274 |
| Myocet | 0 → 0 | 0 (0) | 0 (0) | 69 → 69 |
| Rybelsus | 22 → 11 | 11 (11) | 2 (2) | 45 → 45 |
| **all** | **602 → 206** | **396 (420)** | **207 (218)** | **565 → 567** |

- **New rows:** the same 2 Ibrance rows.
- **Pairing.** `checks.py` now pairs each widened context with a Part A drop whose quote it holds. All 34 widened
  quotes (distinct by event and quote) hold their drop's quote as one run of words, and as one run of characters.
- **What C3 removed.** The widenings of the first run were logged by wrapping `widen_quote`. 6 of the 151 distinct
  widenings fail the new `_holds`:
  - **Wrong passages, now rejected (3):**
    - Keytruda colitis "2.0% Grade 3 and 1.3% Grade 4" had widened to the "158 (2.1%)" sentence. The C3 test pins it.
    - Kalydeco "and 1.0%, 1.5%, and 5.5% in placebo-treated patients", ×2, had widened to the 770-102/103 sentence,
      which gives 1.0%, 1.9% and 8.7%.
  - **Right passages, now lost (3):**
    - Ibrance febrile neutropenia: the PDF text fuses words ("in1.7% ofpatients").
    - Afstyla FVIII inhibition "very common (PUPs)*": the table's text interleaves the columns.
    - Kalydeco "1.0%, 1.9% and 8.7% in placebo-treated patients": the sentence is cut at the page break.
- **Ibrance blood creatinine** still widens to a long run of table text. It holds the quote as one run.

The 10 widened quotes shown, drawn with seed 1 from those that hold their drop:

| Label, page | Event | Model quote | Widened to |
|---|---|---|---|
| Kalydeco p13 | Transaminase elevations | versus 11.5% of placebo-treated patients | the "12.8% … versus 11.5%" sentence |
| Keytruda p16 | immune-mediated adverse reactions | 25% all Grades and 6% for Grades 3-5 in the metastatic setting | the adjuvant/metastatic incidence sentence |
| Keytruda p22 | Hepatitis | including Grade 2, 3 or 4 cases in 12 (0.2%), 55 (0.7%) and 8 (0.1%) patients | the "80 (1.0%)" hepatitis sentence |
| Keytruda p22 | Immune-mediated pneumonitis | ranged from 5.2% to 10.8% for cHL patients … | the cHL sentence |
| Keytruda p22 | Pneumonitis | ranged from 5.2% to 10.8% … respectively | the cHL sentence |
| Keytruda p22 | Pneumonitis | 63 (1.7%), 17 (0.4%) and 10 (0.3%), respectively | the NSCLC "230 (6.1%)" sentence |
| Keytruda p186 | Nephritis | with 0.8% Grade 3 and 0.4% Grade 4 | the non-squamous NSCLC "1.4% (all Grades)" sentence |
| Keytruda p187 | Hypothyroidism | 46.2% (all Grades) with 0.8% Grade 3 or 4 | the axitinib or lenvatinib sentence |
| Kaftrio p13 | Transaminase elevations | 1.0%, 1.5% and 5.5% in placebo-treated patients | the study 445-102 sentence |
| Kaftrio p14 | Rash | While studies in patients above 12 years of age showed an incidence rate of 10.9% (study 445-102) | the 10.9% / 24.2% sentence |

## Fix round 2 (leak gate failed: both leaking headline rules dropped)

The reader found 3 leaks in 40 (`leak-reading.md`), and the gate allows 2.
- Cabometyx hypokalaemia and leucopenia: the block split put a continuation page of the combination's Table 3 into
  the drug-alone vote.
- Libtayo arthritis: two column groups.

**What was dropped, per the plan's Step 2 remedy.** Both T4 headline rules are removed, along with their code:
- **The block split:** `_block`. The combination block is Part A's again: the named table, else the whole page.
- **The stated table band:** `statedTable`, `_stated_table` and `tableRank`.

**What stays from T4:**
- scoped entries keep their own band;
- `0%` has no band;
- rows of other attributions (`_rated_attribution`, `otherRates`).

**C3 follow-up.** `_holds` also accepts the quote as one run of squashed text (whitespace and hyphens dropped).

`checks.py` sets `statedTable` to false when pts no longer gives it. Its leak section reports the pool only, and
draws nothing.

### Rows, entries, Kaftrio, shadowing

These are unchanged from fix round 1. The two rules only set headlines.
- **Rows:** 114,123; 412 folded, 2 shadowed. By attribution: product 109,484, combination 3,025, other_product 784,
  class 551, component 279.
- **Entries:** 10 readers 1,168 → 1,085; run 1.315 → 1.267 per row.
- **No-rate-lost: LOST 0.**
- **Kaftrio:** 49 of 49 product. **Ibrance endocrine:** 10 of 10 product.
- **Shadowing:** 9,990 shadowed; 0 shadowed only by non-side-effect typed contexts.

### Headlines (against Part A)

| Change | Rule | Rows (fix round 1) |
|---|---|---|
| gained | shadowed | 449 (468) |
| gained | variant fold | 136 (81) |
| gained | block split / stated table band | 0 (742 / 50) |
| band changed | shadowed | 67 (69) |
| band changed | variant fold | 47 (16) |
| band changed | block split / stated table band | 0 (20 / 36) |
| lost | shadowed | 389 (356) |
| lost | variant fold | 12 (12) |
| lost | block split | 0 (15) |
| lost | 0% has no band | 1 (1) |

- **Totals:** 585 gained, 402 lost, 114 band changed. Every lost headline has a rule.
- **Rows the dropped rules used to cover:**
  - Some are now credited to the next rule in the order: shadowed and variant fold.
  - Others are back at Part A's headline and drop out of the table.
- **Rybelsus p9 flatulence** is back to no headline. **Kalydeco dizziness** is back to derived `common` (Part A).
- **The 16 rows** are as before: only Taxotere amenorrhoea changes (shadowed).

### Leak sample

The pool of rows that gained a headline from the block split or the stated table band is **0**. No draw.

**Libtayo arthritis** keeps `common` (stated), which is Part A's headline. Both column groups are read without their
treatment and vote as the drug's own. Their bands tie on agreement, and the tie goes to the higher band. That leak
was already in Part A; the column-group header that would separate them is plan C's.

### Widening

Same as fix round 1:
- drops 602 → 206, **396 recovered**;
- 207 widened contexts and 2 new Ibrance rows;
- all 34 matched widened quotes hold their drop's quote.

The first-run widenings were logged and replayed through the new `_holds`. **5** of 151 are rejected now (6 in fix
round 1):
- the Ibrance fused-word case ("in1.7% ofpatients") is back;
- the 3 wrong passages stay rejected;
- the Afstyla interleaved table and the Kalydeco page-break sentence stay lost.

The recovered count does not move: Ibrance's drops were already all recovered.

## Task 10: dev image and sample run

- Settings: `side_effects_ema_sample` max_compute 0, max_judge 40; `side_effects_ema` max_compute 0, max_judge 550.
- Image: `pts@v27.3.0rc10.dev15.se-plan-b.d02d965` (opentargets tag workflow run 50107490662). The first tag,
  `…3309acd`, failed CI: `uv.lock` still carried dev14 (run 50107113401).
- Run: `side_effects_sample` with pts tasks only, run id `manual__2026-12-17T17:05:25.571514+00:00`, 26 min; every
  task succeeded and the VM was deleted.
- Snapshot: `efc671f659fa-pa6250b82` (`gs://side_effects_staging/ema/2026-12-10/side_effects_sample/`).
- Counts:
  - 100 products and 559 units, with 0 to compute and no extraction. 2 max_tokens units were replaced by their
    stored halves.
  - 99 indication reads: Defitelio has no 4.1 text. 1 hit max_tokens and passed on retry. 12 read as
    combination only.
  - 70 main-regimen reads (3 new) and 634 regimen types (36 new).
  - 685 widened contexts, giving 10 rows with `quoteWidened`.
  - 116 variant merges.
  - 8549 summary rows: 8095 product, 344 combination, 54 class, 44 other_product, 12 component.
  - 1187 judged, 40 of them new (the cap); 603 left unjudged by max_judge.
- Cost (batch report): $0.273. Sonnet: 40 requests, $0.269. Haiku: 139 requests, $0.004.
- Columns:
  - `products` has `pdfSha256` and `downloadedAt` (no nulls), plus `indicationCombinationOnly`, `indicationRegimen`,
    `indicationPartners` and `indicationReadError`.
  - The summary has `quoteWidened`.
  - The entries (`frequencyByPopulation`) have `study` (17 of 11305 set) and `outvoted` (8 true).

## Task 11: full rebuild, first attempt (aborted by max_compute 0)

- Run: `side_effects_staging` with pts tasks only (pis not run), run id
  `manual__2026-12-17T17:36:31.568579+00:00`, 17:36 to 17:50 UTC. Image `pts@v27.3.0rc10.dev15.se-plan-b.d02d965`.
  VM `up-pts-side-effects-ema-0952c` was deleted. The uploaded config shows max_compute 0 and max_judge 550.
- The run read 1543 products (1537 downloaded) into 7407 units, with 0 PDFs unreadable. It stopped before any request
  with `ComputeTooLarge: 1 unit extractions to compute, more than max_compute 0`.
- No snapshot was written. No batch was created in the window, so the cost is **$0** and the plan total stays at
  $0.273.
- **The pending unit:** Tecvayli (EMEA/H/C/005865), page 18, unit `e58a3ca0…3bda`, run 1.
  - The first attempt stopped at `max_tokens`. Half 1 is `ok`, and half 2 also stopped at `max_tokens`.
  - C4's `_pending` counts a capped unit-run as done only when both halves are `ok`, so this one stays pending.
  - The store holds 50 capped first attempts at revision `efc671f…`. This is the only one without both halves `ok`.
  - In Part A, run 1 was not replaced. Tecvayli's 241 page-18 contexts come from runs 2 and 3 (agreement 2/3), and
    its `products` row reads `failed` / `max_tokens`.

## Task 11: full rebuild (after the capped-half fix)

**The fix, `a5c37736`:** `_pending` counts a capped unit-run as done when both its halves are stored, each `ok` or
itself stopped at `max_tokens`. `_retry_capped`'s half count does the same. `run_records` never sends a `max_tokens`
record again (`final_errors`), so Tecvayli p18 run 1 keeps its error, as in Part A.

**Image:** `pts@v27.3.0rc10.dev16.se-plan-b.2557664`.
- The version and the relock are one commit, `25576644`. Tag workflow run 50122948996 succeeded.
- Both DAG configs are pinned in `4d9fb25c`.

**Run:**
- `side_effects_staging` with pts tasks only, run id `manual__2026-12-17T18:20:29.757805+00:00`, 18:20 to 19:37 UTC
  (76 min). Every task succeeded.
- VM `up-pts-side-effects-ema-f6222` ran on dev16…2557664 and was deleted. The config showed max_compute 0 and
  max_judge 550.

**Snapshot:** `efc671f659fa-pffc5462b`, published at `gs://side_effects_staging/ema/2026-12-10/side_effects/`.

**Counts** (run log `side effects staged`):

| What | Count |
|---|---|
| Products: extracted / failed | 1536 / 7 (5 download failed, 1 skipped URL, Tecvayli `max_tokens`) |
| Units | 7407, `to_compute` 0, no extraction; 41 capped unit-runs replaced by their halves |
| Indication reads | 1523, 1424 new (the sample's 99 stored). 3 end in `max_tokens` after retries, and 128 read as combination only |
| Main-regimen reads | 1025 (17 new) |
| Regimen types | 7789 distinct, 177 new |
| Widened contexts | 7225, giving 164 rows with `quoteWidened` |
| Variant merges | 2186 |
| Contexts / dropped / rejected | 309,506 / 15,869 / 240 |
| Judge | 550 new requests (the cap). 4646 selected rows judged, 14,500 left unjudged by max_judge; 4406 summary rows carry a verdict |

**Summary: 114,047 rows.**

| Attribution | Rows |
|---|---|
| product | 109,505 |
| combination | 2,924 |
| other_product | 784 |
| class | 553 |
| component | 281 |

**Columns:**
- `pdfSha256` and `downloadedAt` are null only on the 6 products not downloaded.
- Entries: 146,895, with `study` set on 463 and `outvoted` true on 1,105.

**Cost:** **$3.535**. Sonnet: 550 requests, $3.487. Haiku: 1,637 requests, $0.048.
- In the window, `msgbatch_01Gufu76A4JSNArCWGm7vonr` (15 Haiku, openFDA ids, $0.094) is not this run's and is left
  out.
- **Plan B total: $3.808** ($0.273 + $3.535), under $6.

**Local copy:** `/tmp/claude-1017/s/793619994082/scratchpad/partB-snap/`.

## Task 12: gates on run 1, fixes, and run 2 (logic v10)

- **Run 1 gates** (`pffc5462b`): rows passed, but entries, OnSIDES, gold and the judge failed.
- **Task 12a** fixed four defects:
  - severe and serious folds keep their bands;
  - a folded row's canonical term is its own;
  - folds stay within one attribution;
  - the 4.1 read changes nothing beside drug-alone data.
- **Shadowing by agreement:** a typed context shadows an unstated one only at equal or higher agreement.
- **A rerun on dev17 was refused at publish,** because it computed the same v9 tag. It made 550 judge requests
  ($3.499), which are stored.
- **logic_version became 10.** On dev18 `6841834` with `max_judge` 0, run 2 gave `efc671f659fa-p14e16e13` in 40 min,
  at $0.
- **Gate scores** are in this folder: `compare.txt` and the others, overwritten from run 1. Run 1's numbers are in the
  note.
- **Readings** are in this folder: `reading-batch-a.md`, `reading-batch-b.md` and `widened-reading.md`, with
  `widened_sample.md`.
- **Write-up:** `../2026-12-17-part-b-rebuild.md`, with D49–D58.
