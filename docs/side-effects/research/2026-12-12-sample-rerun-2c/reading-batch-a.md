# Read of batch A (v6 sample): 10 products against their PDFs

I read each 4.8 section as text extracted from the PDF (pypdfium2; poppler is not installed, so I could not render pages). I read every summary row, every dropped row and the relevant context rows. Counts are estimates.

| Product | summary rows | correct reactions | wrong / dup | manif. ok / mis-tagged | grouping ok / wrong | ADRs missed |
|---|---|---|---|---|---|---|
| Twinrix Adult 000112 | 50 | 44 | 2 dup | 2 / 0 (+1 lost) | 2 / 0 | 1 (serum sickness, grounding) |
| Cancidas 000379 | 188 | ~176 | ~9 dup | 6 / 1 | 1 / 0 | 0 |
| Mepact 000802 | 127 | ~112 | 1 wrong + ~5 dup | 0 / 5 | 1 / 3 | 0 |
| Filgrastim Hexal 000918 | 96 | ~83 | 1 dup | 10 / 1 | 0 / 0 | 0 |
| Olanzapine Glenmark 001086 | 119 | ~84 | ~24 (9 footnote rows, ~15 dup) | 6 / 6 | 1 / 0 | 0 |
| Capecitabine Medac 002568 | 248 | ~243 (11 with no frequency) | 3 | 0 / 0 | 1 / 1 | 1 (loss of fingerprints) |
| Gardasil 9 003852 | 25 | 20 (5 badly named) | 2 | 2 / 0 | 0 / 1 | 0 (6 excluded as other_product) |
| Coagadex 003855 | 4 | 4 | 0 | – | – | 0 |
| Afstyla 004075 | 12 | 11 | 1 dup | – | – | 0 |
| Yescarta 004480 | 88 | ~83 | 3 dup (+~14 bad frequencyByPopulation entries) | 0 / 0 | 2 / 0 | ~190 footnote manifestations |

## Twinrix Adult (EMEA/H/C/000112), p5-6
- 50 rows. Both the clinical-trial table and the post-marketing table are complete: 44 reactions right. "Gastrointestinal symptoms" and "Injection site reactions" are correctly tagged grouping. Haematoma and Bruising are manifestations of "Injection site reactions" (label: "injection site reactions (such as haematoma, pruritus and bruising)"), correctly parented, but only 1 of 3 runs (a=0.33) found them.
- "Pruritus at the injection site" exists as a manifestation context (a=0.33) but has no summary row. It seems to be absorbed by the skin row "Pruritus" (rare).
- Prose paraphrases were not merged. "The most commonly reported adverse reactions ... are pain and redness occurring in a per dose frequency of 37.6% and 17.0%" gives lowercase rows `pain` and `redness`, separate from the table's "Pain at the injection site" and "Redness at the injection site". They have no frequencyCategory, and frequencyByPopulation splits into 3 entries because of 3 treatmentDescription wordings ("administered with" / "administration with" / "with the standard 0, 1, 6 month schedule"). That is 2 duplicate rows.
- Grounding drop: "Serum sickness-like reactions" was dropped in 3/3 runs (event_not_in_quote) from "allergic reactions including anaphylactoid reactions and mimicking serum sickness". This is a real ADR lost because the event name is a paraphrase.
- Other-product handling works. The block "Following widespread use of the monovalent hepatitis A and/or hepatitis B vaccines..." (MS, myelitis, facial palsy, polyneuritis, GBS, optic neuritis, stinging and burning, abnormal LFTs) is `other_product` in 2/3 runs and `observed` in 1/3, so it is absent from the summary. That is right. The block above it ("reported with either Twinrix or with ... monovalent") is kept, also right.
- Metadata: Fever "(≥ 37.5°C)": one run put "≥" into frequencyPrefix (wrong; it qualifies the temperature), and another put "≥ 37.5°C" into severity. Vomiting got `patientPopulation = paediatric formulation` in 1 run (wrong: the asterisk is only on abdominal pain*).

