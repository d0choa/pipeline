# Batch A: 10 EMA products, extractions checked against the 4.8 PDF text

Method: the Read tool could not render the PDFs (pdftoppm is not installed), so I pulled each page's text with pypdfium2 from the pts venv and read section 4.8 from start to end (including the pages before and after the listed ones). Counts are estimates. "Correct" means the row is a real ADR of this product with an acceptable frequency. Manifestation and grouping rows are counted on their own lines.

---

## EMEA/H/C/000112 Twinrix Adult (vaccine): 60 rows

- **Counts:** about 55 correct, 1 with a wrong frequency, 3 duplicates. Nothing missed.
- **Manifestation and grouping rows:** Haematoma and Bruising are correct manifestations of "Injection site reactions". "Gastrointestinal symptoms" is a correct grouping.
- **Wrong frequency from the merge:** the PDF has "Skin and subcutaneous tissue disorders Rare Rash, pruritus", and pruritus also appears as an injection-site manifestation ("injection site reactions (such as haematoma, pruritus and bruising)", Common). The summary has one row, `Pruritus, reaction, parentEvent=Injection site reactions, common`. The skin ADR is rare, and the row mixes the role of one context with the parent of the other. "Pruritus at the injection site" (0.33) is the injection-site form again.
- **Duplicates:** the prose rows `pain` and `redness` (page 5: "pain and redness occurring in a per dose frequency of 37.6% and 17.0%") have no frequencyCategory. They duplicate "Pain at the injection site" and "Redness at the injection site" (very common). The 37.6% and 17.0% sit only on these prose rows.
- **Attribution:** "Following widespread use of the monovalent hepatitis A and/or hepatitis B vaccines … additionally been reported" covers multiple sclerosis, myelitis, facial palsy, polyneuritis, GBS, optic neuritis, stinging and burning, and abnormal LFTs. These are events of the monovalent vaccines, not Twinrix. Only 1 run in 3 put that in treatmentDescription, and the summary shows nothing.
- **Metadata:** the footnote on "abdominal pain*" ("observed in clinical trials performed with the paediatric formulation") reached population in 1 run in 3. Post-marketing rows have frequencyCategory "not known" with source `stated`, but the table states no frequency.

## EMEA/H/C/000379 Cancidas (caspofungin): 183 rows

- **Counts:** about 170 correct, 2 wrong, 3 duplicates, 6 with a wrong frequency. The adult and paediatric tables are both fully covered.
- **Manifestation and grouping rows:** "Reported clinical and laboratory abnormalities" (grouping, 0.33, judge said no) is a summary sentence, not a grouping of ADRs.
- **Missed manifestations:** the components of "elevated liver values (alanine aminotransferase, aspartate aminotransferase, blood alkaline phosphatase, bilirubin conjugated, blood bilirubin)" have no rows (5).
- **Adult and paediatric frequencies merged into one row:**
  - The adult table has eosinophil count increased, tachycardia, flushing, hypotension, catheter site pain and hypomagnesaemia as **uncommon**.
  - The paediatric table (page 9) has them as **common**.
  - The summary shows common for all six.
  - "hypomagnesaemia" (page 7) and "hypomagnesemia" (page 9) were merged, which is good, but the merged row took the paediatric frequency.
- **Not split:** `Toxic epidermal necrolysis and Stevens-Johnson syndrome` is one row.
- **Duplicates:**
  - `adult respiratory distress syndrome` appears twice: termCanonical "Acute…" (0.33) and "Adult…" (0.67).
  - `pain/tenderness` duplicates the separate `pain` and `tenderness` rows.
- **Metadata:** the paediatric % values are filled (pyrexia 11.7, rash 4.7, headache 2.9). On page 9 table contexts, patientPopulation="paediatric patients" was filled in 1 run in 3 and empty in the other 2, although the table sits under the "Paediatric Patients" heading.

## EMEA/H/C/000802 Mepact (mifamurtide): 130 rows

