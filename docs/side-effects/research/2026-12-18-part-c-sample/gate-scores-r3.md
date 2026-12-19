# Part C sample: gate scores after rule round R3 (Task 12g rescore)

2026-12-19. The sample snapshot is **`3c6af1d4089c-pb1de4111`**, logic_version 13, from a rerun of
`side_effects_sample` with the dev21 image (`pts@v27.3.0rc10.dev21.se-plan-c.912b921`). The rerun read the stored v8
extraction records, retyped every regimen text with the `regimen_type_v2` prompt, and rescored. `max_compute` 0,
`max_judge` 0.
- **A** is Part A (`efc671f659fa-p922902c3`), restricted to the sample's products.
- **12d** is the previous rescore (`3c6af1d4089c-pdbc233ab`, logic_version 12, old typing prompt).
- **f7** is Task 12f's local rebuild (`r/f7`: logic 13 rules, the old typing prompt, the Kaftrio and Symkevi lead-ins
  forced to `pooled`). It was scored here with the same scripts, because 12f scored only f6.

The method is 12d's: `score.sh` (gold, withdrawn gold, OnSIDES with and without comparator rows, `partC/checks.py`),
`summarize.py`, `gatecount.py`, `onsides_rev.py` and `tabnum.py`, against A and B on the sample's products.

**Cost: $0.026.** 1,628 Haiku typing requests, in one batch window 03:00–03:20 UTC, and nothing else. No extraction
request ("727 distinct texts, 0 to compute" on every pass) and no judge request. The estimate for judging is in note 6.

**Result: the gates that failed in 12d still fail, and the rule-level gates still pass.** Revlimid recall recovered
(153 → 183 events of 301, A 209), but OnSIDES default-arm recall stays below A (0.732 against 0.765).

## Gate table

| Gate | Bar | A | 12d | f7 | R3 run | Result |
|---|---|---|---|---|---|---|
| `tableNumber`, numbered tables only (approved reading) | ≥ 0.95 | n/a | 0.980 | | 21,403 / 21,817 = **0.981** | PASS |
| `tableNumber`, as written (every table context) | ≥ 0.95 | n/a | 0.756 | 0.775 | 21,403 / 27,571 = 0.776 | FAIL as written |
| Caption or introducing sentence on numbered tables | ≥ 0.90 | n/a | 1.000 | 1.000 | 158 / 158 = 1.000 | PASS |
| Table contexts with an unstated treatment | < 0.83 | 0.732 | 0.000 | 0.003 | 86 / 27,571 = 0.003 | PASS |
| Table contexts with `unspecified` source | < 0.53 | 0.542 | 0.190 | 0.189 | 5,202 / 27,571 = 0.189 | PASS |
| Footnote marks resolved | ≥ 0.90 | n/a | 0.936 | 0.938 | 6,270 / 6,685 = **0.938** | PASS |
| 1,700-row set, a combination-scoped band counts (approved reading) | ≥ 0.80 | 0 / 131 | (58 + 54) / 131 = 0.855 | (61 + 52) / 131 = 0.863 | (62 + 52) / 131 = **0.870** | PASS |
| 1,700-row set, product headline only | ≥ 0.80 | 0 / 131 | 58 / 131 = 0.443 | 61 / 131 = 0.466 | 62 / 131 = 0.473 | FAIL as written |
| OnSIDES, all 24 measures (R and P, 12 arms) | R ≥ A, P ≥ A − 0.005 | | 13 fail | 13 fail | **13 fail** (11 arms; note 3) | **FAIL** |
| OnSIDES without Revlimid | same | | 6 arms fail | 9 arms fail | **9 arms fail** (note 3) | FAIL |
| OnSIDES default union, string R / P | R ≥ A, P ≥ A − 0.005 | 0.765 / 0.879 | 0.703 / 0.886 | 0.732 / 0.886 | 0.732 / 0.885 | FAIL (R) |
| OnSIDES default union, string R / P without Revlimid | same | 0.808 / 0.851 | 0.819 / 0.872 | 0.806 / 0.869 | 0.806 / 0.869 | FAIL by 0.002 |
| Gold, all 18 arm-measures | same | | 8 fail | 8 fail | **8 fail** as scored; **5** with comparators dropped | **FAIL** |
| Gold full union events R / P | same | 0.858 / 0.773 | 0.884 / 0.735 | 0.879 / 0.730 | 0.879 / 0.730 | FAIL (P) |
| Gold full union category R / P | same | 0.897 / 0.718 | 0.910 / 0.727 | 0.910 / 0.727 | 0.910 / 0.727 | PASS |
| Gold full union percent R / P | same | 0.902 / 0.935 | 0.859 / 0.876 | 0.859 / 0.876 | 0.859 / 0.876 | FAIL |
| Gold full union percent R / P, comparators dropped | same | 0.718 / 0.953 | 0.725 / 0.902 | 0.725 / 0.902 | 0.733 / 0.890 | FAIL (P) |
| Withdrawn gold default union, events / category R / P | no baseline | | 0.728 / 0.827; 0.842 / 0.812 | 0.728 / 0.827; 0.827 / 0.816 | 0.728 / 0.813; 0.842 / 0.812 | n/a |
| Judge weighted precision | ≥ 0.979 | 0.967 | 0.972 (reused verdicts) | | **not measured** (note 6) | open |
| Output cap, Rybelsus hypoglycaemia, cut cell, named checks | | | 9 / 9 | 9 / 9 | **9 / 9**; cut cell (True, True) | PASS |
| Tecentriq recall per page | ≥ 0.95 | | not remeasured | | not remeasured (it needs requests) | pending |
| Leak draw (seed 13), scope packets | readers | | | | `readers-c3/` | pending |

