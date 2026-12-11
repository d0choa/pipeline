# Batch B: side-effect extraction audit (10 products)

Method: the Read tool could not render PDFs on this box (no poppler), so section 4.8 text was pulled with PyMuPDF (layout-sorted text), and one page was rendered to an image to check a table column (Tolvaptan p9). Every 4.8 page was read, including the pages before and after the listed ones.

"Correct" means a real ADR of this product with the right frequencyCategory. "Dup" means a second row for an ADR already present. "Wrong" means not an ADR of the product, or an umbrella or derived term.

| Product | Rows | Correct | Dup | Wrong / borderline | Missed |
|---|---|---|---|---|---|
| 004692 Lyvdelzi | 4 | 4 | 0 | 0 | 0 |
| 004802 Ziextenzo | 58 | ~43 | ~11 | ~4 | 1 |
| 004978 Brukinsa | 40 | 39 (5 with a mismatched quote or category) | 1 | 0 | 0 |
| 005102 Tecartus | 90 | ~77 | ~9 | 4 | 0–1 |
| 005637 Amversio | 16 | 16 | 0 | 0 | 0 |
| 005863 Jaypirca | 25 | 25 | 0 | 0 | 0 |
| 005961 Tolvaptan Accord | 39 | 38 | 0 | 1 | 0 |
| 006267 Capvaxive | 22 | 22 (2–3 with a collapsed category) | 0 | 0 | 0 |
| 006268 Conexxence | 45 | ~24 | ~8 | ~13 | 0 |
| 006339 Pavblu | 57 | 51 | 5 | 1 | 0 |

Recall is very high: 1 clearly missed ADR across about 300 tabulated ADRs. Precision is lost mainly to duplicates and to non-ADR terms taken from prose.

---

## EMEA/H/C/004692 Lyvdelzi (seladelpar)
- 4 rows, 4 correct, 0 missed. The 4.8 section is one short table (Headache, Abdominal pain^a, Nausea, Abdominal distension) plus a prose summary with percentages.
- Footnote a ("Includes abdominal pain, abdominal pain upper, abdominal pain lower, and abdominal discomfort") was rightly not split into rows.
- Metadata is fine: frequencyPercent comes from the prose (11.1, 7.2, 6.5, 3.9), and severity=`non-serious` comes from "These adverse reactions were non-serious". Two runs out of three put "pooled data from the RESPONSE and ENHANCE trials" in treatmentDescription, which is a study name rather than a treatment.

## EMEA/H/C/004802 Ziextenzo (pegfilgrastim)
- 58 rows: about 43 distinct correct ADRs, about 11 duplicates, about 4 umbrella/wrong. 1 ADR missed.
- **Missed: Acute myeloid leukaemia** (table, Neoplasms, Uncommon). The PDF text layer has the cell as `Acute myeloid` / `1` / `leukaemia`, with the footnote digit on its own line. All 3 runs quoted "Acute myeloid leukaemia1" and all 3 were dropped as `quote_not_on_page`. The only surviving row is the prose-derived "MDS/AML" (no category).
- Duplicates:
  - `ARDS` and `Acute respiratory distress syndrome` (same termCanonical).
  - `Sweet's syndrome` and `Sweet's syndrome (acute febrile neutrophilic dermatosis)`.
  - `Transient elevations in ALT`, `Transient elevations in LFTs for ALT` (and the same pair for AST).
  - `Hypersensitivity reactions`, `Hypersensitivity-type reactions` and `Serious allergic reactions`.
  - `sickle cell crises` and `Sickle cell anaemia with crisis`.
  - `MDS/AML` and `Myelodysplastic syndrome`.
- Umbrella strings kept as events, each at agreement 0.33 and unjudged:
  - `Pulmonary adverse reactions`
  - `Pulmonary adverse reactions (interstitial pneumonia, pulmonary oedema, pulmonary infiltrates and pulmonary fibrosis)`
  - `pulmonary adverse reactions including interstitial pneumonia, …`

  The 4 component terms were also extracted (correct).