- **Counts:** table 1 (about 95 terms) is complete and correct. Prose adds about 25 rows: about 7 duplicates, 2 wrong grouping rows, and 5 role errors.
- **Duplicates:**
  - `Pruritis` appears twice (termCanonical empty vs "Pruritus").
  - `Blood creatinine increased` and `increase in blood creatinine`; the same pair exists for urea.
  - `Catheter site reactions`, `Local infusion site reactions` and `local infusion or catheter site reactions` are one phrase on page 8.
  - `Extremity pain` (prose) duplicates `Pain in extremity` (table).
- **Grouping rows:**
  - `Nervous system disorders` (grouping; judge said no) is a SOC name.
  - `Low grade pain` ("Low grade pain was very common …, including myalgia (31%), back pain…") should be a grouping but is tagged reaction.
  - `Respiratory disorders` and `Gastrointestinal disorders` are acceptable groupings.
- **Role errors:** the summary has `eventRole=reaction` with `parentEvent=severe allergic reaction` on Chills, Dizziness, Hypertension, Hypotension, Hypothermia, Nausea, Tachycardia, Vomiting and fever. These ADRs are in the table in their own right; the parent comes from the page-8 anaphylaxis case. `shaking`, `cyanotic lips`, `uncontrollable coughing`, `shortness of breath` and `weakness` are case manifestations but are tagged reaction.
- **Correctly excluded:**
  - "myeloid malignancy" ("same in patients receiving MEPACT plus chemotherapy as in patients receiving only chemotherapy") and "serious cardiac events" ("no serious cardiac events were associated") exist as contexts but have no summary row.
  - The dropped hearing-loss rows quote the chemotherapy-only arm ("7% and 1%") and were correctly dropped.
- **Metadata:** very good. % filled for headache 50, nausea 57, chills 89, hypotension 29 and others; severity mild-moderate and grade 4; dose 6 mg/m2 on the anaphylaxis case.

## EMEA/H/C/000918 Filgrastim Hexal: 94 rows

- **Counts:** about 82 correct, 0 wrong, 6 duplicates. Missed: 2 table ADRs and 1 frequency, plus 7 manifestations.
- **Missed through grounding:** the rotated multi-column table breaks words with a soft hyphen.
  - "Thrombocyto￾penia" (very common) was dropped `quote_not_on_page` in all 3 runs. Only `transient thrombocytopenia` from the donor paragraph survives ("very common, derived" from "35% of donors"), which is a different population.
  - "Aspartate ami￾notransferase increased" (uncommon) was dropped in all 3 runs.
  - "Pseudogouta (Chondrocalcinosis Pyro￾phosphate)" (rare) was dropped in all runs. The pseudogout row survives from page-16 prose with no frequency.
  - "Constipatione" (a glued footnote letter) was dropped in 1 run.
- **Duplicates:**
  - `Pseudogout (…)` appears twice and `transient thrombocytopenia` appears twice (both split by termCanonical).
  - `Sweets syndrome` and `Sweets syndrome (acute febrile neutrophilic dermatosis)`.
  - `decreased bone density` and `Bone density decreased`.
  - `Leukaemia` and `Transformation to leukaemia`.
  - `Sickle cell crisis` and `Sickle cell anaemia with crisis`.
- **Missed manifestations:** footnote c ("Includes bone pain, back pain, arthralgia, myalgia, pain in extremity, musculoskeletal pain, musculoskeletal chest pain, neck pain") gave no manifestations of Musculoskeletal pain.
- **Grouping rows:** `Hypersensitivity-type reactions` and `Serious pulmonary adverse events` are correct groupings. Their members were extracted, but as reaction rows, e.g. context `ARDS, reaction, parentEvent=Serious pulmonary adverse events`.
- **Metadata:** good. Leukocytosis 41% in normal donors, cutaneous vasculitis 2% in SCN patients, musculoskeletal pain 10% mild or moderate and 3% severe, GvHD population. Footnote e ("higher incidence … compared to placebo and associated with the sequelae of the underlying malignancy") is not captured anywhere.