## Cancidas (EMEA/H/C/000379), p6-9 (adult vs paediatric check)
- 188 rows. The adult table spans 3 columns and 3 pages (p6-8) and is fully captured, including about 35 Investigations terms, which the label lists as ADRs. The paediatric table on p9 is captured too.
- **Per-population frequencies are right and the headline is the adult one in all 11 multi-population rows.** Examples: catheter site pain "Paediatric patients: common | -: uncommon" (headline uncommon); eosinophil count increased, flushing, hypotension and tachycardia adult uncommon / paediatric common; headline headache common with paediatric 2.9%; pyrexia "Paediatric: very common 11.7% | -: common" (headline common). The paediatric "hypomagnesemia" was correctly merged into "hypomagnesaemia".
- Paediatric terms were not merged with the adult equivalents: "decreased potassium" vs "blood potassium decreased", "decreased phosphorus", "increased phosphorus", "increased glucose" vs "blood glucose increased", and "fever" (paediatric very common) vs "pyrexia" (which already holds the paediatric 11.7%). "elevated liver enzyme levels (AST, ALT)" vs "elevated liver values". About 6 near-duplicates.
- "Toxic epidermal necrolysis and Stevens-Johnson syndrome" appears as a combined row (a=0.33) next to the split TEN and SJS rows (a=0.67 each). One duplicate.
- Prose local reactions on p6 ("erythema, pain/tenderness, itching, discharge, and a burning sensation"): `pain/tenderness` stays one row although the table has "pain" and "tenderness" separately (dup). `itching` is not merged with pruritus. Phlebitis got the spurious population "all patient populations", which adds a frequencyByPopulation entry.
- "Hypersensitivity reactions (anaphylaxis and possibly histamine-mediated adverse reactions)": anaphylaxis is correctly a manifestation. "histamine-mediated adverse reactions" was a hypothetical manifestation in one run and an observed reaction in another, so the summary shows it as a reaction with judge "unclear". It is mis-tagged.
- "elevated liver values (alanine aminotransferase, aspartate aminotransferase, blood alkaline phosphatase, bilirubin conjugated, blood bilirubin)": the grouping is right. Its 5 manifestations come from only 1/3 runs and have an empty frequencyCategory.

## Mepact (EMEA/H/C/000802), p5-8
- 127 rows. Table 1 (about 105 terms, p5-7) is complete with the right categories. Prose percentages merge into table rows when the name matches exactly (Nausea 57%, Chills 89%, Fever 85%), and even "extremity pain (12%)" merged into "Pain in extremity". This works well.
- SOC headings became grouping rows: "Respiratory disorders, including dyspnoea (21%)..." gives `Respiratory disorders` (very common); there is also `Gastrointestinal disorders` and `nervous system disorders` (judge: no, but the row is still in the summary). 3 wrong rows.
- Case narrative, p8: "severe allergic reaction ... The patient experienced shaking, chills, fever, nausea, vomiting, uncontrollable coughing, shortness of breath, cyanotic lips, dizziness, weakness...". The rows `shaking`, `uncontrollable coughing`, `shortness of breath`, `cyanotic lips` and `weakness` are tagged reaction with no parent. They should be manifestations of "Severe allergic reaction" (5 mis-tags). "Allergic reaction" (the grade 4 case) and "Severe allergic reaction" are 2 rows for one concept.
- Wrong row: `Myeloid malignancy`. The label says "the incidence ... was the same in patients receiving MEPACT plus chemotherapy as in patients receiving only chemotherapy (2.1%)", so there is no excess risk. The comparator arm also appears in frequencyByPopulation ("chemotherapy alone: common 2.1%").
- One prose phrase gives 3 rows: "local infusion or catheter site reactions" becomes `local infusion or catheter site reactions` (0.33), `Local infusion site reaction` (0.67) and `Catheter site reaction` (0.67), next to the table's "Infusion site reaction". `Pyrexia` (from the summary) is separate from the table's `Fever`. About 4 duplicates.
- Hearing loss is right: "objective and subjective hearing loss ... MEPACT and chemotherapy (12% and 4%)". The chemo-only 7%/1% rows were dropped by grounding, which is the right outcome but only by accident.
- Anaemia frequencyByPopulation splits into 3 entries by treatment wording ("mifamurtide used in conjunction with chemotherapeutic agents" / "... in conjunction with ..." / "-").

