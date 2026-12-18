# Part C sample: gate scores after the rule fixes (Task 12d rescore)

2026-12-18. The sample snapshot is **`3c6af1d4089c-pdbc233ab`**, logic_version 12, from a rerun of
`side_effects_sample` with the dev20 image (`pts@v27.3.0rc10.dev20.se-plan-c.97b808b`). The rerun read the stored v8
extraction records, with `max_compute` 0 and `max_judge` 0.
- **A** is Part A (`efc671f659fa-p922902c3`), restricted to the sample's products.
- **C** is the Task 11 snapshot (`3c6af1d4089c-pee3513f2`, logic_version 11).
- **After** is Task 12c's local rescore at `f90a329b` (`score/after4`).

The method is Task 12a's (`gate-scores.md`): the same scorers, A and B restrictions, comparator drops and
`partC/checks.py`, run through Task 12c's `score.sh`.

**Cost of the run: $0.0034.** It sent 214 Haiku requests: 213 regimen typings and 1 section 4.1 regimen read. No
extraction and no judge request was sent.

**Result: the gates still fail.** The rule-level gates pass on the bar readings David approved: `tableNumber` on
numbered tables, footnote marks, the 1,700-row set with a combination-scoped band, and the named checks. OnSIDES
default-arm recall and gold events and percent precision still fail. OnSIDES' default-arm gap is Revlimid.

## Gate table

| Gate | Bar | A | C | Rescore | Result |
|---|---|---|---|---|---|
| `tableNumber`, numbered tables only (approved reading) | ≥ 0.95 | n/a | 15,372 / 18,060 = 0.851 | 18,995 / 19,373 = **0.980** | PASS (note 1) |
| `tableNumber`, as written (every table context) | ≥ 0.95 | n/a | 0.629 | 18,995 / 25,127 = 0.756 | FAIL as written |
| Caption or introducing sentence on numbered tables | ≥ 0.90 | n/a | 1.000 | 158 / 158 = 1.000 | PASS |
| Table contexts with an unstated treatment | < 0.83 | 0.732 | 0.0007; 0.084 typed `unstated` | 0 / 25,127; 0.166 typed `unstated` (I2) | PASS |
| Table contexts with `unspecified` source | < 0.53 | 0.542 | 0.199 | 0.190 | PASS |
| Footnote marks resolved | ≥ 0.90 | n/a | 0.609 | 6,093 / 6,508 = **0.936** | PASS |
| 1,700-row set, a combination-scoped band counts (approved reading) | ≥ 0.80 | 0 / 131 | 107 / 131 = 0.817 | (58 + 54) / 131 = **0.855** | PASS |
| 1,700-row set, product headline only | ≥ 0.80 | 0 / 131 | 57 / 131 = 0.435 | 58 / 131 = 0.443 (57 accepted, note 3) | FAIL as written |
| OnSIDES, every arm (24 measures) | P ≥ A − 0.005, R ≥ A | | 11 of 12 recall arms down | **13 of 24 fail** (note 4) | **FAIL** |
| OnSIDES without Revlimid | same | | | 6 of 24 fail (−0.004 to −0.032, all recall) | FAIL, narrowly |
| Gold (8 authorised labels), 3 arms × 3 measures × R/P | P ≥ A − 0.005, R ≥ A | | | **8 of 18 fail** as scored; **5 of 18** with comparators dropped (D58) | **FAIL** (note 5) |
| Judge weighted precision | ≥ 0.979 | 0.967 on these products | 0.9787 | 0.972 on the reused stored verdicts only | not comparable (note 6) |
| Output cap | no failed product | | 0 failed, 58 capped | 0 failed, 58 capped (stored parts) | PASS |
| Rybelsus hypoglycaemia | conditions separate, `common` kept | | 7 entries | same 7 entries | PASS |
| Named checks (Rybelsus p9, Kalydeco daggers) | all | | 7 / 9 | **9 / 9** | PASS |
| Rybelsus cut cell (joined, fragment gone) | both | | (False, False) | (True, True) | PASS |
| Tecentriq recall per page | ≥ 0.95 | | 0.778 (5 pages below) | not remeasured (note 7) | pending |
| Leak sample | ≤ 2 of 40 | | | new draw, `leak_sample-rescore.md` | readers |
| Reader labels, Kaftrio and Kalydeco attribution | ≥ 0.95 / ≥ 0.90 | | | `scope-packets-rescore/` | readers |

## Notes