## EMEA/H/C/001086 Olanzapine Glenmark Europe: 127 rows for about 70 ADRs

- **Multi-SmPC:** the PDF holds 4 strength SmPCs (4.8 starts on pages 7, 22, 36 and 51). Only the 1st and 3rd were extracted (pages 7–12 and 37–42), and the summary merged them. No ADR was lost because the 4.8 texts are identical, but it is unclear whether skipping 2 of them was deliberate.
- **Counts:** about 62 correct ADR rows, about 10 wrong, about 30 duplicates. Nothing missed (table, elderly-dementia, Parkinson, bipolar and adolescent subsections are all covered).
- **Fragments from the summary sentence:** "elevated prolactin, cholesterol, glucose and triglyceride levels" was split into `cholesterol`, `cholesterol levels`, `glucose`, `glucose levels` and `triglyceride levels` (all "common, derived").
- **Footnote rows that are not ADRs:** `Mean increases in fasting LDL cholesterol/total cholesterol/triglycerides` (3) and seven `Changes in fasting … from borderline to high` variants.
- **Wrong frequency:** `Arthralgia` is very common in the summary, but the PDF has "Arthralgia9" in the Common column. 2 runs said common and 1 said very common, and the summary took the minority value.
- **Duplicates:**
  - Transient aminotransferase elevations take **11 rows**: 6 identical `transient asymptomatic elevations of hepatic aminotransferases`, 3 `Transient, asymptomatic …`, and 2 `Elevations of hepatic aminotransferases (ALT/AST)`.
  - `Mild, transient anticholinergic effects` ×2 plus `anticholinergic effects`.
  - Seizures ×3, Dystonia ×2, Thromboembolism ×2, diabetes ×2.
  - `Ventricular tachycardia/fibrillation`, `Ventricular tachycardia/fibrillation, sudden death` and `Sudden death`.
- **Roles:**
  - Footnote 7 ("Acute symptoms such as sweating, insomnia, tremor, anxiety, nausea and vomiting … stopped abruptly"): the six children are tagged reaction with parentEvent set; they should be manifestations of Discontinuation symptoms.
  - Adolescent "Sedation (including: hypersomnia, lethargy, somnolence)": hypersomnia is tagged manifestation, but lethargy and somnolence are reaction with parentEvent=Sedation.
- **Metadata:**
  - "seen in ≥ 1 % of patients" became frequencyPercent=1.0 on about 10 contexts, and "increased levels (≥ 10 %)" became 10.0. Both are thresholds, not rates.
  - Hallucinations has treatmentDescription="placebo"; the text says "more frequently than with placebo".
  - Abnormal gait is "common" on page 11 and "very common" on identical page 40.
  - 60 of the 73 dropped rows are weight-gain, prolactin and cholesterol % quotes dropped as `event_not_in_quote` (e.g. "≥ 15% was common (4.2%)"). All weight-gain % metadata (22.2%, 4.2%, 0.8%, 40.6%, 89.4%…) is lost.

## EMEA/H/C/002568 Capecitabine Medac: 253 rows

- **Counts:** about 225 correct ADRs. 4 missed, about 8 duplicates, about 20 rows with only the monotherapy frequency, 11 with no frequency.
- **Missed through grounding:** Table 4 skin row "Skin hyper￾pigmentation" has a soft hyphen.
  - Runs 2 and 3 quoted the whole 11-item cell, so all 11 items were dropped `quote_not_on_page`.
  - Skin hyperpigmentation, Rash macular and Skin desquamation (common) are **missed entirely**.
  - Dry skin, Erythema, Dermatitis, Pigmentation disorder and Pruritus survive at agreement 0.33.
  - In run 2, Table 5 metabolism rows that span pages 16→17 were dropped, so Hypocalcaemia and Hyperglycaemia sit at 0.67.