## Filgrastim Hexal (EMEA/H/C/000918), p13-16 (footnote check)
- 96 rows. The 4-column table is complete, and footnote superscripts were stripped well ("Anaemiae", "Splenomegalya", "Oropharyngeal paina, e").
- **The footnote rule works here.** Footnote c, "Includes bone pain, back pain, arthralgia, myalgia, pain in extremity, musculoskeletal pain, musculoskeletal chest pain, neck pain", gives 7 manifestations of "Musculoskeletal pain", a=1.0, correctly parented. Their frequencyCategory is empty (the parent is very common).
- "Hypersensitivity-type reactions including anaphylaxis, rash, urticaria, angioedema, dyspnoea and hypotension": anaphylaxis, angioedema and urticaria are manifestation rows. Rash, dyspnoea and hypotension fold into their table rows. The grouping merged into table "Hypersensitivity". All acceptable.
- Populations are right. Leukocytosis "normal donors: very common 41% | -: uncommon" (headline = table). Thrombocytopenia "donors: very common 35%". Cutaneous vasculitis "SCN patients: common 2%". GvHD and sickle cell crisis have the right populations.
- Musculoskeletal pain "cancer patients: very common 10.0%" is misleading: the label says "mild or moderate in 10%, and severe in 3%". Contexts carry both severities, but frequencyByPopulation keeps only the 10%.
- `Serious pulmonary adverse events` is tagged reaction and should be a grouping; its child "interstitial pneumonia" is a manifestation. `Sickle cell crisis` (0.33) duplicates "Sickle cell anaemia with crisis". On Transfusion reaction, one run set treatmentDescription = "placebo" (footnote e "compared to placebo").

## Olanzapine Glenmark Europe (EMEA/H/C/001086), p7-12 + p37-42 (two SmPCs in one PDF)
- 119 rows. The film-coated and orodispersible SmPCs merge cleanly by name (pages "8;38"), with no cross-SmPC duplicates. The table is complete.
- The "≥1%" inclusion threshold was read as a frequency. "The most frequently (seen in ≥ 1 % of patients) reported adverse reactions ... were somnolence, weight gain, ..." gives every term a context with pct=1.0, prefix "≥", pop "Adults". About 25 rows carry "Adults / -: common ≥1.0%", including very common Somnolence, Weight gain and Orthostatic hypotension. `Anticholinergic effects` got the headline very common (the table says common).
- The same sentence split badly: "elevated prolactin, cholesterol, glucose and triglyceride levels" becomes `cholesterol`, `cholesterol levels`, `glucose`, `glucose levels`, `triglyceride levels` and `elevated prolactin`, not merged with the table's "Elevated cholesterol levels" and so on. `transient asymptomatic elevations of hepatic aminotransferases` and `Anticholinergic effects` duplicate the table wording too. About 8 rows.
- Qualifier variants are kept as separate rows:
  - "Dystonia" + "Dystonia (including oculogyration)"
  - "Thromboembolism" + "Thromboembolism (including pulmonary embolism and deep vein thrombosis)"
  - "Ventricular tachycardia/fibrillation" + "Ventricular tachycardia/fibrillation, sudden death"
  - "Mild, transient anticholinergic effects" + "... including constipation and dry mouth"
  - "Transient, asymptomatic elevations ... (ALT, AST)" + "..., especially in early treatment"
  - "Hepatitis (including hepatocellular, cholestatic or mixed liver injury)", whose manifestations point to a parent "Hepatitis" that has no row.

  That is about 6 duplicates.
