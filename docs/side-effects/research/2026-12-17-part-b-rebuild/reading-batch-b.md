# Reading batch B: Part B rebuild (logic v10) checked against the PDFs

Labels: Ibrance, Kalydeco, Rybelsus (reader B). Snapshot `efc671f659fa-p14e16e13`.

**Method.**
- I read each packet (summary rows, entries, main-regimen read, 4.8 text) against the PDFs in `pdf/`.
- I rendered the 4.8 table pages to PNG with pypdfium2 from the pts venv (scale 1.6) and read the images: Ibrance
  p10–11, Kalydeco p13–14 and Rybelsus p9. Part A had already read Rybelsus p8 and Kalydeco p43–44 the same way.
- The packet shows neither `study` nor `outvoted`, and not why an entry is missing. For those I read the local
  snapshot copy read-only (`summary` entries, `contexts` with `isShadowed`, `isMainRegimen` and `study`).

I kept Part A's conventions:
- "Correct" means a real ADR (or a correctly tagged manifestation or grouping) with the right attribution and the right
  headline. On Rybelsus, as in Part A, a row whose headline needs a regimen it lacks (Hypoglycaemia) is not counted
  correct.
- Manifestations count on their own.
- Attribution, headline, regimen or scope, and entries are counted apart.

There are two rubric changes from Part A. Both are stated where they apply:
1. **Combination-only rows.** A row stated only for a combination regimen should be `combination` with a headline
   scoped to that regimen (`frequencyCategoryRegimen`), as design step 3 says. Part A scored such headlines as wrong
   (its pattern 8); Part B's checks expect this form. So a null headline on such a row is now wrong.
2. **Rybelsus Diabetes-related blindness.** I now judge its null headline right; Part A did not (see §3).

**Deferred to Part C, not counted as Part B failures:** Kalydeco's 15 bandless monotherapy rows, their 26
caption-typed `unstated` entries, and Rybelsus's six p9 headlines. They are listed, and they are shown as "+N Part C"
in the totals.

---

## 1. Ibrance (palbociclib), EMEA/H/C/003853, p9–12

### Specific points

- **Grade 3 and Grade 4 entries carry their own band: fixed.**
  - Every scoped entry now takes the band of its own percentage, and every 0 % cell has no band:
    - ALT increased: "uncommon 0.1% (grade 4)" and "common 2.1% (grade 3)";
    - Leukopenia: "very common 29.1% (grade 3)" and "uncommon 0.8% (grade 4)";
    - Neutropenia: "very common 11.1% (grade 4)";
    - Decreased appetite: "0% (grade 4)", with no band;
    - AST increased: "0% (grade 4)", with no band (it was "very rare 0%").
  - None of the 30 Table 4 rows Part A flagged still carries the all-grades band.
- **"With endocrine therapy" entries are the main regimen: fixed.**
  - Part A had the label's "The most common (≥20%) adverse reactions … in patients receiving palbociclib" sentence
    give two entries.
  - The "palbociclib in combination with endocrine therapy: ≥20%" context is now `isMainRegimen = true`, attribution
    `product`. Its partners are fulvestrant and letrozole, matched against `studiedWith` "with letrozole or
    fulvestrant".
  - The Table 5 "IBRANCE plus letrozole or fulvestrant" and febrile-neutropenia "in combination with letrozole /
    fulvestrant" contexts are also `isMainRegimen = true`, `product`.
  - **Left over.** The twin entry "patients receiving palbociclib: very common ≥20% (**alone**; product)" is still on
    all 10 rows: Neutropenia, Infections, Leukopenia, Fatigue, Nausea, Stomatitis, Anaemia, Diarrhoea, Alopecia,
    Thrombocytopenia.
    - The label has no drug-alone data (`hasDrugAloneData = False`), so this is a phantom `alone` rate.
    - It does not touch the headline.
    - I count it under regimen or scope, as Part A did.

### Counts

