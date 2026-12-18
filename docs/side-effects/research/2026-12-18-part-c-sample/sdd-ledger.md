# Part C: sample stage (ledger)

Branch `se/plan-c`, plan `plans/2026-12-17-plan-c-table-structure-extraction.md`. Part B baseline: the v10 snapshot
`efc671f659fa-p14e16e13` at `/tmp/claude-1017/s/793619994082/scratchpad/partB2-snap/` (preflight F9).

## Task 1: intake selection on the stored reports

2026-12-17. `select_products` on the stored reports (`scratchpad/ema-in/{medicines,documents}.json`, fetched
2026-12-16), with no download, before and after the change.

| | Before | After |
|---|---|---|
| Rows | 1,543 | 1,957 |
| Authorised rows | 1,543 (1 `skipped_url`) | 1,573 (all `pending`) |
| Formerly authorised | 0 | 384 (Withdrawn 330, Lapsed 26, Expired 17, Revoked 10, Suspended 1) |

- **The 1,543 earlier matches are unchanged:** the same `documentUrl` for every product, and none dropped.
- **31 more authorised products:**
  - 26 join by the EPAR slug: Mylotarg, Fulphila, Fingolimod Mylan, Dyrupeg, Eurneffy, DuoPlavin, Neofordex,
    Vanflyta, Tuznue, Multaq, Zefylti, Cimzia, Livmarli, Zynyz, Sondelbay, Tibsovo, Heplisav B, Aripiprazole Mylan
    Pharma, Liprolog (000393), Aflunov, Roctavian, Voraxaze, Tigecycline Accord, VeraSeal, Dabigatran etexilate
    Teva, Eladynos.
  - 4 join once the document number is stripped of spaces: Hympavzi, Agamree, Elucirem, Vueway. Enurev Breezhaler's
    number also carries spaces, but it already joined through another document filed under its clean number. Its
    match is unchanged.
  - Clopidogrel ratiopharm (EMEA/H/C/004006, `…_en.pdf-0`) goes from `skipped_url` to `pending`.
- **Formerly authorised: 384**, as the plan expects, after the controller's ruling that a document belongs to one
  medicine. The first count was 385. The extra row was Liprolog EMEA/H/C/000143 (Withdrawn 2001, EPAR slug
  `liprolog-0`): the current Liprolog label (`liprolog-epar-product-information_en.pdf`) is filed under 000143, and
  000393 (slug `liprolog`) took the same PDF by slug. Under the ruling, the row whose slug the file name carries keeps
  the document, else the authorised row, so 000393 keeps it and 000143 is left out. No two rows share a document now.

## Task 11: images, intake and sample (stopped before the sample run)

**Images** (2026-12-18, opentargets tag workflow):
- `pis@v27.3.0rc7.dev2.se-plan-c.b05f5f1` (run 50289963801) and `pts@v27.3.0rc10.dev19.se-plan-c.b05f5f1` (run
  50289963592), both succeeded.
- The versions and relocks are `0e6ba324` and `b05f5f14`. Both configs are pinned, with `staging_version`
  `2026-12-18`, in `f5bb5d97`.

**Intake:**
- `side_effects_staging` ran with only `pis_side_effects_ema` (`partial_subset`, task list asserted), 12:04 to 13:15
  UTC (71 min). Every task succeeded, and VM `up-pis-side-effects-ema-22f2c` was deleted.
- Manifest `gs://side_effects_staging/ema/2026-12-18/input/ema/manifest.jsonl`: **1,958 rows, all downloaded.**
  - **1,474 copied and 484 fetched.** The plan expected about 1,540 and 420.
  - The 484 fetched: 415 new rows (31 authorised and 384 formerly authorised), plus 69 of the 1,543 earlier rows.
    Those 69 are the 6 earlier failures and about 63 labels EMA updated since 2026-12-10.
  - By status: 1,574 authorised, plus Withdrawn 330, Lapsed 26, Expired 17, Revoked 10 and Suspended 1.
- **All 31 products are downloaded,** as are all 384 formerly authorised ones and Clopidogrel ratiopharm (fetched).
- **The earlier failures are downloaded.** The 2026-12-10 failures were Volibris, Puregon, Qinlock, Zoledronic acid
  Teva and NovoEight, plus Clopidogrel ratiopharm (`skipped_url`). All six are now fetched.