- Case is inconsistent: rows from prose are lowercase (`bone pain`, `angioedema`, `skin rash`), rows from the table are capitalised.
- Dropped rows: 14 page-7 drops are prose quotes from page 6 attributed to page 7 (`quote_not_on_page`). `ARDS`↔`Acute respiratory distress syndrome` and `sickle cell crises`↔`Sickle cell anaemia with crisis` are dropped as `event_not_in_quote` (abbreviation or synonym). The ADRs survived from other runs.
- Metadata:
  - population is filled where stated ("cancer patients undergoing chemotherapy", "paediatric population" for bone pain, "patients with sickle cell trait or sickle cell disease").
  - severity holds free text: "may be fatal", "including some fatal cases", "life-threatening if treatment is delayed", "mild to moderate".
  - frequencyWord mixes `Common`, `common` and `uncommonly`.

## EMEA/H/C/004978 Brukinsa (zanubrutinib), capsules (p8–12) and tablets (p34–38)
- 40 rows: 39 distinct ADRs correct, 1 duplicate (`Platelet count decreased`, no category, from prose, beside `Platelets decreased`). 0 missed: all of Table 3 (monotherapy) and Table 4 (with obinutuzumab) are present.
- The two SmPCs in one PDF merge cleanly (pages "10,11,36,37").
- **The summary collapses the two regimens, so evidence and category disagree:**
  - `Haematuria`: very common, but the quote is "Haematuria Common (<1) 0" (Table 4). Table 3 has "Very common (11)".
  - `Nausea`: very common with quote "Nausea Common (9) 0".
  - `Arthralgia`: very common with quote "Arthralgia Common (4) 0".
  - `Dizziness`: very common with quote "Dizziness§ Common (4) 0".

  The category is the maximum over regimens while the quote comes from the other regimen.
- Evidence quotes are often taken from the grade ≥3 prose: `Anaemia` "anaemia (6%)", `Thrombocytopenia` "thrombocytopenia§ (6%)", `Neutropenia` "neutropenia§ (21%)". These are grade ≥3 rates beside a "very common" category.
- `Dermatitis exfoliative generalized`: the table says "Unknown Unknown" and frequencyCategory is empty. It should be `not known`.
- Contexts are rich: severity = "All grades" / "Grade 3 or higher", and treatmentDescription separates monotherapy from combination. But:
  - "Common (<1)" becomes frequencyPercent 1.0.
  - A grade ≥3 column of "0" gives a context with frequencyPercent 0.0.
  - `Fatigue§` (umbrella, 18%) and `Fatigue` (preferred term (PT), 14%) both map to "Fatigue". The same happens for `Pneumonia§#` and `Pneumonia`.
  - Population ("B-cell malignancies", "follicular lymphoma") is mostly empty for Table 3.
- Dropped (175):
  - Two whole-run failures: page 10 run 1 and page 36 run 2 returned every row with `no_quote` (about 39 rows each).
  - Page 9 run 2 quoted only the cell ("Very common (36)", "2"), so the event was not in the quote.
  - No ADR was lost, because the other runs covered these rows.

## EMEA/H/C/005102 Tecartus (brexucabtagene autoleucel)
- 90 rows: about 77 correct, about 9 duplicates, 4 umbrella. All about 70 Table 1 ADRs captured.
- Missed (borderline): "secondary malignancy of T-cell origin" (class statement: "reported after treatment with other CAR T-cell products, which might also occur after treatment with Tecartus").
- Duplicates:
  - `CRS` (termCanonical Cytokine release syndrome, no category) and `Cytokine Release Syndrome` (no termCanonical).
  - `Bacterial infection` / `Bacterial infections`, and the same pairing for Fungal, Viral and Unspecified pathogen (4 pairs). The singular rows have no category and were judged "yes" on disagreement.
  - `Tachycardia` (from the CRS-symptom prose, "tachycardia (3%)") and `Tachycardias` (table).
- Umbrella/wrong:
  - `Neurologic adverse reactions` ("Neurologic adverse reactions occurred in 69% of patients", judged yes).
  - `Prolonged cytopenias`, `cytopenias` ("Cytopenias are very common following prior lymphodepleting chemotherapy").
  - `infections`.
