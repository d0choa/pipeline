# Batch A: 10 EMA products read against their SmPC section 4.8

Method: every product's 4.8 pages (plus the page before and after) were read as PDF text (pymupdf; the Read tool could not render PDFs on this box). The summary, dropped and context rows were checked against that text. For the grounding failures I re-ran the pipeline's own `build_units` and `ground` (`pts/src/pts/transformers/clinical_mira/side_effects/`) on the failing pages to find the root cause.

Counts are estimates. "Correct" means a real ADR of this product with the right label and frequency. Duplicates and variant labels are counted separately, not as wrong.

| product | rows | correct | duplicates/variants | wrong (or wrong freq) | ADRs missed |
|---|---|---|---|---|---|
| 000112 Twinrix Adult | 63 | ~52 | ~11 | 0 (8 provenance-questionable) | 0 |
| 000379 Cancidas | 183 | ~165 | ~12 | ~5 freq (paediatric freq on adult row) | 0 (SJS/TEN not split) |
| 000802 Mepact | 124 | ~105 | ~9 | ~8 (AML/MDS ×2, case-narrative symptoms) | 2 |
| 000918 Filgrastim Hexal | 95 | ~80 | ~11 | 1 (+2 freq lost) | 2 |
| 001086 Olanzapine Glenmark | 149 | ~80 | ~45 | ~8 (+2 wrong freq) | 1 |
| 002568 Capecitabine Medac | 249 | ~215 | ~12 | ~3 (+~13 freq blank/wrong) | 4–5 |
| 003852 Gardasil 9 | 48 | 28 | 20 | 0 (6 from another vaccine) | 0 |
| 003855 Coagadex | 4 | 4 | 0 | 0 | 0 |
| 004075 Afstyla | 29 | ~12 | 2 | 15 class-effect rows (freq blank) | 0 (PUP freq lost) |
| 004480 Yescarta | 90 | ~80 | ~8 | 2 umbrella rows | 0 from table (footnote sub-terms not extracted) |

Across about 1,034 summary rows: about 820 are correct and unique, about 130 (13%) are duplicates or variant labels, and about 45 are wrong or not ADRs of this product. About 20 more carry a wrong or blank frequency where the PDF gives one. About 10 ADRs that the tables list are missing, several of them very common.

---

## EMEA/H/C/000112 Twinrix Adult (vaccine)
- 4.8 is on pages 5–6. All clinical-trial table terms (24) and post-marketing terms (28) have a row, so nothing is missed. Frequencies match the table.
- **Duplicates (~11).** `Abdominal pain` and `Abdominal pain*`. `Fever` and `Fever (≥ 37.5°C)`. Pain at the injection site has 3 rows: `Injection site pain`, `Pain at the injection site`, and p5 `pain`. Redness also has 3 rows: `Injection site redness`, `Redness at the injection site`, `redness`. Then `Injection site reactions` and `Injection site reactions (such as haematoma, pruritus and bruising)`, and `Allergic reactions` and `Allergic reactions including anaphylactoid reactions`. The single PDF cell "Pain and redness at the injection site" was split three different ways across the runs.
- **Judge inconsistency.** `Abdominal pain*` was judged **no** because the "* refers to … the paediatric formulation". The plain `Abdominal pain` row (0.67, same evidence) was never judged and survives.
- **Provenance.** 8 rows come from "Following widespread use of the monovalent hepatitis A and/or hepatitis B vaccines … reported in temporal association": Multiple sclerosis, Myelitis, Facial palsy, Polyneuritis, Guillain-Barré syndrome, Optic neuritis, Stinging and burning sensation, Abnormal liver function tests. They are kept with no flag. `tableLocation` does record this, but nothing at summary level does.
- **Metadata.** p5 `pain` 37.6% and `redness` 17.0% have frequencyPercent filled but frequencyCategory blank; very common follows from the percentage. Post-marketing rows correctly have no category.
- `Mimicking serum sickness` is a poor label. termCanonical fixes it (Serum sickness-like reaction).