## Notes

1. **`tableNumber`.** 21,403 numbered contexts (`tabnum.py`). The other 6,168 are 5,747 on labels that print no numbered
   table, 414 on pages that have numbered contexts, and 7 in unnumbered tables on labels with numbered ones. The classes
   come from the extracted numbers, so a wrong carry counts as numbered. 12d's caveat stands.
2. **1,700-row set.** 62 product headlines, 52 combination-scoped bands. The leak draw is now 40 of those 62 (seed 13).
   12d's draw held a judge-rejected row; this one does not.
3. **OnSIDES** (`/tmp/claude-1017/s/712339514637/scratchpad/onsrev3.md`).
   - **Default union, string:** R / P 0.732 / 0.885 against A's 0.765 / 0.879. R3's rules raised it from 12d's 0.703.
   - **Per label (found events, default union string):**

     | Label | OnSIDES events | A | 12d | R3 |
     |---|---|---|---|---|
     | Revlimid | 301 | 209 | 153 | 183 |
     | Akynzeo | 105 | 76 | 75 | 69 |
     | Filgrastim Hexal | 105 | 81 | 86 | 85 |

     Every other label is unchanged from 12d. Revlimid still misses 26 events against A. Akynzeo lost 6, because
     the component rule (Q6) moves "palonosetron" rows from `product` to `component`, which the default arm drops
     (product rows 80 → 72, component 11 → 19).
   - **Without Revlimid,** the default union string arm is 0.806 / 0.869 against A's 0.808 / 0.851: recall −0.002,
     where 12d had +0.011. The loss is Akynzeo (6) and filgrastim (1).
   - **Arms that fail:** 11 of 12 as scored (13 of 24 measures), and 9 of 12 without Revlimid. Precision fails only on
     default majority concept (−0.009) and default union_reactions concept (−0.013).
   - **R3 against f7:** the default arms are identical in recall. The v2 typing moves precision by −0.001 to −0.002
     and full-arm recall by −0.001 to −0.003.
4. **Gold** (`score/r3/gold-*`). Category passes on every arm. Events precision, percent recall and precision as scored
   fail as in 12d. With comparators dropped (D58) percent P is 0.890 against A's 0.953 (12d: 0.902).
   - 12d's deferred causes stand: Invega EPS member terms (events P), Palbociclib ILD and pneumonitis and Invega
     prolactin (percent P).
   - **Percent precision with comparators dropped fell 0.902 → 0.890** under v2 typing. This comes from the typing,
     not the rules: f7 (old typing, same rules) is 0.902. v2 types 1,195 contexts `comparator` against f7's 1,461, so
     fewer comparator percentages are dropped before scoring.
5. **Against 12f's f7 numbers.** The two columns match on every rule-level gate and on the OnSIDES and gold recall
   figures. The differences:

   | Measure | f7 | R3 | Why |
   |---|---|---|---|
   | `regimenType` `comparator` contexts | 1,461 | 1,195 | v2 prompt: a comparison with placebo or another drug is no comparator regimen |
   | `regimenType` `pooled` | 3,133 | 2,374 | same prompt: "combined Phase 3 studies" is `alone` |
   | Comparator-only summary rows | 57 | 3 | fewer `comparator` typings; the 62 of 12d were mostly Olanzapine Apotex and Duloxetine Zentiva |
   | `combination` rows | 870 | 914 | |
   | Summary rows | 10,512 | 10,510 | |
   | `component` rows | 140 | 137 | |
   | 1,700-row product headline | 61 | 62 | |
   | Gold percent P, comparators dropped | 0.902 | 0.890 | see note 4 |
   | Withdrawn gold default events P | 0.827 | 0.813 | |
   | `placebo_only` contexts | 47 | 47 | |

   The v2 typing is the expected difference. Its effect is real but small on the scored arms.