- **60 rows:** 36 reactions, 23 manifestations, 1 grouping. **57 correct, 3 duplicates, 0 missed.**
  - In Part A there were 58 rows. The two new rows are duplicates.
- **Headlines: all 37 filled are right.** The 34 reactions take their Table 4 Frequency band. WBC, Neutrophils and
  Platelets decreased are very common from Table 5 (97.4 / 95.6 / 65.2 %).
- **The 23 null headlines are right:** the footnote PTs of Anaemia (e), Stomatitis (g), Rash (h) and VTE (j). None has
  a band of its own.
- **Duplicates (3):**
  - `ILD/pneumonitis` is still split into `ILD`, `pneumonitis` and the grouping, from the single Table 4 term
    "ILD/pneumonitis^i 12 (1.4)". Not fixed.
  - **New:** `Anaemia (laboratory)` (very common, 80.1 %) and `Blood creatinine increased (laboratory)` (very common,
    95.5 %).
    - Both come from one run (agreement 0.33) that named the Table 5 rows "Anaemia" and "Blood creatinine increased"
      with a "(laboratory)" suffix.
    - The base rows already hold the same Table 5 entries, so the goal-6 variant fold missed this suffix.
    - Their headlines are right for the lab measure, but each row repeats its base row.
- **Wrong attribution: 0. Wrong headline: 0.**
- **Wrong regimen or scope: 10.** These are the phantom `alone` entries above.
- **Entry problems: 1 row, Blood creatinine increased.**
  - **Wrong value, not fixed.** The row still has an entry "IBRANCE plus letrozole or fulvestrant: very common
    **97.4%**", but Table 5 reads "Blood creatinine increased 95.5 1.6 0.3". 97.4 is the WBC row, read by one run.
  - **New loss.** Table 4's "57 (6.5) **3 (0.3) 2 (0.2)**" Grade 3 and Grade 4 cells were extracted
    (agreement 0.67) but are `isShadowed`. Their only competitors are the column-typed Table 5 contexts on the same
    page, so the shadow rule (goal 2, rule 3) took them out.
    - The Grade 4 0.2 % is in no entry.
    - The Grade 3 0.3 % survives only by coincidence, as Table 5's Grade 4 0.3 %.
    - Every other Table 4 grade cell is present.
  - Part A's other Ibrance entry problems are fixed:
    - Febrile neutropenia "1.7% of patients receiving palbociclib in combination with letrozole" is now an entry.
    - There are no more banded zeros.
  - Table 5's "Comparator arms*" columns are left out, which is right because they are comparators.

## 2. Kalydeco (ivacaftor), EMEA/H/C/002494, p13–17 and p43–47

### Specific points

- **Dizziness is very common: not fixed.**
  - The table states "Nervous system disorders Headache very common **Dizziness very common**" (image p13; granules
    SmPC p43).
  - The row's headline is still **common**, `derived` from the summary-paragraph figure "dizziness (9.2%)".
  - Both entries are present: "- / -: very common (unstated)" from the table and "patients aged 6 years and older:
    common 9.2% (unstated)".
  - The rule "a stated table band outranks a band derived from a prose percentage" (goal 2) did not apply here. The
    likely cause is that the table context is `unstated` with no band source the vote treats as stated. It is the same
    gap as the 15 bandless rows.