- Footnotes 3/4/5/15, e.g. "Changes in fasting glucose from borderline at baseline (≥ 5.56 - < 7 mmol/l) to high (≥ 7 mmol/l) were very common", give 9 rows: "Changes in fasting glucose/triglycerides/total fasting cholesterol levels", each also as "... from borderline to high" and "... from borderline at baseline to high". They are threshold qualifiers of the Elevated glucose/triglyceride/cholesterol rows, not separate ADRs.
- Footnote 7, "Acute symptoms such as sweating, insomnia, tremor, anxiety, nausea and vomiting have been reported when olanzapine is stopped abruptly", gives plain reaction rows (Sweating, Insomnia, Anxiety, Nausea, Vomiting) with no frequency. They should be manifestations of "Discontinuation symptoms" (6 mis-tags).
- Grounding dropped 77 rows. Weight-gain threshold quotes such as "≥ 15% was common (4.2%)", "were very common (64.4 %, 31.7 % and 12.3 % respectively)" and "55.3 % gained ≥ 15 %" were dropped as event_not_in_quote, and so was "prolactin ... exceeded the upper limit of normal range in approximately 30%". No ADR is lost, but a good part of the percentages is.
- Populations are right: elderly with dementia (abnormal gait and falls very common; Urinary incontinence headline uncommon with dementia common), PD psychosis, "valproate combination: 4.1%" neutropenia, and lithium/valproate ≥10% for tremor, dry mouth, increased appetite and weight gain. But the adolescent population comes in 3 spellings, so there are 3 entries per row. Weight gain uses severity well ("≥ 7% of baseline body weight"). treatmentDescription = "placebo" on Death, Cerebrovascular adverse reactions and Hallucinations (comparator wording leaked).

## Capecitabine Medac (EMEA/H/C/002568), p12-19 (monotherapy vs combination check)
- 248 rows. Table 4 (monotherapy) and table 5 (combination) are complete.
- **Mono/combo works on p13-17, and the headline is the monotherapy category when a term is in both tables.** Examples: Alopecia "mono common | combo very common"; Anaemia; Hypertension "uncommon | combo very common"; Neuropathy peripheral (table 5 "Peripheral neuropathy" merged in); Hypersensitivity. Combo-only rows take the combo category (Dysaesthesia, Myalgia very common).
- **Table 5 continues onto p18 without its column headers, and all frequency was lost there.** The cells are "Pyrexia, Weakness, + Lethargy, Temperature intolerance" (very common) and "Mucosal inflammation, Pain in limb, Pain, Chills, Chest pain, Influenza-like illness, +Fever, Infusion-related reaction, Injection site reaction, Infusion site pain, Injection site pain" (common), plus Contusion. No run gave a frequencyWord or "combination". Result:
  - 11 rows have an empty frequencyCategory (Weakness, Temperature intolerance, Mucosal inflammation, Pain in limb, Pain, Fever, Infusion-related reaction, Injection site reaction, Infusion site pain, Injection site pain, Contusion).
  - 5 monotherapy rows lack their combination entry (Pyrexia and Lethargy combo very common; Chills, Chest pain and Influenza-like illness combo common).

  The "+" marker was captured as severity "grade 3 - 4", which is good.
- `HFS` is a separate row from the table's "Palmar-plantar erythrodysaesthesia syndrome" (dup, empty headline). Its entries "mono 53%" and "combo 22%" are right, with the dose (1,250 / 1,000 mg/m² twice daily) filled. But the meta-analysis "43%" ("monotherapy or ... in combination") is filed under monotherapy, and "63 % ... in the capecitabine/docetaxel arm" was dropped 3/3 as event_not_in_quote.
- The "<0.1%" monotherapy cardiotoxicity rows (cardiomyopathy, cardiac failure, sudden death, ventricular extrasystoles) have "monotherapy: rare <0.1%" in frequencyByPopulation but an empty headline. Encephalopathy (also <0.1%) got rare. This is inconsistent.
- `gastrointestinal disorders` is a grouping from "gastrointestinal disorders (especially diarrhoea, ...)", an SOC name, so it is wrong. Crushed-tablet exposure ("eye irritation, eye swelling, skin rash, ... gastric irritation") gives plain rows with no exposure context; `Skin rash` duplicates Rash.
- frequencyByPopulation is fragmented by wording: "capecitabine in combination treatment" vs "... combination therapy", and "capecitabine monotherapy" (0.67) vs "- / -" (0.33).
- Missed: "loss of fingerprints" (footnote **, post-marketing consequence of PPE).

