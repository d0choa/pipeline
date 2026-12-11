# Batch B audit: 10 EMA products, section 4.8 vs extraction

Method: the Read tool could not render PDFs here (no pdftoppm), so each PDF's text was extracted with PyMuPDF and read from the 4.4/4.7 boundary through 4.9 overdose for every SmPC in the file. Where the flattened text hid which frequency column a term sat in, I checked word coordinates (Tolvaptan). Counts are estimates. Correctly tagged manifestation and grouping rows are counted on their own and not as wrong.

Totals (approximate): 422 summary rows. About 385 are correct ADR rows; about 20 are duplicates or near-duplicates; about 6 are wrong or doubtful (wrong event or wrong frequency). About 5–6 ADRs were missed, 4 of them in one footnote. Manifestation rows: 37, all genuine; 26 tagged correctly, plus about 11 untagged sub-terms (Brukinsa). Grouping rows: 6, all fine.

---

## EMEA/H/C/004692 Lyvdelzi (seladelpar)
- 4 summary rows, all correct, none missed. Table 1 (p5) has only Headache, Abdominal pain^a, Nausea and Abdominal distension.
- Frequencies are right: "Abdominal paina" is very common, the others are common. Footnote marker "a" is stripped correctly.
- Metadata: frequencyPercent comes from the summary prose ("abdominal pain (11.1%)…") and is right. severity "non-serious" was filled in 1 of 3 runs, from "These adverse reactions were non-serious". The PBC population is not filled.
- Footnote a ("Includes abdominal pain, abdominal pain upper, abdominal pain lower, and abdominal discomfort") is not extracted as manifestations. That is acceptable.

## EMEA/H/C/004802 Ziextenzo (pegfilgrastim)
- 60 summary rows: 40 tagged reaction, 19 manifestation, 1 grouping. **About 50 are correct, about 10 are duplicates, 0 wrong ADRs, 0 missed.**
- **Exact duplicate rows**: `erythaema / manifestation / Hypersensitivity-type reactions` appears **4 times**, two with termCanonical blank and two with "Erythema", with identical quotes. Grouping on (adverseEvent, termCanonical) without coalescing termCanonical still leaves two identical pairs, so something else in the key is splitting them.
- **Combined terms both split and kept**: "Elevations in lactate dehydrogenase and alkaline phosphatase" makes 3 rows (combined, LDH, ALP). "Transient elevations in LFTs for ALT or AST" makes 3 rows (combined, "…for ALT", "…for AST").
- **Variants**: "Sweet's syndrome (acute febrile neutrophilic dermatosis)" and "Sweet’s syndrome" (curly apostrophe, from prose) are separate rows. So are "Sickle cell anaemia with crisis" (table) and "Sickle cell crises" (prose). "MDS/AML" appears twice (termCanonical blank and filled), next to separate "Myelodysplastic syndrome" and "Acute myeloid leukaemia" rows. The hypersensitivity family has 3 rows: "Hypersensitivity reactions" (table), "Hypersensitivity-type reactions" and "Serious allergic reactions" (prose).
- Manifestations are genuine and correctly tagged. The 5 children of "Musculoskeletal pain (myalgia, arthralgia, pain in extremity, back pain…, neck pain)" and the 4 children of the pulmonary grouping are right. So are the 7 hypersensitivity signs ("including skin rash, urticaria, angioedema, dyspnoea, erythaema, flushing, and hypotension"). "Injection site erythaema" ("Injection site reactions, including injection site erythaema") should be a manifestation of Injection site reactions but is tagged reaction.
- Frequencies check out against the table columns (Thrombocytopenia/Leukocytosis common; Aortitis, Pulmonary haemorrhage and SJS rare).
- Metadata misuse:
  - severity holds "fatal cases reported" for Splenic rupture and "WBC > 100 × 10⁹/L" for Leukocytosis.
  - treatmentDescription is often just "pegfilgrastim".
  - Footnote 2 ("identified through post-marketing surveillance") is never recorded.
  - Paediatric bone pain is captured with population "paediatric population", which is good.