- **The 14 marked rows are `combination`: fixed on 11, not fixed on 3.**
  - Fixed (11 rows). Each is `combination` with a scoped headline that matches the table:
    - † (IVA/TEZ/ELX): Abnormal breathing common, Rhinorrhoea common, Wheezing uncommon, Abdominal pain upper common,
      Flatulence common, ALT increased very common, AST increased common, Acne common, Pruritus common and Blood
      pressure increased uncommon. All are "with elexacaftor and tezacaftor".
    - \* (TEZ/IVA): Nausea common, "with tezacaftor".
    - Each now has only its combination entry: Part A's spurious "unstated; product" entry is gone.
  - **Not fixed (3 rows).** All three are `product` with a null headline:
    - **Influenza†** and **Hypoglycaemia†** ("Influenza† common", "Hypoglycaemia† common").
      - These two marks sit on p13, and the footnote that defines † is on p14. The same happens in the granules SmPC
        (marks on p43, footnote on p44).
      - Their only context on each page is `unstated` with no treatment, so the mark is lost across the page break.
        This is extraction loss, a Part C matter, but it leaves 2 of the 14 rows wrong.
    - **Blood creatine phosphokinase increased†** ("common") came out as `Increased creatine phosphokinase`.
      - Its table contexts are `combination`, with agreement 0.33 on p14 and 1.0 on p44.
      - But the p15 prose rate "10.4% in ivacaftor/tezacaftor/elexacaftor-treated patients" is typed `unstated;
        product` at agreement 0.67.
      - That entry outvotes the combination one, so the row is `product` with no headline.
  - The ^ rows, Liver injury and Total bilirubin increase, are `combination`, "not known", "with elexacaftor and
    tezacaftor". They are right under the Part B rubric, and their spurious unstated entries are gone.