- **Also missed:** "can eventually lead to loss of fingerprints" (footnote **).
- **Table 5 (combination therapy) frequencies lost:** the summary keeps the Table 4 monotherapy category and drops the combination one. Examples:
  - Neutropenia, Anaemia, Thrombocytopenia and Leukopenia are "+…" very common in combination, but the summary shows common or uncommon.
  - Also affected: Paraesthesia, Headache, Dysgeusia, Lacrimation increased, Constipation, Dyspepsia, Alopecia, Nail disorder, Arthralgia, Pain in extremity, Pyrexia, Lethargy, Hypertension, Hypokalaemia, Hypersensitivity.
  - The "+" marker (frequency based on grade 3–4) is not captured.
- **Table continuation:** page 18 continues Table 5 without a header. Weakness and Temperature intolerance (very common) and Mucosal inflammation, Pain in limb, Pain, Fever, Infusion-related reaction, Injection site reaction, Infusion site pain, Injection site pain and Contusion (common) all have an **empty frequencyCategory**.
- **Duplicates:**
  - `HFS` and `Palmar-plantar erythrodysaesthesia syndrome`.
  - `thrombosis`, `embolism`, `thrombosis/embolism` and `Embolism and thrombosis`.
  - `INR increased`, `INR increased/Prothrombin time prolonged` and `Prothrombin time prolonged`.
  - The label itself lists both Fever and Pyrexia, and both Hypersensitivity and Hypersensitivity reaction.
- **Roles:** diarrhoea, nausea, vomiting, abdominal pain and stomatitis have reaction with parentEvent=gastrointestinal disorders.
- **Frequency left empty:** cardiomyopathy, cardiac failure, sudden death, ventricular extrasystoles and encephalopathy ("incidence of less than 0.1 %") have no frequency; rare is derivable.
- **Dropped metadata:** HFS % (53–60 %, 63 %, 22–30 %, 43 %) was dropped as event_not_in_quote. The crushed-tablet exposure events (eye irritation, eye swelling, skin rash, gastric irritation) are kept without a population or exposure note.

## EMEA/H/C/003852 Gardasil 9: 31 rows

- **Counts:** about 20 correct, 5 duplicates. 6 missed.
- **Missed, silently filtered:** Table 2 ("post-marketing experience with qHPV vaccine", page 8) lists Injection-site cellulitis, Idiopathic thrombocytopaenic purpura, Anaphylactoid reactions, Bronchospasm, ADEM and Guillain-Barré syndrome. All six exist as contexts at agreement 1.0, but none reaches the summary and none is in `dropped`. Excluding them as another product's events is arguable, but the label presents them as relevant to Gardasil 9, and the drop leaves no trace.
- **Duplicates:** "At the injection site: pain, swelling, erythema" gave both `At the injection site: pain` (0.67) and `Pain at the injection site` (0.33). The same happened for swelling, erythema, pruritus and bruising: 5 events in two forms each. The "At the injection site:" prefix is also a poor event name. `injection-site reactions` (reaction, from the co-administration study) and `injection-site adverse reactions` (grouping, 84.8%) are the same concept.
- **Manifestation and grouping rows:** `erythema` and `swelling` are correct manifestations of injection-site reactions; the "*" post-marketing footnote is not captured. `injection-site adverse reactions` is a correct grouping.
- **Metadata:** headache 13.2% and 84.8% are filled. The DTaP-IPV co-administration population is filled.

## EMEA/H/C/003855 Coagadex (factor X): 4 rows

- **Counts:** 4/4 correct (back pain, infusion site erythema, infusion site pain, fatigue; all common). Nothing missed.
- **Class-effect paragraph:** "Hypersensitivity or allergic reactions (which may include angioedema, … wheezing) have been observed rarely with treatment of other haemophilias … not been reported in Coagadex clinical trials" is excluded. That is right, but it happened partly by accident:
  - Run 2's rows died as `event_not_in_quote` because the quote was the fragment "have been observed rarely with treatment of other haemophilias".
  - Context rows for Anaphylaxis, Allergic reactions and Hypersensitivity reactions at agreement 1.0 vanish from the summary without a dropped row.