## Gardasil 9 (EMEA/H/C/003852), p6-8
- 25 rows. Table 1 is complete; the post-marketing asterisks were stripped.
- Bad names: "At the injection site: pain, swelling, erythema" and "at the injection site: pruritus, bruising" give 5 rows named `At the injection site: pain` and so on. The frequencies are right.
- `injection-site adverse reactions` (84.8%, very common) and `injection-site reactions` (concomitant-booster sentence) are 2 rows for one grouping, and both are tagged reaction. Their children `erythema` and `swelling` are manifestations that duplicate the table's injection-site rows.
- Table 2, "Adverse reactions reported from post-marketing experience with qHPV vaccine" (injection-site cellulitis, ITP, anaphylactoid reactions, bronchospasm, ADEM, GBS), is `other_product` at a=1.0 and absent from the summary. That follows the policy, but the label says this experience "is relevant to Gardasil 9 since the vaccines contain L1 HPV proteins of 4 of the same HPV types". This is a policy question with 6 ADRs at stake.
- Headache 13.2% merged into the table's Headache. The concomitant DTaP-IPV booster contexts carry the right population and treatment, in 3 wordings.

## Coagadex (EMEA/H/C/003855), p6 (class-effect check)
- 4 rows, all correct and complete (Back pain, Fatigue, Infusion site erythema, Infusion site pain; common).
- **Class effect works.** All 16 terms in "Hypersensitivity or allergic reactions (which may include angioedema, ... wheezing) have been observed rarely with treatment of other haemophilias" are `class_effect` manifestations of "Hypersensitivity or allergic reactions". Shock is a manifestation of anaphylaxis. None reach the summary.
- "Hypersensitivity reactions, allergic reactions, and anaphylaxis have not been reported in Coagadex clinical trials" is `negated`. Correct.

## Afstyla (EMEA/H/C/004075), p7 (PTPs vs PUPs, class-effect check)
- 12 rows. All 11 table terms are present with the right category.
- **FVIII inhibition is right:** "previously-treated patients (PTPs): uncommon (1.0) | previously-untreated patients (PUPs): very common (0.67)", with headline uncommon (the table is for PTPs). PUPs has only 0.67 because run 3's row was dropped: the quote "very common (PUPs)*" holds only the frequency cell (event_not_in_quote).
- **Class paragraph is right:** "observed rarely with the use of factor VIII products" makes all terms class_effect. The table rows Chills and Hypersensitivity stay `observed`, so nothing was wrongly excluded.
- `Development of neutralizing antibodies (inhibitors)` (no frequency) duplicates "FVIII inhibition". It is in the summary although 2/3 runs gave assertion = hypothetical.