1. **`tableNumber`.** The diagnosis's classes (`diag/tabnum.py`; here `scores-rescore/tabnum.txt`) reproduce C's
   0.851 on 18,060 contexts.
   - **Rescore:** 18,995 numbered contexts. Of the unnumbered ones, 5,747 are on labels that print no numbered table,
     378 are on pages with numbered contexts, and 7 are in unnumbered tables on labels with numbered ones.
   - **Caveat.** The classes come from the extracted numbers, so a wrong carry counts as numbered. Unnumbered tables
     on labels with numbered ones fell from 639 to 7, which means the carry gave most of them a number: 000481 has 161
     such contexts, 006302 145 and 004143 114. Only reading those pages can tell whether each carry is right.
2. **Footnote marks** are the same as After (6,093 / 6,508).
3. **1,700-row set:** 58 product headlines, 54 combination-scoped bands, 15 without a band and 4 rows gone.
   - The 58th headline is Dazublys "antibodies against trastuzumab" (very common), which the judge rejected in C and
     in this run.
   - `checks.py` reads the summary plus the rejected rows, so the count includes it. 57 headlines are accepted rows.
   - The leak draw can include it too (it does: row 1 of `leak_sample-rescore.md`).
4. **OnSIDES** (`scores-rescore/onsides-revlimid.md`, `onsides_per_label.md`).
   - **Default union arm:** string R / P 0.703 / 0.886 against A's 0.765 / 0.879.
   - **Revlimid:** 153 of 301 OnSIDES events found against A's 209. The default arm counts only its product rows,
     and the maintenance and combination tables are now scoped. That is the D46 question already going to the
     readers.
   - **Without Revlimid,** the default union string arm is 0.819 / 0.872 against A's 0.808 / 0.851, a pass.
   - **The 6 failures left** are recall:
     - default and full union concept, −0.004 each;
     - the reactions-only arms, −0.010 to −0.032.
   - **Per label (default union, string),** every label is at or above A except Akynzeo (75 against 76) and Revlimid.
   - Precision fails only on two arms: default majority concept and default union_reactions concept, −0.008 each.
   - **With comparator-only rows dropped:** 13 of 24 fail, and 8 of 24 without Revlimid.
5. **Gold** (`scores-rescore/scores_gold-*.json`). Category passes on every arm: full union 0.910 / 0.727 against A's
   0.897 / 0.718. The failures:
   - **Events precision** fails on the full and default union arms (0.735 and 0.727 against 0.773 and 0.767). This is
     the extrapyramidal and EPS member terms seen in Task 12a (Invega).
   - **Percent recall, as scored,** is 0.859 against 0.902. With comparators dropped it is 0.725 against 0.718, a
     pass.
   - **Percent precision** is 0.876 against 0.935 as scored, and 0.902 against 0.953 with comparators dropped.
     Palbociclib ILD and pneumonitis and Invega prolactin remain: extraction-level, P9 and v9, deferred.
6. **Judge.** `max_judge` 0 sends no request.
   - Of the 2,437 rows selected, the 1,058 whose judge texts match a stored verdict are judged, and 1,379 are left
     unjudged.
   - The groups:
     - sample: 166, precision 0.982;
     - prose-only: 119, 0.874;
     - disagreement: 769, 0.952;
     - widened: 4.
   - Weighted precision is 0.972 (`judge-eval.md`). These are the rows whose evidence did not change, not a fresh
     draw, so the figure does not test the gate.
   - 37 rows are rejected (C: 42).
7. **Tecentriq.** The recall judge was not rerun: it costs requests, and this task allows none. Against Task 11's
   122 missed (page, event) pairs:
   - 34 now have a context on that page (C: 0);
   - 76 of the 82 distinct missed events are summary rows (C: 53);
   - the summary has 346 rows (C: 186).

   The method here is an exact lower-case term match. Task 12c's looser match gave 78 of 82 and 54.

## Withdrawn gold labels (no A or B baseline)

| Arm | events | category | percent | percent, comparators dropped |
|---|---|---|---|---|
| default, union | 0.728 / 0.827 (C 0.503 / 0.756) | 0.842 / 0.812 (C 0.460 / 0.711) | 0.573 / 0.554 | 0.483 / 0.597 |
| full, union | 0.759 / 0.815 | 0.842 / 0.807 | 0.629 / 0.577 | 0.539 / 0.623 |

With comparators dropped, category is 0.827 / 0.816 on the default arm (After: 0.842 / 0.812). See the next section.

## Against Task 12c's local "After"

The rescore equals After on every gold, marks, `tableNumber` and named-check figure. It differs in four places, for
three reasons.