## EMEA/H/C/000379 Cancidas (caspofungin)
- Adult table (pp. 6–8, about 160 terms including about 30 Investigations), paediatric table (p9), and prose on p6. Every table term has a row, and the lab terms are legitimate because they are listed under Investigations.
- **Run failure.** Run 3 returned **no quote for any of the ~100 page-7 rows** (`no_quote` ×100). Every p7 row therefore sits at agreement 0.67 and counts as a "disagreement". That spent about 25 judge calls (abdominal distension, anxiety, bone pain, …), all of which returned yes.
- **Frequency merged across populations.** The summary takes the paediatric category for `tachycardia`, `flushing`, `hypotension` and `eosinophil count increased`, giving common, although in adults they are uncommon. The context rows have both (p7 "Uncommon", p9 "common, paediatric patients"), but the summary row keeps no population. Similarly `fever` is very common (paediatric) next to `pyrexia` common (adult).
- **Duplicates (~12).** `hypomagnesaemia`/`hypomagnesemia`. Paediatric `decreased potassium`, `increased glucose`, `decreased phosphorus` and `increased phosphorus` duplicate the adult `blood … decreased/increased` rows. `elevated liver enzyme levels (AST, ALT)` duplicates `elevated liver values`. `infusion site pruritus` and `infusion-site pruritus` are 2 rows (0.33 and 0.67). Then `fever`/`pyrexia`, `itching`/`pruritus`, `pain/tenderness`/`tenderness`, and `anaphylaxis` + `Hypersensitivity reactions` + `histamine-mediated adverse reactions`, all from one sentence.
- `Toxic epidermal necrolysis and Stevens-Johnson syndrome` is one row (0.33) and should be two. Run 1 dropped it with `quote_not_on_page`: it quoted "StevensJohnson", and the page text has "Stevens￾Johnson" split across a cell line.
- Prose local reactions (erythema, discharge, burning sensation, itching) have no frequency. That is correct, since the PDF gives none.

## EMEA/H/C/000802 Mepact (mifamurtide)
- Table 1 (pp. 5–7, about 95 terms) is complete with correct frequencies. The "Description of selected adverse reactions" prose (pp. 7–8) was also mined.
- **Wrong rows.** There are 2 for myeloid malignancy: `Acute myeloid leukaemia/myelodysplastic syndrome` (judged no: "incidence … the same in patients receiving MEPACT plus chemotherapy as in patients receiving only chemotherapy (2.1%)") and `Myeloid malignancy (acute myeloid leukaemia/myelodysplastic syndrome)`, which is the same event with an unjudged 0.33 row and survives. Then 6 rows come from one phase-I anaphylaxis case narrative: `Shaking`, `Cyanotic lips`, `Uncontrollable coughing`, `Shortness of breath`, `Weakness`, and `Allergic reaction` with "(hypertension)". These are symptoms of one reaction, not separate ADRs.
- **Missed (2).** "showed an increase in blood urea and blood creatinine which was associated with mifamurtide use" was dropped in all 3 runs as `event_not_in_quote`. The event `Blood urea increased` contains "increased", and the quote only has "increase", so the word match is inflection-sensitive.
- **Duplicates (~9).** `Pyrexia` (p5 summary, no frequency) and `Fever`. `Extremity pain` and `Pain in extremity`. `Low grade pain` and `Pain`. `Objective hearing loss` and `Subjective hearing loss` next to `Hearing loss`. `Mild-moderate tachycardia` and `Tachycardia`. `Local infusion site reaction` and `Catheter site reaction` next to the table's `Infusion site reaction`.
- **Metadata is good.** Prose percentages (headache 50%, nausea 57%, chills 89%) and severities (grade 4 seizure, mild–moderate) are filled. The risk is that comparator-arm numbers sit on the same event: `Objective hearing loss` has a context row with 7.0, "only chemotherapy", and `AML/MDS` has 2.1 for both arms. Negated "no serious cardiac events" produced a `Serious cardiac events` context row.

## EMEA/H/C/000918 Filgrastim Hexal (biosimilar)
- The 4-column frequency table runs over pp. 13–15. Frequencies are correct for every surviving table row.
- **Missed (2), both very-common/uncommon table terms.**
  - `Thrombocytopenia` (very common) is in the PDF cell "Thrombocyto-\npenia". All 3 runs were dropped `quote_not_on_page`, and only the p16 donor prose `transient thrombocytopenia` survives, with a blank category.
  - `Aspartate aminotransferase increased` (uncommon) is in "Aspartate ami-\nnotransferase". All 3 runs were dropped and no row survives.
