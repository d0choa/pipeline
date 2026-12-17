# Part C: sample stage (ledger)

Branch `se/plan-c`, plan `plans/2026-12-17-plan-c-table-structure-extraction.md`. Part B baseline: the v10 snapshot
`efc671f659fa-p14e16e13` at `/tmp/claude-1017/s/793619994082/scratchpad/partB2-snap/` (preflight F9).

## Task 1: intake selection on the stored reports

2026-12-17. `select_products` on the stored reports (`scratchpad/ema-in/{medicines,documents}.json`, fetched
2026-12-16), with no download, before and after the change.

| | Before | After |
|---|---|---|
| Rows | 1,543 | 1,958 |
| Authorised rows | 1,543 (1 `skipped_url`) | 1,573 (all `pending`) |
| Formerly authorised | 0 | 385 (Withdrawn 331, Lapsed 26, Expired 17, Revoked 10, Suspended 1) |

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
- **Formerly authorised: 385**, against the plan's "about 384". The extra one is probably Liprolog EMEA/H/C/000143
  (Withdrawn 2001, EPAR slug `liprolog-0`). The current Liprolog label (`liprolog-epar-product-information_en.pdf`)
  is filed under 000143, so 000143 takes it by number and 000393 takes the same PDF by slug. That one document is
  the only one two rows share. It is open for review: the withdrawn row carries a 2026 label.
