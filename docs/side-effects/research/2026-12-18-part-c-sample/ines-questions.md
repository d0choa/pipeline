# Ines's open questions on the Part C sample

Snapshot `3c6af1d4089c-pee3513f2` (123 products). Counts are over the whole sample. Each draw is 20 rows (seed 0) from the 20 labels whose PDFs are in `../pdf/`. Pages are 1-based. For each drawn row, rule as the question asks and quote the label.

## 1. Pure symptom descriptions as manifestations (#4)

Manifestation rows: 1927 of 10061; 348 have a headline. Of them, 1096 on 75 products have a quote that reads as a symptom description or inclusion list (regex `includ|symptoms of|signs of|may present|presents as`). Drawn from 174.

**Rule on each:** is the term a reaction in its own right that the label lists (keep as `manifestation` of its parent), or only a symptom describing the parent (should it be a row at all)? Is the parent right?

| # | product | adverseEvent | parentEvent | attribution | frequencyCategory | pages | evidenceQuote |
|---|---|---|---|---|---|---|---|
| 1 | Thalidomide BMS (previously Thalidomide Celgene) (000823) | Septic shock | Severe infections | product | not known | 12 | Severe infections (e.g. fatal sepsis including septic shock)† |
| 2 | Akynzeo (003728) | Chest tightness | Anaphylaxis | component |  | 9, 25, 60 | The signs may include hives, itch, angioedema, low blood pressure, throat tightness, chest tightness, dyspnoea, loss of consciousness. |
| 3 | Olanzapine Glenmark Europe (001086) | Mixed liver injury | Hepatitis | product |  | 9, 39 | Hepatitis (including hepatocellular, cholestatic or mixed liver injury) |
| 4 | Sprycel (000709) | mucositis | mucosal inflammation | product |  | 14 | mucosal inflammation (including mucositis/stomatitis) |
| 5 | Ibrance (003853) | Peripheral embolism | Venous thromboembolism | product |  | 11 | Venous thromboembolism includes ... peripheral embolism |
| 6 | Sprycel (000709) | stomatitis | mucosal inflammation | product |  | 14 | mucosal inflammation (including mucositis/stomatitis) |
| 7 | Opdivo (003985) | spinal pain | musculoskeletal pain | product |  | 165 | Musculoskeletal pain is a composite term which includes ... spinal pain |
| 8 | Opdivo (003985) | rash vesicular | Rash | product |  | 33, 165 | Rash is a composite term which includes ... rash vesicular |
| 9 | Sprycel (000709) | acute pancreatitis | pancreatitis | product |  | 14 | pancreatitis (including acute pancreatitis) |
| 10 | Revlimid (000717) | Hepatitis B virus reactivation | Viral infections | product | not known | 37 | Viral infections, including herpes zoster and hepatitis B virus reactivation |
| 11 | Olanzapine Glenmark Europe (001086) | Hepatocellular liver injury | Hepatitis | product |  | 9, 39 | Hepatitis (including hepatocellular, cholestatic or mixed liver injury) |
| 12 | Sprycel (000709) | tachycardia | arrhythmia | product |  | 14 | Common congestive heart failure/cardiac dysfunction*c, pericardial effusion*, arrhythmia (including tachycardia), palpitations |
| 13 | Revlimid (000717) | Peptic ulcer haemorrhage | Gastrointestinal haemorrhage | combination | common | 31 | Gastrointestinal haemorrhage (including rectal haemorrhage, haemorrhoidal haemorrhage, peptic ulcer haemorrhage and gingival bleeding)^, ◊◊, Dysphagia |
| 14 | Sprycel (000709) | visual acuity reduced | visual disorder | product |  | 14 | Common visual disorder (including visual disturbance, vision blurred, and visual acuity reduced), dry eye |
| 15 | Revlimid (000717) | Large intestine perforation | Gastrointestinal perforation | product |  | 38 | Gastrointestinal perforation (including diverticular, intestinal and large intestine perforations) |
| 16 | Ibrance (003853) | Embolism | Venous thromboembolism | product |  | 11 | Venous thromboembolism includes ... embolism |
| 17 | Opdivo (003985) | dermatitis exfoliative | Rash | product |  | 33, 165 | Rash is a composite term which includes ... dermatitis exfoliative |
| 18 | Revlimid (000717) | Pneumonia pneumococcal | Pneumonia | combination |  | 29 | "Pneumonia" combined AE term includes ... Pneumonia pneumococcal |
| 19 | Akynzeo (003728) | Hypertonia | Serotonin syndrome | product |  | 9, 60 | The signs may include tremor, agitation, sweating, myoclonic movements, hypertonia and fever. |
| 20 | Ibrance (003853) | Haematocrit decreased | Anaemia | product |  | 11 | Anaemia includes ... Haematocrit decreased |

