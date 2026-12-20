# Part C sample: gate scores (Task 12, Step 1)

2026-12-18. Sample snapshot `3c6af1d4089c-pee3513f2` (123 products; Docetaxel Mylan 002317 left out by ruling),
against Part A (`efc671f659fa-p922902c3`, `rerun-snap`) and Part B v10 (`efc671f659fa-p14e16e13`, `partB2-snap`, F9),
both restricted to the sample's products (121 of the 123 are in A and B; Olanzapine Apotex and Sustiva are new).
No Claude calls: the judge figures are the stored verdicts, and Tecentriq recall is Task 11's measurement.

**Result: the gates fail.** Seven gates fail as written. The readers' gates are prepared but not run (Steps 2–3).

| Gate | Bar | A | B | C | Result |
|---|---|---|---|---|---|
| `tableNumber` on table contexts | ≥ 0.95 | n/a | n/a | 15,372 / 24,427 = **0.629** | **FAIL** |
| Caption or introducing sentence on numbered tables | ≥ 0.90 | n/a | n/a | 158 / 158 = 1.000 | PASS |
| Table contexts with an unstated treatment | < 0.83 | 0.732 | 0.729 | 0.0007 (no level states one); 0.084 typed `unstated` | PASS |
| Table contexts with `unspecified` source | < 0.53 | 0.542 | 0.538 | 0.199 | PASS |
| Reader labels: stated regimen carried with the right `treatmentFrom` | ≥ 0.95 | | | readers (Step 3) | pending |
| Footnote marks resolved | ≥ 0.90 | n/a | n/a | 3,961 / 6,503 = **0.609** | **FAIL** |
| 1,700-row set on sample products: headline recovered | ≥ 0.80 | 0 / 131 | 0 / 131 (13 combination band) | product headline 57 / 131 = **0.435**; any band (product or combination-scoped) 107 / 131 = 0.817 | **FAIL** as `checks.py` scores it (see note 3) |
| Tecentriq recall per page | ≥ 0.95 | v7: 129 missed on the same pages | | 0.778 micro; 5 of 22 pages below (Task 11) | **FAIL** |
| OnSIDES, every arm | P ≥ A − 0.005, R ≥ A | | | precision up on every arm; recall down on 11 of 12 | **FAIL** |
| Gold (8 authorised labels), every arm | P ≥ A − 0.005, R ≥ A | | | 10 of 12 arm-measures fail, as scored and with comparators dropped | **FAIL** |
| Judge weighted precision | ≥ 0.979 (A, 0.9795) | 0.967 on these products | 0.985 | **0.9787** | **FAIL** by 0.0008 (inside the noise) |
| Output cap | no failed product at `max_tokens` | | | 0 failed; 58 of 2,181 unit-runs capped (2.7%): 58 halved, 1 quartered | PASS |
| Rybelsus hypoglycaemia | conditions separate, `common` kept | | | 7 entries: with insulin (severe 1.1%, common), with a sulfonylurea (severe 0.1%, rare), with insulin or a sulfonylurea (very common), with other oral antidiabetics (common) | PASS |
| Leak sample | ≤ 2 of 40 | | B: 1 of 40 | reader L (Step 2) | pending |
| Kaftrio and Kalydeco attribution | ≥ 0.90 right | | | readers (Step 3) | pending |

## Notes on each failing gate

1. **`tableNumber` (0.629).** 37 of the 123 labels have no numbered table at all (5,728 table contexts: Neupro 895,
   Olanzapine Apotex 601, Trecondi 469, Invega 460, …). On the 86 labels with at least one numbered table, 3,327 of
   18,699 table contexts (17.8%) have none (Opdivo 273, Tecentriq 266, Humira 229). The bar counts unnumbered
   tables as misses. Neither figure meets 0.95.
2. **Footnote marks (0.609).** 2,542 of 6,503 marks are unresolved.
3. **1,700-row set.** On sample products 131 rows waited. Now 57 have a `product` headline, 50 have a band scoped to a
   combination (`attribution` combination), 20 have no band, and 4 are gone. `checks.py` counts only the product
   headlines (0.435). If a combination-scoped band counts as recovered (those rows' contexts sit in combination
   blocks, so `combination` is the outcome D46 waited for), the share is 0.817. Which reading the bar means is for
   the controller. 51 of the 131 rows changed attribution from `product` to `combination`.
4. **Tecentriq.** Task 11: pages 22, 23, 28, 88 and 89 miss 122 events (v7 missed 129 on the same footnote
   pages). There is no A or B figure on the same footing: `evaluate.py`'s recall section uses C's recall-judge
   output, so its A and B values are not their own recall and are left out.
5. **OnSIDES** (9 OnSIDES labels in the sample; `scores/compare.md`). Precision rises on every arm (+0.003 to
   +0.026). Recall:
   - full union string +0.006 (pass); every other arm falls: full arm −0.006 to −0.029, **default arm −0.17 to
     −0.20**;
   - the default-arm drop is three labels whose rows left `product` (`scores/onsides_per_label.md`):
     - **Trixeo Aerosphere** (fixed combination): 37 product rows in A, 1 in C. 135 contexts carry the section
       scope "the combination", typed `combination`. For a fixed combination, that is the product itself;
     - **Tecartus**: 86 → 31 product rows. The caption "Adverse drug reactions identified with Tecartus" is typed
       `combination` (154 contexts);
     - **Revlimid**: 199 → 130 product rows (the combination tables are now scoped; the readers will say how many
       are right);
   - with comparator-only rows dropped (D58), the same picture: the misses are not comparator rows.