- **Frequency lost.** `Musculoskeletal pain` should be very common ("Musculoskele-\ntal painc"); the table row was dropped and the prose row has a blank category. `Pseudogout` should be rare ("Pyro-\nphosphate"); same result.
- **Duplicates (~11).** termCanonical is filled, but the summary is keyed on adverseEvent, so duplicates remain:
  - ARDS: `ARDS`, `Acute respiratory distress syndrome`, `acute respiratory distress syndrome (ARDS)`.
  - GvHD: `GvHD` and `Graft versus host disease`.
  - `Pseudogout` and `Pseudogout (chondrocalcinosis pyrophosphate)`.
  - `Sweets syndrome` and `Sweets syndrome (acute febrile neutrophilic dermatosis)`.
  - `Decreased bone density` and `Bone density decreased`.
  - `Hypersensitivity-type reactions` and `Hypersensitivity`.
  - `Leukaemia` and `Transformation to leukaemia`.
- **Wrong (1).** `Serious pulmonary adverse events` is an umbrella term.
- **Handled well.** Footnote letters glued to terms ("Anaemiae", "Headachea", "Splenomegalya") were all stripped correctly.

## EMEA/H/C/001086 Olanzapine Glenmark Europe (generic, 4 SmPCs in one PDF)
- The PDF holds 4 near-identical SmPCs (4.8 on pp. 7–12, 22–26, 37–42, 52–57). All 21 pages were extracted ×3 runs, which explains the 494 dropped rows and why every row lists 4 page groups. Section dedupe (`distinct_sections`) did not catch them.
- **Duplicates and variants (~45 of 149).**
  - 12 rows keep the footnote digit as part of the term: `Abdominal distension9`, `Arthralgia9`, `Elevated plasma prolactin levels8`, `Hepatitis (…)11`, `High creatine phosphokinase11`, `Increased alkaline phosphatase10`, `Pancreatitis11`, `Priapism12`, `Pyrexia10`, `Rhabdomyolysis11`, `Salivary hypersecretion11`, `Urinary hesitation11`. They are all 0.33 rows from one run, and several were judged.
  - About 16 footnote sentences became events: `Changes in fasting glucose from borderline at baseline to high (≥ 7 mmol/l)`, `Mean increase in fasting lipid values (…)`, `Changes in total fasting cholesterol levels from borderline …` (4 variants), and so on.
  - 5 `Weight gain ≥ 7 %/15 %/25 % of baseline body weight` rows.
  - 4 VT/VF rows: `Ventricular tachycardia/fibrillation, sudden death`, `…/fibrillation`, and the two split forms.
  - 5 transaminase variants, 4 anticholinergic variants, plus `Sedation` and `Sedation (including: hypersomnia, …)`.
- **Wrong fragments (~8).** `cholesterol levels`, `glucose levels`, `triglyceride levels` (from "elevated prolactin, cholesterol, glucose and triglyceride levels"), `distension`, `Mild, transient abdominal`, `Mild, transient anticholinergic`, `Plasma prolactin concentrations exceeded the upper limit of normal range`, `Mean increases in fasting lipid values`.
- **Wrong frequency.** `Rash` is very common in the summary but common in the table (no special-population mention). `Arthralgia` is very common, while `Arthralgia9` (0.33) has the correct common. The table text has no column alignment, so the category is inferred from the order of the cells.
- **Missed (1).** `QTc prolongation` (uncommon) was dropped in 12 of 12 attempts as `quote_not_on_page`. In the pipeline's page text, pdfplumber reads the subscript as a separate glyph: "QT prolongation (see … c section 4.4)".
- **Metadata is good for populations.** Elderly with dementia, adolescents 13–17 and bipolar with lithium/valproate are filled. Misuses: "placebo" goes in treatmentDescription (Death, Hallucinations, Parkinsonism), and lab thresholds go in severity ("high (≥ 7 mmol/l)").

