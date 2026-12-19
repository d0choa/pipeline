# Part C sample: gate scores after rule round R4 (Task 12i rescore)

2026-12-19. The sample snapshot is **`3c6af1d4089c-p45779531`**, logic_version 14, from a rerun of `side_effects_sample`
with the dev22 image (`pts@v27.3.0rc10.dev22.se-plan-c.1dfc222`). The rerun read the stored v8 extraction records and
the stored typings, typed the 3 new regimen texts, and rescored. `max_compute` 0, `max_judge` 0.
- **A** is Part A (`efc671f659fa-p922902c3`) and **B** Part B, both restricted to the sample's products.
- **R3** is the 12g run (`3c6af1d4089c-pb1de4111`, logic 13).
- **r4j** is Task 12h's local rebuild with fix round 1 (stored typings only, 3 texts untyped).

The method is 12g's: `score.sh` (gold, withdrawn gold, OnSIDES with and without comparator rows, `partC/checks.py`),
`onsides_rev.py` and `tabnum.py`, against A and B.

**Cost: $0.00012.** 3 Haiku typing requests. No extraction request (`to_compute` 0) and no judge request.

**Result: the run reproduces r4j on every scored gate.** The only differences are the 3 newly typed texts. The gates
that failed in 12g still fail. OnSIDES default-arm recall fell again (0.732 → 0.692) because Revlimid's combination
tables are attributed as printed; without Revlimid it meets A.

## Gate table

