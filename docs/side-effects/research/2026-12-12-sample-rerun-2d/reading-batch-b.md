# Batch B: side-effect extraction (prompt v7) checked against the PDFs

Method: the Read tool could not render PDFs on this box (no pdftoppm). Section 4.8 text was pulled with pdfplumber, and every table page was rendered to PNG with pypdfium2 and read as an image to check column alignment and indentation. Pages before and after the listed ones were checked too.
Count conventions: "correct" covers reaction rows only. Manifestation and grouping rows are counted on their own. A correctly tagged manifestation is not counted as a duplicate of its parent.

---

## 1. Lyvdelzi (seladelpar), EMEA/H/C/004692, p5
- 7 rows: **4 reactions correct, 0 wrong**. **3 manifestations correct**. 0 groupings. **0 missed**.
- Table 1 holds Headache, Abdominal pain^a, Nausea and Abdominal distension, and all four rows are present with the right category. The prose rates (11.1 / 7.2 / 6.5 / 3.9 %) go into frequencyPercent. `severity=non-serious` is set in 1 of 3 runs ("These adverse reactions were non-serious").
- Footnote "a Includes abdominal pain, abdominal pain upper, abdominal pain lower, and abdominal discomfort." gives the manifestations Abdominal pain upper / lower and Abdominal discomfort, with parent Abdominal pain. No self-referencing row is made for "abdominal pain", which is right.
- **quoteFromPage**: this is the only product in the batch with `quoteFromPage=true` (3 context rows, each from 1 of the 3 runs; tableLocation empty). The quote is the real footnote and it is short. It names the term. It does not name the parent as a parent: the footnote marker on "Abdominal pain^a" is what links them. That is acceptable here.

## 2. Ziextenzo (pegfilgrastim), EMEA/H/C/004802, p6–9
- 54 rows: 35 reactions, **~31 correct, 4 duplicates or wrong**. **17 manifestations, all correct**. 2 groupings (1 right, 1 wrong). **0 missed**.
- Duplicates:
  - `sickle cell crises` (prose, agreement 0.33) duplicates `Sickle cell anaemia with crisis` (table).
  - `Hypersensitivity-type reactions` (prose) duplicates `Hypersensitivity reactions` (table).
  - `MDS/AML` (p9 epidemiology sentence) is left unsplit next to `Myelodysplastic syndrome` and `Acute myeloid leukaemia`.
  - `Serious allergic reactions` ("Serious allergic reactions, including anaphylaxis … (uncommon)") is really a grouping or a duplicate of hypersensitivity.
- Wrong grouping: `serious adverse reactions` ("A higher frequency of serious adverse reactions in younger children aged 0-5 years (92%)"). The **judge said `no` and the row is still in the summary**.
- Manifestations are right:
  - Musculoskeletal pain: "(myalgia, arthralgia, pain in extremity, back pain, musculo-skeletal pain, neck pain)" gives 5 rows. The self-reference is skipped.
  - Hypersensitivity-type reactions: "including skin rash, urticaria, angioedema, dyspnoea, erythaema, flushing, and hypotension" gives 7 rows.
  - Pulmonary adverse reactions gives 4 rows. `Pulmonary adverse reactions` is correctly a grouping.
  - Injection site erythaema is parented to Injection site reactions.
- Investigations rows (`Elevations in uric acid`, `… lactate dehydrogenase`, `… alkaline phosphatase`, `Transient elevations in LFTs for ALT` and `… for AST`) are tabulated ADRs and correctly split from "A and B" / "ALT or AST".
- Metadata is good:
  - Capillary leak syndrome: population "cancer patients undergoing chemotherapy".
  - Sickle cell: population "sickle cell patients".
  - Headache and Nausea: very common, "patients receiving chemotherapy".
- Dropped rows (8):
  - Run 3 manifestation rows were dropped because the quote was elided ("Musculoskeletal pain (myalgia, ... neck pain)"). The same elided form survives for the hypersensitivity manifestations ("Hypersensitivity-type reactions, including ... angioedema ... hypotension"). Ellipsis quotes are grounded inconsistently.
  - No real ADR was lost.

