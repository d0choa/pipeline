# Reading batch A: Part B rebuild (logic v10) against the PDFs, section 4.8 (2 labels)

Reader A: Keytruda, Afstyla.

**Method.** I rendered the 4.8 pages to PNG with pypdfium2 (pts venv, scale 1.6) and read the tables from the images:
Keytruda p17, p21, p22 and p184 (SmPC 2's Table 2, last page, which holds "injection site reaction§"), and Afstyla p7.
Part A's reader had already checked every Monotherapy band of Keytruda's Table 2 against the images. To find what
changed, I diffed the summary rows (event, attribution, headline, headline regimen) against Part A's packet
(`partA-readers/Keytruda.md`, `Afstyla.md`). I then re-checked every changed row and the specific points against the
images. I also spot-checked about 30 unchanged Monotherapy headlines on p17 and p184 (see below). I read the prose from
the packet texts. Counts follow Part A's conventions. "Correct" means a real ADR of this medicine with the right
attribution and the right headline. Manifestation and grouping rows count on their own. Judge-rejected rows count as
wrong. Under Part B's fold rule, a term variant folded into its base row is not a missed row.

---

## Keytruda (EMEA/H/C/003820): 274 rows (256 product, 17 combination, 1 other_product)

Part A had 284 rows. Ten rows were folded into their base rows, and nothing else was added or removed:
- immune-mediated adverse reactions;
- immune-mediated arthritis, enterocolitis, gastritis, hypothyroidism, myocarditis, pancreatitis and thyroiditis;
- immune-mediated severe skin reactions;
- severe infusion-related reactions.

Only three rows changed attribution or headline: adverse reactions, febrile neutropenia and urinary tract infection.

### Specific points

- **Urinary tract infection: fixed.** #272 is `combination`, very common, "with axitinib or lenvatinib". On p17 it
  sits only in the axitinib-or-lenvatinib column ("Very common … urinary tract infection"). Part A's
  `- / -: very common (unstated; product)` entry is gone. The single entry left is the TKI column.
- **Febrile neutropenia: fixed.** #260 is `combination`, common, "with chemoradiotherapy or chemotherapy or radiation".
  On p17 it is only in the chemotherapy column ("febrile neutropenia, leukopenia, lymphopenia", Common). The stray
  `unstated product` entry is gone.
- **Injection-site reactions: not fixed.** #135 is still `product` with no headline. On p184 "injection site
  reaction§" is in the chemotherapy column only (Common). Footnote §: "Reported in a study outside of the pooled
  dataset (subcutaneous injection related) … KEYTRUDA solution for injection in MK-3475A-D77". The p180 prose says
  "in combination with platinum doublet chemotherapy, with an additional adverse reaction of injection-site reactions
  (2.4% in the subcutaneous pembrolizumab arm)". The row has the right chemotherapy-column entry (`combination`, common).
  But the 2.4% entry is still `- / subcutaneous pembrolizumab arm: common 2.4% (alone; scope other; product)`, and that
  `alone` entry carries the row to `product`. The row should be `combination`, "common, with chemotherapy". Its four
  manifestations (#262–265) are rightly `combination`.
- **"Immune-mediated severe skin reactions" fold: fixed.** The row is gone. Its rates are now on #225 severe skin
  reactions (p23: "occurred in 130 (1.7%) patients, including Grade 2, 3, 4 or 5 cases in 11 (0.1%), 103 (1.3%),
  1 (< 0.1%) and 1 (< 0.1%)"):
  - 1.7% is held unscoped. That is right, because the base term is already "severe";
  - 1.3% is scoped `grade 3`, which is right;
  - the `<0.1%` entries are `rare` with scope `grade 4`, and `uncommon` with scope `other`. The second is wrong: <0.1%
    is rare;
  - Grade 2 (0.1%) is missing.

  The headline stays common, from the Monotherapy band.
- **"Severe infusion-related reactions" fold: fixed as a row, no scoped entry.** The row is gone, and #134
  infusion-related reaction keeps its three column entries. No `scope severe` entry was added. The label gives no rate
  for the variant: "The most serious adverse reactions were immune-mediated adverse reactions and severe
  infusion-related reactions". So no rate is lost, but the scoped entry the spec expects is not there.
- **Monotherapy headlines: still match.** 106 `product` rows carry a headline: the 104 Monotherapy terms, atrial
  fibrillation, and #11 (below). Apart from #11, all of them are the same as in Part A, which checked every one against
  the Monotherapy band. On p17 and p184 I re-checked:
  - pneumonia: common;
  - anaemia: very common;
  - thrombocytopenia, neutropenia and lymphopenia: common;
  - leukopenia, eosinophilia and immune thrombocytopenia: uncommon;
  - musculoskeletal pain and arthralgia: very common;
  - myositis, pain in extremity and arthritis: common;
  - tenosynovitis: uncommon;
  - Sjogren's syndrome: rare;
  - nephritis: uncommon;
  - cystitis noninfective: rare;
  - fatigue, asthenia, oedema and pyrexia: very common;
  - influenza-like illness and chills: common;
  - ALT, AST, ALP, bilirubin, creatinine and hypercalcaemia: common;
  - amylase increased: uncommon.

  All match.
- **Chemotherapy column: still gives no headline.** Where the chemotherapy column has a higher band, the headline keeps
  the Monotherapy band. Examples: hypokalaemia (very common in chemotherapy, common in Monotherapy, headline common),
  neutropenia, thrombocytopenia, insomnia and alopecia. The only chemotherapy-column headlines are on the
  `combination` rows acute kidney injury and febrile neutropenia, which are right.

### Wrong rows

**Wrong or duplicate (2):**
- **#11 "adverse reactions"** (grouping, `product`, very common, derived). In Part A the judge rejected it, and the
  headline sat on #131 "immune-mediated adverse reactions". Now #131 is folded into #11, which is a wrong fold: "all
  adverse reactions" is not a variant of "immune-mediated adverse reactions". #11 shows in the default view as
  "adverse reactions: very common". The headline comes from "The incidences of immune-mediated adverse reactions were
  37% all Grades … 25% all Grades … in the metastatic setting". The row also holds the combination "Incidences of
  Grades 3-5 adverse reactions … NSCLC were 69% … HNSCC were 80%" (scope other). The judge did not see the new key
  (max_judge 0).
- **#88 "exacerbation"**: rejected by the judge, correctly (from "myasthenia gravis, including exacerbation").

**Wrong attribution (2):**
- #135 injection-site reactions: `product`, should be `combination` (above).
- #274 elevated liver enzymes: `other_product`, the same as in Part A. The words are "For additional axitinib safety
  information for elevated liver enzymes see also section 4.4". It should be `combination` [axitinib], or no row,
  since ALT and AST carry the rates.

**Wrong headline (2):** #11 (very common on a generic grouping), and #135 (null, should be "common, with
chemotherapy…").

**Missed (~1):** "myocarditis-myositis-myasthenia gravis overlap syndrome" (footnote ¶, p184) still has no row.
Part A's other three misses (immune-mediated pneumonitis, hepatitis and nephritis, footnote members) are by design
now: Part B folds term variants into the base row. The seven immune-mediated manifestation rows that were folded away
(arthritis, enterocolitis, gastritis, hypothyroidism, myocarditis, pancreatitis, thyroiditis) are the same kind of
variant, so I do not count them either.

### Regimen and scope (~9 rows, no headline cost)

- **Immune-mediated section rates are still `unstated`, not `alone`.** The section opens "Data for the following
  immune-mediated adverse reactions are based on patients who received pembrolizumab across four doses". The rates are:
  - pneumonitis 4.2%;
  - colitis 2.1%;
  - hepatitis 1%;
  - adrenal insufficiency 1%;
  - hypophysitis 0.7%;
  - hyperthyroidism 5.2%;
  - hypothyroidism 12.3%;
  - severe skin reactions 1.7%.

  The Grade breakdowns of pneumonitis, colitis and hepatitis are now `alone`, from "receiving pembrolizumab", but their
  all-grade totals are not. This is unchanged from Part A.
- **Hypothyroidism 24.7%** is still `pooled [cisplatin]` with attribution `product`, and scope `other` ("all of which
  were Grade 1 or 2"). It should be `combination`/`sequence` [radiation therapy, cisplatin], with scope `all`.
- **"All/majority … Grade 1 or 2" is still scoped `other`.** This affects hypothyroidism cHL 17%, adjuvant 18.5% and
  HNSCC with platinum and 5-FU 15.2%, and hyperthyroidism adjuvant 11%.
- **Injection-site 2.4%** is still `alone` with scope `other` ("which were all Grade 1"). It should be `combination`
  [platinum doublet chemotherapy], scope `all`.

### Entry problems (4 rows, plus about 40 rows of unmerged duplicates)

- **ALT increased: not fixed.** `pembrolizumab monotherapy: common 9.9% (alone; scope grade 3-4)` is still there,
  next to the right 3.1%. The 9.9% is lymphocytes decreased's rate.
- **Severe skin reactions.** `uncommon <0.1%` should be rare, and Grade 2 0.1% is missing (above).
- **Hypothyroidism.** It has `uncommon 0.1% (unstated; product)` with no scope, plus `0.1% (scope other)`. The label
  gives 0.1% only for Grade 3 ("8 (0.1%)", held right as `grade 3`) and for discontinuation ("led to discontinuation of
  pembrolizumab in 6 (0.1%) patients"). These look like discontinuation rates read as incidences.
- **Hyperthyroidism.** It has `uncommon 0.1% (unstated; scope other)` next to the right Grade 3 0.1%: "led to
  discontinuation … in 4 (0.1%)".
- **Fixed since Part A:**
  - Grade 2–5 breakdowns are now held for pneumonitis (1.9/1.1/0.2/0.1%), colitis (0.6/1.1/0.1%), hepatitis
    (0.2/0.7/0.1%) and nephritis (0.1/0.2/<0.1%). Grade 2 is scoped `other`;
  - the metastatic 25% and 6% are now held, but on the wrong row, #11;
  - the `unstated product` entries of UTI and febrile neutropenia are gone.
- **Unmerged duplicates (unchanged).** Some examples:
  - hyperthyroidism 11% four times;
  - hypothyroidism 46.2% three times and 0.8% three times;
  - colitis CRC 6.5/2/1.3% twice each (`alone` and `unstated` "(n=153)");
  - nephritis Grade 2/3/4 twice each;
  - the paediatric triplets (22%, 21%, 26%, …);
  - the TKI-summary pairs with and without "pembrolizumab" and the dose.

### Keytruda counts

**270 correct, 2 wrong or duplicate, 2 wrong attribution (2 wrong headlines, one on a wrong-or-duplicate row),
~1 missed.**

---

## Afstyla (EMEA/H/C/004075): 28 rows (11 product, 17 class)

### Specific points

- **Anaphylaxis: fixed.** #12 is `class` with no headline, so it is out of the default view. Its only source is the
  class sentence: "have been observed rarely with the use of factor VIII products and may in some cases progress to
  severe anaphylaxis (including shock)". Its entry no longer carries `scope severe`: Part A had
  `rare (unstated; scope severe; class)`, and the packet no longer lists it. Anaphylaxis is severe by definition, so
  nothing is lost.
- **Table rows stay `product`: yes.** On the p7 image all 11 table rows are `product` with the printed band:
  - FVIII inhibition: uncommon (PTPs);
  - hypersensitivity, dizziness, paraesthesia, rash and pyrexia: common;
  - erythema, pruritus, injection site pain, chills and feeling hot: uncommon.
- **The class manifestations stay `class`.** These are the 15 named manifestations plus shock. Chills and
  hypersensitivity keep their `class` "rare" entry next to the table band.

### Wrong rows

**Wrong attribution: 0. Wrong headline: 0** (one disputed, as in Part A). The FVIII inhibition footnote reads
"*Frequency is based on studies with all FVIII products". Read strictly, both bands are class rates. This still needs
a decision. **Wrong or duplicate: 0. Missed: 0.**

### Entry problems (2 rows)

- **Hypersensitivity (new).** It now has three entries: `common (product)`, `rare (class)` and
  `rare (unstated; product)`. The third is not in the label. The only "rarely" is the factor VIII class sentence,
  already held as `class`.
- **FVIII inhibition (unchanged).** The PTP rate is still held twice: "previously-treated patients (PTPs)" and
  "previously-treated patients".

### Afstyla counts

**28 correct, 0 wrong.**

---

## Totals

| Label | Rows | Correct | Wrong or duplicate | Missed | Wrong attribution | Wrong headline | Wrong regimen or scope | Entry problems |
|---|---|---|---|---|---|---|---|---|
| Keytruda | 274 | 270 | 2 (1 judge-rejected, 1 wrong fold with headline) | ~1 | 2 | 2 | ~9 rows | 4 rows (+ ~40 rows of unmerged duplicates) |
| Afstyla | 28 | 28 | 0 | 0 | 0 | 0 (1 disputed) | 0 | 2 |
| **Total** | **302** | **298** | **2** | **~1** | **2** | **2** | **~9** | **6** |

## Against Part A (same labels)

| Label | Part A → Part B | Verdict |
|---|---|---|
| Keytruda | rows 284 → 274; wrong attribution 4 → 2; wrong headline 3 → 2; wrong or duplicate 4 → 2; missed ~4 → ~1; entry problems ~9 → 4 rows | **Better** |
| Afstyla | wrong attribution 1 → 0; entry problems 1 → 2 | **Better on rows, slightly worse on entries** |

**Keytruda: better.**
- UTI and febrile neutropenia are fixed, which were the two default-view errors the design named.
- The two prose-heading duplicates are folded.
- The Grade breakdowns and the metastatic rates are now held.

**Keytruda: worse.** Folding "immune-mediated adverse reactions" into "adverse reactions" brought back a row the
judge had rejected. That row now shows "adverse reactions: very common" in the default view.

**Keytruda: the same.**
- injection-site reactions (`product`, null headline);
- elevated liver enzymes (`other_product`);
- the ALT 9.9% entry;
- every prose regimen and scope typing problem;
- the unmerged duplicate entries.

**Afstyla.** Anaphylaxis is fixed. Hypersensitivity gained a spurious `rare (product)` entry, a copy of the class
sentence. The PTP duplicate is unchanged.

## Shares

| Rows | Attribution right | Headline right |
|---|---|---|
| All 302 rows | 300 (99.3%) | 300 (99.3%) |
| 267 `product` rows | 266 (99.6%) | 265 (99.3%) |

Wrong attributions: Keytruda #135 injection-site reactions (`product`) and #274 elevated liver enzymes
(`other_product`). Wrong headlines: Keytruda #11 adverse reactions and #135 injection-site reactions, both on
`product` rows. Part A's figures for these two labels were 307/312 attribution and 309/312 headline over all rows,
and 276/280 attribution and 277/280 headline over `product` rows.

## Remaining causes, for Part C

1. **The `alone` entry from a "subcutaneous arm" outvotes the table column** (Keytruda injection-site reactions). The
   2.4% sentence names the combination ("in combination with platinum doublet chemotherapy … in the subcutaneous
   pembrolizumab arm"), but the treatment string kept is only "subcutaneous pembrolizumab arm". *Fix:* type the entry
   from the whole sentence. Alternatively, when a row's only table-column entry is a combination column, let it
   decide the attribution over an `alone` prose entry from the same SmPC.
2. **The fold joins a qualified grouping to a generic one.** "Immune-mediated adverse reactions" was folded into
   "adverse reactions". *Fix:* do not fold a variant into a base that is a generic grouping ("adverse reactions",
   "reactions"). Alternatively, have the judge, or a deny-list, drop "adverse reactions" as a row.
3. **Discontinuation percentages read as incidences** (hypothyroidism and hyperthyroidism 0.1%). *Fix:* drop a rate
   whose sentence is "led to discontinuation … in N (x%)".
4. **The `class` sentence leaks a `product` copy** (Afstyla hypersensitivity `rare (product)`). *Fix:* when an entry
   with the same band and no population comes from the class sentence, keep only the `class` one.
5. **Unchanged from Part A:**
   - section-level regimen typing (immune-mediated section `unstated`);
   - "Grade 1 or 2" read as scope `other`;
   - the ALT 9.9% mismatch;
   - unmerged duplicate entries;
   - the elevated liver enzymes `other_product` row.

STATUS: DONE
