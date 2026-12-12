# Batch B: v6 extraction read against the PDFs (10 products)

Method: I extracted the PDF text with pypdfium2 because poppler is not on the box, so the Read tool could not render pages. I read section 4.8 in full for every product, from the heading to 4.9, including the pages before and after the listed ones. For the rotated multi-column table in Tolvaptan, I checked which column each term sits in from the character coordinates.

Counting convention: correct/wrong counts cover `reaction` rows. Manifestation and grouping rows are counted separately.

| Product | rows | reaction correct | wrong / dup | manif. / grouping (ok?) | ADRs missed |
|---|---|---|---|---|---|
| Lyvdelzi 004692 | 7 | 4 | 0 | 3 / 0 (ok) | 0 |
| Ziextenzo 004802 | 54 | 32 | 4 dup | 16 / 2 (ok) | 0 |
| Brukinsa 004978 | 40 | 39 | 1 dup | 0 / 0 (13 sub-terms should be manifestations) | 0 (13 manifestation tags) |
| Tecartus 005102 | 84 | 79 | 1 wrong role + ~10 wrong percents | 0 / 4 (ok) | 0 |
| Amversio 005637 | 18 | 14 | 1 dup | 2 / 1 (ok-ish) | 0 |
| Jaypirca 005863 | 25 | 25 | 0 | 0 / 0 | 0 |
| Tolvaptan Accord 005961 | 39 | 38 | 0 | 1 / 0 (ok) | 0 |
| Capvaxive 006267 | 22 | 22 (3 wrong headline) | 0 | 0 / 0 | 1 manifestation (bronchospasm) |
| Conexxence 006268 | 40 | 23 | 4 dup + 1 wrong | 12 / 0 (ok) | 0 |
| Pavblu 006339 | 48 | 47 | 1 wrong | 0 / 0 | 4 manifestations (footnote) |

Overall: about 323 of 336 reaction rows are genuine ADRs of the product. The ~13 wrong rows are mostly paraphrase or combined-term duplicates. Only one table or prose reaction was missed in the whole batch. Recall loss is now concentrated in footnote and sub-row manifestations. Precision loss is in duplicates and, above all, in the percentages inside `frequencyByPopulation`.

---

## Lyvdelzi (seladelpar), 004692

- Table 1 has 4 ADRs (abdominal pain, nausea, abdominal distension, headache). All 4 are present with the right category and the percentage from the prose ("abdominal pain (11.1%)" → `very common 11.1%`).
- **Footnote test passes.** "a Includes abdominal pain, abdominal pain upper, abdominal pain lower, and abdominal discomfort." gives 3 manifestation rows parented to `Abdominal pain`. The judge said yes on all 3. Nothing was lost to grounding (0 dropped rows).
- Agreement on the manifestations is 0.67: one run did not emit them, which sent all 3 to the disagreement judge.
- Evidence quotes carry the SOC and the footnote marker ("Gastrointestinal Disorders Abdominal paina"). This is cosmetic.
- Metadata: population is blank. The table title says "patients treated with seladelpar" and no specific population is stated, so blank is fine.
- Count: 4/4 correct, 3 manifestations correct, 0 missed.

## Ziextenzo (pegfilgrastim), 004802