## 3. Brukinsa (zanubrutinib), EMEA/H/C/004978, p8–12 (capsules) and p34–38 (tablets)
- 45 rows: 42 reactions, **~38 correct, 4 duplicates or wrong**. 3 manifestations correct. **~9 rows mis-tagged as reaction** that should be manifestation. **0 missed**.
- **v7 sub-row rule only half works.** On the page image (p10), these rows are indented under § terms:
  - Contusion, Petechiae, Purpura and Ecchymosis under Bruising§.
  - Haematuria, Epistaxis and GI haemorrhage under Haemorrhage/Haematoma§.
  - Arthralgia and Back pain under Musculoskeletal pain§.
  - Fatigue and Asthenia under Fatigue§.
  - Febrile neutropenia under Neutropenia§.

  Context rows tag them correctly, e.g. Contusion: 13 manifestation vs 2 reaction (the reaction contexts are all from tablet page 37). The **summary still says `reaction`**. Only Asthenia, Febrile neutropenia and GI haemorrhage come out as manifestations. Lower respiratory tract infection behaves the same way (13 manifestation vs 5 reaction). **The summary role rule lets any `reaction` context win.**
- Parent names vary across runs: "Haemorrhage", "Haemorrhage/Haematoma", "Haemorrhage/haematoma".
- "A and B" splitting:
  - "Atrial fibrillation and flutter" gives `Atrial fibrillation` and `Atrial flutter` (right).
  - It also gives `Atrial fibrillation and flutter` (unsplit duplicate) and `Flutter` (a fragment that dropped the head noun, agreement 0.33). Both are wrong.
  - "Haemorrhage/Haematoma§" gives `Haemorrhage`, `Haematoma` **and** `Haemorrhage/haematoma`. Keep the single MedDRA grouped term or the split pair, not both.
- `Platelet count decreased` (prose, "derived") duplicates `Platelets decreased` (table).
- **frequencyByPopulation**:
  - Monotherapy and combination are kept apart (right, not wrongly merged).
  - The combination regimen appears under 3–4 label variants per row: "patients with follicular lymphoma / Zanubrutinib in combination with obinutuzumab", "- / zanubrutinib in combination with obinutuzumab", and "patients with follicular lymphoma / **Adverse reactions of** zanubrutinib in combination with obinutuzumab" (the table caption leaking in). **Normalisation is not working.**
  - Neutrophil count decreased: the monotherapy 52 % is labelled "- / -".
  - Haemoglobin decreased and Platelets decreased lost their monotherapy entries (26 %, 39 %) and show only the combination (31 %, 65 %).
  - Headline categories follow monotherapy (Arthralgia very common 15 %), which is right.
- **Comparator**: the "obinutuzumab alone 43 % / 11 %" platelet rates were dropped (all 15 dropped rows are this comparator), which is correct. The 65 % combination rate survives.
- Metadata noise:
  - Severity labels are not normalised: "grade ≥3", "Grade 3 or higher", "Grade ≥3", "grade 3 or higher".
  - "0" grade ≥3 cells become `frequencyPercent=0.0` contexts.
- Both SmPC copies are merged into the same rows (pages 10;36), which is right. There were no dropped manifestations and no quoteFromPage rows, so the "fewer manifestation drops" check is met: 0 drops.

## 4. Tecartus (brexucabtagene autoleucel), EMEA/H/C/005102, p10–13
- 86 rows: 81 reactions, **~78 correct, 3 duplicates or wrong**. 2 manifestations correct. 3 groupings (2 right). **1 borderline miss**.
- All ~70 Table 1 terms are present with the right category.
- Prose extras are genuine: `agitation` (11 %), `confusional state` (27 %), `cerebral oedema` ("serious cases of cerebral oedema which may become fatal have occurred in patients treated with Tecartus"). They are lower-case and not canonicalised.
- Duplicates or wrong:
  - `Seizures, including status epilepticus` (0.33) duplicates `Seizures` plus the manifestation `Status epilepticus` (parent Seizures, correct).
  - `infections` is a `reaction` in the summary while 13 of 16 contexts say `grouping`. Same role-resolution issue as Brukinsa. It overlaps the four tabulated infection terms.
  - `Prolonged cytopenias` and `Cytopenias` are both groupings, which is redundant.