## EMEA/H/C/004075 Afstyla (lonoctocog alfa): 31 rows

- **Counts:** all 12 table ADRs are correct. 1 has a wrong frequency (FVIII inhibition) and 1 has a spurious parent (Chills). 1 duplicate.
- **Manifestation rows not attributed to Afstyla:** the same class-effect template as Coagadex ("observed rarely with the use of factor VIII products") is **kept** here: `Hypersensitivity or allergic reactions`, 15 manifestations, `severe anaphylaxis` and `shock`, 18 rows in all. The label does not attribute them to Afstyla. The judge said "no" on generalised urticaria, lethargy, severe anaphylaxis and shock, but the rows remain. The two products are handled inconsistently. "rarely" was not mapped to rare either.
- **FVIII inhibition:** the table has "uncommon (PTPs)* / very common (PUPs)*". The summary says very common, a value 1 run in 3 put on its PUP context. The studied population is PTPs, so it should be uncommon, or split by population.
- **Duplicate:** `Development of neutralizing antibodies (inhibitors)` duplicates FVIII inhibition.
- **Hypothetical row:** `insufficient clinical response` (manifestation; judge said no) is hypothetical ("may manifest itself").
- **Spurious parent:** `Chills` (uncommon, a table ADR) carries parentEvent=Hypersensitivity or allergic reactions.

## EMEA/H/C/004480 Yescarta (axicabtagene ciloleucel): 88 rows

- **Counts:** all of table 1 (about 70 terms) is present with the correct frequency. Prose adds 2 groupings (`Infections`, `Neurologic adverse reactions`; both correct) and 4 problem rows.
- **Problem rows:**
  - `Pyrexia` (very common, derived from "pyrexia (89%)" in the CRS paragraph) duplicates `fever`, whose footnote ii reads "Fever includes hyperthermia, pyrexia".
  - `Seizure` ("common, derived" from "seizure (1%)" among *serious* reactions) duplicates `Seizures, including status epilepticus`.
  - `Tachypnoea` gets "common, derived" from 1% serious CRS-associated reactions. The category comes from a serious-only rate.
  - `Hypogammaglobulinaemia` is a sub-term of `Immunoglobulins decreased` (footnote b) and should be a manifestation.
- **Largest recall gap in the batch:** footnotes a–kk list about 150 included PTs, none extracted as manifestations. Examples: Coagulopathy includes DIC and hypofibrinogenaemia; Encephalopathy includes ICANS, aphasia and somnolence; Hypotension includes capillary leak syndrome; Thrombosis includes pulmonary embolism and DVT; Arrhythmia includes atrial fibrillation and ventricular tachycardia.
- **Metadata:** excellent in the prose. Each study population (ZUMA-1/5/7) has its % and Grade ≥3 or serious severity. The "#" footnote (frequency based on Grade ≥3 lab values) is not on the table contexts.
- **Dropped metadata:** 17 CRS rows were dropped because the quotes say "CRS" and the event is "Cytokine release syndrome", for example "In ZUMA-1 and ZUMA-7, CRS occurred in 92% of patients." That loses the headline 92%, 77% and 8% Grade ≥3 rates.
- **Context agreement:** split by free-text population wording ("relapsed/refractory FL (ZUMA-5)" vs "follicular lymphoma after three or more lines…"), so identical facts show 0.33.

---

## Batch totals (approximate)

| | Rows | Correct ADR rows | Wrong or not genuine | Duplicates | Wrong or missing frequency | ADRs missed | Manifestations missed |
|---|---|---|---|---|---|---|---|
| Twinrix | 60 | 55 | 0 | 3 | 1 | 0 | 0 |
| Cancidas | 183 | 170 | 2 | 3 | 6 | 0 | 5 |
| Mepact | 130 | 115 | 2 | 7 | 0 | 0 | 0 (5 role errors) |
| Filgrastim Hexal | 94 | 82 | 0 | 6 | 1 | 2 | 7 |
| Olanzapine | 127 | 62 | 10 | 30 | 1 | 0 | 0 (8 role errors) |
| Capecitabine | 253 | 225 | 0 | 8 | ~31 | 4 | 0 |
| Gardasil 9 | 31 | 20 | 0 | 6 | 0 | 6 | 0 |
| Coagadex | 4 | 4 | 0 | 0 | 0 | 0 | 0 |
| Afstyla | 31 | 12 | 18 (class effect) | 1 | 1 | 0 | 0 |
| Yescarta | 88 | 82 | 0 | 4 | 2 | 0 | ~150 |