- Every table term is present (29 table cells), as are the prose-only ADRs "respiratory failure" and "injection site erythaema (uncommon)". 0 missed.
- **Parenthetical "includes" works.** "Musculoskeletal pain (myalgia, arthralgia, pain in extremity, back pain, musculo-skeletal pain, neck pain)" gives 5 manifestations of `Musculoskeletal pain`. "Pulmonary adverse reactions (interstitial pneumonia, pulmonary oedema, …)" gives a `grouping` plus 4 manifestations. "Hypersensitivity-type reactions, including skin rash, urticaria, angioedema, …" gives a grouping plus 7 manifestations. All are correctly attributed.
- **Grounding:** in run 1 the 5 musculoskeletal manifestations were `no_quote`. They survive at 0.67 agreement, which put 4 of them in front of the disagreement judge.
- **Duplicates (4):**
  - "Elevations in lactate dehydrogenase and alkaline phosphatase" exists combined (0.33) *and* split into `Elevations in lactate dehydrogenase` and `Elevations in alkaline phosphatase` (0.67).
  - "Transient elevations in LFTs for ALT or AST" exists combined (0.67) *and* split into `…for ALT` and `…for AST` (0.33 each). That is 3 rows each for one table cell. The split forms "Transient elevations in LFTs for ALT" are not even well-formed terms.
  - `MDS/AML` (prose, p9, no frequency) duplicates the table rows `Myelodysplastic syndrome` and `Acute myeloid leukaemia`.
  - `Serious allergic reactions` (prose) paraphrases the table's `Hypersensitivity reactions`/`Anaphylaxis`. The grouping `Hypersensitivity-type reactions` is also the prose name of the table's `Hypersensitivity reactions`, so its manifestations hang off a parent that is not the table term.
- **Class effect:** p9 "Cases of capillary leak syndrome have been reported in the post-marketing setting with granulocyte colony-stimulating factor use". One run tagged it `class_effect`. The table lists CLS for this product, so the summary row correctly stays.
- `frequencyByPopulation` noise:
  - Capillary leak syndrome has three entries for one population: "cancer patients undergoing chemotherapy / -", "- / -" and "cancer patients… / following administration of granulocyte colony-stimulating factors".
  - Splenic rupture has "- / following administration of pegfilgrastim" (the treatment field holds the drug itself).
- Metadata:
  - "Bone pain… mild to moderate severity" is captured in a context. Sickle cell crisis "uncommon in sickle cell patients" lost its population because the prose rows were dropped (`event_not_in_quote`: "sickle cell crises" vs the table term).
  - The paediatric bone pain context has population "paediatric population", which is good.
- Count: 36 reaction rows, of which ~32 correct and 4 duplicates. 2 groupings and 16 manifestations are correct. 0 missed.

## Brukinsa (zanubrutinib), 004978: capsule + tablet SmPCs (pp 8-12 and 34-38), monotherapy (Table 3, n=1550) and + obinutuzumab (Table 4, n=143)

- All 37 table terms are present. The two SmPCs merge cleanly (pages "8;9;10;11;35;36;37"). 0 missed.
- **Per-regimen frequencies are right and the headline is the monotherapy one.** I checked them:
  - Haematuria: mono "Very common (11)", combo "Common (<1)" → headline very common.
  - Dizziness: 12% vs 4% → very common.
  - Nausea, Hypertension, UTI and Arthralgia are also right.
- Grade ≥3 columns stay out of `frequencyByPopulation`: they become separate contexts with `severity` set, which is the intended behaviour.
- **Sub-term hierarchy lost (manifestations).** The § terms "Includes multiple adverse reaction terms" have indented sub-rows: Pneumonia§ → Pneumonia, Lower respiratory tract infection; Bruising§ → Contusion, Petechiae, Purpura, Ecchymosis; Haemorrhage/Haematoma§ → Haematuria, Epistaxis, Gastrointestinal haemorrhage; Musculoskeletal pain§ → Arthralgia, Back pain; Fatigue§ → Fatigue, Asthenia.
  - All 13 sub-rows are summary `reaction` rows. Only 10 of 789 contexts tagged any as manifestation (for example "Contusion … manifestation, Bruising" on p11, in one run).
  - Where the sub-term repeats the parent name (Pneumonia 24 vs 15; Fatigue 18 vs 14), the rows were merged. The evidence quote is the sub-row ("Pneumonia Very common (15) 8", "Fatigue Very common (14) 1"), and Fatigue gets a junk entry "- / Fatigue sub-row; All Grades (%): very common 14.0%".