## 2. `placebo_only` without placebo named

`placebo_only` contexts: 67 on 14 products; 48 have a treatment that does not name placebo (4 null). Drawn from 21.

**Rule on each:** does the label say the event was seen only in the placebo or comparator arm? If not, what is it (observed for the drug, a comparator rate, negated)?

| # | product | adverseEvent | page | treatmentDescription | frequencyPercent | evidenceQuote |
|---|---|---|---|---|---|---|
| 1 | Mepact (000802) | Myelodysplastic syndrome | 7 | MEPACT plus chemotherapy | 2.10 | the incidence of myeloid malignancy (acute myeloid leukaemia/myelodysplastic syndrome) was the same in patients receiving MEPACT plus chemotherapy as in patients receiving only chemotherapy (2.1%) |
| 2 | Mepact (000802) | Myelodysplastic syndrome | 7 | MEPACT plus chemotherapy | 2.10 | the incidence of myeloid malignancy (acute myeloid leukaemia/myelodysplastic syndrome) was the same in patients receiving MEPACT plus chemotherapy as in patients receiving only chemotherapy (2.1%) |
| 3 | Revlimid (000717) | Febrile neutropenia | 38 | lenalidomide maintenance after ASCT (CALGB 100104) | 0.40 | Grade 4 febrile neutropenia was reported at similar frequencies in the lenalidomide maintenance arms compared to placebo maintenance arms in both studies (0.4% vs 0.5% |
| 4 | Mepact (000802) | Acute myeloid leukaemia | 7 | comparator: chemotherapy alone | 2.10 | the incidence of myeloid malignancy (acute myeloid leukaemia/myelodysplastic syndrome) was the same in patients receiving MEPACT plus chemotherapy as in patients receiving only chemotherapy (2.1%) |
| 5 | Olanzapine Glenmark Europe (001086) | Dystonia | 40 | olanzapine-treated patients |  | the incidence of Parkinsonism and dystonia in olanzapine-treated patients was numerically higher, but not statistically significantly different from placebo |
| 6 | Mepact (000802) | Acute myeloid leukaemia | 7 | comparator: chemotherapy alone | 2.10 | the incidence of myeloid malignancy (acute myeloid leukaemia/myelodysplastic syndrome) was the same in patients receiving MEPACT plus chemotherapy as in patients receiving only chemotherapy (2.1%) |
| 7 | Rybelsus (004953) | Acute pancreatitis | 10 | semaglutide | 0.40 | In phase 3b cardiovascular outcomes trial SOUL, the frequency of acute pancreatitis confirmed by adjudication was 0.4% for semaglutide and 0.4% for placebo. |
| 8 | Revlimid (000717) | Febrile neutropenia | 38 | lenalidomide maintenance after ASCT (IFM 2005-02) | 0.30 | Grade 4 febrile neutropenia was reported at similar frequencies in the lenalidomide maintenance arms compared to placebo maintenance arms in both studies (0.4% vs 0.5% [0.4% vs 0.5% after the start of maintenance treatme |
| 9 | Olanzapine Glenmark Europe (001086) | Dystonia | 10 |  |  | the incidence of Parkinsonism and dystonia in olanzapine-treated patients was numerically higher, but not statistically significantly different from placebo |
| 10 | Mepact (000802) | Myelodysplastic syndrome | 7 | comparator: chemotherapy alone | 2.10 | the incidence of myeloid malignancy (acute myeloid leukaemia/myelodysplastic syndrome) was the same in patients receiving MEPACT plus chemotherapy as in patients receiving only chemotherapy (2.1%) |
| 11 | Olanzapine Glenmark Europe (001086) | Parkinsonism | 10 | olanzapine-treated patients |  | the incidence of Parkinsonism and dystonia in olanzapine-treated patients was numerically higher, but not statistically significantly different from placebo |
| 12 | Mepact (000802) | Acute myeloid leukaemia | 7 | MEPACT plus chemotherapy | 2.10 | the incidence of myeloid malignancy (acute myeloid leukaemia/myelodysplastic syndrome) was the same in patients receiving MEPACT plus chemotherapy as in patients receiving only chemotherapy (2.1%) |
| 13 | Mepact (000802) | Acute myeloid leukaemia | 7 | MEPACT plus chemotherapy | 2.10 | the incidence of myeloid malignancy (acute myeloid leukaemia/myelodysplastic syndrome) was the same in patients receiving MEPACT plus chemotherapy as in patients receiving only chemotherapy (2.1%) |
| 14 | Olanzapine Glenmark Europe (001086) | Dystonia | 10 | olanzapine-treated patients |  | the incidence of Parkinsonism and dystonia in olanzapine-treated patients was numerically higher, but not statistically significantly different from placebo |
| 15 | Olanzapine Glenmark Europe (001086) | Parkinsonism | 10 |  |  | the incidence of Parkinsonism and dystonia in olanzapine-treated patients was numerically higher, but not statistically significantly different from placebo |
| 16 | Onbrez Breezhaler (001114) | tachycardia | 6 | Onbrez Breezhaler |  | tachycardia was infrequent and reported at a similar rate as under placebo treatment |
| 17 | Rybelsus (004953) | Diabetic retinopathy | 10 | comparator: comparators | 3.80 | In clinical trials with Rybelsus of up to 18 months duration involving 6 352 patients with type 2 diabetes, adverse events related to diabetic retinopathy were reported in similar proportions in subjects treated with sem |
| 18 | Olanzapine Glenmark Europe (001086) | Parkinsonism | 40 | olanzapine-treated patients |  | the incidence of Parkinsonism and dystonia in olanzapine-treated patients was numerically higher, but not statistically significantly different from placebo |
| 19 | Mepact (000802) | Myelodysplastic syndrome | 7 | comparator: chemotherapy alone | 2.10 | the incidence of myeloid malignancy (acute myeloid leukaemia/myelodysplastic syndrome) was the same in patients receiving MEPACT plus chemotherapy as in patients receiving only chemotherapy (2.1%) |
| 20 | Onbrez Breezhaler (001114) | hypokalaemia | 6 | Onbrez Breezhaler |  | reports of hypokalaemia were similar to placebo |

## 3. `grouping` rows with a headline

Grouping rows: 116; 55 have a headline. Drawn from 16.

**Rule on each:** does the label give the grouping term itself a band (keep the headline), or is the band only its members' (drop it)?

| # | product | adverseEvent | attribution | frequencyCategory | frequencyCategorySource | pages | evidenceQuote |
|---|---|---|---|---|---|---|---|
| 1 | Mepact (000802) | Respiratory disorders | product | very common | stated | 7 | Respiratory disorders, including dyspnoea (21%), cough (18%) and tachypnoea (13%) were very commonly reported |
| 2 | Sprycel (000709) | Fluid retention | product | very common | derived | 16, 17, 18 | Fluid retention 34 4 42 6 48 7 |
| 3 | Thalidomide BMS (previously Thalidomide Celgene) (000823) | Viral infections | product | not known | stated | 12 | Viral infections, including herpes zoster and hepatitis B virus reactivation† |
| 4 | Kyinsu (006279) | Abdominal pain | product | common | stated | 11 | Abdominal pain4 |
| 5 | Keytruda (003820) | immune-mediated adverse reactions | product | very common | derived | 16, 179, 180 | The incidences of immune-mediated adverse reactions were 37% all Grades and 9% for Grades 3-5 for pembrolizumab monotherapy in the adjuvant setting |
| 6 | Kyinsu (006279) | Peripheral oedema | product | uncommon | stated | 11 | Peripheral oedema6 |
| 7 | Kyinsu (006279) | Injection site reaction | product | common | stated | 11 | Injection site reaction5,10 |
| 8 | Opdivo (003985) | Nephritis, immune mediated nephritis, renal failure, acute kidney injury, blood creatinine increased or blood urea increased | combination | very common | derived | 39 | In patients treated with nivolumab in combination with cabozantinib, the incidence of nephritis, immune mediated nephritis, renal failure, acute kidney injury, blood creatinine increased or blood urea increased was 10.0% |
| 9 | Tecartus (005102) | Cytopenias | product | very common | stated | 13 | Cytopenias are very common following prior lymphodepleting chemotherapy and Tecartus therapy. |
| 10 | Tecartus (005102) | infections | product | very common | derived | 10, 13 | infections (55%) |
| 11 | Thalidomide BMS (previously Thalidomide Celgene) (000823) | Severe infections | product | not known | stated | 12 | Severe infections (e.g. fatal sepsis including septic shock)† |
| 12 | Tecentriq (004143) | immune-mediated adverse reactions | product | very common | derived | 19, 85 | the incidence of immune-mediated adverse reactions of atezolizumab in IMpower010 was 51.7% |
| 13 | Kyinsu (006279) | Diabetic retinopathy complications | product | common | stated | 11, 13 | Diabetic retinopathy complications |
| 14 | Revlimid (000717) | Bacterial, viral and fungal infections (including opportunistic infections) | product | very common | stated | 32, 34 | Bacterial, viral and fungal infections (including opportunistic infections)◊ |
| 15 | Revlimid (000717) | Haemorrhagic disorder | combination | very common | stated | 30, 40 | Haemorrhagic disorder^ |
| 16 | Kyinsu (006279) | Heart rate increased | product | common | stated | 11, 13 | Heart rate increased |

## 4. Mixed-source rows

Summary rows whose contexts carry both `clinical_trial` and `postmarketing`: 580 of 10061 on 42 products. Drawn from 34.

**Rule on each:** does the label state the event from both sources (one row with entries per source is right), or is one source wrong? Is the headline from the right source?

| # | product | adverseEvent | attribution | frequencyCategory | sources | sourceFrom | contextPages | evidenceQuote |
|---|---|---|---|---|---|---|---|---|
| 1 | Thalidomide BMS (previously Thalidomide Celgene) (000823) | Pulmonary embolism | product | common | clinical_trial, postmarketing, unspecified | caption | 12, 13, 14 | Pulmonary embolism*, Interstitial lung disease, Bronchopneumopathy, Dyspnoea |
| 2 | Capecitabine Accord (002386) | Bradycardia | product | rare | clinical_trial, postmarketing | column | 14 | Bradycardia (rare) |
| 3 | Revlimid (000717) | Angioedema | product |  | clinical_trial, postmarketing |  | 38, 40 | Cases of allergic reactions including angioedema, anaphylactic reaction |
| 4 | Revlimid (000717) | Drug Reaction with Eosinophilia and Systemic Symptoms | product | not known | clinical_trial, postmarketing | caption | 38, 40 | Not Known Leukocytoclastic vasculitis, Drug Reaction with Eosinophilia and Systemic Symptoms^ |
| 5 | Capecitabine Accord (002386) | Punctate keratitis | product | rare | clinical_trial, postmarketing | column | 14 | punctate keratitis (rare) |
| 6 | Revlimid (000717) | Hypothyroidism | product | very common | clinical_trial, postmarketing | caption | 30, 33, 41 | Hypothyroidism |
| 7 | Rybelsus (004953) | Dysaesthesia | product | common | clinical_trial, postmarketing | footnote | 8, 10 | Dysaesthesia |
| 8 | Opdivo (003985) | tumour lysis syndrome | product | not known | clinical_trial, postmarketing | footnote | 27, 31, 34, 164, 168 | Not known tumour lysis syndrome |
| 9 | Capecitabine Accord (002386) | Keratitis | product | rare | clinical_trial, postmarketing | column | 14 | keratitis (rare) |
| 10 | Thalidomide BMS (previously Thalidomide Celgene) (000823) | Peripheral neuropathy | product | very common | clinical_trial, postmarketing, unspecified | caption | 12, 13, 14 | Peripheral neuropathy*, Tremor, Dizziness, Paraesthesia, Dysaesthesia, Somnolence |
| 11 | Capecitabine Accord (002386) | Palmar-plantar erythrodysaesthesia syndrome | product | very common | clinical_trial, postmarketing | row | 15 | Palmar-plantar erythrodysaesthesia syndrome** |
| 12 | Capecitabine Accord (002386) | Angioedema | product | rare | clinical_trial, postmarketing | column | 14 | Angioedema (rare) |
| 13 | Capecitabine Accord (002386) | Corneal disorders | product | rare | clinical_trial, postmarketing | column | 14 | Corneal disorders(rare) |
| 14 | Revlimid (000717) | Anaphylactic reaction | product | rare | clinical_trial, postmarketing | caption | 37, 40 | Rare Anaphylactic reaction^ |
| 15 | Revlimid (000717) | Tumour lysis syndrome | product |  | clinical_trial, postmarketing |  | 29, 37 | Rare Tumour lysis syndrome |
| 16 | Capecitabine Accord (002386) | Vasospasm | product | rare | clinical_trial, postmarketing | column | 14 | Vasospasm (rare) |
| 17 | Opdivo (003985) | lichen sclerosus | product | not known | clinical_trial, postmarketing | footnote | 27, 32, 165, 170 | Not known lichen sclerosus, other lichen disorders |
| 18 | Revlimid (000717) | Herpes zoster | product | not known | clinical_trial, postmarketing | caption | 28, 37 | Viral infections, including herpes zoster and hepatitis B virus reactivation |
| 19 | Capecitabine Accord (002386) | Ventricular fibrillation | product | rare | clinical_trial, postmarketing | column | 14 | Ventricular fibrillation (rare) |
| 20 | Opdivo (003985) | cystitis noninfective | product | rare | clinical_trial, postmarketing, unspecified |  | 28, 33, 165, 170 | Rare tubulointerstitial nephritis, cystitis noninfective |