**Sample manifest: stopped.**
- `sample_manifest.py` fails with `not in the manifest: EMEA/H/C/002317`.
- **Docetaxel Mylan 002317 (Lapsed, EPAR slug `docetaxel-mylan-0`) has no document in EMA's report.** Its only
  product-information PDF, `docetaxel-mylan-epar-product-information_en.pdf` (first published 2012-02-17, updated
  2015-03-12), is filed under EMEA/H/C/001193. That is an "Application withdrawn" row with slug `docetaxel-mylan`,
  which is never authorised and so left out (D45).
- Neither the number nor the slug joins 002317 to the PDF.
- Olanzapine Apotex and Sustiva are present.
- Without 002317, the sample is 123 products.

**Estimate** (not spent; the controller decides on 002317 first):
- 123 products, about 710 units (698 from the v10 snapshot, plus 2 withdrawn labels at the 5.8 mean). The store has
  no v8 record, so **2,129 unit-runs are pending**.
- Haiku at $0.0023 × 1.3–1.5, with 5–10% for retries and splits: **$6.7–8.1**.
- Judge (300): $1.9–2.3. Typing: ≤ $0.5. Section 4.1 reads: < $0.05.
- **Total $9.1–11.0, which is ≤ $12.** Adding 002317 adds about $0.06.
- `max_compute` would be 2,800: 2,129 × 1.25 = 2,662, plus split headroom.

**Ruling (T11): run with 123 products.** 002317 is left out of `LISTED`, and the intake rule for it goes to the
backlog (commit `6d5d1e34`, which also sets `side_effects_ema_sample` to `max_compute` 2800 and `max_judge` 300).
- `sample-c.jsonl` has 123 products (23 beyond `sample-100`). It is uploaded to
  `gs://side_effects_staging/ema/2026-12-18/input/ema/`.
- The config travels with the DAG upload, so the dev19 image needed no rebuild.

**Sample run:**
- `side_effects_sample` ran with only `pts_side_effects_ema_sample` (task list asserted), 13:20 to 14:48 UTC
  (88 min).
- All 4 tasks succeeded, and VM `up-pts-side-effects-ema-sample-0d8cf` was deleted.
- Image `pts@v27.3.0rc10.dev19.se-plan-c.b05f5f1`.

**Snapshot:** `3c6af1d4089c-pee3513f2` (`gs://side_effects_staging/ema/2026-12-18/side_effects_sample/`), copied to
`scratchpad/partC-sample-snap/` (`/tmp/claude-1017/s/012408006422/scratchpad/partC-sample-snap/`).

**Counts** (run log `side effects staged`):

| What | Count |
|---|---|
| Products | 123 extracted, 0 failed, 0 without section 4.8. **No product failed at the output cap.** |
| Units | 727. 2,181 unit-runs to compute (`max_compute` 2800) |
| Capped unit-runs | 58 (2.7%): 58 halved, 1 quartered, 0 retried |
| Contexts / dropped / rejected | 35,679 / 2,057 / 42 |
| Summary rows | 10,061: product 9,018, combination 901, class 65, other_product 43, component 34 |
| Reads | 122 indication, 119 main-regimen, 2,080 regimen types |
| Judged | 1,083 (300 new requests) |
| Widened | 771 contexts, giving 26 rows |
| Variant merges | 126 |
| Footnotes / scope statements | 992 / 1,408 |
| Marks | 6,503, of which 3,961 resolved |
| Cut cells joined | 9 |

`treatmentFrom`:

| Level | Contexts |
|---|---|
| heading | 12,412 |
| row | 7,691 |
| caption | 3,597 |
| section | 3,421 |
| column | 3,319 |
| indication | 1,891 |
| main_regimen | 247 |
| footnote | 175 |
| null | 2,926 |

`sourceFrom`:

| Level | Contexts |
|---|---|
| heading | 16,493 |
| caption | 7,048 |
| section | 3,330 |
| row | 2,366 |
| footnote | 319 |
| column | 41 |
| null | 6,082 |

**Cost** (`batch_cost.py`, window 13:20–14:50): **$9.80**, below the $10 stop.

| Calls | Requests | Cost |
|---|---|---|
| Haiku, first-pass extraction | 2,181 | $7.12 |
| Haiku, halves and quarters | 118 | $0.57 |
| Haiku, indication, regimen and typing | 1,364 | $0.03 |
| Sonnet judge | 300 | $2.08 |

