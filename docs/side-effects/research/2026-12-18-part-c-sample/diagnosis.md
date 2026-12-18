# Part C sample: diagnosis of the failed gates

2026-12-18. Read-only diagnosis of the regressions in `gate-scores.md`. There were no Claude calls, no bucket writes
and no pts changes. The only reads were the stored v8 extraction records (`side_effects_extract/runs/2026-12-18-*`),
the stored typing records and the 123 sample PDFs.

**Classes.**

- **R** (rule): a code fix that a rebuild from the stored records applies at $0.
  - **R1**: `--rules-only` applies it (labels, regimens, layers).
  - **R2**: it needs the structured step rerun from the stored records (grounding, footnotes, scopes, units). This
    is also $0, but `--rules-only` keeps the stored level columns, so it does not apply the fix.
- **X** (extraction): the v8 output itself is wrong or missing.
- **D** (design): the code does what D46, D44 or D54 decided, or the scorer's convention differs from it.

**Method.** `/tmp/claude-1017/s/532390565193/scratchpad/diag/proto.py` monkeypatches labels.py and the stored
contexts, then runs `partB/rebuild_local.py`'s `rules_only` (stored typing, no client).

- `score.sh` scores the result with `fullrun/score_gold.py` and `fullrun/score_onsides.py`, using Task 12's
  arguments and bench (9 OnSIDES labels, Part A's `label_text.json`).
- The summary drops the stored judge-rejected rows.
- With no fix, the harness reproduces C's scores exactly (`base`: gold and OnSIDES identical to
  `scores/gold-C-snap.log` and `scores/onsides-C-snap.log`).
- Fixes P1–P5, P8, P10 and P11 are real R1 rules over every product. P6 and P7 are R2 rules, simulated on Invega
  only, because their general form needs the unit texts.

## 1. Trixeo Aerosphere: 37 product rows in A, 1 in C

- **Cause (R1).**
  - 135 contexts take the section statement "the combination" (p8–24). It types `combination` with no partners.
    A combination is the main regimen only when its partners match `studiedWithPartners`
    (`labels._main_regimen`), and an empty partner list never matches.
  - The `mainIsOwn` exception should catch a fixed combination, but it fails on a salt name: `studiedWithPartners`
    ['glycopyrronium', 'budesonide'] is not a subset of the INN substances ['formoterol', 'glycopyrronium bromide',
    'budesonide'] (`_main_is_own`).
  - The 4.8 read is itself off (`hasDrugAloneData` false, "with formoterol and glycopyrronium or budesonide"), but
    the rule should not depend on it.
- **Fix (P1).** On a label without drug-alone data, a combination naming no partner is the main regimen. The same
  rule covers Sustiva and Fuzeon (§6, §9). Also match own substances by their first word, so salts match.
- **Measured.** Trixeo goes back to 37 product rows. Its OnSIDES default-arm match is 24/37, as in A (C: 1/1).
  Sample-wide, P1 moves 87 rows to `product`, all on Sustiva, Trixeo and Fuzeon. OnSIDES default union string
  recall goes from 0.594 to 0.622.

## 2. Tecartus: 86 → 31 product rows

- **Cause (R1).** `regimens.type_regimen` reads the brand as a partner drug. The caption "Adverse drug reactions
  identified with Tecartus" has the cue "with", and `_partners` returns ['tecartus'], because only the INN
  (brexucabtagene autoleucel) counts as the product's own.
  - The same happens on Paxlovid: "Table 4: Adverse reactions with Paxlovid" moves 11 rows to `combination` (15 → 4
    product rows).
- **Fix (P3).** The product's brand name counts as one of its own names: a "combination" whose only partner is the
  brand is the drug alone.
- **Measured.**
  - Tecartus' OnSIDES default arm is 74/84 (A: 74/86; C: 28/31).
  - Sample-wide, P3 moves 64 rows (Tecartus 53, Paxlovid 11) to `product` and changes nothing else. OnSIDES
    default union string recall goes from 0.594 to 0.651.

## 3. Revlimid: 199 → 130 product rows

Of A's 73 product terms that are not product in C, 69 moved to `combination` and 4 are renames ("bacterial, viral
and fungal infections (including opportunistic infections)" is now one term).