## EMEA/H/C/002568 Capecitabine Medac (generic)
- Table 4 (monotherapy, pp. 13–16), Table 5 (combination, pp. 16–18), and selected-reaction prose (pp. 18–19).
- **Missed (4–5), the costliest misses in the batch.** All 4 split a word over lines inside a table cell:
  - **Palmar-plantar erythrodysaesthesia syndrome (very common)** is in "erythrodysaesthes\nia syndrome**". It was dropped in run 2 (and runs 1 and 3); only `HFS` (blank frequency) and a truncated `HFS (palmar-plantar` (0.33, judged *yes*) survive.
  - `Hyperbilirubinaemia` (common) is in "Hyperbilirubinaemi\na".
  - `Liver function test abnormalities` (common).
  - `Toxic leukoencephalopathy` (very rare) is in "leukoencephalopat\nhy".
  - Also "loss of fingerprints" (footnote **).
- **Run failure.** Run 1 returned no quotes for any of the ~70 p15 rows. Run 2's skin list quote ("… Skin hyperpigmentation …"; the PDF has "hyper-\npigmentation") failed as a whole, so 11 skin terms lost that run too. `Dermatitis`, `Dry skin`, `Erythema`, `Pruritus`, `Rash macular`, `Skin desquamation` and `Pigmentation disorder` rest on 1 of 3 runs (0.33), and about 20 judge calls went to p15 rows, all yes.
- **Frequency blank or wrong (~13).** The Table 5 "General disorders" block (p18) is continued from p17 with no column header. `Weakness`, `Temperature intolerance` (both very common), `Mucosal inflammation`, `Pain in limb`, `Pain`, `Fever`, `Infusion-related reaction`, `Injection site reaction`, `Infusion site pain`, `Injection site pain` and `Contusion` (common) all have a blank frequencyCategory. `Pyrexia` is common in the summary but very common in Table 5, and `Lethargy` the same, whereas other mono→combo upgrades took the higher category (Neutropenia, Hypertension, Constipation). The merge rule is inconsistent.
- **Duplicates (~12).** `diarrhea`/`diarrhoea`, `paresthesia`/`Paraesthesia` (crushed-tablet exposure paragraph, US spelling). `Gastroesophageal reflux disease` (common) and `Gastrooesophageal reflux disease` (uncommon), with different frequencies. `Neuropathy peripheral`/`Peripheral neuropathy`, `Hypersensitivity`/`Hypersensitivity reaction`, `skin rash`/`Rash`, `Pain in limb`/`Pain in extremity`, `Neutropenic fever`/`Febrile neutropenia`, and `HFS` ×2.
- **Wrong (~3).** `gastrointestinal disorders` (a SOC name, p12 summary). `HFS (palmar-plantar` (truncated label). The crushed-tablet exposure events (`eye swelling`, `gastric irritation`) are kept with no population.
- **Metadata.** HFS percentages by dose (53–60% at 1,250 mg/m², 22–30% at 1,000 mg/m²) were dropped as `event_not_in_quote`, because the quote said "a frequency of 63 % …" without "HFS". The Table 4 uncommon column means "grade 3–4 or medically relevant", which is a severity, but it is not captured.

## EMEA/H/C/003852 Gardasil 9 (vaccine)
- Table 1 (22 terms) and Table 2 (6 terms) are complete, and every frequency is correct.
- **Duplicates (20 of 48 rows).**
  - 12 asterisk variants (`Arthralgia*`, `Asthenia*`, `Chills*`, `Hypersensitivity*`, `Lymphadenopathy*`, `Malaise*`, `Myalgia*`, `Urticaria*`, `Vomiting*`, `Injection site nodule*`, `Syncope …*`, `Anaphylactic reactions*`). One run consistently kept the `*`, which split agreement 0.67/0.33 for every post-marketing term.
  - 5 `At the injection site: pain/swelling/erythema/pruritus/bruising` rows next to `Injection site pain/…`.
  - p6 summary rows `erythema`, `swelling`, `injection-site adverse reactions`.