## EMEA/H/C/004978 Brukinsa (zanubrutinib)
- One PDF holding two SmPCs (80 mg capsules, pp 8–12, and 160 mg tablets, pp 34–38) with identical 4.8 sections. Both were extracted and merged into one summary, which is fine. It doubles the contexts (692 rows).
- 40 summary rows: **39 correct, 1 duplicate, 0 wrong, 0 missed.** The duplicate is "Platelet count decreased" (prose p9, no frequency) next to "Platelets decreased" (table, very common).
- **Untagged hierarchy**: Table 3/4 indent MedDRA sub-terms under "§ Includes multiple adverse reaction terms" parents, all tagged reaction. That covers Contusion/Petechiae/Purpura/Ecchymosis under Bruising§, Haematuria/Epistaxis/GI haemorrhage under Haemorrhage/Haematoma§, Arthralgia/Back pain under Musculoskeletal pain§, Lower RTI under Pneumonia§ and Asthenia under Fatigue§: about 11 rows. They are not wrong, but the parent–child link is lost.
- **One frequency for two regimens**: Table 3 (monotherapy) and Table 4 (with obinutuzumab) differ. Dizziness is "Very common (12)" vs "Common (4)", and Hypertension, UTI, Nausea, Arthralgia and Haematuria differ the same way. The summary keeps the monotherapy category only. Context rows do keep the regimen (`treatmentDescription` "zanubrutinib monotherapy" / "…in combination with obinutuzumab") and the patient population.
- **Parse bug**: a Grade ≥3 cell of "<1" becomes frequencyPercent **1.0** (Haematuria and Nausea, Table 3: `10,Haematuria,…,1.0,,grade 3 or higher`).
- Dropped rows (11, "Platelet count decreased" from "…43% … in patients receiving obinutuzumab") are comparator-arm numbers and were dropped correctly, if by accident (event_not_in_quote).

## EMEA/H/C/005102 Tecartus (brexucabtagene autoleucel)
- 83 summary rows: 79 reactions, 3 grouping (Cytopenias, Neurologic adverse reactions, infections), 1 manifestation (Sinus tachycardia of CRS, prose only, correct). **About 83 correct, 0 wrong, 1 borderline miss.**
- Prose-only ADRs were recovered correctly: Agitation (11%, derived very common), Confusional state (27%) and Cerebral oedema ("serious cases of cerebral oedema which may become fatal", prose_only judge: yes).
- **Merge artefact**: 9 Table 1 reactions carry `eventRole=reaction` but `parentEvent=Cytokine Release Syndrome`: Chills, Dyspnoea, Fatigue, Headache, Hypotension, Hypoxia, Nausea, Pyrexia, Tachycardia. The parentEvent comes from the p12 sentence "most common signs or symptoms associated with CRS included pyrexia (94%), hypotension (64%)…". It is a mixed row, neither a clean reaction nor a manifestation.
- The CRS row is named "CRS" (termCanonical "Cytokine release syndrome") because p10 uses the abbreviation.
- **Grounding dropped good context**: "CRS occurred in 91% of patients" and "Twenty percent (20%)… Grade 3 or higher… CRS" were dropped in all 3 runs (event_not_in_quote: event "Cytokine release syndrome" vs quote "CRS"). "Grade 3 or higher hypogammaglobulinemia occurred in 1%" was dropped on the US/UK spelling. No summary row was lost, only quantitative contexts.
- Borderline miss: "secondary malignancy of T-cell origin" ("reported after treatment with other CAR T-cell products, which might also occur after treatment with Tecartus").
- Metadata is strong: ZUMA-2/ZUMA-3 populations, serious and Grade ≥3 percentages. But each run phrases the population differently ("patients with relapsed/refractory MCL" / "relapsed/refractory MCL (ZUMA-2)" / "relapsed/refractory mantle cell lymphoma (ZUMA-2)"), so contexts triplicate. Footnote a ("Frequency based on Grade 3 or higher laboratory parameter") is not recorded.

## EMEA/H/C/005637 Amversio (betaine)
- 19 summary rows: 16 reactions, 1 grouping (dental disorders), 2 manifestations (morning headaches, visual changes of cerebral oedema, from "Symptoms of cerebral oedema include morning headaches with vomiting and/or visual changes"). **17 correct, 2 synonym duplicates, 0 missed.**
- The duplicates are "brain oedema" (table, with *) next to "cerebral oedema" (footnote prose), and "blood methionine increased" next to "hypermethioninemia". Both pairs are the same event, with termCanonical empty on the prose row.
- "vomiting" is tagged reaction with parentEvent "cerebral oedema", the same merge artefact as Tecartus. "hives" is not canonicalised to Urticaria.
- Metadata is good: "severe", "patients with CBS deficiency" and the SOC as tableLocation are all filled.