- **Duplicate (1):** `Platelet count decreased` (p9 prose, "65% (all grade)… 39%") vs the table's `Platelets decreased`. The prose row has no `frequencyCategory`. The obinutuzumab-alone comparator ("compared to 43%… in patients receiving obinutuzumab") was correctly dropped (14 `event_not_in_quote` rows).
- **`frequencyByPopulation` is fragmented.** Anaemia has 6 entries for 2 regimens: "- / combo", "- / mono", "patients with follicular lymphoma / combo", "follicular lymphoma / combo", "patients with B-cell malignancies / mono", "- / -".
- Severity labels are unnormalised: "all grades", "grade 3 or higher", "Grade 3 or higher", "grade ≥3", "Grade ≥3", "grade 3 or 4".
- Count: 39/40 correct, 1 duplicate, 0 missed. 13 rows lack the manifestation tag.

## Tecartus (brexucabtagene autoleucel), 005102: MCL (ZUMA-2) and ALL (ZUMA-3)

- All ~75 Table 1 terms are present with the right category. The prose-only ADRs "confusional state (27%)", "agitation (11%)" and "serious cases of cerebral oedema" are captured. 0 missed.
- **Class effect is excluded correctly.** "There have been cases of … secondary malignancy of T-cell origin" after "other CAR T-cell products" is in contexts only and absent from the summary. The assertion labels are inconsistent across runs (`other_product` ×2, `class_effect` ×1).
- **Wrong role (1):** `Sinus tachycardia` comes only from "signs or symptoms associated with CRS… sinus tachycardia (23%)". Contexts tag it a manifestation of CRS, but the summary makes it a `reaction`, "very common, derived 23%". The 23% is among CRS patients, not all patients. The other CRS signs (pyrexia, hypotension, hypoxia, chills, tachycardia, headache, fatigue, nausea) merge into their table rows, which is fine.
- **Wrong percentages in `frequencyByPopulation` / headline (~10 rows):** subset statistics land in the "- / -" (main) entry or in disease entries.
  - Dyspnoea: headline "very common 2.0%". The 2% is "Serious adverse reactions that may be associated with CRS… dyspnoea (2%)", which contradicts the very common category.
  - Hypotension "- / -: 22%" and Pyrexia "- / -: 15%" are serious CRS-associated figures. Tachycardias "3%" and Hypoxia "9%" are the same.
  - Neutropenia "- / -: 34%", Thrombocytopenia 27% and Anaemia 15% are "Prolonged… Grade 3 or higher cytopenias".
  - The MCL entries ("patients with relapsed/refractory MCL: very common 99%/98%/96%/65%/56%") are the **Grade ≥3 haematological** rates.
  - `infections` (grouping) "30%" is the Grade ≥3 rate, while its own quote says "infections (55%)".
- The per-disease populations (MCL vs ALL) exist only for the summary-paragraph percentages. Each appears under 2-3 label variants ("patients with relapsed/refractory MCL", "…mantle cell lymphoma (ZUMA-2)", "ZUMA-2 and ZUMA-3 (n=182)").
- Groupings `Neurologic adverse reactions` (69%), `Cytopenias`, `Prolonged cytopenias` (48%) and `infections` are correctly tagged.
- Footnote a, "Frequency based on Grade 3 or higher laboratory parameter" (cytopenias and the lab terms), is not reflected as severity on those table rows.
- Count: 79/80 reaction rows genuine, 1 wrong role, ~10 rows with a wrong percent. 4 groupings are ok. 0 missed.

## Amversio (betaine), 005637

- All 14 table terms are correct, all uncommon except "blood methionine increased" (very common). 0 missed.
- **Duplicate (1):** `hypermethioninemia` (from the * footnote "Uncommon cases of severe cerebral oedema and hypermethioninemia") is the prose name of the table's `blood methionine increased*`. The same footnote's "cerebral oedema" *was* merged into `brain oedema`, which is correct. One run's `brain oedema` was dropped (`event_not_in_quote`, cerebral vs brain) without loss.
- Manifestations: "Symptoms of cerebral oedema include morning headaches with vomiting and/or visual changes" gives `morning headaches` and `visual changes` → brain oedema, which is correct. The `vomiting` manifestation merged into the table's vomiting reaction, which is fine.
- `dental disorders` is tagged `grouping` from "Gastrointestinal disorders like diarrhoea, … vomiting and dental disorders may occur uncommonly". It is a real ADR of this product (summary text, not table). A grouping tag is defensible.
- Metadata: brain oedema has `severity=severe` and population "patients with CBS deficiency", both correct.
- Count: 14/15 correct, 1 duplicate. 2 manifestations and 1 grouping ok. 0 missed.