- **Judge budget.** About 13 of the judged rows are asterisk or "At the injection site:" duplicates, all yes.
- **Provenance.** Table 2 is "post-approval use of **qHPV vaccine**", a different product. Its 6 rows (Injection-site cellulitis, ITP, Anaphylactoid reactions, Bronchospasm, ADEM, Guillain-Barré) carry no flag beyond `tableLocation: Table 2`. The `*` meaning (post-marketing, frequency estimated) is not captured as a source field.
- **Metadata.** 84.8% and 13.2% are filled. "mild to moderate" and the concomitant DTaP-IPV study population (adolescents 11–15) are filled.

## EMEA/H/C/003855 Coagadex (factor X)
- 4 rows, all correct; 0 missed.
- The 48 drops are all the class-effect list ("Hypersensitivity or allergic reactions (which may include angioedema, … wheezing) have been observed rarely with treatment of **other haemophilias** … have **not been reported in Coagadex clinical trials**").
  - Dropping them is right, but it happened by accident: every run quoted only the trailing fragment, which does not contain the event (`event_not_in_quote`).
  - Compare Afstyla, where the same sentence pattern survived.
- Context rows exist for `Anaphylaxis`, `Hypersensitivity reactions`, `Shock` and `Severe anaphylaxis` with no summary row. Negated mentions leak into contexts.

## EMEA/H/C/004075 Afstyla (lonoctocog alfa)
- The table (11 terms) is complete with correct frequencies.
- **Class-effect rows (15).** "…have been observed **rarely with the use of factor VIII products**": angioedema, burning and stinging at the injection site, flushing, generalised urticaria, headache, hives, hypotension, lethargy, nausea, restlessness, tachycardia, tightness of the chest, tingling, vomiting, wheezing.
  - All are at agreement 1.0, so the judge never saw them, and frequencyCategory is blank (the PDF says "rarely").
  - The judge said **no** to `Anaphylaxis` and `Shock` from the same sentence ("class statement"), so the 15 siblings contradict that verdict.
  - `Chills` from this sentence merged into the table row.
- **FVIII inhibition.** Only `uncommon (PTPs)` survives (0.33). The "very common (PUPs)*" quote lacks the event (`event_not_in_quote` ×3), so the PUP frequency is lost. `Development of neutralizing antibodies (inhibitors)` duplicates it.
- Population: `FVIII inhibition` context has "previously-treated patients", which is good.

## EMEA/H/C/004480 Yescarta (axicabtagene ciloleucel)
- Table 1 (about 79 terms, pp. 11–13) is complete with correct frequencies. Glued footnote letters ("Encephalopathyg", "Tremorh") were all stripped correctly.
- **Duplicates (~8).** `CRS` (prose, blank frequency) and `Cytokine Release Syndrome` (very common, 0.33). The table CRS was dropped in 2 runs because the model wrote the event "CRS" with the quote "Cytokine Release Syndrome". Also `Pyrexia`/`Fever`, `Seizure`/`Seizures, including status epilepticus`, `Unspecified pathogen infection`/`…infections`, `Hypogammaglobulinaemia`/`immunoglobulins decreased`, and lower-case `anaemia`, `neutropenia`, `thrombocytopenia`.
- **Umbrella rows.** `Infections` and `Neurologic adverse reactions`.
- **Recall policy.** The footnotes list about 150 included terms (e.g. ICANS, capillary leak syndrome, DIC, syncope, acute kidney injury, atrial fibrillation). None was extracted. ICANS in particular is a headline CAR-T ADR that exists only as "Encephalopathy includes … (ICANS)".
- **Dropped metadata.** "CRS occurred in 92% / 77% … 8% / 6% Grade ≥3" was dropped in 12 of 12 attempts (event "Cytokine release syndrome", quote says "CRS"). "encephalopathy and tremor … compared to 8% and 1% treated with SOCT" was dropped, which is fine.
- **Metadata is otherwise the best in the batch.** Per-study populations (ZUMA-1/-5/-7) and grade ≥3 severities are filled.

---

## Patterns (ranked by cost to precision or recall)