## EMEA/H/C/005863 Jaypirca (pirtobrutinib)
- 25 summary rows: **25 correct, 0 wrong, 0 duplicates, 0 missed.** This is a clean single table with "Very common (13.9) | 8.8" cells.
- Metadata is very good: all-grades % and Grade ≥3 % in separate contexts, plus serious/fatal % from the summary prose ("Pneumonia … 0.7 fatal, 8.2 serious").
- The dose "200 mg QD" and the population "B-cell malignancies (MCL, CLL/SLL, NHL)" are stated but not filled. treatmentDescription is just "Jaypirca".
- Footnote b ("Includes multiple adverse reaction terms") does not apply, since there are no sub-terms in this table.

## EMEA/H/C/005961 Tolvaptan Accord (tolvaptan)
- 40 summary rows: 38 reactions plus 1 manifestation ("Neurological symptoms" of "Rapid correction of hyponatremia", correct) plus 1 combined duplicate. **About 39 correct, 1 duplicate, 0 missed.**
- The composite table term "Rapid correction of hyponatremia, sometimes leading to neurological symptoms" is kept whole (1 run) *and* split into "Rapid correction of hyponatremia" plus the manifestation (2 runs). The PDF word coordinates (x=175) confirm it sits in the Very common column, so "very common" is right.
- "Hepatic disorders" (table, not known, footnote 2) is an HLGT-style grouping tagged reaction. Minor.
- US spellings (Hyperkalemia, Hypernatremia, Hyperuricemia, Hypoglycemia) pass through as written, and termCanonical is empty, so they will not join UK-spelled rows from other products.
- Footnotes:
  - Footnote 1 ("observed in clinical trials investigating other indications") applies to 9 terms (Hypoglycemia, Hypernatremia, Syncope, Headache, Dizziness, Diarrhoea, Pruritic rash, ALT/AST…) and is never recorded.
  - Footnote 2 (PASS in SIADH) and footnote 3 ("ADPKD … Liver transplantation was necessary") went into patientPopulation in 2 of 3 runs.
  - Prose percentages (thirst 18%, dry mouth 9%, pollakiuria 6%) are captured.

## EMEA/H/C/006267 Capvaxive (pneumococcal 21-valent conjugate)
- 22 summary rows: **22 correct, 0 duplicates, 0 missed.** The last table rows (Injection-site pruritus, Chills, Injection-site bruising, Malaise) flow to the top of p7 and were still caught.
- **Two populations, one summary frequency**: Table 1 has an Adults column and a "Children and adolescents 2 to less than 18 Y" column. The summary keeps one category:
  - Arthralgia shows "common" (children) although adults are "Uncommon".
  - Injection-site erythema and swelling show "very common" (children) although adults are "Common*†".
  - Irritability, Somnolence, Urticaria, Malaise and Syncope are paediatric-only, but the summary row has no population.
  - Context rows carry the population per column correctly, e.g. `Arthralgia … Uncommon … individuals 18 years of age and older`.
- Not recorded: footnote * ("very common in individuals 18 to 49 years of age") and † ("solicited adverse events"). Syncope "(SAE)… 0.2%… related" is captured with severity serious.

## EMEA/H/C/006268 Conexxence (denosumab)
- 41 summary rows: 28 reactions, 12 manifestations, 1 grouping/reaction (Skin infections). **About 31 correct, about 5 duplicates, about 5 wrong or doubtful, 0–1 missed.**
- Manifestations are genuine and correctly tagged: 9 of Hypocalcaemia (QT prolongation, tetany, seizures, altered mental status, paraesthesias, muscle stiffness, twitching, spasms, muscle cramps) and 3 of drug-related hypersensitivity (erythema, facial swelling, urticaria).
- **Wrong frequency**: the 4 severe-hypocalcaemia manifestations get `not known / stated`, but the text says "rare cases of severe symptomatic hypocalcaemia" and never "not known".
- **Duplicates**: the hypersensitivity cluster is 4 rows ("Drug hypersensitivity" from the table, "Drug-related hypersensitivity", "Drug-related hypersensitivity reactions", "hypersensitivity" from the summary). "Decline of serum calcium levels" and "Declines of serum calcium levels" are 2 rows: a singular/plural pair, and both are lab restatements of Hypocalcaemia.
- **Placebo arm**: the "Skin infections" summary row's evidence is "Skin infections leading to hospitalisation were reported in 0.1% (3 out of 4,041) … receiving placebo". The label says incidence "was similar in the placebo and the denosumab groups", with a 0.4% vs 0.1% hospitalisation imbalance ("predominantly cellulitis"), so the row is doubtful. Context rows keep `treatmentDescription=placebo` entries (Diverticulitis 0.0% placebo, Skin infections 0.1%/0.6% placebo).
- Grounding dropped 18 ONJ incidence quotes ("Incidence of ONJ was 0.04% at 3 years, 0.06% at 5 years and 0.44% at 10 years") over the abbreviation ONJ. The ONJ row survives from the table, but the duration-dependent incidence is lost.
- Paediatric "Serious hypercalcaemia" and "acute renal injury" are captured with population "paediatric patients", which is good.
- Borderline miss: "influenza-like illness … 1.2% for denosumab and 0.7% for placebo", which the label itself discounts ("not identified via a stratified analysis"). Skipping it is defensible.