## Jaypirca (pirtobrutinib), 005863

- All 25 table terms are present with the right category and all-grades percentage (for example "Neutropeniab Very common (27.4) 22.8" → `very common 27.4%`). 0 wrong, 0 missed. The `not known` category for "Hepatic enzyme increased" is right.
- Grade ≥3, serious ("pneumonia (8.2 %)") and fatal ("0.7 %") percentages are kept as contexts with severity set and do not leak into `frequencyByPopulation`. This is the correct behaviour that Tecartus lacks.
- Footnote b, "Includes multiple adverse reaction terms", lists no terms, so there is nothing to extract.
- Noise:
  - `frequencyByPopulation` splits one population into "- / -" and "- / Jaypirca monotherapy" (9 rows).
  - The population in footnote a ("patients with B-cell malignancies") and the dose (200 mg QD) are never filled.
  - The severity value "Grade ≥ 3 (0.1 %)" embeds a percentage.
- Count: 25/25 correct, 0 missed.

## Tolvaptan Accord, 005961: rotated 4-column table (Very common / Common / Uncommon / Not known)

- All 38 terms have the right column. I verified the doubtful ones by character x-coordinates: "Rapid correction of hyponatremia" sits under *Very common* (x=175, same as "Thirst"). "Renal impairment" is Uncommon, and "Elevated transaminases", "Hepatic disorders" and "Acute hepatic failure" are Not known. 0 wrong, 0 missed.
- `Neurological symptoms` is a manifestation of `Rapid correction of hyponatremia` ("sometimes leading to neurological symptoms"). That is correct, but it was found by 1 run only.
- Percentages from the prose (thirst 18%, dry mouth 9%, pollakiuria 6%) are attached correctly.
- Metadata misses:
  - Footnote 1, "observed in clinical trials investigating other indications" (12 terms), is not recorded.
  - Footnote 3, "observed in post-marketing with tolvaptan in ADPKD", is not the population on `Acute hepatic failure`.
  - Footnote 2 (SIADH PASS) *is* captured as population on `Hepatic disorders` and `Elevated transaminases`, but only in a 0.33 side entry.
- Count: 38/38 correct, 1 manifestation ok, 0 missed.

## Capvaxive (21-valent pneumococcal conjugate), 006267: Adults vs Children/adolescents 2-<18 y

- All 22 table terms are present, including the 4 rows that continue on p7 (injection-site pruritus, chills, injection-site bruising, malaise). 0 missed.
- **Per-population frequencies are right, but the headline is wrong for 3 rows.** The table header says "Unless otherwise stated the frequency categories are based on… 4 914 individuals 18 years of age and older", so adults are the main population.
  - `Arthralgia` headline `common`: adults "Uncommon", children "Common†" → should be uncommon.
  - `Injection-site erythema` headline `very common`: adults "Common*†" → should be common.
  - `Injection-site swelling` headline `very common`: adults "Common*†" → should be common.
  - Children-only rows (irritability, somnolence, urticaria, syncope, malaise) correctly take the children category.
- Missed subpopulation: footnote "* very common in individuals 18 to 49 years of age" (myalgia, injection-site erythema and swelling) is absent from contexts.
- Missed manifestation: "Hypersensitivity reaction, including bronchospasm" stays one row, and `bronchospasm` is not split out.
- `frequencyByPopulation` labels are fragmented: adults appear as "adults", "Adults", "individuals 18 years of age and older" and "adults 18 years of age and older". Children appear under 3 variants. Syncope gets a stray "- / -: uncommon 0.2%".
- Count: 22/22 genuine, 3 wrong headline categories, 1 manifestation missed.

