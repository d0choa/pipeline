# Reading batch A: Part A rebuild (logic v8) against the PDFs, section 4.8 (5 labels)

Reader A: Keytruda, Thalidomide BMS, Kyinsu, Onbrez, Afstyla.

**Method.** I rendered the 4.8 pages of each PDF to PNG with pypdfium2 (pts venv, scale 1.6) and read the tables from
the images: Afstyla p7, Onbrez p6–7, Kyinsu p10–11, Thalidomide p12–15, Keytruda p16–25. I read the prose from the
packet texts. For Keytruda's second SmPC (subcutaneous formulation, pp179–189) I used the packet text. Its Table 2 is
the same as SmPC 1's, plus one row: "injection site reaction§" in the chemotherapy column, p184. On the images every
band sits clearly in its column, so no column is uncertain. The packets list a row's entries only when it has more than
one or a scoped one. A row's single entry is therefore invisible here, and I could not check it (Onbrez prose
percentages, Kyinsu component bands, Onbrez tremor dose).

Counts follow plan 2d. "Correct" means a real ADR of this medicine with the right attribution and the right headline.
Manifestation and grouping rows are counted on their own. Rows the judge rejected are counted as wrong.

---

## Keytruda (EMEA/H/C/003820): 284 rows (268 product, 15 combination, 1 other_product)

**~276 correct, 4 wrong or duplicate, ~4 missed.** There are about 140 manifestation rows from the ⁎ footnote list
(p21), all tagged correctly as `product`.

- **Monotherapy headlines.** The Monotherapy column of Table 2 has 104 terms (105 with "atrial fibrillation" inside
  "cardiac arrhythmia (including atrial fibrillation)"). The design counts 106. Every one of them has a row, and every
  headline matches the Monotherapy band. Some I checked where the columns differ:
  - hypertension is common (Monotherapy), not very common (TKI column);
  - insomnia is common, not very common (chemotherapy column);
  - alopecia is common;
  - amylase increased is uncommon;
  - sarcoidosis is uncommon, not rare;
  - pneumonia is common.
- **Chemotherapy column.** It gives no headline to any row with a Monotherapy band. The two exceptions, febrile
  neutropenia and urinary tract infection, are listed below.
- **Lymphocytes decreased: right.** No headline. The entries are 9.9% Grade 3–4 `alone`, 31.7% Grade 3–4
  `combination [chemotherapy, RT, CRT]` and 12.3% `combination [axitinib, lenvatinib]`. All the other lab-shift rows
  (sodium, potassium, glucose, …) also have no headline and correct Grade 3–4 entries for all three regimens.
- **Sjogren's syndrome: right.** One row, rare, with entries for all three columns.
- **Combination rows.** These are by design step 3 and are right: lipase increased, very common with axitinib or
  lenvatinib (TKI column), and dysphonia, PPE syndrome, proteinuria, stomatitis and weight decreased, very common
  derived from "(28%)…" in the TKI summary, all with `headline regimen` "with axitinib or lenvatinib". Acute kidney
  injury (chemotherapy column only) is common "with chemoradiotherapy or chemotherapy or radiation". That regimen name
  is a reordered list, but it is correct. Cholesterol increased, triglycerides increased, INR increased and haemoglobin
  increased have only Grade 3–4 rates, so no headline is right. The injection-site manifestations (p184 footnote §,
  subcutaneous formulation with chemotherapy) are `combination`.

**Wrong attribution (4):**
- **#261 urinary tract infection**: `product`, very common. In Table 2, UTI sits only in the "In combination with
  axitinib or lenvatinib" column (Very common row, p17/p181). It should be `combination` with headline "very common,
  with axitinib or lenvatinib". The row's `- / -: very common (unstated; product)` entry comes from SmPC 2's table
  text, where the columns are lost.
- **#93 febrile neutropenia**: `product`, common. It is only in the chemotherapy column ("febrile neutropenia,
  leukopenia, lymphopenia", Common). It should be `combination` with headline "common, with chemotherapy…". The design
  names this exact event as one the default view should hide. The cause is the same as UTI: an `unstated product` entry
  from p181.
