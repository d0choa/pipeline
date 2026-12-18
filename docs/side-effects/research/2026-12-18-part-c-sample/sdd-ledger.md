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