## Conexxence (denosumab), 006268

- All 23 table terms are correct. The paediatric subsection's `Hypercalcaemia` ("Serious hypercalcaemia has been reported") and `Acute renal injury` are captured, with population "paediatric patients" in contexts. The summary shows no population for them because the frequency is empty. 0 missed.
- **Manifestations are good:**
  - Hypocalcaemia gets 9: "clinical manifestations of severe symptomatic hypocalcaemia have included QT interval prolongation, tetany, seizures and altered mental status" and "Symptoms… included paraesthesias or muscle stiffness, twitching, spasms and muscle cramps".
  - Drug hypersensitivity gets 3 ("rash, urticaria, facial swelling, erythema, and anaphylactic reactions"). Rash and anaphylactic reaction merged into their table rows.
  - The manifestations carry `not known` while the text says "rare events". This is minor.
- **Duplicates (4):**
  - `hypersensitivity` (summary prose "rare cases of … hypersensitivity") and `Drug-related hypersensitivity` (p8 subheading prose) both duplicate the table's `Drug hypersensitivity`.
  - `Declines of serum calcium levels` and `Declines of serum calcium levels (less than 1.88 mmol/L)` are 2 rows (0.33 each) for the lab finding under the "Hypocalcaemia" subsection. Both should merge into `Hypocalcaemia` or be its manifestation.
- **Wrong (1):** `Skin infections` ("uncommon, derived"). The label says "the overall incidence of skin infections was similar in the placebo and the denosumab groups". The percentages used are subsets: hospitalisation 0.4%, and serious 0.6%, which equals placebo's 0.6%. The table ADR is `Cellulitis` ("These cases were predominantly cellulitis"). The placebo-vs-drug percentages were correctly dropped by grounding (16 dropped rows).
- `Osteonecrosis of the jaw`: the headline `rare` is right. `frequencyByPopulation` adds exposure-duration subgroups ("10 years: uncommon 0.44%", "3 years: rare 0.04%"). These are informative, but they are durations, not populations.
- `Influenza-like illness` ("1.2% for denosumab and 0.7% for placebo… not identified via a stratified analysis") is excluded as `placebo_only`. Exclusion is defensible, but the denosumab 1.2% context is mislabelled placebo_only.
- Count: ~23/28 reaction rows correct, 4 duplicates, 1 wrong. 12 manifestations ok. 0 missed.

## Pavblu (aflibercept), 006339

- All 47 table terms are correct, including "Not known" Scleritis and Retinal occlusive vasculitis from p9. Prose percentages are attached (conjunctival haemorrhage 25%, retinal haemorrhage 11%, …). 0 table ADRs missed.
- **Footnote manifestations missed (4).** "*** During the post-marketing period, reports of hypersensitivity included rash, pruritus, urticaria, and isolated cases of severe anaphylactic/anaphylactoid reactions." There are zero contexts for rash, pruritus, urticaria or anaphylactic reaction. This is the "X includes A, B, C" pattern phrased as "reports of X included".
- **Class effect not excluded (1 wrong).** `Arterial thromboembolic events`: "ATEs are adverse events potentially related to systemic VEGF inhibition. There is a theoretical risk… A low incidence rate… was observed… no notable difference between the groups treated with aflibercept and the respective comparator groups". Stroke and myocardial infarction were correctly tagged `hypothetical` (3/3). ATE itself is `hypothetical` in 1 run and `observed` in 2, so it reached the summary with no frequency. It should be `class_effect`/`hypothetical` and stay out.
- Metadata:
  - "* Observed in the wet AMD studies only" is not the population on `Retinal pigment epithelial tear`.
  - `frequencyByPopulation` duplicates "- / -" with "- / patients treated with aflibercept" (8 rows).
- Count: 47/48 correct, 1 wrong, 4 manifestations missed.

---

## Patterns (ranked by cost across the 10 products)