**1. Duplicate and variant labels: about 13% of all summary rows (all 10 products).** This costs the most precision, and it splits agreement.
- Sources:
  - Footnote markers left on the term: `*` (Gardasil ×12, Twinrix), trailing digits (Olanzapine ×12), `**`.
  - Prefix and suffix forms: "At the injection site: pain" vs "Injection site pain"; "Fever (≥37.5°C)".
  - US/UK spelling (diarrhea, paresthesia, hypomagnesemia, Gastroesophageal) and case (anaemia vs Anaemia).
  - Abbreviation vs expansion (CRS, ARDS, GvHD, HFS).
  - Qualifier tails ("(see section 4.4)", "including …", "where in most cases …").
  - Prose re-mentions of table terms (Pyrexia/Fever, Extremity pain/Pain in extremity).
- termCanonical is often filled correctly but is not used as the summary key.
- Side effect: one run keeping a marker drops a true row to 0.67/0.33, so it lands in the disagreement queue.
- **Fix (post-processing):**
  - Key the summary on a normalised term: NFKC, casefold, UK spelling map, strip trailing `[*#†‡]+` and trailing digits/letters glued to a known term, and strip "(see section …)".
  - Then merge on termCanonical when present.
  - Compute agreement after merging.
- **Fix (prompt):** "Remove footnote markers and cross-references from adverseEvent; use the table's preferred term, not a prose paraphrase."

**2. Words broken over lines inside table cells are lost by grounding (Capecitabine, Filgrastim, Olanzapine, Cancidas, Capecitabine skin list).** This costs the most recall: PPE syndrome (very common), thrombocytopenia (very common), hyperbilirubinaemia, LFT abnormalities, AST increased, toxic leukoencephalopathy and QTc prolongation are all missing, and about 10 more rows lost runs.
- Root cause (checked with `build_units` and `ground`): `page_text` comes from pdfplumber `extract_text()` on the cropped page. On a multi-column table it interleaves cells line by line, e.g. "…skin, Pruritus, Skin Photosensitivity (rare), Severe skin disorders hyper- reaction, Palmar … pigmentati…". The `-\s*\n` join and `_squash` never see the two halves next to each other, and a word broken without a hyphen ("Hyperbilirubinaemi / a") has no hyphen to join on. Subscripts (QT**c**) come out as separate glyphs.
- **Fix (grounding rule):** add a second haystack built from pypdfium2 `get_text_range()`. It keeps cell order ("Thrombocyto￾penia", "Stevens￾Johnson", "Hyperbilirubinaemi\r\na"); drop `￾` and line breaks before squashing. Or build the page vocabulary from pdfplumber `extract_words()` and accept a quote word that equals the concatenation of two words adjacent in reading order *within the same x-column*.
- Add a regression test with these five PDFs' cells.

**3. A run that returns no quotes for a whole page, plus all-or-nothing list quotes (Cancidas p7 run 3: ~100 rows; Capecitabine p15 run 1: ~70 rows, run 2: 11 skin rows).** This deflates agreement for true rows and floods the disagreement queue. About 45 of this batch's judge calls went to rows that were plainly in the table, all yes.
- **Fix:**
  - If a run's `no_quote` share on a unit is over 50%, retry that unit/run before aggregating.
  - Compute agreement only over runs that produced grounded output for the unit.
  - Judge policy: skip disagreement rows whose dissenting run failed wholesale on that page.
  - Prompt: quote one cell or one term per row, not the whole comma list.

**4. Frequency category merged across tables and populations, or lost at page breaks (Cancidas, Capecitabine, Olanzapine, Afstyla).**
- The summary picks one category per product × event, and the rule is inconsistent: Cancidas tachycardia, flushing, hypotension and eosinophils take the paediatric "common", while Capecitabine pyrexia and lethargy did *not* take the higher combination category.
- When a table continues onto a page with no header row, the category is left blank (Capecitabine p18: 11 rows).
- Unaligned columns gave Olanzapine `Rash` and `Arthralgia` very common instead of common.
- Afstyla FVIII inhibition PUP "very common" was lost entirely.
- **Fix:**
  - Keep frequency per (population/table) in the summary (`frequencyByContext`), or choose the main-adult-table value and record the others.
  - Prompt: "when a table continues from the previous page, take the column headers from the context page".
  - Post-check: flag a row when its contexts disagree on category.
  - Derive the category from frequencyPercent when only a percentage is given (Twinrix pain 37.6%, Mepact prose).

