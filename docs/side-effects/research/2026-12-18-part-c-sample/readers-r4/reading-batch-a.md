# Reading batch A: Part C R4 rescore (logic 14) against the PDFs, section 4.8 (5 labels)

Reader A: Keytruda, Thalidomide BMS, Kyinsu, Onbrez, Afstyla. Snapshot `3c6af1d4089c-p45779531`.

**Method.** I rendered the 4.8 pages with pypdfium2 (pts venv, scale 1.6) and read the tables and prose from the
images:
- Afstyla p7;
- Onbrez p7;
- Kyinsu p10–13;
- Thalidomide p12–14;
- Keytruda p17–20 (SmPC 1's Table 2), and p184–185 (SmPC 2's Table 2 end and the ⁎ grouped-term list).

The images are in `png/`. The R3 reading of the same labels (`readers-c3/partA-labels/reading-batch-a.md`) checked
every row against the same pages. So I diffed this packet's rows and entries against the R3 packet, re-read every
changed row against the image, and re-checked R3's findings on the unchanged rows. Where a row's headline or scope
needed its source, I read the snapshot's `contexts` and `summary` (the quote, `rowMarks`, `source`, `sourceFrom`,
`parentBand`). The commit messages of e8d20443 (R4) and a73b9900 (fix round 1) say which rules are meant to have
changed. On every image the bands sit clearly in their column, so no column is uncertain.

Counts follow plan 2d:
- "Correct" means a real ADR of this medicine, with the right attribution and the right headline.
- Manifestation and grouping rows count on their own.
- A judge-rejected real row counts as wrong.
- A term variant that should have folded into its base row counts as a duplicate.

**One convention up front: S3's parent band.** R4's S3 rule says "a bandless table member carries its parent cell's
band (parentBand), used only when the row states no band of its own". So a member of a grouped term (Keytruda's ⁎
list, Kyinsu's lipodystrophy) now shows its group's band as its headline. I checked those bands against the parent
cells and count them right, since the rule is a design decision and the band is the label's own cell. Pattern 2 says
what it costs, and gives the count if the decision is reversed.

---

## Keytruda (EMEA/H/C/003820): 268 rows (254 product, 14 combination)

**267 correct, 1 wrong (judge-rejected), 0 wrong headlines, ~1 missed.** The rows and attributions are R3's. What
changed is the headlines: 231 rows have one, against 117 in R3.

### Specific points

- **Monotherapy headlines: still all right.** 221 `product` rows carry a headline:
  - **106 are R3's 107 minus nothing.** They are the 104 Monotherapy terms, atrial fibrillation (from "cardiac
    arrhythmia‡ (including atrial fibrillation)") and #128 immune-mediated adverse reactions. Each matches its
    Monotherapy cell on p17–20 / p181–184. The instruction's "107" counted the one manifestation R3 had with a band.
  - **115 are ⁎-list members, new under S3.** They each carry their grouped term's Monotherapy band. I checked every
    grouped term of the p184–185 list against the Monotherapy column, and all match:
    - haemolytic anaemia rare;
    - infusion-related reaction common;
    - sarcoidosis uncommon;
    - hypothyroidism very common;
    - adrenal insufficiency, thyroiditis, hypophysitis and type 1 diabetes mellitus uncommon;
    - hyperthyroidism common;
    - myasthenic syndrome uncommon;
    - encephalitis, Guillain-Barré, myelitis and vasculitis rare;
    - uveitis, myocarditis and pericarditis uncommon;
    - pneumonitis common;
    - abdominal pain very common;
    - colitis common;
    - gastritis, pancreatitis and gastrointestinal ulceration uncommon;
    - hepatitis common;
    - cholangitis sclerosing rare;
    - pruritus and rash very common;
    - severe skin reactions and vitiligo common;
    - lichenoid keratosis uncommon;
    - musculoskeletal pain very common;
    - myositis and arthritis common;
    - tenosynovitis and nephritis uncommon;
    - oedema very common.

    Each member also gains the other two columns' bands as `combination` entries, one per column its group sits
    in. That is right.
  - **12 members keep no headline.**
    - Ten are the "Grade ≥ 3 of the following" members of severe skin reactions: cutaneous vasculitis, dermatitis
      bullous, dermatitis exfoliative (and generalised), erythema multiforme, oral lichen planus, pemphigoid, rash
      pustular, skin necrosis and toxic skin eruption. That is consistent with D41: the group's band is not theirs at
      all grades. Exfoliative rash and pemphigus, its unconditional members, carry common.
    - Two, meningitis and meningitis noninfective, are inconsistent. Their group "meningitis aseptic" is printed
      "meningitis (aseptic)" in Table 2, so the carry does not find the parent cell. By S3 they would be rare. I do
      not count them wrong: the label gives them no band of their own.
- **#212 rash maculo-papular: fixed.** In R3 it was "very common, with enfortumab vedotin". It is now very common with
  no headline regimen: the Monotherapy band of its group, rash. The two enfortumab entries (36% all grades and
  10% grades 3–4) stay `combination [enfortumab vedotin]`, each held twice. Its role is still `reaction` where the
  label makes it a member of rash and of severe skin reactions, but that no longer costs anything.
