# Plan 2e check: 8 EMA products read against their PDFs

I read the section 4.8 text of each PDF (pypdfium2) and compared it with the summary, rejected, changed, new, dropped and context rows. Yescarta and Tecentriq footnotes were checked by script: each "x. Term includes …" list was parsed and matched against the summary rows (term, role, parent), and the Yescarta evidence quotes were matched against the page text.

## Per product

### Afstyla (004075): 12 rows; 11 right, 1 doubtful, 0 duplicates, 0 missed
- All 11 Table rows are present with the right frequencies (FVIII inhibition uncommon for PTPs and very common for PUPs, Hypersensitivity common, … Feeling hot uncommon). All are tagged reaction, which is right.
- The 15 class-paragraph symptoms ("Hypersensitivity or allergic reactions (which may include angioedema, … wheezing) have been observed rarely with the use of factor VIII products") are gone from the summary and are not in `rejected`. Good.
- Chills is kept, which is right: it has its own row ("Chills uncommon"). Nothing the label attributes to Afstyla was removed.
- Doubtful: **Anaphylaxis** (reaction, agreement 1.0, quote "may in some cases progress to severe anaphylaxis (including shock)"). It comes from the same factor VIII class sentence: 2 of its 3 contexts are `class_effect`. It survives only because it has no parent, so the parent-vote rule doesn't reach it.

### Ziextenzo (004802): 53 rows; about 49 right, 3–4 duplicates, 0 missed
- All Table rows are present, including the 4 pulmonary sub-terms (manifestations of "Pulmonary adverse reactions", which is tagged grouping) and the 6 musculoskeletal pain components. The hypersensitivity symptoms are manifestations of "Hypersensitivity-type reactions". These roles are right.
- Duplicates:
  - "MDS/AML" (0.67, from the p9 epidemiology sentence) next to "Myelodysplastic syndrome" and "Acute myeloid leukaemia".
  - "sickle cell crises" (0.33) next to "Sickle cell anaemia with crisis".
  - "Hypersensitivity-type reactions" (prose) next to "Hypersensitivity reactions" (table).
- Rejected "serious adverse reactions" (the paediatric sentence "A higher frequency of serious adverse reactions in younger children aged 0-5 years (92%)") is correctly not an ADR.
- No remaining summary row needs rejecting.

### Pavblu (006339): 53 rows; 51 right, 2 duplicates, 0 missed
- All 47 Table 1 terms are present with the right frequency band (4 very common, 22 common, 13 uncommon, 5 rare, 2 not known). The percentages from the summary paragraph are attached (Conjunctival haemorrhage 25%, Cataract 8%, …).
- The footnote "*** reports of hypersensitivity included rash, pruritus, urticaria, and isolated cases of severe anaphylactic/anaphylactoid reactions" gives 6 manifestations of Hypersensitivity. The parent is right, but one term is split three ways: "anaphylactic reactions", "anaphylactoid reactions" and "anaphylactic/anaphylactoid reactions" (each 0.33). That is 2 duplicates.
- Rejected "Arterial thromboembolic events" is right to reject. The label gives only "a theoretical risk … following intravitreal use of VEGF inhibitors" and says "no notable difference between the groups treated with aflibercept and the respective comparator groups". Stroke and myocardial infarction (hypothetical manifestations) are not in the summary either. Good.
- The PDF's second presentation (pp. 36–37) is identical and adds nothing. That is fine.

### Jaypirca (005863): 26 rows; 26 right as ADRs, 0 duplicates, 0 missed; 6 role tags wrong (unchanged from 2d)
- All 25 Table 1 rows are present, with "Atrial fibrillation/atrial flutter" split into 2, and with all-grade %, Grade ≥3 % and frequency.
- Confirmed: nothing changed since 2d. The Haemorrhage sub-rows that continue on p8 (Epistaxis 4.2%, Haematuria 4.8%, Haematoma 2.4%, Conjunctival haemorrhage 1.5%) are still `reaction` with no parent, where they should be manifestations of Haemorrhage.
- Bruising (17.0%) and Rash (19.2%), which carry the "b Includes multiple adverse reaction terms" footnote, are tagged `grouping`. Neutropenia, Anaemia and Haemorrhage carry the same footnote and are tagged `reaction`, so the tagging is inconsistent. Each of these is a real ADR row with its own frequency.
- Contusion and Petechiae are manifestations of Bruising, which is plausible.