1. **Judge rejections.** After removed C's 42 rejected rows by key. The step reapplies a stored verdict only where the
   row's judge text is unchanged, and with `max_judge` 0 it judges nothing new.
   - **9 rows rejected in C are kept:**
     - Akynzeo (003728): agitation, myoclonic movements, sweating;
     - 004186: right ventricular failure, syncope;
     - 000581: blood glucose increased;
     - 001106: ectopic pregnancy;
     - 004751: acute lymphoblastic leukaemia;
     - 005178: ventricular fibrillation.
   - **9 others are newly rejected,** their stored verdicts matching under a new key or attribution: 000514 ×2,
     003820, 004143 cystitis, 004186 urinary tract infection, 004320 ×2, 004751 and 005256.
   - **Effect:** the 3 Akynzeo rows are OnSIDES events. That is the whole OnSIDES difference: +0.003 to +0.004
     recall on every union arm (default union string 0.699 → 0.703).
2. **The 213 typing texts.** After left them untyped; the cloud run typed them. This changes 123 contexts on 11
   products.
   - **Amversio 24 and Elonva 51:** `main_regimen` combination, as I2 intended.
   - **Olanzapine Apotex:** the footnote "the incidence of Parkinsonism and dystonia … numerically higher, but not
     statistically significantly different from placebo" is typed `comparator`, which makes 15 contexts comparators.
     This is the withdrawn no-comparator category drop (64 → 62 true positives).
   - **Duloxetine Zentiva:** "Not statistically significantly different from placebo" is typed `comparator` (4
     contexts). Comparator-only rows go from 59 to 62.
   - **Febuxostat Krka:** "in the combined Phase 3 studies" is typed `combination` (8 contexts).
   - **Tadalafil Lilly hypotension:** "more commonly reported when tadalafil is given to patients already taking
     antihypertensive medicinal products" is typed `combination`. The row moves product → combination.
   - **Dazublys ejection fraction decreased** moves product → combination.
   - **Gilenya, Olanzapine Glenmark, Invega and Pioglitazone Accord:** exposure and placebo-controlled footnotes are
     typed `pooled`.
   - **The comparator and combination typings above look wrong.** A footnote that compares the drug with placebo, or
     pools studies, does not make the rate a comparator's or a combination's. They are listed for the readers.
3. **The 1,700-row headline, 57 → 58,** is the judge-rejected Dazublys row in note 3. The local snapshot lost it
   when assembling the rejected table.

One more request was sent: **Tecentriq's 4.1 regimen read was recomputed.** Footnote-member contexts put table
contexts on other pages, so the read took a different page set. Its answer is the same (drug-alone data, no main
regimen), and it now also lists the regimen columns "Atezolizumab monotherapy" and "Atezolizumab in combination
therapy".

## Run figures (Cloud Logging, `side effects staged`)

- **Run:** 123 products extracted, 0 failed, 0 without section 4.8, 727 units.
  - Extraction: 0 to compute on every pass, 58 halved, 1 quartered, 0 retried.
- **Contexts:** 36,379; dropped 2,045; summary 10,511; rejected 37; judged 1,058.
- **Summary rows by attribution:** product 9,260, combination 1,110, class 64, other_product 43, component 34.
- **Reads:** regimen reads 119 (1 computed), indication reads 122 (0 computed), regimen types 2,298 (213 computed).
- **Structure:** footnotes 992, scope statements 1,408, marks 6,508 (6,093 resolved), cut cells joined 6. Widened
  771, giving 26 rows. Variant merges 144.
- **`treatmentFrom`:** indication 6,429, row 7,706, heading 4,948, caption 4,425, column 3,699, section 1,289,
  main_regimen 1,185, footnote 345, null 6,353.
- **`sourceFrom`:** heading 16,195, caption 7,875, section 3,315, row 2,258, footnote 682, column 41, null 6,013.

## Files

- `checks-rescore.txt`, `gates-rescore.json`: the `checks.py` output on the rescore.
- `scores-rescore/`:
  - `compare.md`: A / C / After / Rescore, every arm;
  - `onsides-revlimid.md` and `onsides-revlimid-norows.md`: OnSIDES with and without Revlimid;
  - `onsides_per_label.md`;
  - `tabnum.txt`: the `tableNumber` classes, C and rescore;
  - `judge-eval.md`: the `evaluate.py` report;
  - the scorer logs and JSON.
- **Reader packets:**
  - `leak_sample-rescore.md`: the draw, seed 11. It shares 29 of 40 rows with Task 12a's draw.
  - `leak_contexts-rescore.md`: the contexts behind each drawn row.
  - `scope-packets-rescore/`: 10 labels.
  - The rendered pages and parquet files are in `/tmp/claude-1017/s/750408635673/scratchpad/readers-rescore/`.
- The rescore snapshot's local copy is `/tmp/claude-1017/s/793619994082/scratchpad/partC2-sample-snap/`.
- **Scratch scripts** (`/tmp/claude-1017/s/750408635673/scratchpad/`):
  - `tabnum.py`, the diagnosis classifier on any snapshot;
  - `onsides_rev.py`;
  - `gatecount.py`;
  - `batch_cost.py`, with the window 18:10–18:36.