- **#145 injection-site reactions**: `product`, no headline. The label says "safety profile of KEYTRUDA solution for
  injection in combination with platinum doublet chemotherapy … additional adverse reaction of injection-site
  reactions (2.4% in the subcutaneous pembrolizumab arm)". The table puts it in the chemotherapy column (p184). It
  should be `combination` with "common, with chemotherapy", like its four manifestations (#273–276), which are tagged
  `combination`.
- **#284 elevated liver enzymes**: `other_product`. The heading is "Elevated liver enzymes when pembrolizumab is
  combined with axitinib in RCC", so the row should be `combination` [axitinib], or no row at all, since ALT and AST
  carry the rates.

**Wrong headline (3):** UTI (very common, should be null on a product row or carry the TKI regimen), febrile
neutropenia (common, with no regimen named), and injection-site reactions (null, should be "common, with
chemotherapy").

**Wrong or duplicate (4):**
- #11 "adverse reactions" and #88 "exacerbation": rejected by the judge, correctly.
- #140 "Immune-mediated severe skin reactions" (common, derived from 1.7%) repeats #236 "severe skin reactions". It is
  the prose heading of the same event.
- #235 "severe infusion-related reactions" is the severity form of #144 "infusion-related reaction". It should be a
  scoped entry on #144.

**Missed (~4):** "myocarditis-myositis-myasthenia gravis overlap syndrome" (footnote ¶). Three footnote members have
no row of their own: "immune-mediated pneumonitis", "immune-mediated hepatitis" and "immune-mediated nephritis". They
were probably folded into their parents by eventKey.

**Regimen and scope (~13 rows):**
- **Immune-mediated section rates typed `unstated`, not `alone`.** The section opens "Data for the following
  immune-mediated adverse reactions are based on patients who received pembrolizumab across four doses (2 mg/kg …
  200 mg every 3 weeks)", which is the monotherapy pool. The affected rates are pneumonitis 4.2%, colitis 2.1%,
  hepatitis 1.0%, adrenal insufficiency 1%, hypophysitis 0.7%, hyperthyroidism 5.2%, hypothyroidism 12.3% and
  immune-mediated severe skin reactions 1.7%. Only nephritis 0.5% is `alone`, because its sentence repeats "as
  monotherapy". None of these headlines changes, because the table gives the Monotherapy band.
- **Hypothyroidism 24.7%.** The label says "pembrolizumab as neoadjuvant treatment and in combination with radiation
  therapy with or without concomitant cisplatin for adjuvant treatment". The entry is typed `pooled [cisplatin]`,
  attribution `product`. It should be `sequence` (or `combination`) [radiation therapy, cisplatin] with attribution
  `combination`.
- **"All Grade 1 or 2" scoped `other`.** These rates cover all grades and should be scoped `all`: hypothyroidism cHL
  17% ("all of which were Grade 1 or 2"), adjuvant 18.5% ("the majority of which were Grade 1 or 2"), HNSCC + platinum
  and 5-FU 15.2%, and hyperthyroidism adjuvant 11%, which appears four times, three of them scoped `other`.
- **Injection-site 2.4%.** Typed `alone` and scoped `other` ("which were all Grade 1"). It should be `combination`
  [platinum doublet chemotherapy], scope `all`.

**Entry problems:**
- **ALT increased.** The entry "pembrolizumab monotherapy: common 9.9% (alone; scope grade 3-4)" is wrong. The label
  gives "3.1% for ALT increased"; 9.9% is lymphocytes decreased. AST 2.9% and the other lab entries are right.
- **Missing Grade breakdowns from the immune-mediated prose:**
  - pneumonitis: "Grade 2, 3, 4 or 5 cases in 143 (1.9%), 81 (1.1%), 19 (0.2%) and 9 (0.1%)";
  - colitis: 0.6%, 1.1%, 0.1%;
  - hepatitis: 0.2%, 0.7%, 0.1%;
  - nephritis monotherapy: 0.1%, 0.2%, <0.1%.

  Adrenal insufficiency, hypophysitis and hyperthyroidism do have theirs.
- **Missing metastatic rates on #131.** The immune-mediated adverse reactions row has the adjuvant 37% and 9%, but
  not "25% all Grades and 6% for Grades 3-5 in the metastatic setting".
- **Entries the label does not state.** UTI and febrile neutropenia each have a `- / -: … (unstated; product)` entry.
- **Duplicate entries everywhere.** One rate appears 2–4 times, once per treatment or population wording: "(n=909)"
  vs none, "pembrolizumab in combination with axitinib or lenvatinib" vs "In combination with axitinib or lenvatinib",
  and paediatric entries with and without the dose. Examples are hypothyroidism (24 entries for about 12 distinct
  rates), hyperthyroidism 11% ×4 and colitis CRC ×3. About 40 rows are affected. This costs no correctness, but the
  table is hard to read.

---

## Thalidomide BMS (EMEA/H/C/000823): 96 rows (82 product, 14 combination)

**92 correct, 4 duplicate, ~3 missed.** Of these, 11 are manifestations: 4 of allergic reactions, 2 of viral
infections, 4 of PRES and cerebrovascular event. There are 3 groupings and 1 manifestation, amenorrhea.

- **studiedWith "with melphalan and prednisone": right.** The label says "Table 3 … with thalidomide in combination
  with melphalan and prednisone and from post marketing use". `hasDrugAloneData = False` is right. The Table 3 rows
  carry no `headline regimen`, which is right: MPT is the main regimen.
- **MPT bands: all right against the image (p12–13).** The bands are:
  - very common: neutropenia, leukopenia, anaemia, lymphopenia, thrombocytopenia, peripheral neuropathy, tremor,
    dizziness, paraesthesia, dysaesthesia, somnolence, constipation, peripheral oedema;
  - common: pneumonia, AML, confusional state, convulsions, cardiac failure, bradycardia, DVT, PE, ILD, vomiting, rash,
    renal failure and the rest;
  - uncommon: MDS, MI, AF, AV block, intestinal obstruction;
  - not known: the post-marketing (†) rows.

  Febrile neutropenia and pancytopenia (common †, "from post-marketing experience … not seen in the pivotal study")
  keep their printed band, which is right.
- **Dexamethasone events: right.** Fourteen rows are `combination` with "with dexamethasone" and the band from "led to
  the very common adverse reaction of fatigue; common … transient ischaemic event, syncope, vertigo …; and uncommon …
  bronchitis". The fifteenth, **syncope (#71)**, is `product` with "common, with dexamethasone". That follows design
  step 3: the main-regimen sentence "most clinically important adverse reactions associated with … melphalan and
  prednisone or dexamethasone include … syncope" names it without a band. I count it correct. The design's "15
  dexamethasone events hidden by default" is therefore 14, and syncope shows in the default view.
- **Grade 3–4 percentages: right.** All five Table 4 rates (42.7, 25.8, 13.7, 12.1, 11.3%) are entries scoped
  `grade 3-4`, `combination [melphalan, prednisone]`, and none is a headline. The entry attribution `product` under a
  `combination` regimen type is consistent with MPT being the main regimen.

**Wrong attribution: 0. Wrong headline: 0.**

**Duplicate (4):**
- #34 "Hearing impaired or deafness" (agr 0.33) next to #20 Deafness and #33 Hearing impaired. By the
  compound-term rule the whole should be the `grouping`, not a second `reaction`.
- #47 "Menstrual disorders including amenorrhea" repeats #46 "Menstrual disorders" (grouping).
- #67 "severe skin reactions" (grouping, from the p12 summary) repeats #65 "Severe cutaneous reactions" (grouping,
  p14).
- #63 "Reversible posterior leukoencephalopathy syndrome (RPLS)", no headline, repeats #57 PRES. The label treats them
  as one event: "PRES/RPLS".

**Missed (~3):** "The risk of intra-uterine death or severe birth defects, primarily phocomelia, is extremely high"
(Teratogenicity, p14) gives no row. "Severe infections (e.g. fatal sepsis including septic shock)" gives no
sepsis or septic shock manifestations.

**Regimen and scope (1):** Peripheral neuropathy has a second entry "very common (unstated; scope other)" from
"Peripheral neuropathy is a very common, potentially severe, adverse reaction". That rate is not severity-restricted,
so its scope should be `all`. It also duplicates the table entry.

**Entry problems:**
- **Grade 3–4 entries doubled.** Each Table 4 rate is held twice, once as treatment "melphalan, prednisone,
  thalidomide (MPT)" and once as "MPT (n = 124)". That affects 5 rows.
- **MP comparator rates not held.** "MP (n = 193) … 57 (29.5) … 32 (16.6) …" should be `comparator` entries (5 rows).
  This is minor.

---

## Kyinsu (EMEA/H/C/006279): 37 rows (32 product, 5 component)

**35 correct, 1 wrong attribution (and its headline), 1 duplicate, 0 missed.** That includes 1 grouping
("gastrointestinal adverse reactions") and 2 manifestations (lipoatrophy and lipohypertrophy of lipodystrophy).

- **The five semaglutide rows are right.** Angioedema⁸ and intestinal obstruction⁸ ("From post-marketing adverse
  reaction reports of monotherapy with subcutaneous semaglutide"), and delayed gastric emptying⁷, increased lipase⁷ and
  increased amylase⁷ ("observed in phase 3a studies with monotherapy with subcutaneous semaglutide") are all
  `component` with no headline.
- **Icodec/semaglutide table rows are right.** They are `product` with the right band (image p10–11): hypoglycaemia,
  nausea and diarrhoea very common; vomiting, abdominal pain, GERD, heart rate increased and the others common; acute
  pancreatitis, cholelithiasis, dysgeusia, injection site reaction and peripheral oedema uncommon; lipodystrophy and
  cutaneous amyloidosis rare; NAION very rare.

**Wrong attribution (1), wrong headline (1):**
- **#4 Anaphylactic reaction**: `product`, rare. The table prints "Anaphylactic reaction⁷" in the Rare column, and
  footnote 7 is "Adverse reactions observed in phase 3a studies with monotherapy with subcutaneous semaglutide". The row
  should be `component` with no headline, like the other footnote-7 rows. It is the sixth component row, missed.

**Duplicate (1):** #30 "Non-arteritic anterior ischaemic optic neuropathy (NAION)" (no headline, p12) repeats #29.
Row #29 is also misnamed "Non-arteritic anterior ischaemic", because the table cell breaks across pages 10 and 11 ("…
ischaemic" / "optic neuropathy (NAION)"). The p12 prose behind #30 is a component statement: "exposure to
semaglutide, a mono-component of Kyinsu … approximately two-fold increase in the relative risk of developing NAION".
It belongs as a `component` entry on #29.

**Class statements:** "Increased heart rate has been observed with GLP-1 receptor agonists" (p13) has no `class` entry
on #21 heart rate increased, so it is missed. The label makes no insulin class statement, and lipodystrophy ("may
occur at the injection site") is not worded as a class statement.

**Regimen and scope (1 row):**
- **Diabetic retinopathy complications.** The entry "insulin-treated patients with known diabetic retinopathy /
  subcutaneous semaglutide: common 3% (alone; product)" and its twin "patients with type 2 diabetes with high
  cardiovascular risk / -: 3% (unstated; product)" come from "A 2-year clinical study with subcutaneous semaglutide …
  (3.0%) compared to placebo (1.8%)". They are semaglutide alone: one entry, `component`.

**Entry problems:**
- **Diabetic retinopathy.** The entry above is wrong as described. The label's own fixed-combination rates are missing:
  "adverse events related to diabetic retinopathy were reported in 9.3% of participants treated with insulin
  icodec/semaglutide and 8.1% … comparators", and 5.2% vs 3.8% in participants without retinopathy at baseline.
- **Acute pancreatitis** has a second entry "uncommon (unstated; component)". The table cell has no footnote, so the
  label does not state this.
- **Nausea, diarrhoea and vomiting.** Each subgroup rate is held twice, once `alone` with treatment
  "insulin icodec/semaglutide" and once `unstated` with no treatment. The basal-bolus comparison is missing: "nausea was
  21.8% … diarrhoea was 12.6% … vomiting was 10.0%". So are the comparator arms (semaglutide 11.5/12.4/6.5%; icodec
  3.9/7.3/2.6%), which would be `component` / `comparator` entries.
- **Hypoglycaemia.** The 3.5% and 7.1% "severe or clinically significant" rates are rightly scoped. The basal-bolus
  study's "10.0% vs. 58.5%" is missing.

---

## Onbrez Breezhaler (EMEA/H/C/001114): 27 rows (27 product)

**26 correct, 1 duplicate, 0 missed.** That includes 1 manifestation, throat irritation.

- **Table 1 bands: all right (image p7).** "Diabetes mellitus and hyperglycaemia" and "Pruritus/rash" split into
  parts, each common.
- **Dose rule: the one null is right.** Table 1 is the label's own COPD safety database, so its bands are the headline.
  Tremor's only rate is "At 600 microgram once daily … An additional adverse reaction was tremor (common)". That dose is
  above the recommended 150/300 microgram, so tremor rightly has no headline. No other row takes a band from 600
  microgram. Tremor's single entry is not in the packet, so I could not check that it carries dose 600 and band
  common.

**Duplicate (1):** #14 "Oropharyngeal pain" (agr 0.33) repeats #15 "Oropharyngeal pain including throat irritation",
the table term. #25 "Throat irritation" is a correct manifestation of #15.

**Wrong attribution: 0. Wrong headline: 0. Regimen or scope: 0.**

**Entry problems (1, plus one unverifiable):**
- **Cough has a single entry.** The label gives three things: the band common, "cough (8.2%)" at recommended doses,
  and the post-inhalation cough "on average 17 to 20% of patients experienced a sporadic cough … within 15 seconds
  following inhalation". At least one of them is not held.
- **Unverifiable.** The summary percentages "nasopharyngitis (14.3%), upper respiratory tract infection (14.2%) …
  headache (3.7%) and muscle spasms (3.5%)" leave no second entry either. They are held only if they share the table
  entry.

---

## Afstyla (EMEA/H/C/004075): 28 rows (12 product, 16 class)

**27 correct, 1 wrong attribution, 0 missed.**

- **Class paragraph: right.** "Hypersensitivity or allergic reactions (which may include angioedema, … wheezing) have
  been observed rarely with the use of factor VIII products and may in some cases progress to severe anaphylaxis
  (including shock)". All 15 named manifestations plus "shock" are `class` with no headline, so they are out of the
  default view. Chills and hypersensitivity, which are also table rows, are `product` with their table band. Each also
  carries a `class` "rare" entry, which is right.
- **The 11 table rows are `product` with the right band (image p7):** FVIII inhibition, hypersensitivity, dizziness,
  paraesthesia, rash, pyrexia (common); erythema, pruritus, injection site pain, chills, feeling hot (uncommon).

**Wrong attribution (1):** #1 Anaphylaxis is `product`. Its only source is the class sentence ("may in some cases
progress to severe anaphylaxis"), and its own entry says `class`. It should be `class`, out of the default view. The
null headline is right.

**PUP and PTP rates (FVIII inhibition):**
- **Entries.** The rows are "uncommon (PTPs)*" and "very common (PUPs)*". The PTP rate is held twice, as
  "previously-treated patients (PTPs)" and "previously-treated patients", and those two entries were not merged.
- **Headline.** It is uncommon, from PTPs. That is right for the label's studied population ("completed clinical
  studies in previously treated patients").
- **Disputed.** The footnote on both bands reads "*Frequency is based on studies with all FVIII products which
  included patients with severe haemophilia A". Read strictly, both rates are class rates, so their entries should be
  `class` and the headline null. The row stays `product` through "inhibitors … may occur … including with AFSTYLA". I
  have not counted this as wrong, but the rule needs a decision.

**Entry problems (1):** the PTP duplicate.

---

## Totals

| Label | Rows | Correct | Wrong or duplicate | Missed | Wrong attribution | Wrong headline | Wrong regimen or scope | Entry problems |
|---|---|---|---|---|---|---|---|---|
| Keytruda | 284 | ~276 | 4 (2 judge-rejected, 2 dup) | ~4 | 4 | 3 | ~13 rows | ~9 rows (+ ~40 rows of unmerged duplicates) |
| Thalidomide BMS | 96 | 92 | 4 | ~3 | 0 | 0 | 1 | 10 rows (5 doubled Grade 3–4, 5 missing MP comparator) |
| Kyinsu | 37 | 35 | 1 | 0 (1 class entry) | 1 | 1 | 1 | 6 rows |
| Onbrez | 27 | 26 | 1 | 0 | 0 | 0 | 0 | 1 (+1 unverifiable) |
| Afstyla | 28 | 27 | 0 | 0 | 1 | 0 (1 disputed) | 0 | 1 |
| **Total** | **472** | **~456** | **10** | **~7** | **6** | **4** | **~15** | **~27** |

**Shares:**

| Rows | Attribution right | Headline right |
|---|---|---|
| All 472 rows | 466 (98.7%) | 468 (99.2%) |
| 421 `product` rows | 416 (98.8%) | 417 (99.0%) |

The 5 wrong `product` attributions are Keytruda UTI, febrile neutropenia and injection-site reactions, Kyinsu
anaphylactic reaction, and Afstyla anaphylaxis. The 4 wrong product headlines are Keytruda UTI, febrile neutropenia
and injection-site reactions, and Kyinsu anaphylactic reaction. If the Afstyla FVIII-inhibition footnote is read as a
class rate, add one wrong headline.

## Patterns, ranked by cost

1. **Duplicate SmPC with table text loses the columns, so a combination-only event becomes `product`.** This hit
   Keytruda UTI, febrile neutropenia and injection-site reactions: 3 wrong attributions and 3 wrong headlines, all in
   the default view. The design named febrile neutropenia as hidden by default, and it is not. The p181 contexts have
   one column-typed `combination` context and one `unstated product` context for the same table cell.
   *Fix:* on a page where the event has a regimen-typed context from a multi-column table, an `unstated` context on
   that page does not count as `product` and does not vote. Alternatively, when a second SmPC repeats the first SmPC's
   table, take the first SmPC's column typing.
2. **A footnote component marker missed on one row.** Kyinsu anaphylactic reaction⁷ (1 wrong attribution and headline,
   in the default view). *Fix:* apply the component rule to every table cell carrying a footnote whose text says
   "monotherapy with <own active substance>", not only to the stored `other_product` contexts. Check the count against
   the table, which has six footnote-7/8 cells.
3. **A class-sentence event with no table row is tagged `product`.** Afstyla anaphylaxis (1 row, in the default view).
   The row's only entry is `class`, yet the row is `product`, so the row vote ignores its own contexts. *Fix:* a row
   whose every entry is `class` (or `other_product` or `component`) cannot be `product`. Assert this in the build.
4. **Duplicate rows from term variants** (10 rows across 4 labels):
   - "X including Y" whole vs part (Onbrez oropharyngeal pain, Thalidomide menstrual disorders);
   - "A or B" whole left as a `reaction` (Thalidomide hearing);
   - slash aliases (PRES/RPLS);
   - a cell name cut at a page break (Kyinsu NAION);
   - prose headings and severity forms (Keytruda "Immune-mediated severe skin reactions", "severe infusion-related
     reactions").

   *Fix:* extend the compound-term rule to "including" when the first part equals the whole's stem, and to re-tag an
   "or" whole as `grouping`. Merge "A/B" aliases from the same sentence. Join a table cell cut at a page break with the
   first cell of the next page's same column. Fold "immune-mediated X" and "severe X" into X as an entry with the
   right scope.
5. **Prose regimen and scope typing** (~15 rows, no headline cost on these labels):
   - section-level regimen not carried: Keytruda's immune-mediated section is monotherapy, but its rates are typed
     `unstated`;
   - "all of which were Grade 1 or 2" read as a severity scope;
   - "neoadjuvant … and in combination with radiation therapy" typed `pooled`;
   - a semaglutide-alone study typed `alone` `product` in a fixed combination.

   *Fix:*
   - give the typing pass the section's opening sentence;
   - add a rule that "all/majority … Grade 1 or 2" means scope `all`;
   - type "neoadjuvant … and adjuvant … with" as `sequence`;
   - in a fixed-combination label, a treatment naming one active substance alone is `component`.
6. **Missing or wrong entries in long prose lists:**
   - Keytruda ALT 9.9% took lymphocytes' rate;
   - Grade 2–5 breakdowns missing for pneumonitis, colitis, hepatitis and nephritis;
   - basal-bolus and comparator rates missing (Kyinsu);
   - Onbrez cough rates missing.

   *Fix:* check each entry's percent against the quote, so that "X% for <event>" must be adjacent. Extract "Grade 2,
   3, 4 or 5 cases in … (a%), (b%) …" as scoped entries.
7. **Unmerged duplicate entries** (~45 rows): "(n=…)" suffixes, treatment wording ("In combination with…" vs
   "pembrolizumab in combination with…"), `alone` vs `unstated` with the same percent and population. This makes the
   table harder to read but does not affect correctness. *Fix:* normalise population and treatment by stripping
   "(n=…)" and a leading drug name before grouping, and merge an `unstated` entry into an `alone` entry with the same
   rate and population.
8. **Decision needed: frequency footnotes that cite the class** (Afstyla "*Frequency is based on studies with all FVIII
   products"). Decide whether such a band is `product` or `class`. This label is unaffected either way, except for the
   FVIII inhibition headline.

STATUS: DONE