Precision on ADR identity is high: the PDFs show few rows that are not ADRs at all. Most of the cost comes from duplicates, frequencies lost when rows merge, and footnote or grounding recall.

---

## Patterns, ranked by cost

### 1. Duplicate summary rows from weak normalisation (about 70 rows; 9 of 10 products)

- **What happens:** the same ADR appears as several summary rows.
  - **termCanonical is part of the key:** ARDS in Cancidas, Pruritis in Mepact, Pseudogout and transient thrombocytopenia in Filgrastim, and Olanzapine's 6 identical `transient asymptomatic elevations…` rows.
  - **Parenthetical or "including" variants:** Sweets syndrome; Dystonia (including oculogyration); Seizures where…; Thromboembolism (including PE and DVT).
  - **Prose paraphrases of table terms:** `increase in blood urea` vs `Blood urea increased`; `Extremity pain` vs `Pain in extremity`.
  - **Prefix and suffix forms:** "At the injection site: pain" vs "Pain at the injection site" (Gardasil 9).
  - **Abbreviations:** HFS vs PPE (Capecitabine).
  - **Fragments of coordinated phrases:** `cholesterol`, `glucose levels` (Olanzapine).
- **Products:** Twinrix, Cancidas, Mepact, Filgrastim, Olanzapine, Capecitabine, Gardasil 9, Afstyla, Yescarta.
- **Fix:**
  - **Post-processing:**
    - Key the summary on a normalised adverseEvent only: casefold; strip footnote markers and trailing "(see section …)"; strip parenthetical and "including …" tails into a qualifier field; rewrite "X at the injection site" and "At the injection site: X" to one form.
    - Never key on termCanonical.
    - Build a per-label abbreviation map from "Long form (ABBR)" and "ABBR (long form)" patterns on the page (HFS, CRS, GvHD, ARDS, DRESS) and merge on it.
  - **Prompt:** "When prose names an ADR that is also in this product's table, use the table's preferred term". Also: "A coordinated phrase 'elevated X, Y and Z levels' means 'elevated X levels', 'elevated Y levels', 'elevated Z levels'".

### 2. Summary aggregation loses or corrupts frequency and role (about 45 rows; 7 products)

- **What happens:** one summary row per adverseEvent merges contexts from different tables or populations and picks one value.
  - **Merged populations:** Cancidas adult/paediatric, Capecitabine monotherapy/combination, Afstyla PTPs/PUPs.
  - **Minority run wins:** Olanzapine arthralgia ("very common", 1 run in 3) and Afstyla FVIII inhibition.
  - **Inconsistent rule:** sometimes the highest category wins (Cancidas, Afstyla), sometimes the first page (Capecitabine).
  - **Role and parent mixed:** eventRole comes from one context and parentEvent from another, giving `reaction` with a parentEvent. Examples: Twinrix Pruritus; 9 Mepact table ADRs with parent "severe allergic reaction"; Afstyla Chills; Olanzapine somnolence and lethargy; Capecitabine GI terms.
- **Products:** Twinrix, Cancidas, Mepact, Olanzapine, Capecitabine, Afstyla, Filgrastim (context level).
- **Fix:**
  - **Post-processing:**
    - Take frequencyCategory by majority vote over runs within the same (page, table cell or tableLocation) first, then across tables.
    - Keep one frequency per population or treatment arm (a `frequencyByPopulation` list, or a summary key of event × population). Do not collapse to one category.
    - Set eventRole and parentEvent together from the same context. Tag a row manifestation only if no context lists it as a standalone reaction; otherwise reaction with an empty parent.