| Gate | Bar | A | R3 | r4j | R4 run | Result |
|---|---|---|---|---|---|---|
| `tableNumber`, numbered tables only | ≥ 0.95 | n/a | 0.981 | | 21,501 / 21,914 = **0.981** | PASS |
| `tableNumber`, as written | ≥ 0.95 | n/a | 0.776 | 0.777 | 21,501 / 27,662 = 0.777 | FAIL as written |
| Caption or introducing sentence on numbered tables | ≥ 0.90 | n/a | 1.000 | 1.000 | 158 / 158 = 1.000 | PASS |
| Table contexts with an unstated treatment | < 0.83 | 0.732 | 0.003 | 0.003 | 86 / 27,662 = 0.003 | PASS |
| Table contexts with `unspecified` source | < 0.53 | 0.542 | 0.189 | 0.188 | 5,201 / 27,662 = 0.188 | PASS |
| Footnote marks resolved | ≥ 0.90 | n/a | 0.938 | 0.938 | 6,277 / 6,691 = **0.938** | PASS |
| 1,700-row set, a combination-scoped band counts | ≥ 0.80 | 0 / 131 | (62 + 52) / 131 = 0.870 | (58 + 54) / 130 = 0.862 | (59 + 54) / 130 = **0.869** | PASS |
| 1,700-row set, product headline only | ≥ 0.80 | 0 / 131 | 62 / 131 = 0.473 | 58 / 130 = 0.446 | 59 / 130 = 0.454 | FAIL as written |
| OnSIDES, all 24 measures | R ≥ A, P ≥ A − 0.005 | | 13 fail | 13 fail | **13 fail** | **FAIL** |
| OnSIDES default union, string R / P | same | 0.765 / 0.879 (B 0.755 / 0.877) | 0.732 / 0.885 | 0.692 / 0.883 | 0.692 / 0.883 | FAIL (R) |
| OnSIDES default union, string R / P, without Revlimid | same | 0.808 / 0.851 | 0.806 / 0.869 | 0.808 / 0.869 | **0.808 / 0.869** | PASS |
| Gold, all 18 arm-measures | same | | 8 fail; 5 comparators dropped | 8; 5 | **8 fail** as scored; **5** with comparators dropped | **FAIL** |
| Gold full union events R / P | same | 0.858 / 0.773 | 0.879 / 0.730 | 0.879 / 0.731 | 0.879 / 0.731 | FAIL (P) |
| Gold full union category R / P | same | 0.897 / 0.718 | 0.910 / 0.727 | same | 0.910 / 0.727 | PASS |
| Gold full union percent R / P | same | 0.902 / 0.935 | 0.859 / 0.876 | same | 0.859 / 0.876 | FAIL |
| Gold full union percent R / P, comparators dropped | same | 0.718 / 0.953 | 0.733 / 0.890 | 0.733 / 0.890 | 0.733 / 0.890 | FAIL (P) |
| Judge weighted precision | ≥ 0.979 | 0.967 | not measured | | **not measured** | open (David's decision, about $4.2 for 600 rows) |
| Tecentriq recall per page | ≥ 0.95 | | not remeasured | | not remeasured (needs requests) | pending |

## Run against r4j

Gold and OnSIDES logs are identical to r4j's, line for line, except the summary-row count (10,497 → 10,501). The checks
differ in four places, all from the 3 texts that now carry a typing (corifollitropin alfa "with a GnRH antagonist and
human chorionic gonadotropin", voclosporin and the third text 12h lists in its concern 4):
- `treatmentFrom` `main_regimen` 165 → 168 and `null` 1,417 → 1,414;
- 1,700-row product headlines 58 → 59 and rows gone 5 → 4;
- summary plus rejected 10,517 → 10,532 rows, against A: product gained 593 → 580 and lost 367 → 339 (rows with a
  main regimen now key to A's rows).
- Keytruda ⁎ product rows 127 → 126 and Kivexa product 9 → 8 (12h counted before judge-rejected rows leave the summary;
  the run's summary excludes the 31 rejected).

## OnSIDES with and without Revlimid (`onsrev4i.md`)

| Arm | Measure | A (all) | R3 (all) | R4 (all) | A (no Revlimid) | R3 (no Revlimid) | R4 (no Revlimid) |
|---|---|---|---|---|---|---|---|
| default union | string R / P | 0.765 / 0.879 | 0.732 / 0.885 | 0.692 / 0.883 | 0.808 / 0.851 | 0.806 / 0.869 | 0.808 / 0.869 |
| default union | concept R / P | 0.796 / 0.908 | 0.752 / 0.905 | 0.709 / 0.905 | 0.847 / 0.891 | 0.829 / 0.897 | 0.831 / 0.897 |
| default majority | string R / P | 0.760 / 0.895 | 0.707 / 0.897 | 0.667 / 0.895 | 0.800 / 0.872 | 0.802 / 0.879 | 0.804 / 0.880 |
| full union | string R / P | 0.839 / 0.882 | 0.845 / 0.893 | 0.845 / 0.896 | 0.827 / 0.850 | 0.841 / 0.870 | 0.843 / 0.870 |
| full union | concept R / P | 0.871 / 0.909 | 0.865 / 0.913 | 0.866 / 0.916 | 0.867 / 0.889 | 0.865 / 0.897 | 0.867 / 0.897 |

Revlimid's default-arm events found: 150 of 301 (A 209, R3 183); the full arm 255 (A 258). The loss is Revlimid's
combination-table rates, now `combination` as printed (S1/S2/S4d), which the default arm drops. Without Revlimid the string arms meet A in recall (default union 0.808 = 0.808, default majority 0.804 against 0.800), and the
concept arms still miss it (default union 0.831 against 0.847, default majority 0.827 against 0.839), which is the Akynzeo
component loss of R3. The full table is in the scratchpad (`/tmp/claude-1017/s/711353688391/scratchpad/onsrev4i.md`).

## Requested counts (R4 run; 12h "Requested counts" columns)

| Count | R3 | R4 (12h fix 1) | R4 run |
|---|---|---|---|
| Revlimid product rows with only partner-table rates | 21 | 13 | **13** |
| Revlimid product headlines from a combination band | 9 | 0 | **0** |
| Revlimid Dysgeusia | very common | common | **product, common** |
| Revlimid Arrhythmia | product uncommon | combination uncommon | **combination, uncommon** "with bortezomib or dexamethasone or melphalan or prednisone" |
| Revlimid Influenza-like illness | 2 rows | 1 row | **1 row, product, very common** |
| Sprycel Decreased appetite | very common "with chemotherapy" | common | **product, common** |
| Opdivo product headlines whose only band is combination | 11 | 0 | **0** |
| Kivexa component / product | 47 / 17 | 56 / 9 | **56 / 8** |
| Kyinsu / Kalydeco `unstated` contexts | 58 / 66 | 0 / 30 | **0 / 30** |
| Rybelsus section-scope contexts / naming another trial | 17 / 6 | 3 / 0 | **3 / 0** |
| Ibrance repeated cells / extra entries; entries | 73 / 77; 216 | 0 / 0; 149 | **0 / 0; 149** |
| Keytruda ⁎ member rows product / combination | 126 / 0 | 127 / 0 | **126 / 0** |
| Tecentriq member rows combination / product | 24 / 221 | 24 / 221 | **24 / 221** |
| Sprycel combination rows | 0 | 0 | **0** |
| Akynzeo component / product | 19 / 72 | 19 / 72 | **19 / 72** |

Rows by attribution: product 9,575, combination 627, component 192, class 64, other_product 43 (R3: 9,352, 914, 137,
64, 43). Contexts by regimenType: alone 22,972, combination 11,293, pooled 2,357, comparator 1,186, unstated 1,414,
sequence 155.

### Rows by attribution on the five product-name labels

| Label | R3 | R4 run |
|---|---|---|
| Ganfort (000668) | product 108, component 1, other_product 1 | product 63, **component 47**, other_product 1 |
| Qarziba (003918) | combination 290, product 10 | **product 300** |
| Oyavas (005556) | combination 45, product 110 | combination 30, product 125 |
| Biopoin (001036) | combination 9, product 16 | combination 2, product 23 |
| Paxlovid (005973) | combination 11, product 4 | **product 15** |
| Kivexa (000581) | component 47, product 17 | component 56, product 8 |

## Notes
1. **Judge not measured.** `max_judge` 0 (David's decision: about $4.2 for 600 rows). 1,018 stored verdicts were used.
2. **Combination rows 914 → 627** and component 137 → 192 are R4's effect (table carry, combination votes and bands,
   product-name scopes): the same totals as 12h's local rebuild.
3. **`tableNumber`:** the numbered-table denominator comes from the extracted numbers (12d caveat stands).
