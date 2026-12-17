# Part B, Task 9: the rules on the stored run (ledger)

2026-12-17, branch `se/plan-b` at `22ade24d` plus this task's scripts. No Claude calls.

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