- Prose-only rows have no category: `agitation`, `confusional state`, `cerebral oedema`, `sinus tachycardia`. These are real ADRs. Their quote is often the serious-subset figure ("sinus tachycardia (2%)", from "Serious adverse reactions that may be associated with CRS included … sinus tachycardia (2%)").
- Dropped: `CRS` against a quote with "cytokine release syndrome", and the reverse (abbreviation). `Hypogammaglobulinaemia` against a quote with "hypogammaglobulinemia" (spelling).
- Metadata:
  - Population is filled for MCL/ALL, but as variant free text ("relapsed/refractory mantle cell lymphoma", "… (MCL)", "… (ZUMA-2)"). Context rows from the 3 runs therefore never merge: each is agreement 0.33.
  - Dose (2 × 10⁶ CAR T cells/kg) is never filled.
  - Judge rationales say "Page 2", which is relative to the unit, not the PDF page.

## EMEA/H/C/005637 Amversio (betaine)
- 16 rows, 16 correct, 0 missed. The table is in "Uncommon: a, b, c" form, and every list item was split correctly.
- `hypermethioninemia` (from the footnote) sits beside `blood methionine increased`: related but distinct statements, acceptable.
- `dental disorders` comes from the summary prose only ("… and dental disorders may occur uncommonly"), not from the table: correct.
- `brain oedema`: 1 run dropped as `event_not_in_quote` because it quoted the "severe cerebral oedema" footnote (synonym), so agreement 0.67 and the judge said yes. This is wasted judge budget.
- Metadata: severity `severe` and population "patients with CBS deficiency" are correctly attached to brain oedema and hypermethioninemia.

## EMEA/H/C/005863 Jaypirca (pirtobrutinib)
- 25 rows, 25 correct, 0 missed. Table 1 has 25 ADRs. `Hepatic enzyme increased` is correctly `not known`, and the run-in cells ("Upper respiratory … tract infection") were handled.
- Evidence quotes are badly chosen for 5 rows, which take the serious/fatal sentence instead of the table row:
  - `Haemorrhage`: "in 0.3 % of patients for haemorrhage" (fatal rate).
  - `Pneumonia`: "Fatal adverse reactions have been observed in 0.7 % of patients for pneumonia".
  - `Urinary tract infection`: "in 0.1 % of patients for urinary tract infection".
  - `Anaemia`: "anaemia (2.4 %)" (serious rate).
  - `Neutropenia`: "neutropenia (2.6 %)" (serious rate).

  The category is still right because it comes from the table contexts.
- Metadata:
  - Severity mixes `All grades`/`all grades`/`any grade`, `Grade ≥ 3`, `serious` and `fatal`.
  - Dose "200 / mg QD" is filled in 1 of 3 runs, including on the fatal-prose contexts.
  - Population (footnote a, "patients with B-cell malignancies") is never filled.
  - The grade ≥3 "0" for Petechiae gives a context with frequencyPercent 0.0.
  - Context rows from the 3 runs do not merge (casing and tableLocation wording), so agreement is 0.33 on each.

## EMEA/H/C/005961 Tolvaptan Accord
- 39 rows: 38 correct, 1 wrong, 0 missed. The table is split across pages 8–9 and columns were read correctly. I checked `Rapid correction of hyponatremia` = very common against the rendered page.
- Wrong: `Neurological symptoms` (very common, agreement 0.33, judge "unclear"). It is split off the single term "Rapid correction of hyponatremia, sometimes leading to neurological symptoms".
- US spellings (Hyperkalemia, Hyperglycemia) are kept as in the PDF. Fine, but they will not match UK spellings from other products without canonicalisation.
- Metadata:
  - Population comes from footnotes 2 and 3 ("patients with ADPKD" for Acute hepatic failure, "hyponatremia secondary to SIADH" for Elevated transaminases and Hepatic disorders): good.
  - Footnote 1 ("observed in clinical trials investigating other indications") is not reflected on its 12 rows.
  - "Liver transplantation was necessary" gives no severity on Acute hepatic failure.

## EMEA/H/C/006267 Capvaxive (pneumococcal vaccine)
- 22 rows, all real ADRs, 0 missed. The table has two frequency columns (Adults | Children 2–<18 y).
- **The summary category is the maximum over the two populations:**
  - `Arthralgia` = common (adults "Uncommon", children "Common†").
  - `Injection-site erythema` / `swelling` = very common (adults "Common*†", children "Very common†").
  - `Myalgia` = common, with quote "myalgia (10.4%)", which is the adult overall rate (>10%, so very common by the convention).