- **The chemotherapy column gives no headline: right.** As in R3, where the chemotherapy column has a higher band,
  the headline keeps the Monotherapy band:
  - hypokalaemia: very common with chemotherapy, common alone, headline common;
  - neutropenia, thrombocytopenia, insomnia and neuropathy peripheral.

  The 14 `combination` rows are unchanged and right:
  - UTI and lipase increased: TKI column;
  - acute kidney injury, febrile neutropenia and injection site reaction: chemotherapy column;
  - dysphonia, PPE, proteinuria, stomatitis and weight decreased: p17 TKI prose;
  - cholesterol, triglycerides, INR and haemoglobin increased: lab paragraphs only, no headline.
- **Lymphocytes decreased: right, unchanged.** No headline. The entries are monotherapy 9.9%, chemotherapy/RT/CRT
  31.7% and TKI 12.3%, all `grade 3-4`. The other monotherapy lab rows likewise have only Grade 3–4 entries and no
  headline.
- **Sjogren's syndrome: one row** (#225), rare, with the three column entries (rare in each, p20).
- **Immune-mediated prose rates: `alone`, unchanged from R3.** These are pneumonitis 4.2%, colitis, hepatitis, adrenal
  insufficiency, hypophysitis, hyperthyroidism 5.2%, hypothyroidism 12.3% and severe skin reactions 1.7%, with their
  Grade breakdowns. One rate is still `unstated`, pneumonitis in cHL: "ranged from 5.2% to 10.8% for cHL patients in
  KEYNOTE-087 (n=210) and KEYNOTE-204 (n=148)". Each is held twice, once `alone` and once `unstated`.
- **Hypothyroidism 24.7%: fixed.** It is now `combination [cisplatin]` with attribution `combination`. The text is
  "as neoadjuvant treatment and in combination with radiation therapy with or without concomitant cisplatin". Radiation
  therapy is missing from the partners, and `sequence` would be closer, but the attribution is now right.

### Wrong rows

**Wrong (1):** #215 **rash pustular** is still `REJECTED (no)`. It is in the label, as a severe skin reactions member
(p185: "Grade ≥ 3 of the following: … rash pruritic, rash pustular, skin necrosis …").

**Wrong attribution: 0. Wrong headline: 0** (S3 accepted; see pattern 2).

**Missed (~1):** "myocarditis-myositis-myasthenia gravis overlap syndrome" (footnote ¶, p20/p184), as in Parts A, B
and R3.

### Regimen and scope (~5 rows, no headline cost)

- **"All/majority … Grade 1 or 2" is still scoped `other`.** This affects hypothyroidism cHL 17%, adjuvant 18.5% and
  HNSCC with platinum and 5-FU 15.2%, and hyperthyroidism adjuvant 11%. The scope should be `all`.
- **#128 immune-mediated adverse reactions:** "9% for Grades 3-5" and "6% for Grades 3-5" are scoped `other`.
- **Injection site reaction 2.4%:** `combination [platinum doublet chemotherapy]` (right), scoped `other` from "which
  were all Grade 1".
- **Pneumonitis in cHL 5.2% / 10.8%:** still `unstated` (twins `alone`). They should be `alone`; see the scope packet.

### Entry problems (3 rows, plus ~40 rows of unmerged duplicates): unchanged from R3

- **ALT increased** still has `pembrolizumab monotherapy: 9.9% (alone; grade 3-4)` beside the right 3.1%. 9.9% is
  lymphocytes decreased's rate.
- **Severe skin reactions:**
  - `uncommon <0.1% (scope other)` should be rare;
  - Grade 2 ("11 (0.1%)") is still missing.
- **Hypothyroidism** has an unscoped `uncommon 0.1% (alone)` entry from "Grade 2 or 3 cases in 687 (9.0%) and 8 (0.1%)
  patients". 0.1% is Grade 3 only, and is held right as `grade 3` beside it.
- **Unmerged duplicates**, as in R3: the SmPC 1 and SmPC 2 wording; "(n=153)" and "(n=1 456)"; "advanced RCC or
  advanced EC" and "patients with advanced RCC or advanced EC"; the paediatric triplets.

### Against R3

- **Fixed:**
  - the rash maculo-papular headline from enfortumab vedotin;
  - the hypothyroidism 24.7% attribution.
- **New:** 115 member headlines (S3), all matching the parent's Monotherapy cell. Two members miss the carry
  (meningitis).
- **Unchanged:**
  - the rash pustular rejection;
  - ALT 9.9%;
  - severe skin <0.1% and the missing Grade 2;
  - hypothyroidism 0.1%;
  - "Grade 1 or 2" as `other`;
  - pneumonitis cHL `unstated`;
  - the overlap syndrome miss.

---

## Thalidomide BMS (EMEA/H/C/000823): 99 rows (85 product, 14 combination)