- **Subset rates are excluded correctly**: "signs or symptoms associated with CRS among the patients who experienced CRS included pyrexia (94%), hypotension (64%) …". Pyrexia and Hypotension carry no 94 % / 64 % in frequencyByPopulation. `Sinus tachycardia` is a manifestation of CRS (prose_only, judge yes).
- **Population normalisation fails**:
  - Cytokine Release Syndrome has 7 entries for 3 real populations: "ZUMA-2 and ZUMA-3 (n=182)", "patients in ZUMA-2 and ZUMA-3 (n=182) and post-marketing reporting", "relapsed/refractory MCL", "relapsed/refractory mantle cell lymphoma", "… (ZUMA-2)", "relapsed/refractory B-cell precursor ALL", "… (ZUMA-3)".
  - Encephalopathy and infections show the same pattern: MCL 51 % / ALL 57 %, each 2–3 times.
  - The Encephalopathy headline uses the pooled 27 % (pooled n=182 is the main population), which is right.
- Missed (borderline): "secondary malignancy of T-cell origin" (reported with other CAR-T products and "might also occur" with Tecartus). It is a class warning.
- Dropped rows: 3 × Hypogammaglobulinaemia, because the quote spells it "hypogammaglobulinemia" (US spelling). The row survives, but the Grade ≥3 1 % metadata is lost.

## 5. Amversio (betaine), EMEA/H/C/005637, p4
- 18 rows: **15 reactions correct, 0 wrong**. 2 manifestations correct. 1 grouping (acceptable). **0 missed**.
- Every table term is present with the right category.
- `hypermethioninemia` (prose, "patients with CBS deficiency") is a genuine reaction, separate from `blood methionine increased`.
- Manifestations: "Symptoms of cerebral oedema include morning headaches with vomiting and/or visual changes" gives `morning headaches` (canonical Headache) and `visual changes`, parent `brain oedema`. The parent is mapped to the table term, which is right. The vomiting manifestation collapses into the reaction row, which is fine.
- `dental disorders` (grouping), from "Gastrointestinal disorders like … and dental disorders may occur uncommonly", is acceptable.
- One brain oedema context was dropped because its quote says "cerebral oedema" (a synonym), which did no harm. `severity=severe` is set in only 1 of 3 runs.

## 6. Jaypirca (pirtobrutinib), EMEA/H/C/005863, p7–8
- 26 rows: 22 reactions, **22 present**. 2 manifestations correct. **2 groupings wrong**. **4 reactions should be manifestations**. **0 missed**.
- All 24 table terms are present. "Atrial fibrillation/atrial flutter" is split into 2 rows (right, with no unsplit duplicate). Frequencies and percentages are right (agreement 0.67 on frequency).
- `Contusion` and `Petechiae` are manifestations of Bruising^b. They are correct, and their evidence quote ("Bruising ... Contusion Very common (14.2) 0.1") is elided.
- **Parent lost across a page break**: Epistaxis, Haematuria, Haematoma and Conjunctival haemorrhage are indented under Haemorrhage^b (end of p7). The indented rows continue at the top of p8 and are all tagged `reaction`.
- **Footnote ^b is handled inconsistently**: `Rash^b` "Very common (19.2)" and `Bruising^b` "Very common (17.0)" are tagged `grouping`. `Haemorrhage^b`, `Neutropenia^b`, `Anaemia^b` and `Thrombocytopenia^b` (same footnote, "Includes multiple adverse reaction terms") are `reaction`. A term with its own frequency should be a reaction.