### Brukinsa (004978): 45 rows; about 38 distinct right, about 6 duplicates, 0 missed; 9/9 role changes right, 1 old role wrong
- All Table 3 and Table 4 terms are present, with frequencies per regimen (monotherapy and combination with obinutuzumab).
- All 9 role changes are right. Each is an indented sub-row under a § term:
  - Contusion (20%), Petechiae, Purpura, Ecchymosis under "Bruising§ Very common (32)"
  - Haematuria and Epistaxis under "Haemorrhage/Haematoma§ #"
  - Arthralgia and Back pain under "Musculoskeletal pain§"
  - Lower respiratory tract infection under "Pneumonia§#"
- Example vote: Contusion had manifestation 7.0 against reaction 1.0.
- Wrong, and already wrong in 2d: **Febrile neutropenia** is a manifestation of Neutropenia, but in the PDF it is its own non-indented row: "Febrile neutropenia Common ( 2) 2".
- Duplicates:
  - Atrial fibrillation / Atrial flutter / "Atrial fibrillation and flutter" / "Flutter" (4 rows for 1 entry)
  - Haemorrhage / Haematoma / "Haemorrhage/haematoma" (3 rows for 1)
  - "Platelet count decreased" (prose) next to "Platelets decreased" (table)
- Parent names vary in case ("Musculoskeletal Pain" and "Musculoskeletal pain").
- The PDF has two identical presentations (pp. 8–12 and 34–38), so every vote is counted twice. That doesn't change the outcome here, but it inflates the sums.

### Tecartus (005102): 86 rows; about 80 right, 1 duplicate, 0 missed; 1/5 role changes right, **4/5 wrong**
- All about 70 Table 1 terms are present (my script checked every one). The extra prose terms are reasonable: confusional state 27%, agitation 11%, cerebral oedema, sinus tachycardia, status epilepticus.
- infections → grouping is right ("infections (55%)" is the umbrella for the 4 infection rows).
- **Hypotension, Hypoxia, Pyrexia and Tachycardias → manifestation of CRS is wrong.** Each has its own Table 1 row:
  - "Vascular disorders / Very common Hypotension"
  - "Very common … Hypoxia"
  - "General disorders / Very common … Pyrexia"
  - "Cardiac disorders / Very common Tachycardias"
- How it happened: the one table context (1.0) is outvoted by the CRS prose, which names each sign twice ("most common signs or symptoms associated with CRS included pyrexia (94%), hypotension (64%) …" and "Serious adverse reactions that may be associated with CRS included hypotension (22%) …"). Hypotension: reaction 1.0, manifestation 0.67 + 0.33 + 1.0 = 2.0. Tachycardias (table) is merged with "Tachycardia" (prose), 1.0 against 2.0.
- Chills, Headache, Fatigue, Nausea and Dyspnoea sit in the same prose but tied 1.0–1.0 and stayed reaction, so they kept the right role only because of the tie.
- Duplicate: "Seizures" and "Seizures, including status epilepticus".