- **Right (D46), about 53 terms.** The term's contexts are only in Revlimid's combination tables:
  - MM Table 2, "lenalidomide in combination with bortezomib and dexamethasone, dexamethasone, or melphalan and
    prednisone", p29. Its continuation pages p30–32 carry no table number, and the heading "Tabulated summary for
    combination therapy in MM" scopes them, typed `combination`: 36 terms, such as colitis, hyperhidrosis and AST
    increased;
  - FL Table 5, "lenalidomide in combination with rituximab", p35–37: 17 terms.

  None of these terms has a monotherapy (MDS, MCL) or maintenance context.
- **Wrong (R1), 15 rows.** On p29, Table 1 (maintenance) ends and Table 2 starts. Footnote a ("'Pneumonia' combined
  AE term includes the following PTs: Bronchopneumonia, …") and footnote b ("Sepsis") belong to Table 1.
  `labels._parent_attribution` votes the parent on the whole page, so Table 2's "Pneumonia◊,◊◊" outvotes Table 1's,
  and 15 manifestations (bronchopneumonia, septic shock, …) become `combination`.
  - **Fix (P5):** vote the parent within the context's table key. Measured: 15 rows back to `product`; Revlimid's
    OnSIDES default arm 135 → 150 found (A: 209).
- **Questionable, a few rows.**
  - Rhabdomyolysis: "some of them when lenalidomide is administered with a statin" (p41) is typed `combination` by
    the typing pass. That is an interaction condition, not a regimen.
  - "In mantle cell lymphoma patients, lenalidomide is associated with…" (p40) takes the heading "lenalidomide in
    combination with melphalan and prednisone" from an earlier paragraph. A heading statement carries until the
    next one (R2, `scopes.carry_scopes`).
  - Chest pain's winning level is the ◊ footnote ("reported as serious in clinical trials … in combination with
    dexamethasone"). That is a seriousness marker, though the row is in Table 2 anyway.
- **What is left.** Revlimid's remaining gap to A (150 against 209 OnSIDES events found) is its combination tables,
  scoped as D46 intends. OnSIDES annotates every event in the label, so the default (product-only) arm cannot reach
  A's recall on Revlimid while the combination tables are scoped.

## 4. Invega page 11: 0 of 217 contexts banded, 176 comparator

Two independent causes.

- **(a) The bands: X, with an R2 rescue.**
  - Page 11 continues the unnumbered ADR table. Its band header ("Very common Common Uncommon Rare Not known") is
    printed on p9 only.
  - All three v8 runs give the cells `table_location` "…, column 3/4/5" and no `frequency_word`: 172 such contexts
    on p10–11, none banded on p11.
  - A had the same unbanded "column N" contexts, and also 66 banded ones from runs that read "uncommon column".
  - The mapping is exact against A's bands on p11: column 3 = common (10/10), column 4 = uncommon (33/33),
    column 5 = rare (23/23).
  - The v8 prompt already asks for the column header (line 47). The model leaves it out on a continuation page.
  - **Fix (P6, R2):** a "column N" cell without a band takes the N-th entry of the table's printed band header (SOC
    first). It needs the header page's unit text. Simulated for Invega p10–11 (172 contexts).
  - **Measured:**
    - gold category, full union: 0.690 / 0.669 → **0.910 / 0.727** (A: 0.897 / 0.718);
    - gold category, default union: 0.661 / 0.671 → 0.881 / 0.731 (A: 0.856 / 0.712).

    Both now pass. The fix covers all of the 113 lost category pairs.
  - Four more labels have unbanded "column N" contexts that the same rule may serve, after a check of their headers:
    Neupro 11, Olanzapine Apotex 8, 002568 33 and 004109 38.