- **The rash and transaminase entries are merged, with no rate lost and each study apart: partly fixed.**
  - **Rash: no rate lost, which is fixed.** The monotherapy "rash (11.8%)" in 2 to <6 years, missing in Part A, is now
    present. All of these are in one row:
    - monotherapy: 12.8 % (≥6 y) and 11.8 % (2 to <6 y);
    - serious 1.5 % (`combination`, scope serious);
    - study 445-102: 10.9 %, females 16.3 %, males 5.8 %, with hormonal contraceptive 20.5 % and without 13.6 %;
    - study 445-111: 20.0 %, males 32.4 % and females 9.8 %.
  - **Rash: not merged.** There are 30 entries for about 12 facts; Part A counted 27.
    - Each 445-102 rate appears **three times**:
      - "IVA/TEZ/ELX: 16.3% (combination)" at 0.67;
      - "IVA/TEZ/ELX-treated patients: 16.3% (**unstated; product**)" at 0.67;
      - "females / -: 16.3% (unstated; product)" at 0.33.
    - Each 445-111 rate appears **four times**. For 20.0 %:
      - "patients aged 2 to less than 6 years / IVA/TEZ/ELX in combination with ivacaftor" (combination);
      - "paediatric patients aged 2 to less than 6 years / …" (combination);
      - "2 to less than 6 years (study 445-111) / -" (unstated; product);
      - "patients aged 2 to less than 6 years / -" (unstated; product).
    - The "-treated patients" fold (goal 5) does not happen, because the two wordings carry different regimen types
      (`combination` against `unstated`). The `unstated` ones are attributed `product`.
    - So 13 IVA/TEZ/ELX rates still sit on the row as Kalydeco's own.
  - **Rash: studies not apart.**
    - `study` is set to 445-111 on some of the 445-111 entries.
    - It is never set on the 445-102 entries. The label names the study in the first sentence ("In study 445-102, the
      incidence of rash events…") but not in the sex and contraceptive sentences that follow.
    - The case goal 5 named is still there:
      - bare "males / -: common 5.8%" (445-102);
      - "males / IVA/TEZ/ELX in combination with ivacaftor: very common 32.4%" (445-111, with no study set);
      - so two rates from two studies under "males".
  - **Transaminase: merged and nothing lost against the contexts, which is fixed for what was extracted.**
    - These are now in the row:
      - Table 5 per age group (27.8, 11.1, 8.3, 4.2, 15.0, 2.5, 14.7 %), which Part A had missing;
      - monotherapy ≥6 y "> 8, > 5 or > 3 × ULN was 3.7%, 3.7% and 8.3%";
      - serious 1.8 %;
      - IVA/TEZ/ELX 10.9 %;
      - 445-106 (10.6, 1.5, 0 %) and 445-111 (8.0, 2.7, 1.3 %), each with its study.
    - **Still missing:**
      - the 445-102 thresholds "1.5%, 2.5%, and 7.9%";
      - TEZ/IVA "0.2%, 1.0%, and 3.4%" (p15).
      - These have no context at all in the snapshot, so they are extraction losses, not summary losses.
    - **Still triplicated:** "transaminase elevations were similar between treatment with ivacaftor (15.0%)" is entered
      under "paediatric patients", "paediatric patients in placebo-controlled studies" and "paediatric patients
      receiving ivacaftor as monotherapy".
- **The transaminase wordings make one generic row beside ALT and AST: not fixed.**
  - `maximum transaminase (ALT or AST) → Transaminase elevations (ALT or AST)` is still a separate row (agreement 0.33,
    null headline) beside `Transaminase elevations`.
  - Its entries are "patients aged 6 to less than 12 years: 10% / 1.4% / 4.3% (**unstated; product**)". That is the
    TEZ/IVA study 661-113 ("1.4%, 4.3%, and 10.0%"), so the entries are also mis-attributed: they should be
    `combination` [tezacaftor].
  - ALT increased and AST increased are separate `combination` rows, which is right.
- **Outvoted entries are flagged: no entry on this label is flagged.**
  - `outvoted` is false on all Kalydeco entries.
  - The flag works elsewhere: 1,176 of 147,779 entries in the snapshot carry it.
  - The look-alike entries here (Rash ×3/×4, CPK 10.4 % ×2, Transaminase 15 % ×3) are not vote losers. They come from
    wording and regimen typing, so the flag does not separate them.
  - I cannot show a Kalydeco entry that should carry the flag and does not.
- **The 15 bandless monotherapy rows, left for Part C.** They are Rhinitis (common), Depression (not known), Ear pain,
  Ear discomfort, Tinnitus, Tympanic membrane hyperaemia, Vestibular disorder (common), Ear congestion (uncommon),
  Sinus congestion, Pharyngeal erythema, Breast mass (common), Breast inflammation, Gynaecomastia, Nipple disorder and
  Nipple pain (uncommon).
  - All 15 are `product` (right) with a null headline.
  - Each has a single unbanded `unstated` table context.
  - Their entries are typed `unstated` although the caption says "observed with ivacaftor monotherapy". With the 11
    banded monotherapy rows, that makes 26 caption-typed entries, also Part C.

### Counts

- **44 rows, all reactions:**
  - 26 unmarked monotherapy rows, 14 footnoted, 2 ^, 2 others.
  - **23 correct (+15 Part C), 2 wrong or duplicate, 0 missed.**
- **Correct (23):**
  - 10 monotherapy rows with the right very-common headline: URTI, Nasopharyngitis, Headache, Oropharyngeal pain,
    Nasal congestion, Abdominal pain, Diarrhoea, Transaminase elevations, Rash and Bacteria in sputum. All are
    `derived` from the summary percentages, which match the table.
  - The 11 fixed marked rows.
  - Liver injury and Total bilirubin increase.
- **Wrong or duplicate (2), both unchanged:**
  - `maximum transaminase (ALT or AST)`: it duplicates Transaminase elevations and is TEZ/IVA data.
  - `lenticular opacity`: "One patient had an adverse event of lenticular opacity", under the IVA/TEZ/ELX heading.
    It is not a stated reaction.
- **Wrong attribution (5):** Influenza, Hypoglycaemia, Increased creatine phosphokinase, maximum transaminase and
  lenticular opacity. All five are `product`; all should be `combination`.
- **Wrong headline (4, +15 Part C):**
  - Dizziness: common, where the label says very common.
  - Influenza, Hypoglycaemia and CPK: null, where the label says common with IVA/TEZ/ELX.
- **Wrong regimen or scope: 0 (+26 Part C).** These are the caption-typed monotherapy entries.
- **Entry problems (4 rows):**
  - Rash: 13 IVA/TEZ/ELX rates as `unstated; product`, 30 entries, the 445-102 study not set, and the bare "males".
  - Transaminase elevations: 15 % ×3; the 445-102 and TEZ/IVA thresholds were never extracted.
  - Increased CPK: "IVA/TEZ/ELX-treated patients: 10.4% (unstated; scope other; **product**)" beside the correct
    `combination` 10.4 %.
  - maximum transaminase: 661-113 typed `product`.

## 3. Rybelsus (oral semaglutide), EMEA/H/C/004953, p7–10

### Specific points

- **The six p9 headlines are not back, as expected.** They are Part C. Each null is wrong against the label (image p9;
  the "Common" and "Uncommon" columns):

  | Row | Band in Table 1 |
  |---|---|
  | Flatulence | common |
  | Fatigue | common |
  | Increased lipase | common |
  | Increased amylase | common |
  | Cholelithiasis | uncommon |
  | Weight decreased | uncommon |

- **The other 12 null headlines** (18 nulls in all; 27 of 45 rows are filled):
  - **Right (11).** Burning skin sensation, Pain of skin, Paraesthesia and Sensitive skin (manifestations of
    dysaesthesia); Ileus and Small intestinal obstruction (footnote f PTs); Rash and Urticaria (footnote c); Retinal
    photocoagulation and Vitreous haemorrhage (composite parts); and Treatment with intravitreal agents, which is
    rejected and is a treatment, not an event.
  - **Diabetes-related blindness: right. This revises Part A's call.**
    - The band in footnote b, "diabetes-related blindness (uncommon)", is followed at once by "Frequency is based on
      the cardiovascular outcomes trial with subcutaneous semaglutide".
    - So it is another product's rate, like the composite's own band. Under the same rule I apply to Diabetic
      retinopathy complications (below), it should not be a Rybelsus headline.
    - The band is in no entry, though, as an `other_product` rate, so I count an entry problem.
- **GLP-1 class statement is `class`: not fixed.**
  - The one class sentence in 4.8 is "Increased heart rate has been observed with GLP-1 receptor agonists" (p10).
  - It still leaves no trace: there is no `class` row or entry, and no p10 context for Increased heart rate at all.
  - The row is `product`, uncommon, from Table 1. That is right, because the table lists it for Rybelsus.
  - The immunogenicity sentence ("medicinal products containing proteins or peptides") concerns antibodies, not a
    reaction.
  - No other class statement appears in 4.8.

### Counts

- **45 rows:** 32 reactions, 12 manifestations, 1 grouping, the same as Part A. **33 correct (+6 Part C), 4 wrong,
  0 missed.**
- **Wrong (4), unchanged:**
  - `Anti-semaglutide antibodies`, uncommon from "low (0.5%)";
  - `Diabetic retinopathy`, common from 4.2 %;
  - the grouping `adverse events related to diabetic retinopathy`, common from 4.2 %. The label's words are "adverse
    events related to diabetic retinopathy were reported in similar proportions in subjects treated with semaglutide
    (4.2%) and comparators (3.8%)";
  - `Treatment with intravitreal agents`, rejected.
- **Missed: 0.**
  - Part A had "Hypoglycaemia when used with other oral antidiabetic products" (common) as missed.
  - Its band is now on the merged row as "- / -: common (unstated; product)", so it is not lost.
  - But the condition is gone (see regimen below).
- **Wrong attribution: 0.**
- **Wrong headline (1, +6 Part C): Diabetic retinopathy complications, common. Not fixed.**
  - Footnote b: "Frequency is based on the cardiovascular outcomes trial with subcutaneous semaglutide".
  - Its entry is still "insulin-treated patients with known diabetic retinopathy / subcutaneous semaglutide: common 3%
    (**alone; product**)".
  - The 0.67 `unstated` reading of the same rate folded into this `alone` one (goal 5's fold), so the other-product
    rate is now typed as Rybelsus alone.
- **Wrong regimen or scope (2), unchanged:**
  - **Hypoglycaemia:**
    - The headline is "very common" with no regimen. The label says "Hypoglycaemia when used with insulin or
      sulfonylurea", very common, and "…when used with other oral antidiabetic products", common.
    - The two bands are now both entries, but both are `unstated`, with no partners.
    - Not counted correct, as in Part A.
  - **Dysaesthesia:** the 2.1 % and 5.2 % entries are scoped `other`, but they are all-severity rates ("Events related
    to a clinical picture of altered skin sensation … were reported in 2.1% and 5.2%").
- **Entry problems (7 rows):**
  - Nausea, Diarrhoea and Vomiting:
    - each PIONEER PLUS rate is still entered twice, as "PIONEER PLUS semaglutide" and "PIONEER PLUS semaglutide
      25 mg" (or 50 mg);
    - both copies carry the same dose, so they differ only in wording.
  - **Acute pancreatitis:**
    - The SOUL rate is now "uncommon 0.4%", which is the right band (Part A had "rare 0.4%").
    - But it still has no trial named, and it is "0.4% for semaglutide and 0.4% for placebo".
    - The phase 3a "< 0.1%" that supports the table's rare band is still not an entry.
    - PIONEER 6 "0.1%" is uncommon, with the trial as treatment.
  - **Hypoglycaemia:**
    - The severe rate with insulin, 1.1 %, is now present (`combination` [insulin], severe), which is fixed.
    - The severe rate "< 0.1%" with sulfonylurea is still present.
    - **Still missing:** "Few episodes (0.1% of subjects …) were observed with semaglutide in combination with oral
      antidiabetics other than sulfonylurea".
  - Diabetic retinopathy complications: the subcutaneous rate is typed `alone; product`.
  - Diabetes-related blindness: the footnote's uncommon band is in no entry.
- **Name, unchanged:** `Gastro-oesophageal` is cut at the page break (it should be "Gastro-oesophageal reflux disease").
  I counted it correct with a name defect.

---

## Totals

| Label | Rows | Correct | Wrong or duplicate | Missed | Wrong attribution | Wrong headline | Wrong regimen or scope | Entry problems |
|---|---|---|---|---|---|---|---|---|
| Ibrance | 60 | 57 | 3 | 0 | 0 | 0 | 10 | 1 |
| Kalydeco | 44 | 23 (+15 Part C) | 2 | 0 | 5 | 4 (+15 Part C) | 0 (+26 Part C) | 4 |
| Rybelsus | 45 | 33 (+6 Part C) | 4 | 0 | 0 | 1 (+6 Part C) | 2 | 7 |
| **Total** | **149** | **113 (+21)** | **9** | **0** | **5** | **5 (+21)** | **12 (+26)** | **12** |

How the columns overlap:
- On Kalydeco, wrong attribution and wrong headline overlap on Influenza, Hypoglycaemia and CPK. The other two
  wrong-attribution rows are the two wrong rows.
- On Rybelsus, Hypoglycaemia is counted under regimen, not headline.
- The 3 wrong Rybelsus rows that carry a band (antibodies, retinopathy and its grouping) are counted as wrong rows only.

## Against Part A (same three labels)

| Label | Part A (v8) | Part B (v10) | Verdict |
|---|---|---|---|
| Ibrance | 58 rows: 57 correct, 1 duplicate, 10 regimen, ~30 entry | 60 rows: 57 correct, 3 duplicates, 10 regimen, 1 entry | **Better on entries** (grade bands, zeros, febrile neutropenia 1.7 %, main-regimen typing). Slightly worse on rows: 2 new "(laboratory)" duplicates, and shadowing drops Table 4's creatinine Grade 4 0.2 %. The phantom `alone` ≥20 % entries remain. |
| Kalydeco | 10 correct, 16 wrong attribution, 18 wrong headline, ~20 entry | 23 correct (+15 Part C), 5 wrong attribution, 4 wrong headline (+15), 4 entry | **Much better** on attribution: 11 of the 14 marked rows are now `combination` with the right scoped band, and the spurious product entries are gone. Rash has no rate lost, and the Table 5 transaminase rates are back. **The same** on Dizziness, the generic transaminase row, lenticular opacity and the bandless rows. **Worse** on Rash duplication (30 entries, against 27). |
| Rybelsus | 32 correct, 4 wrong, 1 missed, 8 wrong headline, 7 entry | 33 correct (+6 Part C), 4 wrong, 0 missed, 1 wrong headline (+6), 7 entry | **About the same.** The other-OAD hypoglycaemia band, severe hypoglycaemia with insulin and the pancreatitis band are fixed. The retinopathy other-product rate is now typed `alone` by the fold. The class statement still leaves no trace. One headline moved by my rubric change (blindness), not by the build. |

Part A's Kalydeco figures under the Part B rubric (scoped headline expected on combination rows) would be 14 headlines
right of 44 (Part A itself reported 26), against 25 now.

## Shares

"Strict" counts the Part C deferrals as wrong. "Part B view" leaves them out of the denominator.

| | Attribution right | Headline right (strict) | Headline right (Part B view) |
|---|---|---|---|
| All rows | 144 / 149 (96.6 %) | 119 / 149 (79.9 %) | 119 / 128 (93.0 %) |
| `product` rows | 131 / 136 (96.3 %) | 106 / 136 (77.9 %) | 106 / 115 (92.2 %) |

| Label | Attribution right | Headline right (strict) | Headline right (Part B view) |
|---|---|---|---|
| Ibrance | 60 / 60 | 60 / 60 | 60 / 60 |
| Kalydeco | 39 / 44 | 25 / 44 | 25 / 29 |
| Rybelsus | 45 / 45 | 34 / 45 | 34 / 39 |

How headline right is counted:
- Rows with a right band, or a rightful null, count as right. That includes duplicate rows whose band is right.
- Rows that should carry no band but do (the 3 Rybelsus non-ADR rows) count as wrong, and so does Rybelsus
  Hypoglycaemia (its headline needs its regimen).
- Kalydeco's 13 `combination` rows are counted as right on both shares.

## Patterns still open, ranked by cost

1. **Typed regimens beaten by `unstated; product` prose readings of another regimen's rate** (Kalydeco CPK, the 13
   Rash rates and the 661-113 transaminase rates; Rybelsus retinopathy as `alone`).
   - A sentence that names "ivacaftor/tezacaftor/elexacaftor-treated patients" or "tezacaftor/ivacaftor" should type
     the rate `combination` whatever the run said. "Subcutaneous semaglutide" should be `other_product`.
   - Until it does, the "-treated" fold cannot merge, because the regimen keys differ.
   - The "unstated folds into alone" rule should not fire when the treatment names another product.
2. **A stated table band still loses to a derived one** (Kalydeco Dizziness). Goal 2's first rule did not reach this
   row.
3. **Cross-page footnote marks** (Kalydeco Influenza†, Hypoglycaemia†: mark on p13, footnote on p14). This is Part C,
   but name it there.
4. **The shadow rule removes real Table 4 rates** (Ibrance Blood creatinine Grade 3/4). A column-typed Table 5 context
   is another table, not a competing reading of the same cell. Shadow only within the same table, or the same
   `tableLocation` prefix.
5. **Variant fold misses**:
   - a "(laboratory)" suffix (Ibrance ×2);
   - "maximum transaminase (ALT or AST)" against "Transaminase elevations" (Kalydeco);
   - "ILD/pneumonitis" split three ways (Ibrance);
   - PIONEER PLUS with and without its dose in the treatment (Rybelsus).
6. **Study not carried to follow-on sentences** (Kalydeco 445-102 sex and contraceptive rates). The bare "males" still
   holds two studies' rates.
7. **Class statements leave no trace** (Rybelsus GLP-1 heart rate). If no context is extracted for the class sentence,
   this is an extraction gap, not a summary one.
8. **Unchanged small items:**
   - the phantom Ibrance `alone` ≥20 % entries;
   - the Ibrance creatinine 97.4 %;
   - the Rybelsus non-ADR rows (antibodies, 4.2 % retinopathy AEs);
   - Kalydeco lenticular opacity;
   - the Rybelsus name cut at the page break.

STATUS: DONE