1. **Subset percentages leak into `frequencyByPopulation` and the headline percent (precision of frequency).**
   - Products: Tecartus (~10 rows: serious-CRS %, % among CRS patients, prolonged Grade ≥3 cytopenias, Grade ≥3 haematological rates as "MCL"), Conexxence (skin infections hospitalisation/serious subsets; ONJ duration subgroups), Brukinsa (the "Fatigue sub-row" entry).
   - Jaypirca and Brukinsa show it works when the statistic sits in a separate severity column; it fails when the subset is described in prose.
   - *Fix (post-processing):* build `frequencyByPopulation` only from contexts with empty or "all grades" severity and no subset qualifier. Put percentages with severity serious/grade ≥3/fatal/prolonged, or with population "patients who experienced X", in a separate `frequencyBySeverity` field, or drop them.
   - *Fix (prompt):* "A percentage among patients who had another reaction (e.g. 'among patients who experienced CRS') makes the term a manifestation of that reaction, not a population. Set severity whenever the sentence says serious, Grade ≥3, severe, fatal, prolonged or leading to hospitalisation."
   - *Fix (summary rule):* a prose-only term whose only frequency is a CRS-sign style subset (Tecartus `Sinus tachycardia`) takes eventRole=manifestation from its contexts. Today the summary overrides the majority context role.

2. **Duplicates from prose paraphrases and combined terms (precision, ~10 rows).**
   - Products: Ziextenzo (LDH/ALP and ALT/AST each as combined + split, `MDS/AML`, `Serious allergic reactions`), Conexxence (`hypersensitivity`, `Drug-related hypersensitivity`, 2× `Declines of serum calcium levels`), Brukinsa (`Platelet count decreased` vs `Platelets decreased`), Amversio (`hypermethioninemia` vs `blood methionine increased`).
   - The v6 paraphrase merge works for synonyms (cerebral→brain oedema, tachycardia→Tachycardias). It fails for (a) prose under a "Description of selected adverse reactions: X" subheading, (b) slash/"and"/"or" combined table terms, and (c) modifier variants (hypersensitivity / drug hypersensitivity / drug-related hypersensitivity).
   - *Fix (post-processing):*
     - Make the combined-term decision deterministic: always split "A and B" / "A or B" / "A/B" table cells, or never split them. Today the 3 runs disagree, so both forms survive.
     - Merge a prose-only row into a table row of the same product when one's token set contains the other's after dropping modifiers (serious, drug-related, transient, -type).
     - Rewrite an abbreviation pair like "MDS/AML" to the two table terms.
   - *Fix (prompt):* "Prose under a subheading that names a table term describes that term: use the table wording; a lab value that defines the term (serum calcium < 1.88 mmol/L for hypocalcaemia; plasma methionine for blood methionine increased) is that term, not a new one."