**87 correct, 2 duplicate, 10 wrong headlines, 0 missed.**

### Specific points

- **studiedWith "with melphalan and prednisone": right.** `hasDrugAloneData = False`. This matches Table 3's caption
  ("… pivotal clinical study with thalidomide in combination with melphalan and prednisone and from post marketing
  use") and 4.1. Each Table 3 row has one entry, `with melphalan and prednisone: <band> (combination [melphalan,
  prednisone]; product)`, with no headline regimen, which is right for the main regimen.
- **MPT bands: all right against p12–13**, as in R3:
  - very common: the five cytopenias, peripheral neuropathy, tremor, dizziness, paraesthesia, dysaesthesia,
    somnolence, constipation and peripheral oedema;
  - common: pneumonia, AML, febrile neutropenia†, pancytopenia†, confusional state, depression, convulsions†,
    abnormal coordination, hearing impaired and deafness, cardiac failure, bradycardia, DVT, PE, ILD,
    bronchopneumopathy, dyspnoea, vomiting, dry mouth, toxic skin eruption, rash, dry skin, renal failure†, pyrexia,
    asthenia and malaise;
  - uncommon: MDS, MI†, AF†, AV block† and intestinal obstruction†;
  - not known: the † post-marketing rows and their members.
- **Dexamethasone events: right, unchanged.** The 14 events are `combination`, "with dexamethasone", with the bands
  of "led to the very common adverse reaction of fatigue; common … ; and uncommon …":
  - fatigue;
  - TIE, vertigo, hypotension, mood altered, anxiety, blurred vision, nausea and dyspepsia;
  - CVA, diverticular perforation, peritonitis, orthostatic hypotension and bronchitis.

  The fifteenth, **syncope (#74)**, is `product`, "common, with dexamethasone". As in Part A and R3, I count it
  correct: "The most clinically important adverse reactions associated with … melphalan and prednisone or
  dexamethasone include … syncope" names it without a band.
- **Grade 3–4 percentages: right as scoped entries, never headlines.** Table 4's MPT column is held `grade 3-4`:
  neutropenia 42.7%, leukopenia 25.8%, anaemia 13.7%, lymphopenia 12.1% and thrombocytopenia 11.3%. None sets a
  headline.
- **Peripheral neuropathy: fixed.** R3's stray `thalidomide: very common (alone)` entry is gone. The row has the
  single MPT entry.
- **"Myelodysplastic syndromes" duplicate: fixed** (S5 folds the plural). #48 holds both.

### Wrong headlines (10): a post-marketing scope carried down all of p14

On p14, ten rows that the label gives no band now have **"not known"**. In R3 they had no headline. Each has no entry
at all (`frequencyByPopulation` is empty), so the band comes from nothing the label states:
- #42 intra-uterine death, from "The risk of intra-uterine death or severe birth defects, primarily phocomelia, is
  extremely high";
- #56 phocomelia (manifestation);
- #81 venous thromboembolism and #9 arterial thromboembolism, from "An increased risk of venous thromboembolism (such
  as deep vein thrombosis and pulmonary embolism) and arterial thromboembolism (…) has been reported". DVT and PE
  themselves are common in Table 3;
- #16 cerebrovascular event (manifestation of arterial thromboembolism);
- #83 visual disturbance, #33 headache, #64 seizures and #4 altered mental status, from "Signs and symptoms included
  visual disturbance, headache, seizures and altered mental status" under PRES;
- #68 severe cutaneous reactions, from "Cases of allergic reactions including angioedema, anaphylactic reaction and
  severe cutaneous reactions including Stevens-Johnson syndrome, TEN and DRESS have been reported".

**Cause.** Every p14 prose context has `source = postmarketing`, `sourceFrom = heading`. The heading scope is the
sentence above "Teratogenicity": "Additional adverse reactions from post-marketing experience with thalidomide and not
seen in the pivotal study include febrile neutropenia and pancytopenia". It was carried as a following-text scope over
the rest of 4.8: Teratogenicity, thromboembolic events, peripheral neuropathy, PRES, AML/MDS, and allergic reactions.
`summary_frame` then sets "not known when every one is post-marketing without a percentage". The sentence names its
two events, and the italic subheadings after it restart the text. #67 severe birth defects escapes only because its
context is scoped `severe`.

### Wrong rows

**Duplicate (2):**
- #22 "Deep vein thrombosis and pulmonary embolism" (agr 0.33, p12, no headline) next to #21 DVT and #59 PE.
- #70 "Severe skin reactions" (grouping, p12) repeats #68 "Severe cutaneous reactions" (grouping, p14).

**Wrong attribution: 0. Missed: 0.**

### Regimen and scope (5 rows, no headline cost)

- **The MP comparator arm is still typed as this medicine's regimen (5 rows).** Table 4's MP column is
  `combination [melphalan, prednisone]; product`: neutropenia 29.5%, leukopenia 16.6%, anaemia 14.5%, lymphopenia
  7.3% and thrombocytopenia 9.8%. MP is the arm without thalidomide ("melphalan, prednisone (MP) and melphalan,
  prednisone, thalidomide (MPT) combinations"), so these should be `comparator` entries.
- **p14 prose "thalidomide" now takes the main regimen.** S4 types "thalidomide" as MPT with `treatmentFrom = row`.
  The regimen value is what R3 asked for: the main regimen, not `alone`. The provenance should be `main_regimen`, since
  the row text names no partner.

### Source (not a gate item)

- p14: about 25 prose contexts carry `postmarketing` from the febrile-neutropenia sentence (above).
- p12: the † rows of Table 3 (severe infections, sepsis, septic shock, viral infections, TLS) keep `clinical_trial`
  from the caption, although their row mark resolves to "† identified from post marketing data". The p13 † rows rightly
  take `postmarketing` from the row.

### Against R3

- **Fixed:**
  - the MDS duplicate;
  - the peripheral neuropathy `alone` entry.
- **New:** 10 invented "not known" headlines. All are `product` rows in the default view.
- **Unchanged:**
  - the MP comparator;
  - DVT+PE and severe skin/cutaneous duplicates;
  - syncope.

---

## Kyinsu (EMEA/H/C/006279): 38 rows (32 product, 6 component)

**36 correct, 2 duplicate, 0 missed.**

### Specific points

- **Semaglutide-alone rows: six `component`, no headline. Right, unchanged.**
  - Footnote 7, "Adverse reactions observed in phase 3a studies with monotherapy with subcutaneous semaglutide":
    anaphylactic reaction⁷, delayed gastric emptying⁷˒¹¹, increased lipase⁷ and increased amylase⁷.
  - Footnote 8, "From post-marketing adverse reaction reports of monotherapy with subcutaneous semaglutide":
    intestinal obstruction⁸ and angioedema⁸.

  The plan's "five" is six on the image.
- **The product's own name is now the product (fixed, R3's pattern 1).** "insulin icodec/semaglutide" is typed
  `alone`, attribution `product`, everywhere:
  - the Table 2 lead-in;
  - the 4.8 opening;
  - the p12 GI and p13 retinopathy prose.

  The `combination; combination` entries for the phase 3a/3b nausea, diarrhoea and vomiting rates are gone. They are
  now `alone; product`.
- **Icodec/semaglutide rows: `product`, right bands (p10–11):**
  - very common: hypoglycaemia, nausea, diarrhoea, vomiting⁹ and constipation⁹;
  - common: hypersensitivity¹, decreased appetite, headache, dizziness, diabetic retinopathy complications², heart rate
    increased³, abdominal pain⁴, abdominal distension, dyspepsia, gastritis, GERD, eructation, flatulence, fatigue and
    injection site reaction⁵˒¹⁰;
  - uncommon: dysgeusia, acute pancreatitis, cholelithiasis and peripheral oedema⁶;
  - rare: lipodystrophy and cutaneous amyloidosis;
  - very rare: NAION.
- **#9 diabetic retinopathy complications: headline regimen fixed.** R3 had `pooled` from footnote 2 ("Grouped term
  …"). It is now null, because S4's "a footnote wins only when it states a regimen" applies.
- **Lipohypertrophy and lipoatrophy (#27, #25)** are now rare, from their parent lipodystrophy under S3. The p13
  text "Lipodystrophy (including lipohypertrophy, lipoatrophy)" makes them members, so S3 applies.
- **Class statements.** The label has one: "Increased heart rate has been observed with GLP-1 receptor agonists"
  (p13). #21 heart rate increased is `product`, common, from Table 2, which is right. But the class sentence is
  merged into the next sentence's context ("… In the semaglutide naïve population … 1.59 bpm") and typed
  `alone; product`. It gives no `class` entry. The label makes no insulin class statement.

### Wrong rows

**Duplicate (2), unchanged:**
- #30 "Nonarteritic anterior ischaemic optic neuropathy" (agr 0.67) repeats #29 NAION.
- #8 "Diabetic retinopathy" (derived common, agr 0.33, p13) repeats #9. It comes from "events of diabetic
  retinopathy at week 52 were observed in 5.2%". That 5.2% should be an entry of #9.

**Wrong attribution: 0. Wrong headline: 0.**

### Regimen and scope (1 row)

- **#9: 10.8% scoped `other`** from "Most of the events were mild or moderate in severity", next to two unscoped
  copies. All grades is meant; the scope should be `all`.

### Entry problems (5 rows)

- **Footnote 9 leaks to nausea and diarrhoea (2 rows; already in R3, which did not flag it).** On the p11 image the ⁹
  mark follows only "Vomiting⁹" and "Constipation⁹". The snapshot gives `rowMarks ['9']` to every term of the cell
  ("Nausea Diarrhoea Vomiting9 Constipation9"). So nausea and diarrhoea get
  `patients previously treated with basal insulins or GLP-1 receptor agonists: common`. The label says the opposite
  for nausea: "nausea was 11.7% with insulin icodec/semaglutide" in GLP-1 RA-treated patients, and "23.8%" and
  "21.8%" in basal-insulin-treated patients, all very common.
- **Hypoglycaemia** still has a single entry. All of "severe or clinically significant hypoglycaemic episodes was 7.1% …
  10.0% … 3.5% … 9.5%" are missing.
- **Diabetic retinopathy complications:**
  - 9.3% (phase 3a) is missing;
  - 10.8% is held three times;
  - the 3% semaglutide rate is held twice (`component`, right).
- **Nausea, diarrhoea, vomiting:** the subcutaneous semaglutide comparator arms (11.5%, 12.4%, 6.5%) give no
  `component` entry. Nausea 30.3% and 20.1% are each held twice (with and without "phase 3b/3a clinical study").
- **Heart rate increased:** no `class` entry (above).

Delayed gastric emptying stays `component` with footnote 11's split ("uncommon in patients previously treated with OADs
and unknown in …"). The two footnotes conflict, and `component` is defensible, as in R3.

### Against R3

- **Fixed:**
  - the product-name typing (10 `unstated` scope contexts and the `combination` entries);
  - the `pooled` headline regimen on #9.
- **New:** lipohypertrophy and lipoatrophy rare (S3).
- **Unchanged:**
  - the two duplicates;
  - hypoglycaemia;
  - retinopathy 9.3%;
  - the footnote 9 leak;
  - no class entry.

---

## Onbrez Breezhaler (EMEA/H/C/001114): 28 rows (28 product)

**25 correct, 3 wrong or duplicate, ~1 missed.** The rows are R3's. Only the entries' treatment text changed:
"monotherapy" became "Onbrez Breezhaler".

### Specific points

- **Table 1 bands: all right (p7).**
  - nasopharyngitis and URTI: very common;
  - hypersensitivity¹, paraesthesia, atrial fibrillation, tachycardia, paradoxical bronchospasm and myalgia: uncommon;
  - the rest: common.

  "Diabetes mellitus and hyperglycaemia" and "Pruritus/rash" are split into parts, each common.
- **Dose rule: the three nulls are right, or right for this rule.**
  - #27 **tremor**: its only rate is "At 600 microgram once daily, the safety profile … An additional adverse reaction
    was tremor (common)". 4.2 gives 150 µg as the dose and 300 µg as the maximum, so no headline is right.
  - No other row takes a band from 600 µg. Table 1 gives no per-dose (150 / 300) split, and the prose percentages are
    "at the recommended doses", so every other headline is the label's dose.
  - #10 hypokalaemia and #25 sporadic cough have no headline for other reasons (below).
- **Prose percentages held** "at the recommended doses", `alone`: nasopharyngitis 14.3%, URTI 14.2%, cough 8.2%,
  headache 3.7% and muscle spasm 3.5%.

### Wrong rows

**Wrong or duplicate (3), unchanged:**
- #10 **hypokalaemia** is not an adverse reaction here: "reports of hypokalaemia were similar to placebo".
- #5 "Diabetes mellitus and hyperglycaemia" (agr 0.33) is the whole term, next to its parts #4 and #8.
- #25 **sporadic cough** (judge "unclear") is the post-inhalation cough: "on average 17 to 20% of patients
  experienced a sporadic cough that occurred usually within 15 seconds following inhalation". It belongs on #3 cough
  as an entry. As its own row, its null headline would also be wrong (17–20% is very common).

**Missed (~1):** the manifestation "throat irritation" of "Oropharyngeal pain including throat irritation".

**Wrong attribution: 0. Wrong headline: 0. Regimen or scope: 0.**

### Entry problems (2 rows)

- **Cough:** the 17–20% post-inhalation rate is held nowhere.
- **Tremor:** the same rate is still held twice ("600 microgram once daily" and "Onbrez Breezhaler at 600 microgram once
  daily").

---

## Afstyla (EMEA/H/C/004075): 31 rows (11 product, 20 class)

**29 correct, 2 duplicate, 0 missed.** The rows are R3's, line for line. Only the judge column moved: FVIII inhibition
is now judged "yes", and chills unjudged.

### Specific points

- **The factor VIII class paragraph is `class`, out of the default view: right.** The paragraph reads "Hypersensitivity
  or allergic reactions (which may include angioedema, … wheezing) have been observed rarely with the use of factor VIII
  products and may in some cases progress to severe anaphylaxis (including shock)". These rows are `class` with no
  headline:
  - #20 "Hypersensitivity or allergic reactions";
  - its 14 named manifestations that are not table rows;
  - anaphylaxis and shock.

  Chills, a named manifestation that is also a table row, is `product` with its table band.
- **Table rows: `product`, right bands (p7).**
  - FVIII inhibition: uncommon (PTPs);
  - hypersensitivity, dizziness, paraesthesia, rash and pyrexia: common;
  - erythema, pruritus, injection site pain, chills and feeling hot: uncommon.
- **PUP and PTP rates.** FVIII inhibition has the two entries "previously-treated patients (PTPs): uncommon" and
  "previously-untreated patients (PUPs): very common". The headline is uncommon (PTP), which fits "completed clinical
  studies in previously treated patients". **Disputed, as before:** "*Frequency is based on studies with all FVIII
  products" makes both bands class rates if read strictly. I do not count it wrong.

### Wrong rows

**Duplicate (2):** "burning and stinging at the injection site" is held three times: #14 (whole), #15 "Burning …" and
#26 "Stinging …". Either the parts or the whole should stay.

**Wrong attribution: 0. Wrong headline: 0** (1 disputed). **Entry problems: 0** beyond R3's note that chills holds no
class "rarely" entry. That is acceptable now that the class rate sits on #20.

---

## Totals

| Label | Rows | Correct | Wrong or duplicate | Missed | Wrong attribution | Wrong headline | Wrong regimen or scope | Entry problems |
|---|---|---|---|---|---|---|---|---|
| Keytruda | 268 | 267 | 1 (judge-rejected real manifestation) | ~1 | 0 | 0 (S3 accepted) | ~5 rows | 3 rows (+ ~40 rows of unmerged duplicates) |
| Thalidomide BMS | 99 | 87 | 2 | 0 | 0 | 10 (invented "not known") | 5 rows (MP comparator) | 0 (the 10 have no entry at all) |
| Kyinsu | 38 | 36 | 2 | 0 (1 class entry) | 0 | 0 | 1 row | 5 rows |
| Onbrez | 28 | 25 | 3 | ~1 | 0 | 0 | 0 | 2 rows |
| Afstyla | 31 | 29 | 2 | 0 | 0 | 0 (1 disputed) | 0 | 0 |
| **Total** | **464** | **444** | **10** | **~2** | **0** | **10** | **~11** | **~10** |

Against R3 (465 rows: 453 correct, 11 wrong or duplicate, 1 wrong headline, ~16 regimen, ~11 entry):
- one duplicate fewer (MDS);
- one wrong headline fixed (Keytruda rash maculo-papular), but ten new ones (Thalidomide p14);
- regimen and scope problems down from ~16 to ~11 (Kyinsu product name, Thalidomide PN, Keytruda 24.7%).

Against Part A (472 rows: ~456 correct, 6 wrong attributions, 4 wrong headlines), attribution is still right on every
row. The headline is now worse on one label.

## Shares

| Rows | Attribution right | Headline right |
|---|---|---|
| All 464 rows | 464 (100%) | 454 (97.8%) |
| 410 `product` rows | 410 (100%) | 400 (97.6%) |

- All ten wrong headlines are Thalidomide p14 "not known" on `product` rows (pattern 1). R3 had 464/465 and 410/411.
- If S3's parent band is not accepted, add 117 wrong headlines on `product` rows: 115 Keytruda members and Kyinsu's
  two lipodystrophy members. That gives 337/464 (72.6%) and 283/410 (69.0%). Thalidomide's six table members (sepsis,
  septic shock, the allergic reactions members, amenorrhea and so on) had their cell's band already in R3 and are not
  affected.
- If the Afstyla FVIII footnote is read as a class rate, add one wrong headline.

## Patterns, ranked by cost

1. **A post-marketing source scope runs past the sentence that states it, and its bandless contexts become "not
   known" (Thalidomide).** It costs 10 wrong headlines in the default view and ~25 contexts with the wrong `source`.
   The scope is p14's "Additional adverse reactions from post-marketing experience … include febrile neutropenia and
   pancytopenia". It names its events, yet it is carried over the italic subsections that follow (Teratogenicity, VTE,
   PRES, allergic reactions).
   *Fix:*
   - a source statement that lists its events ("include A and B") applies to those events only (`applies_to` the
     named list), never as following text;
   - a following-text scope stops at the next subheading of any level;
   - the "not known when every context is post-marketing without a percentage" rule should count only post-marketing
     stated by the row, its footnote or its table (a † mark, "post-marketing" in a caption or column), never a carried
     heading.
2. **S3's parent band on grouped-term members (design question).** 117 `product` rows (Keytruda 115, Kyinsu 2) now
   show their group's band in the default view. Every one matches the parent's drug-alone cell, but the band is the
   group's frequency, not the member's. Examples: "myxoedema: very common", "back pain: very common", "genital rash:
   very common", "renal failure: uncommon" (as a nephritis member). The carry is also inconsistent where the parent
   is spelled differently: Keytruda "meningitis (aseptic)" vs the list's "meningitis aseptic".
   *Fix:*
   - keep the carry but record it as such (`frequencyCategorySource = parent`, or a `headlineFrom` naming the
     group), so the view can say "very common (as hypothyroidism)";
   - match the parent with the same key normalisation as rows (S5's bracket rule).
3. **Term-variant duplicates** (9 rows across four labels; R3 had 11):
   - Thalidomide: DVT+PE, severe skin vs severe cutaneous reactions;
   - Kyinsu: NAION twice, diabetic retinopathy vs complications;
   - Onbrez: diabetes+hyperglycaemia whole, sporadic cough;
   - Afstyla: burning/stinging split next to the whole;
   - Keytruda: none new.

   *Fix:* after splitting an "A and B" term, drop the whole. Fold "severe skin/cutaneous reactions". Fold a
   "sporadic/post-inhalation X" into X as an entry.
4. **Severity and rate entries lost or misread in prose** (~7 rows, unchanged):
   - Kyinsu hypoglycaemia's severe rates and retinopathy 9.3%;
   - Keytruda ALT 9.9% (lymphocytes' rate), severe skin <0.1% typed uncommon with Grade 2 missing, and hypothyroidism
     unscoped 0.1%;
   - Onbrez 17–20%.

   *Fix (as R3):* check the percent's adjacency to the event in the quote. Read "Grade 2, 3, 4 or 5 cases in … (a%),
   (b%) …" as one entry per grade. Map "<0.1%" to rare.
5. **A footnote mark binds to every term of a multi-term cell** (Kyinsu ⁹ on nausea and diarrhoea, 2 rows). The
   resulting entries contradict the label's prose rates.
   *Fix:* in a cell listing several terms, a mark belongs to the term it follows. Set `rowMarks` per term, not per
   cell.
6. **A comparator column typed as this medicine's regimen** (Thalidomide Table 4 MP; 5 rows, 2 scope contexts, no
   headline cost). *Fix:* in a table whose columns are study arms, a column whose header lacks the product's substance
   (MP vs MPT) is `comparator`.
7. **S4's trial stop cuts a section scope that covers the trial** (Keytruda; 3 scope misses). Hypothyroidism cHL 17%,
   and pneumonitis cHL KEYNOTE-087 5.2% and KEYNOTE-204 10.8%, are left `unstated`. The immune-mediated section
   ("based on patients who received pembrolizumab across four doses … in clinical studies") includes the cHL studies.
   *Fix:* stop a pool's scope at a named trial only when that trial is outside the pool (another drug, a combination,
   a different section). A monotherapy trial of the same drug inside the section keeps the scope.
8. **"All/majority … Grade 1 or 2" and "Grades 3-5" scoped `other`** (Keytruda ~5 rows, Kyinsu 1, "most … mild or
   moderate"). *Fix:* "all or most of which were Grade 1 or 2" and "mild or moderate" mean scope `all`. "Grades 3-5"
   maps to a severe-grade scope.
9. **Judge and non-ADR errors** (2 rows, unchanged): the judge rejects Keytruda rash pustular, and Onbrez hypokalaemia
   ("similar to placebo") is a row. *Fix (as R3):* give the judge the grouped-term footnote list, and treat "similar to
   placebo" as no adverse reaction.
10. **Provenance only** (no regimen cost): Thalidomide p14 "thalidomide" takes the main regimen with
    `treatmentFrom = row`, where it should be `main_regimen`.

## Scope packets

I checked each context against the rendered page and its quote in the snapshot `contexts`. As in R3:
- a lead-in sentence counts as `heading`;
- a member context copied from its parent's cell (S3) is right when the parent cell's column or lead-in is;
- a context is "right" only when both the regimen and `treatmentFrom` are right.

### Keytruda: 40 scope, 9 unstated. Stated 43, right 40.

- **Column contexts (27): all right** against p17–20 and p181–184:
  - Monotherapy: leukopenia uncommon, dry eye, decreased appetite, pericarditis and oedema;
  - chemotherapy column: thrombocytopenia and anaemia very common, haemolytic anaemia uncommon, immune
    thrombocytopenia rare, hyponatraemia, atrial fibrillation and cardiac arrhythmia common, uveitis uncommon,
    epilepsy rare (p18 and p182), Sjogren's rare;
  - TKI column: pancreatitis common, hypoparathyroidism rare, cough and nausea very common, GI ulceration uncommon,
    VKH rare, arthritis common, psoriasis and hair colour changes uncommon.

  Five are member copies: renal failure, abdominal discomfort and face oedema (Monotherapy), silent thyroiditis (TKI)
  and tendonitis (chemotherapy). Each group sits in that column.
- **Heading contexts (13): all right.**
  - fatigue p180, from "The safety of pembrolizumab in combination with chemotherapy, RT or CRT has been evaluated … the
    most frequent adverse reactions were anaemia (51%), nausea (50%), fatigue (36%)";
  - constipation p17 and nausea p181, from the TKI paragraph;
  - rash maculo-papular p185, from enfortumab vedotin;
  - the lab paragraphs: sodium decreased and potassium increased (monotherapy, p24); amylase and sodium increased
    (TKI, p25); calcium decreased and haemoglobin increased (chemotherapy, p24/p188).
- **Unstated (9).**
  - **6 are right.** These are the p185 grouped-term definition lines (nephritis, arthritis, tenosynovitis,
    musculoskeletal pain, myositis, oedema). Each defines a group and states no regimen.
  - **3 are misses (heading).**
    - Hypothyroidism p187, "In patients with cHL (n=389) the incidence of hypothyroidism was 17%". Its twin contexts are
      `alone`.
    - Pneumonitis p186, KEYNOTE-087 5.2% and KEYNOTE-204 10.8%.

    All three sit in the immune-mediated section, whose opening, "based on patients who received pembrolizumab
    across four doses", scopes them to pembrolizumab alone (pattern 7).

  R3's GVHD misses are not in this draw.

### Thalidomide BMS: 40 scope, 0 unstated. Stated 40, right 38.

- **Caption contexts (25): right.** Table 3's caption gives `combination [melphalan, prednisone]`. The † rows on p13
  take `postmarketing` from the row mark. The p12 † rows (sepsis, septic shock, severe infections, TLS) keep
  `clinical_trial` from the caption, which is a source error, not a regimen error.
- **Heading contexts (8): right.** They come from "The most commonly observed adverse reactions associated with the use
  of thalidomide in combination with melphalan and prednisone are …": dysaesthesia, leukopenia, peripheral
  neuropathy, tremor, dizziness, lymphopenia and peripheral oedema.
- **Table 4 MPT column contexts (5): right.** These are leukopenia, lymphopenia (twice) and anaemia, all `grade 3-4`.
- **Wrong (2, column):** leukopenia and neutropenia "MP (n = 193)" are typed `combination`. They are the comparator arm
  and should be `comparator`.

### Kyinsu: 40 scope, 0 unstated. Stated 40, right 40.

- **Table 2 contexts (26), `alone` from the lead-in** ("Adverse reactions associated with insulin icodec/semaglutide
  obtained from clinical studies are tabulated below"): right. Every context's `treatmentFrom` is `heading`.
  R3's footnote-9 and footnote-2 wins are gone, so S4's "a footnote wins only when it states a regimen" works here.
- **Footnote 7 contexts (3), `alone`, `component`:** anaphylactic reaction, increased amylase and increased lipase.
  Right. Anaphylactic reaction's `scopedTreatment` is the whole footnote sentence, which is cosmetic.
- **Prose contexts (11)**, `alone`:
  - 4.8 opening (section): GI adverse reactions and diarrhoea p10;
  - p12 GI paragraphs (heading): nausea, diarrhoea, vomiting and constipation;
  - p13 retinopathy: "insulin icodec/semaglutide" ×2 and "subcutaneous semaglutide", which is right as `component`;
  - heart rate increased p13 (section).

  All right. Most p12/p13 quotes name "insulin icodec/semaglutide" in their own sentence, so `row` would be the
  nearer level. I count `heading` right, as R3 did for Keytruda's following-text scopes.
- **Lipoatrophy p13:** a member copy of lipodystrophy's Table 2 cell (`heading`, the lead-in). Right.
- **Unstated: none.** R3's 10 misses are fixed.

### Onbrez: 40 scope, 0 unstated. Stated 40, right 40.

- **Table 1 contexts (29), `alone`, heading.** The heading is "The Onbrez Breezhaler Phase III clinical development
  programme …", which introduces Table 1. Right. Hypersensitivity no longer takes footnote 1 as its treatment, which
  fixes R3's one wrong context.
- **Tremor:** `alone` from "At 600 microgram once daily", with the dose. Right.
- **p6 summary percentages (9), `alone` from the 4.1 indication.** 4.1 reads "indicated for maintenance bronchodilator
  treatment" and names no partner. Right.
- **Hypokalaemia p6:** `alone`, heading. The scope is right; the row itself is wrong (above).

### Afstyla: 40 scope, 0 unstated. Stated 40, right 40.

- Every context is `alone` from the 4.1 indication ("Treatment and prophylaxis of bleeding in patients with haemophilia
  A"), with no partner named.
- The 11 table contexts have source `clinical_trial` from the following text ("observed in completed clinical studies
  in previously treated patients").
- The class paragraph's contexts are `unspecified`, which is right ("observed rarely with the use of factor VIII
  products"). Their rows are `class`, so the `alone` regimen costs nothing.

### Scope counts

| Label | Stated | Right | Wrong, by level |
|---|---|---|---|
| Keytruda | 43 | 40 | heading 3 (unstated misses in the immune-mediated section: hypothyroidism cHL, pneumonitis KEYNOTE-087/204) |
| Thalidomide BMS | 40 | 38 | column 2 (MP comparator typed combination) |
| Kyinsu | 40 | 40 | none |
| Onbrez | 40 | 40 | none |
| Afstyla | 40 | 40 | none |
| **Total** | **203** | **198 (97.5%)** | heading 3, column 2 |

R3 was 162/188 (86.2%), and Kyinsu alone sank it. Kyinsu is now 40/40, and Onbrez's footnote win is fixed. Outside
the gate, the scope carry has one cost in this batch: the Thalidomide p14 post-marketing `source` carry, which sets 10
wrong headlines (pattern 1). None of its contexts fell in the seed-0 draw. In the draw, the four p12 † rows keep
`clinical_trial`.

SCOPE: 198/203

STATUS: DONE