- The context rows carry the right per-population word and population ("Uncommon … individuals 18 years of age and older" / "Common … children and adolescents …"), so the information exists but is lost at summary level.
- Footnote * ("very common in individuals 18 to 49 years of age") is not captured anywhere.
- `Syncope`'s evidence is the SAE sentence "One serious adverse event (SAE) syncope (0.2%) …" rather than the table cell.
- Population capitalisation differs between runs ("Children …" / "children …"), which splits contexts.

## EMEA/H/C/006268 Conexxence (denosumab 60 mg)
- 45 rows: all 21 Table 1 ADRs captured (0 missed), plus hypersensitivity components (`Erythema`, `Facial swelling`, `Urticaria`, rare). Then about 13 wrong/borderline and about 8 duplicates.
- Wrong: 11 rows are manifestations or symptoms of hypocalcaemia, not ADRs of their own. All have an empty category, and 9 of them have agreement ≥0.67, so no judge saw them:
  - `QT interval prolongation`, `Tetany`, `Seizures`, `Altered mental status`. Source: "Examples of the clinical manifestations of severe symptomatic hypocalcaemia have included QT interval prolongation, tetany, seizures and altered mental status".
  - `Paraesthesias`, `Muscle stiffness`, `Twitching`, `Muscle twitching`, `Spasms`, `Muscle spasms`, `Muscle cramps`. Source: "Symptoms of hypocalcaemia … included paraesthesias or muscle stiffness, twitching, spasms and muscle cramps".
- Also wrong:
  - `Influenza-like illness`. The text says "this imbalance … was not identified via a stratified analysis".
  - `Skin infections`. The text says "incidence of skin infections was similar in the placebo and the denosumab groups".
- Borderline: `Hypercalcaemia` and `Acute renal injury`, from "Denosumab should not be used in paediatric patients … Serious hypercalcaemia has been reported".
- Duplicates:
  - `Anaphylactic reaction` / `Anaphylactic reactions`.
  - `Drug hypersensitivity` / `Drug-related hypersensitivity` / `Drug-related hypersensitivity reactions` / `hypersensitivity`.
  - `ONJ` / `Osteonecrosis of the jaw`.
  - `Pain in extremity` / `pain in the extremity` (no category).
  - `Muscle spasms` / `Spasms` and `Muscle twitching` / `Twitching`.
- The judge is inconsistent: `Muscle spasms` got "no" but `Muscle twitching` got "yes", from the same sentence.
- Dropped (54): about 30 are page-7 prose quoted inside the page-8 unit (`quote_not_on_page`), and about 20 are numeric-only quotes such as "denosumab [1.4%, 12 out of 860]". The drops cost nothing here; the wrong rows survived anyway.

## EMEA/H/C/006339 Pavblu (aflibercept), vial (p8–9) and pre-filled syringe (p36–37)
- 57 rows: 47 table ADRs all captured (0 missed), plus `Rash`, `Pruritus`, `Urticaria` and `Anaphylactic/anaphylactoid reactions` from footnote *** (correct). The two identical SmPCs merged cleanly.
- Duplicates (5), all caused by footnote markers: `Endophthalmitis**`, `Hypersensitivity***`, `Retinal pigment epithelial tear*`, `Scleritis****`, `Retinal occlusive vasculitis****`. termCanonical already strips the marker, so grouping on it would merge them.
- Borderline: `Arterial thromboembolic events`. The text says "no notable difference between the groups treated with aflibercept and the respective comparator groups".
- Rash/Pruritus/Urticaria/Anaphylactic are post-marketing ("During the post-marketing period …") but frequencyCategory is empty. It should be `not known`, or inherit uncommon from Hypersensitivity***.
- Metadata:
  - Footnote * "Observed in the wet AMD studies only" is not added as population on RPE tear.
  - "Serious ocular adverse reactions … in less than 1 in 1 900 intravitreal injections" gives no severity=serious on blindness, endophthalmitis and the others. Run 1 quoted only "less than 1 in 1 900 intravitreal injections with aflibercept" for these, and the 8 rows were dropped as `event_not_in_quote`.

---