6. **Gold** (`scores/compare.md`, row by row in `scores/gold-fp.md`).
   - **Category recall** 0.897 → 0.690, almost all on **Invega**: 113 category pairs lost. On Invega's page 11 (the
     continued ADR table) 0 of 217 contexts carry a band and 176 are marked `isComparator`, where A had 66 of 152
     banded and 1 comparator.
   - **Percent precision** 0.935 → 0.862: 20 new false positives. Invega 5 (prolactin-related 2.0% and 9.3%), Eliquis
     6, Palbociclib Viatris 8 (A had 0), Rivastigmine Actavis 1. Percent recall also falls (Rivastigmine Actavis 34 →
     24 true positives).
   - **Events precision** 0.773 → 0.736. Invega's 36 new false positives are extrapyramidal terms (akinesia,
     athetosis, blepharospasm, …).
   - **F27 (D58).** With `isComparator` contexts dropped from both runs, percent precision is A 0.953 and C 0.885.
     The miss is not D58's comparator exception. 15 of C's 20 new percent false positives remain without
     comparators: Invega 5, Palbociclib Viatris 8 (ILD and pneumonitis 0.0 / 0.1 / 1.4%, split from the gold's
     "ild/pneumonitis"; ALT and AST increased ≥ 2.0%), Eliquis 1 and Rivastigmine Actavis 1. Eliquis' other 5
     (bleeding 9.6–24.3%) are comparator contexts, the D58 kind.
   - The reactions-only events arms pass (recall +0.020 to +0.028, precision +0.011).
7. **Judge.** Weighted 0.9787 against A's 0.9795 (full run, fresh sample). Groups: sample 180 / 181 (0.994, Wilson
   0.969–0.999), prose-only 119 / 143 (0.832, 0.762–0.885), disagreement 713 / 755 (0.944, 0.926–0.959), widened 3 /
   4. On the same products, A's stored verdicts give 0.967 and B's 0.985. The miss is far inside the intervals.

## Withdrawn gold labels, on their own

Olanzapine Apotex (001178) and Sustiva (000249, gold `WC500058311`). Neither is in A or B, so there is no baseline.
Pooled recall / precision (`scores/scores_gold_withdrawn-C-*.json`):

| Arm | events | category | percent | percent, comparators dropped |
|---|---|---|---|---|
| full, union | 0.754 / 0.804 | 0.842 / 0.807 | 0.629 / 0.577 | 0.539 / 0.623 |
| full, reactions | 0.728 / 0.842 | 0.842 / 0.807 | 0.584 / 0.559 | 0.517 / 0.613 |
| default, union | 0.503 / 0.756 | 0.460 / 0.711 | 0.494 / 0.518 | 0.404 / 0.554 |
| default, reactions | 0.487 / 0.802 | 0.460 / 0.711 | 0.449 / 0.494 | 0.382 / 0.540 |

- Sustiva's percent precision is 26 / 58: 32 false positives.
- On the default arm, Sustiva keeps 22 of 98 gold events. Its table is "efavirenz … in combination with PIs and/or
  NRTIs", which C scopes as `combination`. Whether efavirenz-based regimens are Sustiva's own is a reader question.

## Other figures from `checks.py`

- **Rows:** C 10,103 (summary plus rejected), A 10,265, B 10,245.
  - Against A: product +444 / −679, combination +107 / −30, class +3 / −3, other_product +2 / −5, component −1.
- **Named checks:**
  - pass: Rybelsus' six p9 headlines, and Kalydeco dizziness (very common);
  - **fail:** Kalydeco Influenza† and Hypoglycaemia†, which are `product` common and are expected combination-scoped
    (F23);
  - the Rybelsus "Gastro-oesophageal reflux disease" cut cell is not joined, and its fragment remains.
- **Cut-cell joins:** 9 contexts on 6 products.
- **All-scope entries with a stated band and 0%:** C 1, A 6, B 0.
- **Comparator-only summary rows:** C 179, A 6, B 6. This is mostly Invega page 11 (note 6).
- **Provenance:** `treatmentFrom` and `sourceFrom` counts are in `checks.txt` and `gates.json`, overall and per product.

## Files

- `checks.txt` and `gates.json`: the `checks.py` output.
- `scores/`:
  - `compare.md`: the OnSIDES and gold tables, A / B / C and C − A;
  - `gold-fp.md`: the gold false positives, row by row;
  - `onsides_per_label.md`;
  - the scorer logs and JSON for A, B and C, as scored and without comparators;
  - `judge-eval-{A,B,C}.md`: the `evaluate.py` reports.
- Scratch scripts (not in the repository; `/tmp/claude-1017/s/159595920571/scratchpad/scripts/`):
  - `restrict.py` restricts A and B to the sample's products.
  - `drop_comparators.py` and `drop_comparator_rows.py` are Part B's D58 rescore.
  - `gold_sets.py` gives the per-pair true positives, false positives and false negatives. `gold_withdrawn.py` scores
    the withdrawn gold labels.
  - `leak_packet.py`, `ines_packet.py` and `scope_blocks.py` build the packets.
- Reader packets: `leak_sample.md` and `leak_contexts.md` (Step 2), `scope-packets/`, `ines-questions.md`, and
  `reader-instructions/`.
  - The packets that hold whole label text, the PDFs and the rendered pages are in the scratchpad:
    `/tmp/claude-1017/s/159595920571/scratchpad/readers/`.