### 3. Footnote and "includes" lists are not extracted as manifestations (about 165 terms; 5 products)

- **What happens:** grouped-term footnotes are ignored, so their included terms get no rows.
- **Products:**
  - Yescarta: footnotes a–kk, about 150 PTs, including ICANS, capillary leak syndrome, DIC and pulmonary embolism.
  - Filgrastim: footnote c, 7 musculoskeletal pain terms.
  - Cancidas: the "elevated liver values (ALT, AST, ALP, …)" parenthetical.
  - Capecitabine: "loss of fingerprints".
  - Olanzapine: PE and DVT inside thromboembolism.
- **Fix:**
  - **Prompt:** "Footnotes of the form 'X includes A, B, C' and parentheticals listing component terms define manifestations: emit one manifestation row per included term with parentEvent=X and the parent's frequency."
  - **Page units:** footnotes often sit on the next page (Yescarta page 13), so the 4.8 unit must include the footnote page. Downstream users can drop the rows by role.

### 4. Grounding fails on soft hyphens, hyphenated line breaks, glued footnote letters and page breaks (about 8 ADRs fully lost, about 20 rows at reduced agreement; 3 products)

- **What happens:** words split by a soft hyphen or line break (`U+FFFE`/`U+00AD`, "Thrombocyto-\npenia", "hyper-\npigmentation", "ami-\nnotransferase", "Pyro-\nphosphate") or glued to a footnote letter ("Constipatione") fail `quote_not_on_page`. A single bad token in a quoted list also kills every event that shares the quote: Capecitabine skin row, 11 events × 2 runs.
- **Products:** Filgrastim (Thrombocytopenia very common and AST increased missed; Pseudogout frequency lost), Capecitabine (3 skin ADRs missed, 5 at 0.33, 2 at 0.67), Gardasil 9 ("tonicclonic" in the evidence quote survived).
- **Fix:**
  - **Grounding rule:**
    - Before matching, normalise both page and quote: remove U+FFFE and U+00AD; join `-\s*\n`; collapse whitespace; also try with trailing footnote letters, digits, `*` and `#` stripped.
    - Ground each event against its own span (the event string, or the shortest list item containing it), not the whole list quote.
    - Allow a quote to span the page break into the next unit.

### 5. `event_not_in_quote` throws away metadata-bearing sentences (about 100 dropped rows; 5 products)

- **What happens:** quotes that carry a % but not the literal event name are dropped. Examples:
  - Olanzapine: weight gain "≥ 15% was common (4.2%)", prolactin "approximately 30%" (60 rows).
  - Yescarta: "CRS occurred in 92%" against event "Cytokine release syndrome" (17 rows).
  - Capecitabine: HFS 53–60 % (6 rows).
  - Afstyla: FVIII inhibition "very common (PUPs)*".
- The ADR survives elsewhere, but the % and population metadata are lost.
- **Products:** Olanzapine, Yescarta, Capecitabine, Afstyla, Coagadex, Mepact.
- **Fix:**
  - **Grounding rule:** accept when the quote has the event, its abbreviation (from the map in pattern 1) or its synonym, or when the event occurs in the same sentence or footnote as the quote on the page (a ±1 sentence window).
  - **Prompt:** "quote the whole sentence, including the event name".
  - **Coagadex caveat:** the same rule there only dropped class-effect rows by accident. Handle class-effect rows explicitly (pattern 6) rather than by grounding luck.

### 6. Statements about other products or the drug class: inconsistent attribution and silent drops (about 30 rows; 5 products)

- **What happens:** the same SmPC template ("Hypersensitivity or allergic reactions (which may include …) have been observed rarely with … factor VIII products / other haemophilias") gives different results:
  - Afstyla keeps 18 rows, even after judge "no" verdicts.
  - Coagadex drops them.
  - Gardasil 9's qHPV Table 2 (6 events, agreement 1.0) disappears with no entry in `dropped`.
  - Twinrix's monovalent-vaccine-only events are kept without a flag.
  - Mepact's comparator-arm events are correctly excluded, but silently.