## 7. Tolvaptan Accord (tolvaptan), EMEA/H/C/005961, p8–9
- 40 rows: 39 reactions, **38 correct, 1 duplicate**. 1 manifestation correct. **0 missed**.
- All 38 table terms are present with the right column, checked on the rendered page (Nausea and Thirst are very common, the rest as placed). The prose rates thirst 18 %, dry mouth 9 % and pollakiuria 6 % are attached.
- Duplicate: `Rapid correction of hyponatremia, sometimes leading to neurological symptoms` (0.33), next to `Rapid correction of hyponatremia` plus the manifestation `Neurological symptoms`.
- The manifestation `Neurological symptoms` inherits "very common" from its parent, but the label states no frequency for the symptoms.
- Footnotes 2 and 3 become populations (Elevated transaminases: "hyponatremia secondary to SIADH"; Acute hepatic failure: "patients with ADPKD"), which is good. Footnote 1 ("observed in clinical trials investigating other indications") is not recorded on 12 terms (minor).

## 8. Capvaxive (21-valent pneumococcal conjugate), EMEA/H/C/006267, p5–7
- 24 rows: 23 reactions, **22 correct, 1 duplicate**. **3 with the wrong headline category**. 1 manifestation correct. **0 missed**.
- Duplicate: `Hypersensitivity reaction, including bronchospasm` (0.33), next to `Hypersensitivity reaction` plus the manifestation `bronchospasm`.
- **Headline is not the main population's.** "Unless otherwise stated the frequency categories are based on … 4 914 individuals 18 years of age and older", so adults are the main population. The headline takes the child column:
  - `Injection-site erythema`: headline very common, adults "Common*†".
  - `Injection-site swelling`: headline very common, adults common.
  - `Arthralgia`: headline common, adults "Uncommon".
- **Population labels are not merged**: "individuals 18 years of age and older" and "Adults" are separate entries on almost every row. "Children and adolescents 2 to less than 18 years" and "… years of age" are separate on Malaise.
- The footnote "* very common in individuals 18 to 49 years of age" is not captured. Prose percentages go to the right population: injection-site pain 52.9 % adults, 67.7 % children.

## 9. Conexxence (denosumab), EMEA/H/C/006268, p6–9
- 42 rows: 30 reactions, **~23 correct, ~7 duplicates or wrong**. **12 manifestations correct**. **0 missed**.
- All 21 Table 1 terms are present. `Hypercalcaemia` (paediatric, "Serious hypercalcaemia has been reported") is genuine.
- Duplicates (hypersensitivity has 4 rows for one concept, lab declines 2 rows):
  - `Drug hypersensitivity` (table), `Drug-related hypersensitivity`, `Drug-related hypersensitivity reactions` and lower-case `hypersensitivity` (summary sentence).
  - `Decline of serum calcium level` and `Declines of serum calcium levels` (0.33 each). These are lab findings that duplicate each other and Hypocalcaemia.
- Wrong: `Skin infections`. The label says incidence was "similar in the placebo and the denosumab groups", and the only ADR in it is Cellulitis, which has its own row.
- Borderline:
  - `Influenza-like illness` (common 1.2 %): "it was not identified via a stratified analysis".
  - `Acute renal injury`: a complication of the paediatric hypercalcaemia (judge "unclear"). It should be a manifestation of Hypercalcaemia.
- Manifestations:
  - Severe symptomatic hypocalcaemia: QT interval prolongation, tetany, seizures, altered mental status (4 rows).
  - Symptoms of hypocalcaemia: paraesthesias, muscle stiffness, twitching, spasms, muscle cramps (5 rows).
  - Drug-related hypersensitivity: erythema, facial swelling, urticaria (3 rows).

  All are genuine. The parent should be the table term `Drug hypersensitivity`. Every manifestation gets frequencyCategory "not known", which the label does not state.
- **Comparator arms are handled correctly**:
  - Influenza-like illness keeps 1.2 % denosumab and drops placebo 0.7 %.
  - Diverticulitis keeps 1.2 % denosumab (ADT) and drops placebo 0 %.
  - Placebo rates for Skin infections stay out of the summary.