### Yescarta (004480): 262 rows; about 255 right, about 4 duplicates, 1–2 missed
- Footnotes a–kk on p13 hold 176 component terms, not counting each head term repeated in its own list. 172 are present, all new, all `manifestation`, and each has the right parent. Examples:
  - "agraphia" → Encephalopathy
  - "capillary leak syndrome" → Hypotension
  - "oxygen saturation decreased" → Hypoxia
  - "blood bilirubin increased" → "Hyperbilirubinaemia increased" (the label's own wording)
- All 172 quotes are found on p13 (ellipsis segments checked), and every row's term appears in its quote. There are no duplicates and no garbled terms around the cut.
- Missing:
  - **ventricular tachycardia**, the last item of footnote p. It wraps onto its own line ("…ventricular extrasystoles, ventricular / tachycardia") at lines 34–35 of the page's 65, so right at the half-page cut. It is probably lost at the cut.
  - "hyperbilirubinemia" (it is effectively the parent, so this is harmless).
- pyrexia (→Fever) and hypogammaglobulinaemia (→Immunoglobulins decreased) appear instead as reaction rows from the prose. "Pyrexia" therefore duplicates "Fever".
- **Every footnote row has agreement 0.33.** Only one of the three runs produced them (177 of 180 p13 contexts are at 0.33; the 3 Table continuation rows are at 1.0). So all 172 rows went to the judge as `disagreement`: 168 yes and 4 unclear. The unclear ones (agitation, delusion, disorientation, hypophagia) got "the Delirium row itself is on the earlier part of the table that is not shown", meaning the judge cannot see the parent's page.
- Other duplicates: Seizure / Seizures / "Seizures, including status epilepticus". "Status epilepticus" is not split out (Tecartus does split it).
- Main Table 1: all about 88 rows are present and tagged reaction. Infections and "Neurologic adverse reactions" are grouping, which is right.
- Here Hypotension, Tachycardia and Hypoxia stayed reaction, because the CRS-prose contexts were tagged reaction this time.

### Tecentriq (004143): 259 rows; about 245 right, about 3 duplicates; **about 130–150 footnote manifestations still missing**
- No new rows since 2d: the half-page rescue recovered nothing here.
- p23 (the second footnote page of the IV presentation: footnotes ac–ax, about 140 terms) has only 4 contexts, all for "Pneumonitis" from the prose under the footnotes. Missing examples:
  - footnote ak, all 11 terms: "Stevens-Johnson syndrome", "toxic epidermal necrolysis", "drug reaction with eosinophilia and systemic symptoms", …
  - footnote aj: 10 of 12 sepsis terms ("septic shock", "urosepsis", …)
  - footnote ao: pericarditis, pericardial effusion, cardiac tamponade
  - footnote ax: 19 of 21 GI-ulcer terms
- p89 (the subcutaneous presentation's footnote page, y–az, about 200 terms) gave only footnote y, from one run, with the parent garbled to **"footnote y"** (7 summary rows carry this parent, e.g. "hepatic steatosis", "liver injury"; it should be hepatitis).
- Footnotes a–aa on pp. 21–22 are well covered, except footnote i (thyroid): 4 of 27 terms (missing "autoimmune thyroiditis", "goitre", "thyroiditis", …).
- Parent names aren't normalized: rash ×29 and Rash ×5, myositis and Myositis, pancreatitis and Pancreatitis, hypothyroidism and Hypothyroidism.
- Duplicate: "blood creatine phosphokinase" (0.67, the term cut at the p87/88 page break) next to "blood creatine phosphokinase increased".
- Borderline reactions with no frequency: "cerebrovascular accident", "epistaxis", "haemoptysis", "mucosal inflammation", "weight decreased". They come from the IMpower150 arm comparison ("observed more frequently in the atezolizumab, bevacizumab, paclitaxel, and carboplatin arm"), which arguably points at bevacizumab.
- The class effect "pancreatic exocrine insufficiency" is rightly kept out of the summary. No role changes.

## Checks 1–5

1. **Half-page re-extraction:**
   - **Yescarta works.** 172 footnote manifestations, correct parents, real quotes, no duplicates or garbling at the cut. One term is lost, probably at the cut: "ventricular tachycardia", which wraps across the middle of the page.
   - But only 1 of the 3 runs yields the footnotes, so all 172 rows get agreement 0.33 and a judge call each.
   - **Tecentriq is not fixed.** It has 0 new rows. p23 gives nothing from its footnotes, and p89 gives only footnote y, with the parent "footnote y". About 130 or more footnote terms are still missing.
2. **Role by summed agreement:**
   - Brukinsa: 9/9 right.
   - Tecartus: 1/5 right. Hypotension, Hypoxia, Pyrexia and Tachycardias are real Table 1 ADRs, wrongly demoted to manifestations of CRS because the CRS prose names them twice and the votes are summed per context row.
   - The 20 random changes: Brukinsa's Back pain, Ecchymosis and Purpura are right (indented sub-rows). The other 17 are not checked (no PDF). By name, the 006219 Dyspnoea, 000709 Pulmonary hypertension / Pericardial effusion and 000717 herpes zoster changes look like the Tecartus pattern and deserve a look.
3. **Afstyla:** the 15 class symptoms are gone and none are in `rejected`. Nothing the label attributes to Afstyla itself was removed (Chills is kept from its own row). Anaphylaxis, from the same class sentence, is still a reaction.
4. **Rejected rows:**
   - Ziextenzo "serious adverse reactions" and Pavblu "Arterial thromboembolic events" are both correctly not ADRs of the product.
   - No other summary row in these two products needed rejecting.
   - Elsewhere, Afstyla Anaphylaxis and Tecentriq's IMpower150 arm-difference AEs are the nearest candidates.
5. **Jaypirca:** unchanged, as expected. Epistaxis, Haematuria, Haematoma and Conjunctival haemorrhage on p8 are still `reaction` with no Haemorrhage parent, and Bruising and Rash are `grouping`.

## Remaining problems, by cost in a full run (~1,000 products)

1. **Footnote "includes" pages still lost or only partly extracted** (Tecentriq, Yescarta; likely every PD-1/PD-L1, CAR-T and other oncology label with MedDRA grouping footnotes).
   - Tecentriq still loses about 130–200 manifestations on its 2 footnote pages after the half-page rescue.
   - Where the rescue works (Yescarta), only 1 run of 3 produces the footnotes. Every footnote row then has agreement 0.33 and costs a Sonnet judge call (172 calls for one product, 168 yes).
   - The 0.33 agreement will also understate these rows anywhere agreement is used as a threshold.
   - The halves may need a further split (quarters), and agreement for footnote rows may need to be counted over the runs that actually finished the page.
2. **Summed-agreement role vote demotes real table ADRs** (Tecartus: 4 rows; probably every CAR-T or bispecific with a CRS "signs or symptoms" paragraph; maybe more among the 81 changes).
   - A table row counts once, and prose that lists the symptom twice outvotes it.
   - Fix options: let a context with a `tableLocation` and role reaction win, or count each run once (max per run, not a sum over context rows).
   - Duplicate presentations in one PDF (Brukinsa, Pavblu, Tecentriq) also double the votes.
3. **Duplicates from splitting, truncation and case** (Brukinsa about 6, Ziextenzo 3–4, Yescarta about 4, Pavblu 2, Tecentriq about 2, Tecartus 1).
   - "A/B" and "A and B" entries split into several rows (AF and flutter ×4, Haemorrhage/Haematoma ×3).
   - Prose wording next to table wording (MDS/AML, Platelet count decreased, Seizure/Seizures).
   - A term cut at a page break ("blood creatine phosphokinase").
   - Parent names not case-normalized (Tecentriq rash/Rash, Brukinsa Musculoskeletal Pain/pain).
4. **Wrong parent or role, unchanged from 2d:**
   - Jaypirca: Haemorrhage sub-rows on the next page are reaction; Bruising and Rash are grouping.
   - Brukinsa: Febrile neutropenia is a manifestation of Neutropenia although it is its own row.
   - Tecentriq: the parent is "footnote y".
5. **Class or comparison statements kept as reactions:**
   - Afstyla: Anaphylaxis from the factor VIII class paragraph.
   - Tecentriq: the IMpower150 arm-difference AEs (cerebrovascular accident, epistaxis, haemoptysis, mucosal inflammation, weight decreased).
   - These are few rows, but they are visible errors.
6. **The judge can't see the parent's page for footnote rows:** 4 "unclear" verdicts on Yescarta. This is noise, not data loss.

**View:** take the half-page split, the Afstyla parent-vote rule and the judge-driven `rejected` table into the full run. Do not take the summed-agreement role rule as it stands: it demoted 4 of Tecartus's 5 changed rows, real Table 1 ADRs, to manifestations. Give a table row precedence, or count one vote per run, first.