- **Products:** Afstyla, Coagadex, Gardasil 9, Twinrix, Mepact.
- **Fix:**
  - **Prompt and schema:** add an `attribution` field (this_product / drug_class / related_product / comparator_arm / negated) instead of deciding inclusion in the model.
  - **Post-processing:** keep all rows tagged. Write every row removed after grounding (negation, comparator or other-product filters) to `dropped` with its reason, so that drops can be audited.
  - **Judge policy:** a judge "no" should set a flag (or demote to `attribution=drug_class`), not be ignored.

### 7. Tables that continue across pages lose the frequency column (11 rows; 1 product; likely common elsewhere)

- **What happens:** Capecitabine page 18 continues Table 5 without its header, and every row there has an empty frequencyCategory. The same risk exists for Cancidas pages 7–8 and Filgrastim pages 13–15, which worked here because the header repeats.
- **Fix:**
  - **Page units:** pass the previous page's last table header and column state, or the last 30 lines, as context for the next page unit. Or extract 4.8 as one multi-page unit when a table spans pages.
  - **Post-processing:** fill a missing frequency from another run's or page's context for the same event and table.

### 8. Metadata errors (about 30 contexts; 5 products)

- **Thresholds stored as rates:** "seen in ≥ 1 %" → 1.0 and "(≥ 10 %)" → 10.0 (Olanzapine). Fix: in the prompt, a threshold is not frequencyPercent; add `frequencyQualifier` (≥, <, up to).
- **Frequency derived from a subset:** categories derived from serious-only or Grade ≥3 percentages (Yescarta seizure and tachypnoea 1% → "common derived"). Fix: derive frequencyCategory only from all-grade incidence; keep the subset % with severity.
- **Comparator recorded as treatment:** "placebo" appears as treatmentDescription when placebo is only the comparator (Olanzapine hallucinations).
- **Source mislabelled:** post-marketing "not known" is labelled `stated` when it is implied (Twinrix). Use `implied`.
- **Thinly filled population:** filled in only 1 run in 3 (Cancidas paediatric table, Twinrix paediatric footnote), and free-text variants split context agreement (Yescarta). Fix: carry section headings ("Paediatric population", "Table 5 … combination") into the unit prompt as explicit context. Normalise population text before computing context agreement.
- **Table markers not parsed:** "+" (grade 3–4 basis, Capecitabine), "#" (Grade ≥3 lab basis, Yescarta), "*" (post-marketing, Gardasil 9) and "e" (higher than placebo, Filgrastim). Fix: prompt the model to resolve footnote markers into severity, source or qualifier fields.

### 9. Non-ADR groupings, combined terms and hypothetical rows (about 15 rows; 5 products)

- **Rows that are not ADR groupings:** SOC names or summary sentences tagged as grouping: "Nervous system disorders" (Mepact), "Reported clinical and laboratory abnormalities" (Cancidas).
- **Combined terms not split:** "Toxic epidermal necrolysis and Stevens-Johnson syndrome" (Cancidas), "Ventricular tachycardia/fibrillation, sudden death" (Olanzapine).
- **Hypothetical manifestations:** "insufficient clinical response" (Afstyla).
- **Fix:**
  - **Post-processing:** drop or flag any grouping whose text equals a MedDRA SOC name; split on " and " or "," only when both sides are known terms, keeping the original as a qualifier.
  - **Prompt:** "Do not tag a grouping unless the label lists member ADRs for it."

### 10. Multi-SmPC PDFs (1 product)

- **What happens:** Olanzapine has 4 identical strength SmPCs; 2 were extracted. There was no harm because the texts are identical, but if extraction picks only some SmPCs on purpose, the logic should be confirmed and documented. If the strengths had differed (as in some multi-formulation PDFs), ADRs would be missed silently.
- **Fix:** hash each 4.8 section. Extract once per distinct hash and record the duplicates.