3. **Listed sub-terms not parented (recall of manifestations, ~18 rows).**
   - Brukinsa: 13 indented sub-rows under "§ Includes multiple adverse reaction terms" are summary `reaction` rows. Pavblu: footnote "reports of hypersensitivity included rash, pruritus, urticaria, … anaphylactic/anaphylactoid reactions" gives 0 rows. Capvaxive: "Hypersensitivity reaction, including bronchospasm" is not split.
   - The v6 footnote rule fires on the literal "Includes …" (Lyvdelzi, and Ziextenzo's parentheses) but not on "reports of X included", "X, including Y" inside a cell, or an indented table hierarchy.
   - *Fix (prompt):* add two examples:
     - an indented sub-row under a §/"includes multiple terms" parent → manifestation with parentEvent = parent, keeping its own frequency;
     - "reports of X included A, B" and "X, including Y" in a table cell or footnote → manifestations of X.
   - *Fix (summary):* when the majority of contexts tag a term manifestation, keep it manifestation even if one run made it a reaction.

4. **Headline taken from the wrong population (precision of headline).**
   - Products: Capvaxive (3/22: Arthralgia, Injection-site erythema, Injection-site swelling take the children category). It looks like the headline takes the most frequent or first-listed category, not the main population.
   - Brukinsa (mono vs combo) is right.
   - *Fix:* pick the headline from the population named by "Unless otherwise stated…" or the largest n. Fall back to the first frequency column, never the maximum.
   - Also capture a footnote subpopulation ("* very common in individuals 18 to 49 years") as an extra entry.

5. **Population and treatment label fragmentation in `frequencyByPopulation` (usability, no wrong values).**
   - Products: Brukinsa (6 entries for 2 regimens), Capvaxive (4 adult and 3 child variants), Tecartus, Jaypirca, Pavblu, Tolvaptan, Ziextenzo.
   - *Fix (post-processing):*
     - Normalise labels per product: case-fold, strip "patients with", and cluster against the populations named in the table header or column titles.
     - Fold a "- / -" entry into a labelled entry with the same category and percent.
     - Blank a treatment equal to the product name ("Jaypirca monotherapy", "patients treated with aflibercept", "following administration of pegfilgrastim").
     - Reject treatment strings that describe table position ("Fatigue sub-row; All Grades (%)").

6. **Mixed assertion labels let a class or theoretical effect into the summary (precision, 1 row; risk is higher elsewhere).**
   - Pavblu `Arterial thromboembolic events`: hypothetical in 1 run, observed in 2. The text gives "theoretical risk… no notable difference vs comparator".
   - Tecartus mixes `other_product` and `class_effect` labels for the same sentence (the exclusion still worked).
   - Conexxence labels the drug-arm figure for influenza-like illness `placebo_only`.
   - *Fix:*
     - Send to the judge any summary row where any run asserted hypothetical, class_effect, other_product or placebo_only (cheap, and few rows).
     - Prompt: "'no notable difference from comparator' or 'similar to placebo' means not attributed to this medicine".
     - Merge `other_product` and `class_effect` into one label. Apply the same rule to Conexxence `Skin infections` ("similar in the placebo and the denosumab groups").

7. **Grounding (minor cost, some benefit).**
   - Losses: `no_quote` manifestations in one run (Ziextenzo, 5 rows) cut agreement to 0.67 and spend judge calls. Synonym quotes are dropped as `event_not_in_quote` ("sickle cell crises" vs the table term; "cerebral oedema" vs "brain oedema"; "platelet counts decreased"). In this batch the table row always survived, but the drop also discards those contexts' population and percentage.
   - Benefit: comparator and placebo statistics were removed (Brukinsa obinutuzumab-alone 43%, Conexxence placebo skin-infection figures).
   - *Fix:*
     - Accept a quote that contains the event's head noun or a plural/inflected form.
     - For manifestations with no quote, inherit the parent row's quote when the term appears in it.
     - Keep the event_not_in_quote check for numbers attributed to a comparator arm.

8. **Metadata gaps (low cost).**
   - Footnote populations are not applied: "Observed in the wet AMD studies only" (Pavblu), "observed in clinical trials investigating other indications" and "in ADPKD" (Tolvaptan), "patients with B-cell malignancies" (Jaypirca).
   - Dose (200 mg QD) is never filled. Footnote "Frequency based on Grade 3 or higher laboratory parameter" (Tecartus) is not set as severity.
   - Severity strings are not normalised (Brukinsa has 8 spellings of all-grades / ≥3).
   - Manifestations from post-marketing "rare events" get `not known` (Conexxence).
   - *Fix:*
     - Prompt: apply a footnote's population or setting to every term that carries the marker.
     - Post-processing: map severity onto a small vocabulary {all grades, grade ≥3, grade 3-4, serious, severe, fatal, mild-moderate}.
     - Post-processing: give manifestations their parent's category unless they state their own.

None of the products the brief names (Cancidas, Capecitabine, Afstyla, Coagadex, Yescarta, Filgrastim) is in this batch. Brukinsa (regimens) and Capvaxive and Tecartus (populations) stand in for the multi-population check. Lyvdelzi, Ziextenzo, Brukinsa and Pavblu stand in for the footnote check. Tecartus, Ziextenzo and Pavblu stand in for the class-effect check.