- **(b) The comparator: R2.**
  - The scope statements "Undesirable effects noted with risperidone formulations" and "Paliperidone is the active
    metabolite of risperidone…" (treatment "risperidone products", typed `comparator`) sit at the foot of p11
    (pdfplumber position about 2,030 of 2,770).
  - `carry_scopes` places a context at its quote's position in the unit's `page_text`, else at the end of the page.
    pdfplumber interleaves the lines of multi-line cells ("hepatobiliary transaminases gamma-glutamyltran jaundice
    disorders increased…"), so most cell quotes, such as "gamma-glutamyltransferase increased, hepatic enzyme
    increased", are not found.
  - Those cells are put after the risperidone statements and inherit them: 176 `isComparator` contexts, though in
    pdfium's order 124 of them sit before the statement and the other 52 are cells too.
  - **Fix (P7, R2):** place an unfound quote by `page_text_alt` (pdfium order, which keeps cell lines together; the
    unit already holds it), mapped proportionally, or at the position of the nearest found context of the same
    `tableLocation`. Simulated on Invega p11.
  - **Measured:** comparator-only summary rows 179 → 126. The gold scores do not move, because the scorers do not
    read `isComparator`.
  - "risperidone products" itself should be `other_product`, not `comparator`.

## 5. Gold percent false positives

| Label | False positives | Cause | Class | Fix and effect |
|---|---|---|---|---|
| Palbociclib Viatris | ILD and pneumonitis 0.0 / 0.1 / 1.4% (6) | v8 splits the written "ILD/pneumonitis" (`termAsWritten`, `sharedRate`) into two events (D44). The gold keeps the compound. | D | Keeping the written compound as the row, with its parts as rate-less manifestations, removes 6 false positives and gains 1 true positive (estimated percent precision +0.022). This is a D44 decision. |
| Palbociclib Viatris | ALT and AST increased ≥ 2.0% (2) | p9 "The most common (≥ 2%) Grade ≥ 3 adverse reactions … were …": 2 of 3 runs give each listed event the threshold as a rate. | X | A rule dropping "(≥ N%)" list thresholds (P9) removes them, but it also removes Olanzapine Apotex's "(≥10%)" rates, which the withdrawn gold counts: percent recall there falls 0.629 → 0.584. Not recommended. |
| Invega | amenorrhoea, galactorrhoea, gynaecomastia, menstrual disturbances 2.0% (4) | One run (agreement 0.33) copies the grouping's rate ("Adverse reactions that may suggest increase in prolactin levels (e.g., amenorrhoea, …)", 2.0%) onto its e.g. manifestations. | X, with an R1 guard | P8: a manifestation's percentage equal to its grouping's, from the same quote, is dropped. Measured: percent precision 0.862 → 0.876; recall unchanged. |
| Invega | elevated serum prolactin 9.3% (1) | One-run read (0.33). | X | none |
| Rivastigmine Actavis | salivary hypersecretion 5.0% (1) | Run 3 reads the count of "Salivary hypersecretion 5 (1.4) 0" as the percentage. | X | none (an "n (x%)" guard is possible) |
| Rivastigmine Actavis | recall 34 → 24 | The placebo cells print "0" with no percentage. v8 extracts the placebo context with a null percentage, where A read 0.0. The gold counts the 10 placebo 0.0 pairs (gait abnormality, hypokinesia, …). | X (comparator cells) | none at the rule level |
| Eliquis | bleeding 9.6–24.3% (6) | Comparator contexts (D58). With comparators dropped, 1 remains. | D | none |

Exelon also loses two true positives that A had: "nausea (38%) and vomiting (23%)" (p7) is absent from every v8 run
(X).

## 6. Sustiva: is an efavirenz-based regimen the drug's own use?

**Yes, by the code's own design.**

- Efavirenz is only ever given in antiretroviral combination (4.1: combination treatment of HIV-1).
- The 4.8 read says the label has no drug-alone data (`hasDrugAloneData` false), with `studiedWith` "with protease
  inhibitors and/or nucleoside reverse transcriptase inhibitors".
- On such a label, `label_defaults` and `_main_regimen` take `studiedWith` as the main regimen, and its contexts are
  `product`.

**Cause (R1).** The table's regimens fail to match the main regimen in two ways:

- "efavirenz at the recommended dose in combination therapy" (heading, 66 contexts, p23–25) is a combination with
  no named partner, the P1 case;
- "efavirenz in combination with PIs and/or NRTIs" (p22) has partners ['nrtis', 'pis'], which never match the
  spelled-out ['protease inhibitors', 'nucleoside reverse transcriptase inhibitors'].

The 4.1 read also missed the combination-only indication (`indicationCombinationOnly` false). That is a Haiku read
miss, but it does not matter once P1 holds.

**Fix.** P1, plus P2: a partner that is an acronym of a main-regimen partner is that partner.

**Measured (withdrawn gold).**

- Sustiva's default arm keeps **65** of 98 gold events, against 22 (the full arm keeps 70).
- Withdrawn pooled default union: events 0.503 / 0.756 → 0.728 / 0.827, category 0.460 / 0.711 → 0.842 / 0.812.
- Sustiva's rows: `combination` 51 → 9, `product` 26 → 67.
- The 9 left are "switch from nevirapine to efavirenz", "combination antiretroviral therapy (CART)" and similar row
  texts.

## 7. Kalydeco daggers and the Rybelsus cut cell

- **Kalydeco Influenza† and Hypoglycaemia† (R1).**
  - The † footnote ("Adverse reaction and frequency reported from clinical studies with ivacaftor in combination
    with ivacaftor/tezacaftor/elexacaftor") resolves, and `footnoteSays` is `combination_only`.
  - But v8 writes "ivacaftor monotherapy" as every row's own treatment. The row level wins precedence as `alone`,
    which is the main regimen on a drug-alone label.
  - `_attribution`'s guard `(says == 'combination_only') & ~isMainRegimen` then keeps the row `product`.
  - **Fix (P4):** a `combination_only` footnote beats a row read as the drug alone.
  - **Measured:** both named checks pass (`combination` common). Sample-wide, only those 2 rows change.
- **Rybelsus "Gastro-oesophageal reflux disease" (R2).** `structure.join_cut_cells` assumes that:
  1. the fragment is the run's last event of the table on page p;
  2. the continuation is the first event on page p+1, printed starting in lower case ("reflux disease").

  v8 breaks both:
  - it orders page 8's events by band column, so the last event is "Intestinal obstruction";
  - on page 9 all three runs already write the whole term, "Gastro-oesophageal reflux disease", quoting "reflux
    disease".

  The fragment "Gastro-oesophageal" (agreement 0.33) survives. **Fix:** drop a fragment on page p whose term is a
  prefix of a same-table term on page p+1, beside the join.
- **The 9 cut-cell joins that did happen look false.** Each joins two separate terms: "alopecia lichenoid eruption",
  "hypercholesterolemia diabetes mellitus", "Urinary tract infections fungal infections", "haematuria penile
  haemorrhage", "vasculitis dyspnoea".
  - The lower-case test of condition 2 cannot tell a continuation from a new row in tables whose terms are written in
    lower case.
  - **Fix (R2):** also require that the fragment does not ground as a term on its own page and that the joined term
    is not two known terms.

## 8. `tableNumber` 0.629 and footnote marks 0.609: bar or misses

**`tableNumber`** (24,427 table contexts; "Table N" searched in the PDF text of the page and the page before):

| Class | Contexts | Share | Kind |
|---|---|---|---|
| numbered | 15,372 | 0.629 | |
| label prints no numbered table near the context | 5,728 | 0.234 | bar definition (Neupro 895, Olanzapine Apotex 601, Trecondi 469, Invega 460) |
| continuation page of a numbered table (previous page numbered, no "Table N" on this page) | 2,020 | 0.083 | R2: carry the number of the table open at the end of the previous page |
| page has numbered contexts, this cell has none | 445 | 0.018 | R2: fill from the same page's same table location |
| unnumbered table on a label with numbered ones | 639 | 0.026 | mostly the bar |
| page prints "Table N", no context has it | 223 | 0.009 | X (all on 002386) |

- On the bar as written (every table context): 0.629, about 0.71 after the carry, and it cannot pass while 23% of
  table contexts sit in labels that print no number.
- On tables the label numbers (the 18,060 contexts left after the first and fifth classes): 0.851 now, **≈ 0.96**
  with the continuation carry and the same-page fill.

**Footnote marks** (2,542 unresolved of 6,503). Each unresolved mark was checked against every run's stored
footnotes (same product and SmPC, same marker key):

| Class | Marks | Share of unresolved |
|---|---|---|
| a footnote with the marker is extracted within `FOOTNOTE_REACH` (2 pages), but `resolve_footnotes` rejects it | 1,985 | 0.781 |
| a footnote is extracted, but further than 2 pages away | 422 | 0.166 |
| the definition is printed, but no run extracted it | 68 | 0.027 (X) |
| no definition found in the text | 67 | 0.026 (bar: not a footnote mark) |

- Of the 1,985, 1,834 are footnotes 1–2 pages after the row (697 + 380 with both table keys null, 377 + 261 with
  only the footnote's key null, the rest with only the row's key null).
- Off the row's page, the rule requires equal non-null table keys. v8 leaves the key null on continuation pages and
  on footnotes printed after the table.
- **Fix (R2):** off-page, accept a null key on either side, nearest page first (forward before backward). Estimated
  resolved share: (3,961 + 1,985) / 6,503 = **0.914**, and up to 0.979 with a reach of 4.
- These matches are unchecked: single-letter markers repeat between tables, so a reader should check a sample of the
  new matches before this counts.

## 9. Labels whose product rows fell by more than 30% against A

| Label | A → C | Main cause | Class | After the recommended rules |
|---|---|---|---|---|
| Trixeo Aerosphere | 37 → 1 | §1 | R1 (P1) | 37 |
| Paxlovid | 15 → 4 | §2 (brand as partner) | R1 (P3) | 15 |
| Tecartus | 86 → 31 | §2 | R1 (P3) | 84 |
| Tepkinly | 128 → 53 | 40 terms in the "epcoritamab in combination with lenalidomide and rituximab" table (D46, right); 35 footnote members | D + X (rescuable) | 53 |
| Tecentriq | 237 → 106 | 58 terms in the "atezolizumab, bevacizumab, paclitaxel, and carboplatin" table (D46); 72 footnote members | D + X (rescuable) | 106 |
| Tecvayli | 293 → 149 | 144 of 145 lost terms are footnote members ("Sepsis includes … Acinetobacter bacteraemia") | X (rescuable) | 149 |
| Trecondi | 157 → 94 | "treosulfan combined with fludarabine": the 4.1 read is combination-only (with fludarabine), but the 4.8 read says the label has drug-alone data, and D54 ignores 4.1 then | R1 (P11) or a D54 decision | 152 (58 rows back) |
| Revlimid | 199 → 130 | §3 | mostly D, 15 R1 (P5) | 145 |
| Fuzeon | 54 → 36 | "with optimised background" (main regimen, no named partner) | R1 (P1) | 48 |
| Orkambi | 63 → 43 | footnote "ivacaftor monotherapy": `component` | D (component, as on Akynzeo) | 43 |
| Yescarta | 262 → 182 | all 87 lost terms are footnote members | X (rescuable) | 182 |

**Footnote members, the largest cause by count.**

- 381 of the 701 A product terms that appear in no C context are grouped-term members: Tecvayli 144, Yescarta 87,
  Tecentriq 72, Tepkinly 35, Opdivo 23. A extracted them as manifestations.
- The v8 prompt asks for that (line 38: "A footnote … that says a term includes … defines manifestations: extract
  each included term with role 'manifestation'"). The model instead lists the footnote in `footnotes` and stops.
- Every one of the 381 is in the stored v8 footnote text. A rule that expands "X includes [the following PTs]: a, b,
  c" footnotes into manifestation contexts (parent X, no band, quote grounded on the footnote's page) recovers them
  from stored output (R2, a new rule).
- The same rule answers the **Tecentriq per-page gate**: 117 of the 122 events Task 11 found missing are in the
  stored footnotes of those pages.
  - Estimated micro recall 0.778 → **0.991**.
  - Page 23 (about 21/24 = 0.875) and page 28 (0/1) stay below 0.95, and page 89 reaches about 0.97.

**Another rule-level case found on the way (P10, R1).**

- Table captions that describe placebo-controlled studies are typed `comparator` by the typing pass. Every row under
  them becomes a comparator:
  - Ongentys "Frequency of adverse reactions (MedDRA) in placebo-controlled Phase 3 studies" (44 contexts);
  - Tasmar "Summary of potentially Tasmar-related adverse reactions…" (46).
- **Fix (P10):** a caption, heading or section typed `comparator` that does not start with a comparator word states
  no regimen.
- **Measured:** 285 contexts are undone, and comparator-only summary rows fall 126 → 26 (A: 6). Gold and OnSIDES do
  not move.
- Bonviva's 14 rows ("Bonviva 150 mg once monthly or ibandronic acid 2.5 mg daily", a row text typed `comparator`)
  remain.

## Summary table

| # | Regression | Cause | Class | Fix | Effect |
|---|---|---|---|---|---|
| 1 | Trixeo 37 → 1 | A combination with no named partner never matches the main regimen; salt name breaks `mainIsOwn` | R1 | P1 | measured: 37 rows back; OnSIDES 24/37 |
| 2 | Tecartus 86 → 31 (and Paxlovid) | The brand read as a partner drug | R1 | P3 | measured: Tecartus 84, Paxlovid 15 |
| 3 | Revlimid 199 → 130 | Mostly the combination tables (right, D46); 15 Table-1 manifestations outvoted on a shared page | D + R1 | P5 | measured: +15 rows; OnSIDES 135 → 150 (A 209) |
| 4a | Invega p11 bands | v8 gives "column N" without a band on a continuation page | X, R2 rescue | P6 (header band order) | measured (simulated): gold category recall 0.690 → 0.910 |
| 4b | Invega p11 comparator | Unfound cell quotes placed at the page end, after the risperidone statements | R2 | P7 (place by `page_text_alt`) | measured (simulated): 176 contexts; comparator-only rows −53 |
| 5 | Gold percent false positives | ILD split (D44); "(≥ 2%)" threshold (X); grouping rate copied to manifestations (X, guardable); counts read as %, placebo "0" (X) | D / X / R1 | P8 | measured: percent precision 0.862 → 0.876 |
| 6 | Sustiva 22/98 on the default arm | P1 case, and "PIs/NRTIs" not matched to spelled-out partners. It is the drug's own regimen. | R1 | P1 + P2 | measured: 65/98 |
| 7 | Kalydeco daggers | Row "ivacaftor monotherapy" shields the footnote | R1 | P4 | measured: both checks pass |
| 7 | Rybelsus cut cell | The joiner's last/first and lower-case assumptions fail on v8 | R2 | prefix dedupe | not measured |
| 8 | `tableNumber` 0.629 | 23% bar definition (no number printed); 8% continuation pages; 2% same-page | bar + R2 | number carry | estimated ≈ 0.96 on numbered tables; 0.71 as written |
| 8 | Footnote marks 0.609 | 78% of the misses rejected by the table-key rule off-page | R2 | null key accepted off-page | estimated 0.914 (≤ 0.979 with a reach of 4) |
| 9 | Footnote members (Tecvayli, Yescarta, Tecentriq, Tepkinly, Opdivo) | v8 lists "includes" footnotes without extracting their terms | X, R2 rescue | expand stored footnotes | estimated: 381 terms; Tecentriq 0.991 micro |
| 9 | Trecondi 157 → 94 | 4.1 combination-only overridden by the 4.8 "drug-alone" read (D54) | R1 or D | P11 | measured: 58 rows back |
| 9 | Comparator captions (Ongentys, Tasmar) | A "placebo-controlled studies" caption typed `comparator` | R1 | P10 | measured: comparator-only rows 126 → 26 |

## What a rules-only rescore recovers

Measured with **P1–P8, P10 and P11** (`rec11`), against A and C on the sample products. P6 and P7 are simulated on
Invega only.

| Gate | Bar | A | C | C + rules | Result after the rules |
|---|---|---|---|---|---|
| OnSIDES default union, string R / P | R ≥ A, P ≥ A − 0.005 | 0.765 / 0.879 | 0.594 / 0.902 | **0.698 / 0.886** | recall fails. All of the gap is Revlimid's combination tables (150 against 209 found). With Revlimid at A's count it would be 0.771 (D46 against the bar). |
| OnSIDES default union, concept | | 0.796 / 0.908 | 0.606 / 0.919 | 0.716 / 0.907 | same |
| OnSIDES full union, string | | 0.839 / 0.882 | 0.845 / 0.896 | 0.843 / 0.895 | pass |
| OnSIDES full majority and reactions, concept recall | R ≥ A | 0.866 / 0.773 | 0.837 / 0.744 | 0.837 / 0.745 | fail, by 0.03. X: v8 agreement (Revlimid majority 264 → 242 found) and more terms marked `manifestation` (Tecartus reactions 71 → 64) |
| Gold category, full union R / P | | 0.897 / 0.718 | 0.690 / 0.669 | **0.910 / 0.727** | **pass** (needs the P6 rule in general form) |
| Gold events, full union R / P | | 0.858 / 0.773 | 0.884 / 0.736 | 0.884 / 0.736 | precision fails. 36 Invega extrapyramidal member terms ("EPS includes …", which the gold does not list): without them 0.774. Scorer convention, or X. |
| Gold percent, full union R / P | | 0.902 / 0.935 | 0.859 / 0.862 | 0.859 / 0.876 | fails. Recall: Rivastigmine placebo "0" ×10 and Exelon prose ×2 (X). Precision: 0.905 with the ILD compound kept (D44), 0.940 with Eliquis' comparator rows dropped too (D58). |
| Gold percent, comparators dropped R / P | | 0.718 / 0.953 | 0.725 / 0.885 | 0.725 / 0.902 | precision fails, as above |
| Withdrawn gold, default union events / category R | none | n/a | 0.503 / 0.460 | 0.728 / 0.842 | Sustiva (P1 + P2) |
| Tecentriq per page | ≥ 0.95 | | 0.778 micro, 5 pages below | not moved by these rules | the footnote-member rule (R2) gives an estimated 0.991, with pages 23 and 28 still below |
| `tableNumber` | ≥ 0.95 | | 0.629 | not moved (R2) | ≈ 0.96 on numbered tables with the carry; the bar needs redefining |
| Footnote marks | ≥ 0.90 | | 0.609 | not moved (R2) | ≈ 0.91 estimated with the null-key rule; a reader check of the matches is needed |
| 1,700-row set, product headline | ≥ 0.80 | | 57/131 | 57/131 (52 more with a combination band) | unchanged by the rules: a definition question (0.83 if a combination-scoped band counts) |
| Kalydeco named checks | ok | | fail | **pass** | P4 |
| Judge | ≥ 0.979 | 0.9795 | 0.9787 | n/a | inside the noise. Rows that change attribution were judged under the old attribution, and a rerun of the judge on them is a Claude cost. |

No fix moved any row outside the products it targets: Sustiva, Trixeo, Fuzeon, Tecartus, Paxlovid, Revlimid,
Kalydeco, Trecondi, and Invega's contexts.

## What would still need re-extraction

- **Extraction-level misses.** A v8 prompt change could address these, at $0.00327 per unit-run:
  - Rivastigmine Actavis placebo "0" cells and the count read as a percentage (p9);
  - Exelon's prose percentages (p7);
  - Invega's one-run prolactin reads;
  - Palbociclib's "(≥ 2%)" threshold reads;
  - the "Table N" miss on 002386;
  - 68 printed footnote definitions no run extracted;
  - the 5 Tecentriq events not in any stored footnote;
  - and, if the rescue rules are not taken:
    - the "column N" bands;
    - the footnote members.
- **Targeted units.** The affected pages are about 19 units: Invega p10–11, Tecentriq p22/23/28/88/89, Rivastigmine
  p9, Exelon p7, Palbociclib p9, Tecvayli p18–19, Yescarta p13, Tepkinly p17/18/20, and Opdivo's footnote pages.
  - 19 × 3 runs = 57 unit-runs ≈ **$0.19**.
- **Validating a prompt change.** That needs the whole sample rerun:
  - 727 units × 3 runs = 2,181 unit-runs ≈ **$7.13**, plus about $0.4 if the 118 split records recur;
  - Plan C has spent $9.86 of $15, so this does not fit in the remaining $5.14.
- **The rule fixes.** R1 and R2 cost $0. R2 needs a rebuild that reruns `structured_contexts` from the stored records:
  - `rebuild_local.py --products` does this, but it reads the 2026-12-10 intake and takes at most 20 products;
  - a sample-wide R2 rescore needs it pointed at the 2026-12-18 intake, with no product cap.

## Scratch files (not in the repository)

In `/tmp/claude-1017/s/532390565193/scratchpad/diag/`:

- `proto.py`: the fix prototypes P1–P11, run as `proto.py OUT FIXES`;
- `score.sh` and `mksnap.py`: the rescore;
- `h.py`: the snapshot and record loaders;
- `tabnum.py`, `marks.py`, `gone.py` and `scan.py`: the counts for §8 and §9;
- the run outputs: `base`, `p-P*`, `rec`, `rec10` and `rec11`, each with `snap/`, `gold.log`, `onsides.log` and
  `checks.txt`.

The stored v8 records copied for reading are in `../rec/`, and the 123 sample PDFs in `../pdf/`.

STATUS: DONE