## Patterns (ranked by cost across these 10 products)

### 1. Duplicate rows from un-normalised surface forms: precision, about 35 rows (004802, 004978, 005102, 006268, 006339)
Variants that produce separate rows:
- footnote markers kept in the term (`Scleritis****`, `Endophthalmitis**`, `Retinal pigment epithelial tear*`);
- abbreviation and full form (`CRS`/`Cytokine Release Syndrome`, `ARDS`, `ONJ`);
- singular and plural (`Bacterial infection(s)`, `Tachycardia(s)`, `Anaphylactic reaction(s)`);
- case (`pain in the extremity` / `Pain in extremity`);
- reworded table terms (`Transient elevations in ALT` / `… in LFTs for ALT`, `Sweet's syndrome (acute febrile…)`).

termCanonical is often filled correctly (`Endophthalmitis**` → Endophthalmitis), but the summary is keyed on adverseEvent.

**Fix (post-processing):**
- Key the summary on a normalised term: strip trailing `[*†‡§#±¹²³0-9a-c]+` markers, casefold, singularise the last token, expand a small abbreviation map (CRS, ARDS, ONJ, ICANS, MDS, AML, ALT, AST, LFT), and then termCanonical. Strip the superscript letters only when the term is a known PT plus a single letter, because "increaseda" in Tecartus is a footnote letter.
- In the prompt, tell the model to output the table term without footnote markers, and to prefer the table wording over prose paraphrases.

### 2. Non-ADR terms extracted from prose, mostly at agreement 1.0 and so never judged: precision, about 20 rows (006268 ×13, 005102 ×4, 004802 ×3–4, 005961 ×1, 006339 ×1)
Kinds:
- symptoms or manifestations of a listed ADR (the hypocalcaemia signs in 006268, "neurological symptoms" in 005961);
- umbrella or class phrases (`Neurologic adverse reactions`, `infections`, `cytopenias`, `Prolonged cytopenias`, `Pulmonary adverse reactions (…)`, `Serious allergic reactions`);
- events the text itself says are not drug-related (`Skin infections` "similar in the placebo and the denosumab groups", `Influenza-like illness` "not identified via a stratified analysis", `Arterial thromboembolic events` "no notable difference");
- events in a contraindicated population (paediatric `Hypercalcaemia`).

**Fixes:**
- **Prompt:** "Do not extract signs or symptoms listed as manifestations of another adverse reaction; do not extract events stated to occur at a similar rate to placebo or comparator, or whose imbalance was not confirmed; do not extract grouping phrases (X adverse reactions, infections, cytopenias) when the table lists the specific terms."
- **Judge policy:** add a reason `prose_only`, sampled at a high rate: rows with no `tableLocation` context and an empty frequencyCategory, even at agreement 1.0. In this batch that rule would have caught 006268's 13 wrong rows and 005102's umbrella rows. Disagreement-only targeting misses them because the runs agree on the error.

### 3. Summary frequency and evidence collapsed across regimens, populations or seriousness strata: frequency correctness and evidence, about 15 rows (004978, 006267, 005863, 005102)
- The summary keeps one category (apparently the maximum) and one quote (apparently arbitrary). Examples:
  - 004978: `Haematuria` very common with quote "Common (<1)".
  - 006267: `Arthralgia` "common" though adults are "Uncommon".
- Quotes are often the grade ≥3, serious or fatal subset sentence (005863 "in 0.3 % of patients for haemorrhage", 004978 "anaemia (6%)", 006267 syncope SAE).

**Fixes:**
- **Post-processing:** take frequencyCategory from table-sourced contexts with all-grades severity. When contexts disagree by population or treatment, emit one summary row per population/treatment, or add `frequencyCategoryMin/Max` plus a `stratified` flag.
- **Evidence:** choose the quote from the context that supplied the category, and prefer table rows over prose; do not pick from contexts whose severity is serious, fatal or grade ≥3.

### 4. Grounding too strict on table cells broken by the text layer, plus page misattribution: recall, 1 ADR lost (004802 AML); cheap to fix
- AML is lost because the PDF text is `Acute myeloid` / `1` / `leukaemia`, so "Acute myeloid leukaemia1" is not a substring.
- Grounding also drops on:
  - abbreviation (`CRS` against "cytokine release syndrome", `ARDS`);
  - spelling (`hypogammaglobulinaemia` / `-emia`);
  - synonyms (`brain oedema` / "cerebral oedema");
  - curly or straight apostrophes (`Sweet's`).