6. **Judge: not measured.** The step logged "judging 1,029 of 2,420 selected rows (1,391 left unjudged by max_judge 0)".
   - **Estimate.** Task 11's Sonnet judge cost $2.08 for 300 requests, $0.0069 each. The 1,391 unjudged rows would cost
     about $9.6. Judging only the 600 of the standing sample value would cost about $4.2. Typing was $0.026.
   - **So typing plus judge exceeds $3 at any `max_judge` above about 430.** `max_judge` stayed 0, as the brief says.
     To measure the gate, David would have to approve about $4.2 for 600 judged rows, or about $3 for 430.
7. **Tecentriq recall** was not remeasured: the recall judge sends Sonnet requests, and this task allows none.

## Counts named in 12f's table

All from the published snapshot `3c6af1d4089c-pb1de4111`, next to 12f's f6 rebuild (old typing) and f7.

| Measure | 12d | 12f (f7) | R3 run |
|---|---|---|---|
| Keytruda ⁎ member (manifestation) rows, product / combination | 1 / 126 | 127 / 0 | **126 / 0** |
| Tecentriq manifestation rows, combination / product | 116 / 130 | 24 / 221 | **24 / 221** |
| Sprycel combination rows | 8 | 0 | **0** |
| Kaftrio unmarked Table 4 rows that are `product` | 21 | 1 | **1** of 21 (Transaminase elevations, 10.9% from p13 prose); the other 20 are `component` with no headline |
| Symkevi unmarked Table 4 rows that are `product` | 22 | 0 | **0** of 22 |
| Kalydeco Influenza / Hypoglycaemia | product, "ivacaftor monotherapy" | combination, "with elexacaftor and tezacaftor" | **combination, common, "with elexacaftor and tezacaftor"** both |
| Akynzeo `component` rows (product rows) | 11 (80) | 19 (72) | **19 (72)** |
| Revlimid Bone pain | product | combination, very common | **combination, very common**, "with dexamethasone or melphalan or prednisone" |
| Revlimid Muscle cramp | product, very common, "with dexamethasone" | product (same) | **product, very common, "with dexamethasone"** (v2 did not change it, see concern 2) |
| Revlimid Rhabdomyolysis | combination, rare | product, rare | **product, rare** |
| Revlimid Herpes zoster | product, not known | product, common | **product, common** |
| Revlimid Cholestasis | product, no headline | product, not known | **product, not known** |
| abacavir/lamivudine (000581, Kivexa) rows | 64 `product` | 47 `component` | **47 `component`, 17 `product`** |
| Olanzapine Apotex footnote "not statistically significantly different from placebo" | `comparator`, 15 contexts | | **`alone` / `product`, footnote, 18 contexts** |
| Duloxetine Zentiva, the same wording | `comparator`, 4 contexts | | **`unstated` / `product`**, 4 contexts |
| Febuxostat Krka "combined Phase 3 studies" | `combination`, 8 contexts | | **`alone` / `product`** (row 172, footnote 4) and `pooled` (caption, 166); none `combination` |
| Tadalafil Lilly "already taking antihypertensives" | `combination` | | **`alone` / `product`, footnote, 3 contexts** |
| `placebo_only` contexts | 67 | 47 | **47** |

Revlimid Angioedema and Stevens-Johnson syndrome keep no headline (their only bands are Table 6's grade 3–4 column; 12f
concern 3).

## Withdrawn gold labels (no A or B baseline)

| Arm | events | category | percent | percent, comparators dropped |
|---|---|---|---|---|
| default, union | 0.728 / 0.813 | 0.842 / 0.812 | 0.483 / 0.597 | 0.483 / 0.597 |
| full, union | 0.759 / 0.815 | 0.842 / 0.807 | 0.629 / 0.577 | 0.539 / 0.623 |

## Files

- Scores and checks: `/tmp/claude-1017/s/712339514637/scratchpad/score/{r3,f7}/`, summary table `summ.txt`, OnSIDES
  with and without Revlimid `onsrev3.md`, counts `counts-r3.txt`, `tabnum-r3.txt`.
- Snapshot copy: `/tmp/claude-1017/s/793619994082/scratchpad/partC3-sample-snap/`.
- Reader tree: `/tmp/claude-1017/s/793619994082/scratchpad/readers-c3/` (see its `BUILD.md`).