**5. Footnote sentences, umbrella terms, SOC names and truncated labels as events (Olanzapine ~24, Yescarta 2, Filgrastim 1, Capecitabine 2, Mepact 1).**
- Examples: "Changes in fasting glucose from borderline at baseline to high (≥ 7 mmol/l)", "Mean increase in fasting lipid values …", "gastrointestinal disorders", "Infections", "Serious pulmonary adverse events", "HFS (palmar-plantar", "Mild, transient abdominal", "cholesterol levels".
- **Fix:**
  - Post-filter: reject an exact MedDRA SOC name, an unbalanced parenthesis, more than ~8 words, or an event starting with "Changes in / Mean increase".
  - Prompt: "event is a short clinical term as it appears in the table; footnote text and section headings are context, not events".

**6. Statements about other products, classes or comparators are kept without a flag (Afstyla 15 rows, Twinrix 8, Gardasil 6, Mepact AML/MDS, Capecitabine crushed-tablet exposure; Coagadex was excluded only by accident).** The judge contradicts itself here: it said no to Afstyla Anaphylaxis/Shock and yes to nothing for their 15 siblings, which were never judged.
- **Fix:**
  - Prompt: add a `source` field (this product clinical / post-marketing / class effect / related product / comparator / negated).
  - Judge policy: propagate a verdict to every row that shares the product, the evidence sentence and the reason, and judge at least one row per distinct evidence sentence that names another product or class ("factor VIII products", "other haemophilias", "qHPV vaccine", "monovalent").

**7. Grounding false-drops on the event-in-quote check (Mepact, Afstyla, Yescarta, Capecitabine, Olanzapine).**
- Causes:
  - Inflection: "increase in blood urea" vs "Blood urea increased".
  - Abbreviation: the quote says "CRS", the event is "Cytokine release syndrome".
  - The quote is a bare frequency or threshold fragment ("uncommon (PTPs)*", "seen in ≥ 1 % of patients", "≥ 15% was common (4.2%)", "a frequency of 63 % was observed").
- Lost: 2 Mepact ADRs, and most percentage and severity metadata for CRS, HFS and weight gain.
- **Fix:**
  - Stem the event words in `ground` (increase/increased, decrease/decreased).
  - Accept an abbreviation when the page defines it ("cytokine release syndrome (CRS)"), or when the termCanonical words or the abbreviation are in the quote.
  - Prompt: "the quote must contain the event term; for a table cell quote the term, not the frequency".

**8. Judge applied per row, not per event (Twinrix, Mepact, Gardasil, Afstyla).**
- A "no" on `Abdominal pain*` or `Myeloid malignancy` leaves its unjudged twin (`Abdominal pain`, `Acute myeloid leukaemia/…`) live.
- Budget goes to asterisk twins (Gardasil ~13 calls).
- **Fix:** dedupe (pattern 1) *before* selecting rows to judge, and apply the verdict to the merged event.

**9. Metadata field misuse (Olanzapine, Mepact, Gardasil, Capecitabine).** Population, percentages and grades are filled well when the PDF states them (Yescarta, Olanzapine special populations, Cancidas paediatric). The misuses:
- Comparator text goes into treatmentDescription ("placebo", "only chemotherapy") with the comparator's percentage on the event (Mepact hearing loss 7% / 1% chemo-only).
- severity holds lab thresholds ("high (≥ 7 mmol/l)").
- Negated mentions create context rows (Coagadex anaphylaxis, Mepact "Serious cardiac events").
- **Fix:**
  - Add a `comparator` / `arm` field and require that frequencyPercent belongs to the product arm.
  - Drop contexts whose event has no summary row, or mark them `negated`.

**10. Repeated SmPCs in one PDF (Olanzapine: 4 formulations).** This costs 4× extraction (21 units × 3 runs, 494 drops) for identical text, and inflates the page lists.
- **Fix:** dedupe sections on normalised 4.8 text similarity (e.g. a shingle Jaccard over 0.95), not exact page text, before building units.