- **Population normalisation fails badly on Osteonecrosis of the jaw**: 11 entries where there are about 3 populations (pooled trials; PMO extension at 3 / 5 / 10 years; retrospective cohort up to 3 / 5 years). The same population appears as "postmenopausal women with osteoporosis at 3 years of denosumab treatment / denosumab" and as "postmenopausal women with osteoporosis, denosumab treatment for 3 years / -".
  - Diverticulitis and Atypical femoral fractures each repeat one population with treatment "denosumab" and with "-".
  - The cohort 0.51 % (5 years) is lost: 3 runs were dropped because the quote "0.51% (95% CI …) among patients using denosumab up to 5 years" does not contain "ONJ".
  - The headline category (ONJ rare, Diverticulitis uncommon) is the table's, which is right.

## 10. Pavblu (aflibercept), EMEA/H/C/006339, p8–9 (identical second SmPC on p36 not extracted)
- 54 rows: 48 reactions, **47 correct, 1 wrong**. 6 manifestations: 5 correct, **1 unsplit duplicate**. **0 missed**.
- All 47 Table 1 terms are present with the right category. The prose percentages are attached (conjunctival haemorrhage 25 %, retinal haemorrhage 11 %, visual acuity reduced 11 %, eye pain 10 %, cataract 8 %, IOP 8 %, vitreous detachment and floaters 7 %).
- Wrong: `Arterial thromboembolic events`. The label says "no notable difference between the groups treated with aflibercept and the respective comparator groups"; it is a theoretical class risk. The **judge said `no`, and the row is kept**.
- **Comparator**: the ranibizumab comparison ("comparable between patients treated with ranibizumab and aflibercept") does not leak into any frequency, which is right.
- Manifestations of Hypersensitivity from footnote *** ("reports of hypersensitivity included rash, pruritus, urticaria, and isolated cases of severe anaphylactic/anaphylactoid reactions"):
  - rash, pruritus and urticaria are right.
  - `anaphylactic/anaphylactoid reactions` is kept **and** split into `anaphylactic reactions` and `anaphylactoid reactions`, each at agreement 0.33: 1 duplicate.
  - All are lower-case and frequency "not known" (post-marketing), which is acceptable.
- p36 repeats the same 4.8 and is not extracted, which costs nothing here. Brukinsa's second copy was extracted, so multi-SmPC handling is not consistent.

---

## Batch totals (estimate)
| Product | Reactions correct | Reactions wrong or duplicate | Missed | Manifestations (ok / mis-tagged) | Groupings (ok / wrong) |
|---|---|---|---|---|---|
| Lyvdelzi | 4 | 0 | 0 | 3 / 0 | 0 / 0 |
| Ziextenzo | 31 | 4 | 0 | 17 / 0 | 1 / 1 |
| Brukinsa | 38 | 4 | 0 | 3 / ~9 tagged reaction | 0 / 0 |
| Tecartus | 78 | 3 | 1 (borderline) | 2 / 0 | 2 / 1 (`infections` as reaction) |
| Amversio | 15 | 0 | 0 | 2 / 0 | 1 / 0 |
| Jaypirca | 22 | 0 | 0 | 2 / 4 tagged reaction | 0 / 2 (Rash, Bruising) |
| Tolvaptan | 38 | 1 | 0 | 1 / 0 | 0 / 0 |
| Capvaxive | 22 (3 wrong headline) | 1 | 0 | 1 / 0 | 0 / 0 |
| Conexxence | 23 | 7 | 0 | 12 / 0 | 0 / 0 |
| Pavblu | 47 | 1 | 0 | 5 / 1 duplicate | 0 / 0 |

Precision on reaction rows is about 318/339 (≈94 %). Recall on tabulated ADRs is about 100 %; the only misses are borderline prose class effects. Most of the remaining errors are duplicates, role tags and population labels, not missed ADRs.

---

## Patterns (ranked by cost across these 10 products)