## Yescarta (EMEA/H/C/004480), p10-15 (footnote check)
- 88 rows. Table 1 is complete, and the footnote letters glued to terms were stripped well (Coagulopathya, Deliriume, Encephalopathyg, Abdominal painaa, Cerebral oedema##).
- **The footnote rule failed completely.** Footnotes a-kk on p13 ("g. Encephalopathy includes encephalopathy, agraphia, altered state of consciousness, amnesia, aphasia, ..."; "p. Arrhythmia includes ... atrial fibrillation, atrial flutter ..."; "ee. Rash includes ...") hold about 190 child terms. There are 0 manifestation rows in contexts or summary. Runs 1 and 3 extracted nothing from the block. Run 2 extracted about 180 terms with no evidence quote, and all were dropped as `no_quote`. This is the largest recall loss in the batch.
- The comparator arm leaked into frequencyByPopulation. "compared to 51% and 63% treated with SOCT" gives "ZUMA-7 / SOCT: very common 51.0%" on Neutropenia and "... 63.0%" on Thrombocytopenia. There are also "SOCT: common 1.0%" on Immunoglobulins decreased and "standard of care therapy (SOCT): common 8.0%" on Encephalopathy. Each appears in 3 wordings.
- Severity-subset percentages were merged into the main entry. "Serious adverse reactions that may be associated with CRS included ... arrhythmia (3%), cardiac failure (2%), fatigue (2%), headache (2%)" gives Arrhythmia "- / -: very common 3.0%", Fatigue "very common 2.0%" and Headache "very common 2.0%". Hypoxia shows "common 24.0%" from the CRS-associated list. Contexts carry severity = "serious" or "Grade 3 or higher", but frequencyByPopulation drops it. The grade ≥3 haematological rates (Lymphopenia 99%, Neutropenia 94%) also read as all-grade. About 14 misleading entries.
- Correct entries: CRS "ZUMA-1 and ZUMA-7: 92% | ZUMA-5: 77%"; Cerebral oedema headline uncommon with PMBCL 1.6%; groupings `infections` (48%) and `Neurologic adverse reactions` (63% / 57%).
- Duplicates: `Seizure` vs "Seizures, including status epilepticus". `Pyrexia` 89% should be a manifestation of Fever (footnote ii). `Hypogammaglobulinaemia` 15% is a footnote-b child of Immunoglobulins decreased but stands as a reaction with an empty headline.

## Patterns (ranked by cost across the 10 products)

1. **"X includes A, B, C" footnote manifestations lost to `no_quote`** (Yescarta about 190 terms; Filgrastim's 7 survived). Recall cost: by far the largest. A long footnote block makes the model either skip it (2 runs) or emit terms without quotes (1 run).
   - Fix, grounding: when quote is empty, accept the row if the event name and its parentEvent both occur on the page, ideally on the same line or footnote, instead of dropping.
   - Fix, prompt: "for each footnote 'X includes A, B, C' give one row per child with parentEvent X; the quote may be the footnote line".
   - Fix, chunking: send dense footnote blocks as their own sub-unit if output length is the limit. Check whether run 2 hit max tokens on p13.

2. **Duplicates from wording variants: prose paraphrases, parenthetical/qualifier variants, combined terms, synonyms.** Precision cost about 50 rows: Olanzapine ~15, Cancidas ~9, Mepact ~5, Yescarta 3, Twinrix 2, Capecitabine 2, Gardasil 2, Filgrastim 1, Afstyla 1. Examples: "pain"/"Pain at the injection site", "Dystonia (including oculogyration)", "Ventricular tachycardia/fibrillation, sudden death", "TEN and SJS" next to split rows, "HFS" vs "Palmar-plantar erythrodysaesthesia syndrome", "decreased potassium" vs "blood potassium decreased", "Pyrexia" vs "Fever", "Seizure" vs "Seizures, including status epilepticus". The v6 prose merge only catches exact or near-exact names.
   - Fix, post-processing per product:
     - (a) strip "(including …)", "(see section …)", ", especially …" and trailing qualifiers, then re-merge;
     - (b) if a prose-only row's name is a token subset of exactly one table row, or that table row contains it (e.g. "pain" ⊂ "Pain at the injection site"), merge into the table row;
     - (c) if "A and B" or "A, B" exists while A and B exist separately, drop the combined row;
     - (d) map lay synonyms with a small dictionary or MedDRA LLT→PT (fever→pyrexia, itching→pruritus, shortness of breath→dyspnoea, HFS→PPE, increased glucose→blood glucose increased).
   - Fix, judge policy: send prose-only rows whose name overlaps a table row to the judge with the question "same ADR as table term Y?".

3. **Wrong frequencyByPopulation entries: comparator arms, severity subsets, thresholds.** Precision cost about 50 entries over 6 products:
   - Comparator arms recorded as a regimen: Yescarta "SOCT" (4 rows × 3 wordings); Mepact "chemotherapy alone"; treatment = "placebo" in Olanzapine (3) and Filgrastim (1).
   - Severity-subset percentages shown as the overall frequency: Yescarta serious/CRS-associated % and grade ≥3 % (~10); Filgrastim "mild or moderate in 10%".
   - Inclusion thresholds read as frequencies: Olanzapine "seen in ≥ 1 %" (~25 rows, and one wrong headline).

   Fixes:
   - Prompt: "an arm the medicine is compared against (placebo, SOC/SOCT, chemotherapy alone, haloperidol) is not a treatment of this medicine; give those contexts assertion=comparator". Post: exclude assertion=comparator, or treatment matching placebo|SOC|standard of care|alone, from frequencyByPopulation.
   - Key frequencyByPopulation by severity as well, or keep only all-grade entries when an all-grade entry exists; label subset entries "(serious)" or "(grade ≥3)".
   - Ignore "≥ N %" contexts whose quote has "seen in ≥" or "at least N %": that is a list cutoff.

4. **Population and treatment strings fragment frequencyByPopulation.** This affects every multi-population product (Capecitabine "combination treatment"/"combination therapy"; Olanzapine "adolescent patients (aged 13-17 years)"/"adolescents aged 13-17 years"; Yescarta with or without "(ZUMA-7)"; Mepact; Twinrix). It does not change the headline but makes the column hard to read and splits agreement (0.33 + 0.33 + 0.33 instead of 1.0).
   - Fix, post-processing: normalise population and treatment strings (lowercase, strip parentheses and trial IDs, strip the product name, cluster by token Jaccard ≥ 0.6 within a product), then sum agreement per cluster.

5. **Table continued on the next page without headers loses the frequency column** (Capecitabine p18: 11 rows with no frequency, 5 rows missing the combination entry). This likely affects any SmPC whose table breaks mid-SOC.
   - Fix, extraction input: give each page unit the column header row of the last table on the previous page ("table continues: columns are Very common / Common / Rare; table = Table 5 combination therapy").
   - Fix, post-processing fallback: if a page's table rows all lack frequencyWord and the previous page had a table, flag the product for the judge.

6. **"Such as" lists and case narratives not tagged as manifestations.** Mepact: shaking, uncontrollable coughing, shortness of breath, cyanotic lips, weakness. Olanzapine: discontinuation symptoms "such as sweating, insomnia, tremor, anxiety, nausea and vomiting". Cancidas: "possibly histamine-mediated". About 12 mis-tags in 3 products; these rows then also inflate the reaction count.
   - Fix, prompt: "symptoms a single patient or case experienced in a described reaction, and symptoms listed with 'such as' / 'acute symptoms such as' after a named reaction, are manifestations of that reaction".

7. **SOC names and section headings emitted as grouping rows** (Mepact ×3: "Respiratory disorders", "Gastrointestinal disorders", "nervous system disorders"; Capecitabine "gastrointestinal disorders"). The judge said "no" to one but the row stays.
   - Fix, post-processing: drop grouping rows whose name matches a MedDRA SOC name or its short form ("X disorders").
   - Fix, judge policy: drop rows with judgeVerdict = no and agreement < 1.

8. **Grounding too strict when the quote is the continuation of a sentence or a split table cell** (event_not_in_quote). Real ADR lost: Twinrix "serum sickness". Data lost: Olanzapine weight thresholds and prolactin 30%, Capecitabine HFS 63%, Afstyla PUP cell, Yescarta DLBCL 0.7%.
   - Fix, grounding: accept the row if the event occurs within ±1 sentence (or the same table row) of the quote on the page, or match on the head noun ("serum sickness" in "mimicking serum sickness").
   - Fix, prompt: "the quote must contain the event name; include the preceding words if needed".

9. **Empty headline frequencyCategory** where frequency comes only from a percent (Capecitabine <0.1% cardiotoxicity ×4, HFS, Yescarta hypogammaglobulinaemia) and for all manifestation rows (Filgrastim, Cancidas, Twinrix).
   - Fix, post-processing: derive the category from frequencyPercent when no stated category exists (<0.1% → rare, labelled "derived"). Decide whether manifestations inherit the parent's category; currently they show nothing.

10. **Smaller items:**
    - Not an ADR: Mepact "Myeloid malignancy" (same incidence in both arms). Prompt: "same incidence as the comparator → not an ADR".
    - Heading prefix glued to the term: Gardasil "At the injection site: pain". Post-processing: rewrite "At the injection site: X" as "Injection site X".
    - Hypothetical-majority row in the summary: Afstyla "Development of neutralizing antibodies (inhibitors)".
    - Policy questions, not bugs:
      - Gardasil's qHPV table and Twinrix's monovalent-vaccine block are excluded as other_product although the label prints them in this product's 4.8. Decide whether "predecessor or same-antigen product" counts.
      - The `assertion` value is `other_product` for these and `class_effect` for Coagadex/Afstyla. Both stay out of the summary, so that is consistent.

What worked in v6: class_effect exclusion (Coagadex, Afstyla); negated assertions; per-population headlines (Cancidas adult, Capecitabine monotherapy, Afstyla PTPs, Filgrastim and Olanzapine special populations); Filgrastim's footnote manifestations; footnote-marker stripping (Filgrastim, Olanzapine, Yescarta); merging the duplicate SmPC (Olanzapine); severity and dose capture (Capecitabine, Yescarta, Olanzapine weight thresholds).
