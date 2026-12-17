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