1. **Combined or "including" terms kept next to their split parts** (precision, about 9 rows, 7 products):
   - Brukinsa: `Atrial fibrillation and flutter` plus the fragment `Flutter`, and `Haemorrhage/haematoma`.
   - Tecartus: `Seizures, including status epilepticus`.
   - Tolvaptan: `Rapid correction of hyponatremia, sometimes leading to neurological symptoms`.
   - Capvaxive: `Hypersensitivity reaction, including bronchospasm`.
   - Pavblu: `anaphylactic/anaphylactoid reactions`.
   - Ziextenzo: `MDS/AML`.

   These are almost always minority-run rows (agreement 0.33). **Fix (post-processing):** in the summary, drop a row whose name is "A and B", "A/B" or "A, including B" (or "…, sometimes leading to …") when rows for A and B, or A plus manifestation B, exist for the same product and page. **Prompt fix:** when splitting "X A and B", carry the head noun across: "Atrial fibrillation and flutter" gives "Atrial fibrillation" and "Atrial flutter", never "Flutter". The fragment guard can also be a post-check: drop a split piece that is a suffix of a sibling's head noun.

2. **Prose variants of a table term not merged** (precision, about 8 rows, 4 products):
   - Ziextenzo: `Hypersensitivity-type reactions` / `Hypersensitivity reactions`, and `sickle cell crises` / `Sickle cell anaemia with crisis`.
   - Conexxence: `Drug hypersensitivity` / `Drug-related hypersensitivity` / `…reactions` / `hypersensitivity`, and `Decline(s) of serum calcium level(s)`.
   - Brukinsa: `Platelet count decreased` / `Platelets decreased`.
   - Tecartus: `infections` next to the infection rows.

   **Fix (termCanonical step):** lemmatise and strip "-type", "-related", "reaction(s)"; then, within a product, map a prose term to the tabulated term when one is a token-subset or near-match of the other. Map manifestation parents to the same canonical term, so Conexxence's parent becomes `Drug hypersensitivity`.

3. **Summary role: any `reaction` context wins over a majority of `manifestation` contexts, and sub-row parents are lost across a page break** (role accuracy, about 14 rows, 3 products).
   - Brukinsa: 9 indented rows such as Contusion are 13 manifestation vs 2 reaction in context, yet `reaction` in the summary.
   - Jaypirca: the Haemorrhage sub-rows continue on p8 and lose their parent.
   - Tecartus: `infections` is 13 grouping vs 3 reaction in context.

   **Fix:** resolve the summary role by majority vote across contexts. Let `reaction` win only if the term also appears as its own unindented table row or as a standalone prose ADR; tie-break to manifestation when a parent is given. For tables that run across pages, pass the last SOC and parent row of the previous page into the next page's prompt ("this table continues; the previous row was Haemorrhage^b, indented rows follow").

4. **Population labels not normalised** (metadata, 4 products: Tecartus, Conexxence, Brukinsa, Capvaxive). The v7 normalisation is not visible in the output:
   - Tecartus CRS: 7 entries for 3 populations.
   - Conexxence ONJ: 11 entries for about 3.
   - Brukinsa: 3–4 labels for the obinutuzumab combination, including the table caption "Adverse reactions of …".
   - Capvaxive: "Adults" vs "individuals 18 years of age and older".

   Nothing was wrongly merged: monotherapy vs combination, MCL vs ALL and adults vs children all stay apart. **Fix:**
   - Build a per-product population dictionary first, from table column headers, "Table N … in patients with X (n=…)" captions and the subsection headers (one cheap call, or regex).
   - Map every context to it. Strip parenthesised study IDs and n=, expand abbreviations (MCL, ALL), and drop caption prefixes ("Adverse reactions of").
   - Merge entries whose (population, treatment) differ only by "-" vs a value at the same rate.

5. **Headline frequencyCategory is the maximum across populations, not the main population's** (precision of frequency, 3 rows in Capvaxive; it would also affect Brukinsa where combination rates are higher). **Fix:** mark one population as main: the one named in "unless otherwise stated", the first column, or the largest pooled n. Take the headline from it, and fall back to the maximum only when no population is marked.