- These drops lower agreement and send rows to the judge for nothing (005637 brain oedema, the 4 infection rows in 005102).
- `quote_not_on_page` also fires when the model quotes text from the neighbouring page of its unit (004802 p6→p7: 14 drops; 006268 p7→p8: about 30 drops).

**Fixes:**
- **Grounding rule:** normalise both sides (strip footnote digits and symbols, map ’→', collapse whitespace and newlines, casefold), then match the quote as a token subsequence allowing up to 2 inserted short tokens.
- Check the quote against the whole unit text, including the context pages, and reassign the page to where it matched.
- For `event_not_in_quote`, accept a match through the abbreviation/synonym map or via termCanonical.

### 5. frequencyCategory empty where a convention applies: about 10 rows (004978, 006339, 005102, 006268)
- "Unknown" in a table cell is not mapped to `not known` (`Dermatitis exfoliative generalized`).
- Post-marketing ADRs with no frequency (`Rash`, `Pruritus`, `Urticaria` in 006339) get nothing.
- Prose-only ADRs with a percentage but no category word (`agitation (11%)`, `confusional state`) also get nothing.

**Fix (post-processing):** map Unknown/Not Known/"frequency cannot be estimated" to `not known`. Derive the category from frequencyPercent using the convention when no word is given (≥10 → very common, and so on). Default post-marketing statements to `not known`.

### 6. Context metadata does not merge across runs, and its vocabulary is uncontrolled (005102, 005863, 006267, 004802, 004978)
- Runs that agree still produce 3 context rows at 0.33, because population, tableLocation and severity are free text ("all grades"/"All grades"/"any grade"; "…lymphoma"/"…lymphoma (MCL)"/"…(ZUMA-2)").
- Severity mixes CTCAE grade, seriousness, fatality and prose ("may be fatal", "including some fatal cases").
- "(<1)" is stored as 1.0. Grade ≥3 "0" cells create 0.0% contexts.
- Dose is rarely filled (005863: 1 of 3 runs; 005102: never). Footnote-scoped populations are lost (006339 "wet AMD only", 005961 "other indications", 006267 "very common in 18–49").

**Fixes:**
- **Schema:** split severity into `grade` (all / ≥3 / 3–4), `serious` (bool) and `fatal` (bool), and add `frequencyQualifier` ("<", "≤", "approximately"). Tell the model to skip zero-percent cells.
- **Merging:** merge contexts on (event, percent, normalised population), with casefold and parentheticals stripped.
- **Prompt:** "apply table footnotes that restrict a population or setting to each marked term".

### 7. Whole-run failures on table pages: no ADR lost here, but they cost agreement
- 004978: p10 run 1 and p36 run 2 returned every row with `no_quote` (about 39 rows each). p9 run 2 quoted only the cell value ("Very common (36)") without the term.
- With 3 runs this costs no ADR, but it lowers agreement on every row of that page.

**Fix:** retry the unit when more than half of a run's rows are `no_quote`. In the prompt, require the quote to contain the event term ("quote the row including the term, not only the frequency cell").

### 8. Judge quality and coverage (006268, 005102, 005961)
- The same sentence gives opposite verdicts (`Muscle spasms` no, `Muscle twitching` yes).
- Rationales cite unit-relative pages ("Page 2").
- `unclear` is used for a clear split error (`Neurological symptoms`).
- Most precision errors in this batch are at agreement 1.0 and never reach the judge (see 2).

**Fix:** give the judge the product's whole 4.8 text and the list of sibling rows from the same quote, so it judges them together. Add the `prose_only` reason from pattern 2. Pass PDF page numbers to the judge.

### What worked
- Multi-SmPC PDFs (004978 capsule+tablet, 006339 vial+PFS) merge cleanly.
- Tables split across pages (004802, 004978, 005961) and multi-column frequency tables (005961, 006267 contexts) are read correctly.
- "Uncommon: a, b, c" lists (005637) split correctly.
- Recall of tabulated ADRs is about 99.7% in this batch.
