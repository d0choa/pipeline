# Ines's open questions: reading of the draws (reader L), 2026-12-19

## Method

I read every drawn row in `ines-questions.md` against the label text in `text/` (pypdfium2 text, one block per page),
reading each cited page and the caption, legend and footnotes around it. I rendered no images for this part: the
footnote markers and column order came out clean in the text. Quotes below are the label's own words.

A note on the draw: §4 says "Drawn from 21", but it lists 20 rows. I read the 20.

---

## 1. Pure symptom descriptions as manifestations (#4)

The question for each row: is the term a reaction the label lists in its own right (keep it as a `manifestation`
of its parent), or only a symptom describing the parent? And is the parent right?

One thing runs through the draw. In 19 of the 20 rows the term is a **member of a composite or "includes" term**:

- "X is a composite term which includes …"
- "'X' combined AE term includes the following PTs: …"
- "Includes reports of …"
- "X (including …)"

These members are MedDRA preferred terms that the label lists by name. They are subtypes of the parent, not symptoms
of it, so keeping them as manifestations of that parent is right. But 18 of the 19 members carry exactly the
parent's band as their headline. The label never gives the member a band; it gives one only to the composite.

| # | product | term → parent | label | ruling |
|---|---|---|---|---|
| 1 | Opdivo | exfoliative rash → rash | p28/p165 footnote c: "Rash is a composite term which includes … rash vesicular, exfoliative rash, dermatitis …"; Rash is very common | right: a member, and the parent is right. The very common is the composite's band |
| 2 | Opdivo | rash erythematous → rash | same footnote c | right (as #1) |
| 3 | Opdivo | neutrophil count decreased → Neutropenia | p36 (Table 20, combinations) footnote a: "Neutropenia includes neutropenia and neutrophil count decreased" | right: a member, the parent is right, and the attribution is combination |
| 4 | Sprycel | eczema → dermatitis | p15 Table 5: "Common … dermatitis (including eczema)" | right |
| 5 | Tecentriq | bronchitis → lung infection | p19 "lung infection^b"; p21 b: "Includes reports of pneumonia, bronchitis, lower respiratory tract infection …" | right |
| 6 | Sprycel | mucositis → mucosal inflammation | p14: "mucosal inflammation (including mucositis/stomatitis)" | right |
| 7 | Tecentriq | rhinorrhoea → nasopharyngitis | p89 am: "Includes reports of nasopharyngitis, nasal congestion and rhinorrhoea" | right: rhinorrhoea is a reported PT pooled into the term, not a description of it |
| 8 | Tecentriq | renal abscess → urinary tract infection | p21 a: "Includes reports of urinary tract infection, cystitis, pyelonephritis … renal abscess …" | right |
| 9 | Opdivo | dermatitis acneiform → rash | footnote c | right |
| 10 | Revlimid | Lymphocyte count decreased → Lymphopenia | p37: "*** Lymphopenia includes PT lymphopenia and lymphocyte count decreased" | right (combination) |
| 11 | Opdivo | facial nerve paresis → autoimmune neuropathy | p27/p164: "Uncommon polyneuropathy, autoimmune neuropathy (including facial and abducens nerve paresis)" | right: a named subtype |
| 12 | Revlimid | Lung disorder → Pneumonia | p29 a: "'Pneumonia' combined AE term includes the following PTs: … Pneumonia viral, Lung disorder, Pneumonitis" | right: a PT of the combined term |
| 13 | Revlimid | Rigors → Influenza like illness syndrome | p32 Table 3: "Influenza like illness syndrome (including pyrexia, cough, myalgia, musculoskeletal pain, headache and rigors)" | **wrong**: the list describes what the syndrome presents as; it is not a list of reported PTs. Rigors appears nowhere else in section 4.8. The row has no headline, so no band is claimed |
| 14 | Revlimid | Polyneuropathy → Peripheral neuropathy | p29 c: "'Peripheral neuropathy' combined AE term includes the following PTs: …" | right |
| 15 | Revlimid | Peptic ulcer haemorrhage → Gastrointestinal haemorrhage | p31 Table 2: "Gastrointestinal haemorrhage (including rectal haemorrhage, haemorrhoidal haemorrhage, peptic ulcer haemorrhage and gingival bleeding)" | right (combination) |
| 16 | Opdivo | white blood cell count decreased → Leucopenia | p36 b: "Leucopenia includes leucopenia and white blood cell count decreased" | right (combination) |
| 17 | Tecentriq | herpes zoster → peripheral neuropathy | p22 o: "Includes reports of neuropathy peripheral, autoimmune neuropathy, … polyneuropathy, herpes zoster, …" | right as the label states it, odd as it is: the label itself puts herpes zoster into this pooled term |
| 18 | Thalidomide BMS | Amenorrhea → Menstrual disorders | p13 Table 3: "Not Known … Menstrual disorders including amenorrhea†"; p7 says the same | right |
| 19 | Opdivo | myalgia → musculoskeletal pain | p165 e: "Musculoskeletal pain is a composite term which includes back pain, bone pain, … myalgia …" | right |
| 20 | Tecentriq | Basedow's disease → hyperthyroidism | p22 j: "Includes reports of hyperthyroidism, Basedow's disease, endocrine ophthalmopathy, exophthalmos." | right |

**Counts:** right 19, wrong 1 (#13), unclear 0.

On the headlines: the 18 rows with a band all carry their parent's band (#13 has none, #18 has "not known"). No row
in the draw has a band of its own on the label.

**Proposed rule (for David):**

1. Keep members of a composite or "includes" term as `manifestation` rows of that parent. The pattern is right
   almost every time.
2. Tell a **syndrome description** apart from a **member list**:
   - Syndrome description: "<syndrome> (including <symptoms>)", "signs and symptoms of", "may present as",
     "presents as", where the parent is a syndrome or reaction and the listed items are its clinical features.
   - For those, make the item a manifestation without a headline, or no row at all.
   - In this draw that changes 1 row of 20.
3. Bigger decision: **a manifestation should not headline its parent's band as its own.** Either leave the member
   headline blank, or keep it and mark it `frequencyCategorySource = parent` so the platform can show it as "within
   <parent>, <band>".
   - As things stand, a reader sees "exfoliative rash: very common" on Opdivo when the label only says the
     composite "rash" is very common.
   - This would touch most of the 1895 headlined manifestation rows. Judging by this draw, nearly all of them carry
     the parent's band.

---

## 2. `placebo_only` without placebo named

The question for each row: does the label say the event was seen only in the placebo or comparator arm?

None of the 11 does. They fall into two groups.

| # | product | term | label | what it is | ruling |
|---|---|---|---|---|---|
| 1 | Mepact | Myelodysplastic syndrome | p7: "the incidence of myeloid malignancy (acute myeloid leukaemia/myelodysplastic syndrome) was the same in patients receiving MEPACT plus chemotherapy as in patients receiving only chemotherapy (2.1%)" | both arms at 2.1%: a comparator rate, and the same rate for MEPACT + chemotherapy | wrong (should be comparator, plus a combination context at 2.1%) |
| 2 | Mepact | Acute myeloid leukaemia | same | same | wrong |
| 3 | Olanzapine | Dystonia (p10, no treatment) | p10 footnote 6: "the incidence of Parkinsonism and dystonia in olanzapine-treated patients was numerically higher, but not statistically significantly different from placebo" | seen with olanzapine, with no rate; the main table also lists Dystonia "Uncommon" | wrong (observed for the drug) |
| 4 | Olanzapine | Parkinsonism (p10, no treatment) | same | seen with olanzapine; the table lists Parkinsonism "Common" | wrong |
| 5 | Olanzapine | Dystonia (p40) | same text in the second SmPC | same | wrong |
| 6 | Mepact | Acute myeloid leukaemia | same as #2 (a duplicate context) | same | wrong |
| 7 | Mepact | Myelodysplastic syndrome | same as #1 (a duplicate context) | same | wrong |
| 8 | Olanzapine | Parkinsonism (p10, "olanzapine-treated patients") | same as #4 | same. The treatment names the drug, yet the context is `placebo_only` | wrong |
| 9 | Olanzapine | Parkinsonism (p40) | same | same | wrong |
| 10 | Rybelsus | Diabetic retinopathy | p10: "adverse events related to diabetic retinopathy were reported in similar proportions in subjects treated with semaglutide (4.2%) and comparators (3.8%)" | 3.8% is the comparator arm's rate; the drug's rate is 4.2% | wrong as `placebo_only`. The rate itself is right as a comparator context |
| 11 | Olanzapine | Dystonia (p10, "olanzapine-treated patients") | same as #3 | same | wrong |

**Counts:** right 0, wrong 11, unclear 0.

- 5 are comparator rates typed `placebo_only` (Mepact ×4, Rybelsus ×1).
- 6 are drug observations typed `placebo_only` (Olanzapine). The signal is the phrase "numerically higher, but not
  statistically significantly different from placebo".
- The draw also shows duplicate contexts: Mepact #1/#7 and #2/#6, and Olanzapine p10 appearing once with a null
  treatment and once with "olanzapine-treated patients".

**Proposed rule (for David):** `placebo_only` should hold only when the label says the event occurred in the
placebo or comparator arm **and not** in the drug arm, and the treatment names that arm. A deterministic check after
extraction:

- If the treatment starts "comparator:" or names a comparator arm, re-type the context as an ordinary comparator
  context (`isComparator = True`, with the regimen of the arm).
- If the treatment names the drug, or is null, and the sentence says "similar", "the same", or "not significantly
  different from placebo", re-type it as an observation for the drug (product or combination, with no rate).
- Mepact also needs the "MEPACT plus chemotherapy" arm at 2.1% as a combination context.

This would re-type the 32 contexts with no placebo named. Judging by this draw, none would stay `placebo_only`. No
product headlines change, because `placebo_only` contexts do not feed them.

---

## 3. `grouping` rows with a headline

The question for each row: does the label give the grouping term itself a band, or is the band only its members'?

| # | product | grouping | label | ruling |
|---|---|---|---|---|
| 1 | Thalidomide BMS | Severe cutaneous reactions (not known) | p14: "severe cutaneous reactions including Stevens-Johnson syndrome, TEN and DRESS have been reported with the use of thalidomide therapy". No band. Table 3 (p13) gives the members "Not Known: Stevens-Johnson syndrome*,†, Toxic epidermal necrolysis*,†, Drug reaction with eosinophilia…" | **drop**: the band belongs only to the members |
| 2 | Sprycel | Fluid retention (very common, derived) | p16-18, a table row "Fluid retention 34 4 42 6 48 7" with the group's own percentages | keep |
| 3 | Thalidomide BMS | Viral infections (not known) | p12 Table 3: "Not Known … Viral infections, including herpes zoster and hepatitis B virus reactivation†" | keep: the row names the group |
| 4 | Tecartus | infections (55%) | p13 and p10: infections at 55% | keep: a rate stated for the group |
| 5 | Keytruda | immune-mediated adverse reactions (37%) | "The incidences of immune-mediated adverse reactions were 37% all Grades … for pembrolizumab monotherapy in the adjuvant setting" | keep |
| 6 | Kyinsu | Injection site reaction (common) | p11 table, Common: "Injection site reaction5,10"; footnote 5: "Grouped term covering adverse reactions related to injection site reactions" | keep: the grouped term holds the table cell |
| 7 | Kyinsu | Heart rate increased (common) | p11 table, Common: "Heart rate increased3"; footnote 3 calls it a grouped term | keep |
| 8 | Opdivo | Nephritis, immune mediated nephritis, renal failure… (10.0%, combination) | p39: "In patients treated with nivolumab in combination with cabozantinib, the incidence of nephritis, … was 10.0%" | keep: a rate for the group (combination) |
| 9 | Tecartus | Cytopenias (very common) | p13: "Cytopenias are very common following prior lymphodepleting chemotherapy and Tecartus therapy." | keep |
| 10 | Tecartus | Neurologic adverse reactions (69%) | p13: "Neurologic adverse reactions occurred in 69% of patients." | keep |
| 11 | Thalidomide BMS | Severe infections (not known) | p12 Table 3, Not Known: "Severe infections (e.g. fatal sepsis including septic shock)†" | keep |
| 12 | Tecentriq | immune-mediated adverse reactions (51.7%) | "the incidence of immune-mediated adverse reactions of atezolizumab in IMpower010 was 51.7%" | keep |
| 13 | Kyinsu | Peripheral oedema (uncommon) | p11 table, Uncommon: "Peripheral oedema6"; footnote 6 calls it a grouped term | keep |
| 14 | Revlimid | Bacterial, viral and fungal infections (including opportunistic infections) (very common) | p34 Table 4 row, as quoted, Very Common | keep |
| 15 | Mepact | Respiratory disorders (very common) | p7: "Respiratory disorders, including dyspnoea (21%), cough (18%) and tachypnoea (13%) were very commonly reported" | keep: the sentence gives the group its band |
| 16 | Kyinsu | Diabetic retinopathy complications (common) | p11 table, Common, footnote 2 "Grouped term …" | keep |
| 17 | Kyinsu | Abdominal pain (common) | p11 table, Common, footnote 4 "Grouped term …" | keep |

**Counts:** right 16 (keep), wrong 1 (#1, drop), unclear 0.

**Proposed rule (for David):** keep a grouping's headline only when a context whose own term is the grouping carries
the band or percent. That means:

- a table cell naming the group,
- a sentence giving the group a rate or frequency word, or
- a "grouped term" footnote on a table row.

When the grouping appears only in an "including A, B, C" sentence with no frequency, give it no headline, even if
A, B and C have bands elsewhere on the label. A band should not flow up from members to the group.

Judging by this draw (1 of 17), this would clear the headline on a few of the 53 headlined groupings. The value
dropped in #1 is "not known", so little information is lost; the point is to keep a member band from posing as
the group's.

---

## 4. Mixed-source rows

The questions for each row: does the label state the event from both sources? Is either source wrong? Is the
headline from the right source?

Here are the source markers each label uses, since the rulings depend on them:

| label | marker | meaning |
|---|---|---|
| Revlimid | Tables 1-5 | clinical trials |
| Revlimid | Table 6 (p37) | "ADRs reported in post-marketing use" |
| Thalidomide | Table 3 caption | "pivotal clinical study … and from post marketing use" |
| Thalidomide | † on a row | "identified from post marketing data" |
| Opdivo, monotherapy Table 18 | f | "Post-marketing event" |
| Opdivo, monotherapy Table 18 | g | "Reported in clinical studies and in the post-marketing setting" |
| Opdivo, combination Table 19 | g | "Post-marketing event" |
| Opdivo, combination Table 19 | h | "Reported in clinical studies and in the post-marketing setting" |
| Olanzapine | footnote 11 | "identified from spontaneous post-marketing reporting with frequency determined utilising the Olanzapine Integrated Database" |

| # | product | term | label | sources | headline | ruling |
|---|---|---|---|---|---|---|
| 1 | Revlimid | Stevens-Johnson Syndrome | p38 Table 6: "Rare Stevens-Johnson Syndrome^". p40 "Description of selected adverse reactions": "Cases of … severe cutaneous reactions including SJS, TEN and DRESS have been reported with the use of lenalidomide" (states no source). SJS is in none of Tables 1-5 | `clinical_trial` is wrong: the p40 sentence states no source (`unspecified`) | blank. The label gives "rare" (post-marketing) | **wrong** (source and headline) |
| 2 | Revlimid | Tumour lysis syndrome | p29 Table 2 (combination, MM): "Uncommon … Tumour lysis syndrome". p37 Table 6: "Rare Tumour lysis syndrome" | both right (clinical trial in combination; post-marketing for lenalidomide) | blank. The label's band for the drug is "rare" (Table 6) | **wrong** (headline) |
| 3 | Revlimid | Angioedema | p38 Table 6: "Uncommon Angioedema"; p40 sentence as in #1; not in Tables 1-5 | `clinical_trial` is wrong (the p40 sentence) | blank; the label says "uncommon" (post-marketing) | **wrong** (source and headline) |
| 4 | Revlimid | DRESS | p38 Table 6: "Not Known … Drug Reaction with Eosinophilia and Systemic Symptoms^"; p40 sentence | `clinical_trial` is wrong (the p40 sentence) | not known, from the caption: right | **wrong** (source) |
| 5 | Olanzapine | Dystonia | p8 table: "Dystonia (including oculogyration) 11" (Uncommon; footnote 11: post-marketing with integrated-database frequency). p10 footnote 6: "In clinical trials, the incidence of Parkinsonism and dystonia…" | both right | uncommon: right | right |
| 6 | Revlimid | Hypothyroidism | p30 Table 2 (combination) Common; p33 Table 3 (MDS monotherapy) Very Common; p41: "Cases of hypothyroidism and cases of hyperthyroidism have been reported" (no source). Table 6 lists hyperthyroidism, not hypothyroidism | `postmarketing` is wrong (the p41 sentence states no source) | very common, from Table 3: right | **wrong** (source) |
| 7 | Opdivo | solid organ transplant rejection | p26 Table 18: "Not known solid organ transplant rejection^f" (f = post-marketing event); p30 Table 19: "rejection^g" (g = post-marketing event) | `clinical_trial` is wrong: both tables mark it post-marketing only | not known: right | **wrong** (source) |
| 8 | Revlimid | Anaphylactic reaction | p37 Table 6: "Rare Anaphylactic reaction^"; p40 sentence; not in Tables 1-5 | `clinical_trial` is wrong (the p40 sentence) | rare: right | **wrong** (source) |
| 9 | Thalidomide BMS | Pulmonary embolism | p13 Table 3: "Common Pulmonary embolism*, …", with no †. The caption mixes both sources; the † legend separates them | `postmarketing` is wrong: no † means pivotal study | common: right | **wrong** (source) |
| 10 | Thalidomide BMS | Deep vein thrombosis | p13 Table 3: "Common Deep vein thrombosis*", no † | `postmarketing` is wrong | common: right | **wrong** (source) |
| 11 | Olanzapine | High creatine phosphokinase | p9 table: "High creatine phosphokinase11" (Common; footnote 11 is post-marketing with integrated-database frequency); p7 summary of clinical findings | both right (identified post-marketing, frequency from the trials) | common: right | right |
| 12 | Revlimid | Cholestasis | p31 Table 2 (combination): "Common Cholestasis◊"; p41: "The following post-marketing adverse reactions have been reported (frequency unknown): acute hepatic failure and cholestasis" | both right | not known (post-marketing, drug alone; the trial band is the combination's): right | right |
| 13 | Revlimid | Herpes zoster | p28 Table 1 (MM maintenance, monotherapy): "Herpes zoster◊" in the **Grade 3-4** column, Common, and absent from the All ADRs column. p37 Table 6: "Viral infections, including herpes zoster…" Not Known | both right | common, from a Grade 3-4-only listing: a lower bound, and the open question (a) for Reader E | right (sources); flag on the headline |
| 14 | Thalidomide BMS | Peripheral neuropathy | p13 Table 3: "Very Common Peripheral neuropathy*", no †; p14: "a very common … adverse reaction of treatment with thalidomide" | `postmarketing` is wrong | very common: right | **wrong** (source) |
| 15 | Opdivo | Vogt-Koyanagi-Harada syndrome | p27 Table 18: "Not known … syndrome^f" (post-marketing); p31 Table 19: "Rare Vogt-Koyanagi-Harada" (no marker, so clinical trials, in combination) | both right | not known (monotherapy, post-marketing): right for the product | right |
| 16 | Opdivo | lichen sclerosus | p27 Table 18: "Not known lichen sclerosus^g" (clinical studies and post-marketing); p32 Table 19 | both right | not known: right | right |
| 17 | Opdivo | tumour lysis syndrome | p27 Table 18: "^g" (both sources); p31 Table 19: "Rare …" and "Not known …^h"; p34 "Uncommon" | both right | not known (monotherapy): right | right |
| 18 | Opdivo | cystitis noninfective | p28 Table 18: "Rare tubulointerstitial nephritis, cystitis noninfective" (clinical trials); p33 Table 19: "cystitis noninfective^h" (both sources) | both right | rare: right (`sourceFrom` blank) | right |
| 19 | Revlimid | Toxic epidermal necrolysis | p38 Table 6: "Rare … Toxic epidermal necrolysis^"; p40 sentence | `clinical_trial` is wrong (the p40 sentence) | blank; the label says "rare" | **wrong** (source and headline) |
| 20 | Opdivo | haemophagocytic lymphohistiocytosis | p26 Table 18 and p30 Table 19: "Not known haemophagocytic lymphohistiocytosis", with no footnote. p30 defines "not known (cannot be estimated from available post-marketing data)" | `postmarketing` follows from that definition. Whether `clinical_trial` also holds for an unmarked "not known" row in a trial table is unclear | not known: right | unclear |

**Counts:** right 8 (#5, 11, 12, 13, 15-18), wrong 11 (#1-4, 6-10, 14, 19), unclear 1 (#20).

- A source is wrong in 10 rows.
- The headline is missing in 4 rows (#1, 2, 3, 19, all Revlimid). In each, the label's only band for the drug
  alone is post-marketing (Table 6).

Three patterns explain the wrong sources:

1. **Sentences that state no source are given one.** These are "Description of selected adverse reactions"
   sentences ("have been reported", "Cases of … have been reported"). Revlimid p40 became `clinical_trial` (#1, 3,
   4, 8, 19) and p41 became `postmarketing` (#6).
2. **A mixed-source caption overrides the row markers.** Thalidomide Table 3 says "pivotal study … and post
   marketing use", and every row got both sources, though the † legend marks which rows are post-marketing
   (#9, 10, 14).
3. **A "post-marketing event" footnote does not drop the table's trial source** (Opdivo f and g, #7).

**Proposed rule (for David):**

- **Source.** Take each context's source from the most specific level that states it: the row's footnote or marker,
  then the table legend, then the caption, then the section. A caption naming both sources gives a row that has no
  marker the source the legend leaves it with: with Thalidomide's legend "† = post-marketing", unmarked rows are
  clinical trial. A footnote "post-marketing event" sets `postmarketing` alone. A descriptive sentence that names
  no study or setting gets `unspecified`; it inherits nothing.
  - This changes only the `sources` lists and `sourceFrom`, not bands.
  - It would shrink the 589 mixed-source rows. On this draw, about half would become single-source.
- **Headline.** When a product row's only band for the drug alone is post-marketing, headline it, with
  `frequencyCategorySource` stated and the source post-marketing, rather than leaving it blank. The trial bands
  for #2 are the combination's.
  - Revlimid's SJS, TEN and angioedema would get "rare", "rare" and "uncommon", and TLS "rare".
  - Separately, if the blank came from the members of "severe cutaneous reactions including SJS, TEN and DRESS"
    on p40, a member should still take its own band from its own table row (Table 6).

---

## Summary

| question | right | wrong | unclear |
|---|---|---|---|
| 1. symptom descriptions as manifestations | 19 | 1 | 0 |
| 2. `placebo_only` without placebo | 0 | 11 | 0 |
| 3. `grouping` with a headline | 16 | 1 | 0 |
| 4. mixed-source rows | 8 | 11 | 1 |

The two that need a decision most are:

- §2: re-type `placebo_only` when the treatment does not name placebo. All 11 in the draw are wrong.
- §4: take the source from the row marker first, and give a sentence that states no source `unspecified`.

The question that would change the most rows is §1: whether a manifestation may headline its parent's band.

STATUS: DONE