- **Measured v8 rate: $0.00327 per first-pass unit-run**, or $0.00352 with splits. That is 1.42× (1.53×) v7's
  $0.0023.

**Tecentriq recall:**
- `recall_judge.py` checked all 22 units (store `gs://side_effects_staging/store`): 8 new Sonnet requests, 14 reused,
  **$0.06**.
- **Micro recall 0.778.** 17 of 22 pages are at 1.0 (page 94 has no events).
- Misses:

  | Page | Found | Missed |
  |---|---|---|
  | 22 | 76 | 44 |
  | 23 | 1 | 23 |
  | 28 | 0 | 1 |
  | 88 | 25 | 20 |
  | 89 | 0 | 34 |

- These are the same footnote pages as v7 (129 missed there; 122 now).
- All three runs of those units are `ok`, not capped: the extraction leaves those events out.
- Outputs are in `scratchpad/tecentriq/out/`.

**Plan C spend so far: $9.86 of $15.**

## Task 12a: gates and reader packets (readers not run)

2026-12-18. No Claude calls; nothing written to the bucket. The full table is in `gate-scores.md`.

- **Inputs:**
  - the sample snapshot `3c6af1d4089c-pee3513f2` (123 products);
  - Part A `rerun-snap` and Part B v10 `partB2-snap`, both restricted to the sample's products (121 in common);
  - Tecentriq recall from Task 11.
- **Scorers:**
  - `partC/checks.py`;
  - `fullrun/score_onsides.py`, on the 9 OnSIDES labels in the sample, with Part A's `label_text.json` cache;
  - `fullrun/score_gold.py`, on the 8 authorised gold labels;
  - each as scored, and with comparators dropped (F27/D58);
  - the withdrawn gold labels (Olanzapine Apotex and Sustiva), on their own;
  - `sample/evaluate.py`, on the stored judge verdicts.
- **Fail:**
  - `tableNumber` 0.629;
  - footnote marks 0.609;
  - the 1,700-row set: 0.435 with a product headline (0.817 if a combination-scoped band counts);
  - Tecentriq: 5 pages below 0.95;
  - OnSIDES recall on 11 of 12 arms, with the default arm down 0.17–0.20 (Trixeo, Tecartus, Revlimid);
  - gold on 10 of 12 arm-measures: Invega p11 lost its bands, and Palbociclib Viatris and Invega have new percent
    false positives. Dropping comparators does not explain it;
  - judge 0.9787 against 0.9795.
- **Pass:**
  - captions;
  - unstated-treatment and unspecified-source rates;
  - output cap: 0 failed, 2.7% capped;
  - Rybelsus hypoglycaemia.
- **Pending (readers):**
  - the leak draw;
  - the 10 labels and their scope packets: the 95% scope gate, and Kaftrio and Kalydeco attribution;
  - the six example labels;
  - Ines's questions.

  The packets are in this folder (`leak_*`, `scope-packets/`, `ines-questions.md` and `reader-instructions/`). Those
  with whole label text, and the PDFs, are in `/tmp/claude-1017/s/159595920571/scratchpad/readers/`.

## Task 12d: rescore run (logic_version 12)

- **Image:** `pts@v27.3.0rc10.dev20.se-plan-c.97b808b`. Guards: `max_compute` 0 (it counts extractions only) and
  `max_judge` 0.
- **Run:** `side_effects_sample`, `pts_side_effects_ema_sample` only, 18:10–18:35 UTC. All 4 tasks succeeded and no VM
  is left.
- **Snapshot:** `3c6af1d4089c-pdbc233ab`.
- **Requests:** 0 extraction and 0 judge. The run sent 213 typings and 1 regimen read (Tecentriq), **$0.0034**.
- **Gates** (`gate-scores-rescore.md`):
  - **Pass on the approved readings:** `tableNumber` on numbered tables 0.980, footnote marks 0.936, the 1,700-row
    set 0.855 with combination-scoped bands, named checks 9/9.
  - **Fail:** OnSIDES on 13 of 24 measures. Without Revlimid it is 6 of 24, all recall, −0.004 to −0.032.
  - **Fail:** gold on 8 of 18 as scored and 5 of 18 with comparators dropped, on events and percent precision.
  - **Not comparable:** the judge, which reused stored verdicts only.
  - **Not remeasured:** Tecentriq.
- **Readers:** the leak draw and scope packets are regenerated with the suffix `-rescore`.