## EMEA/H/C/006339 Pavblu (aflibercept)
- One PDF with two identical SmPCs (vial and pre-filled syringe; 4.8 on pp 8–9 and 36–37). Only the first was extracted, and the diff of the two sections shows no content difference.
- 48 summary rows: **47 correct, 1 wrong, 4 missed.**
- **Wrong**: "Arterial thromboembolic events" (prose_only, unjudged). The label says "theoretical risk … A low incidence rate … no notable difference between the groups treated with aflibercept and the respective comparator groups". That is a class risk, not an ADR of this product.
- **Missed**: footnote *** ("During the post-marketing period, reports of hypersensitivity included rash, pruritus, urticaria, and isolated cases of severe anaphylactic/anaphylactoid reactions"). That is 4 manifestations of Hypersensitivity, none extracted.
- Cataract, Cataract cortical, Cataract nuclear and Cataract subcapsular are all genuine table terms, so they are not duplicates.
- Footnotes not recorded: * ("Observed in the wet AMD studies only") for the RPE tear, and **** ("From post-marketing reporting") for Scleritis and Retinal occlusive vasculitis. The dose "2 mg" is not filled.
- Run 3 dropped 8 rows quoting "Serious ocular adverse reactions … related to the injection procedure", a quote without the event name. They are harmless, since the table rows survive.

---

## Patterns (ranked by cost across these 10 products)

1. **Duplicate summary rows (precision, about 20 rows; 004802, 006268, 005637, 005961, 004978).**
   - Sources:
     - (a) Combined terms ("X and Y", "X or Y", "X, sometimes leading to Y") kept whole *and* split: LDH/ALP, ALT/AST, rapid correction of hyponatremia.
     - (b) Spelling and punctuation variants: ’ vs ', singular vs plural ("Decline/Declines"), case ("bone pain"), parenthetical synonyms (Sweet's syndrome (acute febrile…)).
     - (c) Table term vs prose synonym: brain/cerebral oedema, blood methionine increased/hypermethioninemia, Platelets decreased/Platelet count decreased, MDS/AML vs MDS plus AML, the hypersensitivity families.
     - (d) A grouping bug: 4 identical "erythaema" rows.
   - Fix:
     - Post-process with a normalised key: NFKC, curly→straight quotes, casefold, strip trailing footnote markers and parentheticals, simple plural lemmatising.
     - Pick one policy for combined terms: keep the label's composite as the reaction and emit the split parts as manifestations, or the reverse. Never keep both as reactions.
     - Coalesce termCanonical before grouping, and fix the key that lets identical rows through.
     - For (c), fill termCanonical on every row (it is empty on most) and map to MedDRA PT before summarising.

2. **Summary frequency collapses populations and regimens (information loss in 2 of 10: 006267, 004978).** Adults vs children and monotherapy vs combination have different categories, but the summary shows one, with no population.
   - Fix: summarise per (product, event, population/regimen) when the context rows carry distinct populations/regimens with different frequencyWord. Or add `frequencyCategoryByPopulation` and mark population-restricted events (paediatric-only Irritability/Somnolence).

3. **Footnote content not used (recall plus metadata; 006339, 005961, 004802, 006267, 004692, 005102).**
   - Recall: 4 ADRs missed in Pavblu footnote ***.
   - Metadata: "observed in other indications", "post-marketing only", "wet AMD only", "solicited", "very common in 18–49", "frequency based on Grade ≥3 lab" are mostly not recorded.
   - Fix: in the prompt, have the model resolve each footnote marker on a term to its footnote text, store it (new `footnote` field, or map it to patientPopulation / source=post-marketing), and extract any ADRs listed inside footnotes as manifestations of the marked term.