6. **Judge `no` verdicts are not applied** (precision: 2 rows, Ziextenzo `serious adverse reactions` and Pavblu `Arterial thromboembolic events`). **Fix:** drop judgeVerdict=no rows from the default summary, or set a `rejected` flag that downstream users filter on by default.

7. **Prose events with a negative or comparator-equal statement extracted as ADRs** (precision: about 3 rows):
   - Conexxence `Skin infections`: "similar in the placebo and the denosumab groups".
   - Conexxence `Influenza-like illness`: "not identified via a stratified analysis".
   - Pavblu ATE: "no notable difference … comparator".

   **Fix (prompt):** an event whose rate is said to be similar to placebo or comparator, or whose signal was not confirmed, is not an ADR of the product unless it is also tabulated. **Judge policy:** send prose_only rows that contain comparator language to the judge first.

8. **Grounding too strict on spelling, abbreviations and elided quotes** (lost metadata, not lost ADRs):
   - Tecartus: "hypogammaglobulinemia" vs "-aemia" drops the Grade ≥3 1 %.
   - Conexxence: ONJ cohort 0.51 % dropped because the quote lacks "ONJ"; Amversio "cerebral" vs "brain oedema".
   - Ziextenzo: run-3 manifestation quotes with "...". Other elided quotes pass when the elided fragment holds the term, so the check is inconsistent.

   **Fix:** normalise US/UK spellings (ae/e, oe/e) and abbreviations defined on the page before the event-in-quote check. Let grounding widen the quote to the full sentence containing the matched span, then look for the event there. Handle "..." the same way everywhere: check each fragment and require the term in at least one.

9. **"Includes multiple terms" footnote misread as grouping** (role: Jaypirca `Rash^b` and `Bruising^b`). **Fix (prompt):** a table row with its own frequency or percentage is a `reaction`, even when a footnote says it pools several terms. Use `grouping` only for untabulated umbrella phrases.

10. **Manifestations inherit the parent's frequencyCategory** (Tolvaptan `Neurological symptoms` very common; Conexxence hypocalcaemia signs "not known"). **Fix:** leave frequencyCategory empty on a manifestation unless the label gives one for it.

11. **Metadata noise** (low cost): severity vocabulary is not normalised ("grade ≥3" / "Grade 3 or higher" / "Grade ≥3"), "0" grade ≥3 cells become frequencyPercent 0.0 (Brukinsa), and manifestation names stay lower-case (Pavblu, Tecartus). **Fix:** map severity to an enum (all / grade≥3 / serious / severe / fatal), skip 0 % contexts, and title-case adverseEvent.

12. **Multi-SmPC PDFs:** Brukinsa's capsule and tablet sections are both extracted and merged correctly. Pavblu's identical second 4.8 (p36) is not extracted. That costs nothing here, but it would lose ADRs if the second SmPC differed. **Fix:** detect repeated "4.8 Undesirable effects" headers and either always extract each, or extract only one after checking the text is the same.

**v7 checks in short:**
- Sub-row parenting is correct in the contexts but undone by summary role resolution (Brukinsa) and by page breaks (Jaypirca).
- "X includes A, B" and "reports of X included A, B" give correctly parented manifestations (Ziextenzo, Conexxence, Pavblu, Lyvdelzi).
- "A and B" splitting works in Ziextenzo but leaves the unsplit row and fragments elsewhere.
- quoteFromPage appears only in Lyvdelzi (3 rows); the quotes are real, short and name the term. Brukinsa has no manifestation drops. Yescarta is not in this batch.
- Subset rates are excluded (Tecartus CRS signs).
- Comparator and placebo arms are excluded (Brukinsa obinutuzumab arm, Conexxence placebo, Pavblu ranibizumab) while the active arms stay.
- Population-label normalisation is not effective, and the headline is not always the main population's (Capvaxive).