4. **Comparator, placebo and class-risk statements treated as ADRs (precision, 2 summary rows plus several context rows; 006339, 006268).** Examples: ATEs "no notable difference … comparator", the Skin infections evidence quoting the placebo arm, and context rows with treatmentDescription=placebo.
   - Fix:
     - Prompt: never extract numbers for placebo/comparator arms; do not extract events the label says showed no difference from comparator.
     - Post-processing: drop contexts whose treatmentDescription matches placebo|comparator|vehicle (excluding "+ placebo" add-on arms).
     - Judge: send all prose_only rows (ATEs went unjudged), with an explicit "attributed to this product vs comparator/class/theoretical" criterion.

5. **Grounding too literal on abbreviations and spelling (context recall; 005102, 006268).** Quotes using "CRS", "ONJ" or "hypogammaglobulinemia" are dropped (event_not_in_quote), losing 91%/20% CRS rates and ONJ incidence by duration. No summary row was lost in this batch, but prose-only events named only by abbreviation would be.
   - Fix: when the event is not in the quote, accept the quote if it contains an abbreviation defined on the same page ("Cytokine release syndrome (CRS)", "ONJ") or termCanonical, or if it matches after US/UK spelling normalisation (ae→e, oe→e).

6. **Role and parent tagging inconsistencies (precision of the role field, about 25 rows; 004978, 005102, 006268, 005637, 004802).**
   - (a) MedDRA sub-terms indented under §-parents are tagged reaction (Brukinsa, about 11 rows).
   - (b) The summary takes parentEvent from one mention and eventRole from another, giving `reaction` with a parentEvent (Tecartus 9, Conexxence 2, Amversio 1).
   - (c) "Injection site erythaema" (of injection site reactions) and "Hepatic disorders" are mis-tagged.
   - Fix: in the summary, set parentEvent only if eventRole=manifestation wins the majority. A table term listed in its own row stays reaction, with a separate `alsoManifestationOf`. Prompt: indented rows under a "§ includes multiple terms" parent are manifestations of that parent.

7. **Metadata hygiene (no ADR loss, but noisy context data; most products).**
   - The severity field holds non-severity text ("fatal cases reported", "WBC > 100 × 10⁹/L").
   - Cell "<1" is parsed as frequencyPercent 1.0 (Brukinsa).
   - Manifestations get an invented "not known / stated" frequency (Conexxence).
   - treatmentDescription is filled with just the drug name.
   - Dose (Jaypirca 200 mg QD, Pavblu 2 mg) and the study population (PBC, B-cell malignancies) are rarely filled.
   - Free-text population/tableLocation phrasing differs per run, so contexts don't collapse (Tecartus 3× per fact).
   - frequencyWord case is mixed (Uncommon/uncommon).
   - Fix:
     - Parse "<x" into frequencyPercentUpper=x, or null, never x.
     - Restrict severity to an enum (mild/moderate/severe/serious/fatal/life-threatening/grade N) and send other text to a notes field.
     - Lower-case frequencyWord.
     - Set frequencyCategorySource=inherited (not stated) for manifestation frequencies taken from a parent.
     - Extract the section-level study population and dose once per page unit, and copy them to that unit's rows.
     - Dedup contexts on (event, percent, severity, regimen), ignoring free-text fields.

8. **Judge coverage and policy (process).** In this batch, disagreement rows judged "yes" include pure duplicates (erythaema ×4, LFT ALT/AST variants, Declines/Decline), because the judge checks truth, not redundancy. The one wrong prose row (ATEs) and the placebo-evidence row (Skin infections) were not judged.
   - Fix: give the judge the product's other summary rows and ask "duplicate of another row?" alongside "is it an ADR of this product?". Prioritise unjudged prose-only rows whose quote contains placebo|comparator|theoretical|no notable difference.

Recall overall is high: about 5–6 missed ADRs out of about 390 (4 of them in one Pavblu footnote, plus borderline class-effect and discounted-signal cases). Precision losses come mainly from duplicates (pattern 1) and frequency/population collapse (pattern 2), not from non-ADR rows. Multi-SmPC PDFs (Brukinsa, Pavblu) and tables split across pages (Ziextenzo, Capvaxive, Tolvaptan) were handled without loss.
