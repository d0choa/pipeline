# Reading batch B: Part C R4 rescore checked against the PDFs

Labels: Ibrance, Kaftrio, Ultibro, Kalydeco, Rybelsus (reader B). Snapshot `3c6af1d4089c-p45779531` (logic 14, rule
round R4), PDFs from the 2026-12-18 intake.

**Method.**
- I read each packet (rows, entries, main-regimen read, 4.8 text) against the PDF.
- I rendered the 4.8 pages to PNG with pypdfium2 from the pts venv (scale 1.6) and read the images:
  - Ibrance p9–12;
  - Kaftrio p11–14;
  - Ultibro p8;
  - Kalydeco p13–17;
  - Rybelsus p8–10.
  - The film-coated SmPC was enough for Kalydeco; for its granules SmPC (p43–47) I used the packet text.
  - The images are in `png-b/`.
- I read the local snapshot read-only in three cases:
  - Kaftrio's Liver injury and Behavioural changes contexts (`footnoteSays`, `treatmentFrom`);
  - the Rybelsus heart-rate contexts;
  - the scope contexts' `headingText` and `evidenceQuote`, which the scope packet does not show.
- I also read the R4 code docstring for `parentBand` (`layers.py` `summary_frame`), because Ibrance's footnote members
  now carry a band.
- I kept plan 2d's conventions and Part B's rubric:
  - a combination-only row is `combination` with a scoped headline;
  - a row's band that comes only from another product's trial is not a headline.
  - Where my call differs from Part A's or Part B's, I say so.

**The packet counts differ from INSTRUCTIONS.md** in four places. I scored the packets:
- Ibrance has headlines on 59 of 59 rows, not 35 of 59 (the 24 footnote members now take `parentBand`).
- Kalydeco has 44 rows: 26 `product` and 18 `combination` (1 rejected), with 42 headlines.
- Rybelsus has 4 null headlines, not 7.
- Rybelsus "Gastro-oesophageal reflux disease" is joined in this snapshot.

---

## 1. Ibrance (palbociclib), EMEA/H/C/003853, p9–12

### Points to check

- **The main-regimen read is right.**
  - `hasDrugAloneData = False`, `studiedWith` "with letrozole or fulvestrant".
  - Label: "pooled data from 872 patients who received palbociclib in combination with endocrine therapy (N=527 in
    combination with letrozole and N=345 in combination with fulvestrant)".
- **The headlines come from the pooled table: right.**
  - All 35 Table 4 reactions take their Table 4 Frequency band (image p10–11).
  - Example: Febrile neutropenia is common, "Common … Febrile neutropenia 12 (1.4)", and not the Grade 3 1.1 %.
  - No headline comes from a Grade 3 or Grade 4 cell, and none from Table 5's comparator arms.
- **WBC, neutrophil and platelet counts decreased are very common: right.**
  - They come from Table 5 "IBRANCE plus letrozole or fulvestrant", All grades 97.4 / 95.6 / 65.2 %.
  - The rows are `derived`, from the percentage. Table 5 has no band column, so that is right.
- **The 24 rows that had no headline now take their parent's band.**
  - These are the footnote members:
    - c–f: Neutrophil count decreased, WBC decreased, Haemoglobin decreased, Haematocrit decreased, Platelet count
      decreased;
    - g (9 stomatitis PTs) and h (7 rash PTs), very common;
    - j (5 VTE PTs), common.
  - Part B judged their nulls right ("none has a band of its own").
  - R4's `parentBand` rule now gives each member the band of its parent's cell, by design ("a manifestation copied from
    its parent's cell states the parent's band").
  - Read against the label, the band belongs to the grouped term ("Stomatitis includes the following PTs: …"), not
    to each PT. "Aphthous stomatitis very common" therefore overstates what the label says, but it follows the
    design. **I count them right under the design**, and I name the question in the patterns below.
  - The three Table 5 lab rows have their own Table 5 rates, so their bands are not borrowed.

### Counts

- **59 rows:** 35 reactions and 24 manifestations. **56 correct, 3 wrong or duplicate, 0 missed.**
- **Wrong (1, new): `infestations`.**
  - It is a manifestation, very common.
  - It is the second half of the SOC name "Infections and infestations", read as a member of `Infections`
    (footnote b: "Infections includes all PTs that are part of the System Organ Class Infections and infestations").
  - It is not a reaction.
- **Duplicates (2, unchanged from Part B):** `Interstitial lung disease` and `Pneumonitis`.
  - Both are `reaction` rows with the 1.4 / 0.1 / 0 % entries.
  - They sit beside `ILD/pneumonitis`, from the single row "ILD/pneumonitis^i 12 (1.4) 1 (0.1) 0 (0.0)".
- Part B's two "(laboratory)" duplicates are gone.
- **Wrong attribution: 0.** All 59 rows are `product`, which is right for this label's own regimen.
- **Wrong headline: 0.** The `infestations` band is counted only as a wrong row.
- **Wrong regimen or scope: 0.**
  - Part B's phantom "patients receiving palbociclib: ≥20% (**alone**)" entries are fixed. All 10 are now
    `combination [fulvestrant, letrozole]`, main regimen.
  - Table 4 rates are typed `pooled` and Table 5 rates `combination [fulvestrant, letrozole]`. Both are the main
    regimen. The two types differ but are not wrong.
- **Entry problems: 0.**
  - Blood creatinine increased now has Table 4's 6.5 / 0.3 / 0.2 % and Table 5's 95.5 / 1.6 / 0.3 %. Part B's wrong
    97.4 % and the lost Grade 4 0.2 % are fixed.
  - Febrile neutropenia has all six rates: 1.4 / 1.1 / 0.2 %, "0.9% … in combination with fulvestrant", "1.7% … with
    letrozole" and "about 2% … across the overall clinical programme".
  - The Table 5 comparator columns are left out, which is right.
  - The "(≥2%) Grade ≥3" sentence gives no entries. Those are thresholds, left out by design.

## 2. Kaftrio (ivacaftor/tezacaftor/elexacaftor), EMEA/H/C/005269, p11–14

### Points to check

- **The main-regimen read is right.**
  - `hasDrugAloneData = False`, `studiedWith` "with ivacaftor".
  - Label: "IVA/TEZ/ELX in combination with IVA".
- **The 23 `product` / 22 `component` split is right on 19 of the 22 component rows.**
  - The lead-in: "Table 4 reflects adverse reactions observed with IVA/TEZ/ELX in combination with IVA, TEZ/IVA in
    combination with IVA, and IVA monotherapy."
  - The star footnote: "*Adverse reactions observed during clinical studies with IVA/TEZ/ELX in combination with IVA."
  - All 21 starred rows are `product` with the Table 4 band (image p12). I checked each:
    - URTI vc, Rhinitis c, Influenza c, Hypoglycaemia c;
    - Headache vc, Dizziness vc;
    - Nasal congestion vc, Rhinorrhoea c, Abnormal breathing c, Wheezing unc;
    - Diarrhoea vc, Abdominal pain vc, Abdominal pain upper c, Flatulence c;
    - ALT vc, AST vc;
    - Rash vc, Acne c, Pruritus c;
    - CPK vc, Blood pressure increased unc.
  - Transaminase elevations is unmarked in the table, but p13 states it for Kaftrio: "The incidence of adverse
    reactions of transaminase elevations was 10.9% in IVA/TEZ/ELX-treated patients". `product` very common is right.
  - **The unmarked rows as `component`: the wording supports this.**
    - The label says only that an unmarked row was seen with one of the other two regimens, which are made of
      Kaftrio's own active substances (ivacaftor alone, or tezacaftor/ivacaftor).
    - Nothing in the label makes them Kaftrio's own.
    - Part A reached the same reading.
    - Strictly, TEZ/IVA is two components and not one. `component` is the nearest of the five values.
    - The 16 rows that stand only on the listing are right: Nasopharyngitis, Hypersensitivity, Depression, the six ear
      rows, Oropharyngeal pain, Sinus congestion, Pharyngeal erythema, Nausea, the four breast rows and Bacteria in
      sputum.
    - (Kalydeco does not list Hypersensitivity, but the rule is not to infer from another label.)
  - **Wrong (3):**
    - **Liver injury† and Total bilirubin increase†.**
      - The † footnote on the same page reads: "Liver injury (ALT and AST and total bilirubin increase) reported from
        post-marketing data with IVA/TEZ/ELX in combination with IVA."
      - Both rows should be `product`, not known.
      - Both contexts carry `rowMarks ["†"]`, the footnote resolved and `footnoteSays = postmarketing`. But
        `treatmentFrom` stays `caption` with the three-regimen listing, so the footnote's regimen is never read.
    - **Behavioural changes.**
      - The Table 4 row is unmarked, not known.
      - But p14 states it under "Paediatric population: The safety data of IVA/TEZ/ELX in combination with IVA in
        studies …": "Behavioural changes. Most cases of behavioural changes have been reported in younger children aged
        2-5 years."
      - The p14 contexts are `product`, main regimen, `treatmentFrom row`. They state no rate, so the p12 `component`
        "not known" decides the row.
      - It should be `product`, not known. Part A also had it as `product`.
- **Statements about ivacaftor alone.** 4.8 never names ivacaftor alone for a specific reaction. The only statement is
  the lead-in's "IVA monotherapy", so `component` is the most the wording supports.
- **The paediatric subgroup rates:**
  - Rash is right:
    - "patients between 6 and 11 years of age had an incidence rate of 24.2% (study 445-106)";
    - "15 (20.0%) … 4 (9.8%) females and 11 (32.4%) males" in 2 to <6 years;
    - all are entries, scoped to their ages. 24.2 % appears twice, under two wordings.
  - **Transaminase elevations is missing all six paediatric rates.**
    - "During study 445-106 … >8, >5, and >3 × ULN were 0.0%, 1.5%, and 10.6%";
    - "During study 445-111 … were 1.3%, 2.7%, and 8.0%".
    - Neither set is an entry. Only the 445-102 adult thresholds 1.5 / 2.5 / 7.9 % are.

### Counts

- **45 rows:** all reactions. **41 correct, 1 wrong, 0 missed.**
- **Wrong (1): `Lenticular opacity`** (`product`, no headline).
  - The label: "One patient had an adverse event of lenticular opacity."
  - It is not a stated reaction (Part B judged the same row on Kalydeco the same way).
- **Wrong attribution (3):** Liver injury, Total bilirubin increase and Behavioural changes. All three are
  `component` and should be `product`.
- **Wrong headline (3):** the same three rows. Each is null and should be not known.
- **Wrong regimen or scope (3 rows): "IVA/TEZ/ELX" typed `alone`.**
  - The label has no drug-alone data. "IVA/TEZ/ELX-treated patients" in study 445-102 is the product's own regimen,
    taken with ivacaftor.
  - Each rate appears twice, once `alone` and once `combination`:
    - Rash: 16.3, 13.6, 20.5, 5.8 and 10.9 %, the last three times ("patients above 12 years of age /
      IVA/TEZ/ELX-treated patients (study 445-102): 10.9% (alone)");
    - Transaminase elevations: 10.9, 1.5, 2.5 and 7.9 %;
    - CPK: "IVA/TEZ/ELX: very common 10.4% (**alone**; scope other)".
- **Entry problems (2 rows):**
  - Rash: 18 entries for 10 facts (the twins above, and 24.2 % twice).
  - Transaminase elevations:
    - the six paediatric rates are missing;
    - the row also holds the Table 4 cell as "- / -: very common (pooled; **component**)" on a `product` row.
  - Blood pressure: "5.0% and 3.0%" (SBP >140 / DBP >90) is not an entry. These are measurement thresholds, so I do
    not count them.

## 3. Ultibro Breezhaler (indacaterol/glycopyrronium), EMEA/H/C/002679, p7–8

### Points to check

- **All 40 rows are `product`, none `component`: right.**
  - 4.8's component sentences are general: "Ultibro Breezhaler showed similar adverse reactions to the individual
    components. As it contains indacaterol and glycopyrronium, the type and severity of adverse reactions associated
    with each of these components may be expected in the combination."
  - No reaction is stated for indacaterol alone or for glycopyrronium alone.
  - Footnote 1 points the other way: "Adverse reaction observed with Ultibro Breezhaler, but not with the individual
    components" (Glaucoma, Pyrexia). Both are `product`.
  - Section 4.9's beta-2 and anticholinergic overdose effects are outside 4.8 and give no rows, which is right.
- **All 36 Table 1 bands match** (image p8, one Frequency column).
  - Paraesthesia is rare and URTI very common.
  - Dysphonia² and Angioedema² keep their trial band, uncommon ("frequencies calculated, however, on the basis of
    clinical trial data").

### Counts

- **40 rows:** all reactions. **39 correct, 1 duplicate, 0 missed.**
- **Compound terms:**
  - "Hyperglycaemia and diabetes mellitus" gives `Hyperglycaemia`, `Diabetes mellitus` and the written compound.
    - The compound is a `reaction`, not a grouping (agreement 0.33).
    - I count it as **1 duplicate**. Part A had it as a grouping and counted it correct.
  - "Bladder obstruction and urinary retention" and "Pruritus/rash" each give their two parts, with no compound row.
    - Part A had a grouping for the first.
    - Nothing is lost, but the three compounds are handled two ways (D44).
- **Wrong attribution: 0. Wrong headline: 0. Wrong regimen or scope: 0. Entry problems: 0.** The label states no
  rates. The ≥3 % sentence is a threshold.
- This is the same as Part A, except for one grouping row fewer.

## 4. Kalydeco (ivacaftor), EMEA/H/C/002494, p13–17 and p43–47

### Points to check

- **Influenza† and Hypoglycaemia† (F23): fixed.**
  - The marks are on p13 and the footnote is on p14: "† Adverse reaction and frequency reported from clinical studies
    with ivacaftor in combination with ivacaftor/tezacaftor/elexacaftor."
  - The checks find these two rows `product`. This snapshot has both `combination`, common, "with elexacaftor and
    tezacaftor", and that is what the dagger says.
  - The granules SmPC uses `*` for the same footnote on p43, and those contexts are also footnote-scoped.
- **Ivacaftor alone against the two combinations: right on every table row.**
  - The lead-in: "Table 4 reflects the adverse reactions observed with ivacaftor monotherapy … Additional adverse
    reactions observed with ivacaftor in a combination regimen with tezacaftor/ivacaftor and/or … with
    ivacaftor/tezacaftor/elexacaftor are also provided in Table 4."
  - Unmarked rows are monotherapy (`product`). The marks are:
    - `*` TEZ/IVA (Nausea);
    - `†` IVA/TEZ/ELX (13 rows);
    - `^` post-marketing IVA/TEZ/ELX (Liver injury, Total bilirubin increase).
- **The mixed Table 4: right on every row.**
  - The 26 unmarked rows are `product` with the table band, checked on the images:
    - URTI vc, Nasopharyngitis vc, Rhinitis c, Depression nk;
    - Headache vc, **Dizziness vc**;
    - the ear rows c, and Ear congestion unc;
    - Oropharyngeal pain vc, Nasal congestion vc, Sinus congestion c, Pharyngeal erythema c;
    - Abdominal pain vc, Diarrhoea vc, Transaminase elevations vc, Rash vc;
    - Breast mass c, and Breast inflammation, Gynaecomastia, Nipple disorder, Nipple pain unc;
    - Bacteria in sputum vc.
  - **"Nipple disorder" is unmarked on p14**, so `product` uncommon is right. The post-run flag on it does not hold.
  - Part B's 15 bandless rows now carry their band. Dizziness is now very common, as the table says; Part B had it
    common, from 9.2 %.
  - The 16 marked rows are `combination` with the right scoped band:
    - † "with elexacaftor and tezacaftor": Influenza c, Hypoglycaemia c, Abnormal breathing c, Rhinorrhoea c,
      Wheezing unc, Abdominal pain upper c, Flatulence c, ALT vc, **AST c** (Kaftrio's table says vc; this label says
      common), Acne c, Pruritus c, **CPK c**, Blood pressure increased unc;
    - \* Nausea c, "with tezacaftor";
    - ^ Liver injury and Total bilirubin increase, not known.
- **42 of 44 rows have a headline. Each null is right:**
  - `Lenticular opacity` (`combination`, under "Ivacaftor in a combination regimen with
    ivacaftor/tezacaftor/elexacaftor"): "One patient had an adverse event of lenticular opacity". The label gives no
    band, and it is not a stated reaction.
  - `Rash pruritic` (rejected): "rash events (e.g., rash, rash pruritic)" in study 445-102. It is an example term of
    IVA/TEZ/ELX rash events and has no band of its own. The rejection is acceptable.
  - No drug-alone band is missing.

### Counts

- **44 rows:** 43 live and 1 rejected. **42 correct (+1 rightly rejected), 1 wrong, 0 missed.**
- **Wrong (1): `Lenticular opacity`**, unchanged.
- Part B's duplicate `maximum transaminase (ALT or AST)` row is gone.
- **Wrong attribution: 0.** CPK is now `combination`, so Part B's three misattributed table rows are all fixed.
- **Wrong headline: 0.**
- **Wrong regimen or scope (2 rows):**
  - **Rash.** The 445-102 sex and contraceptive rates are entered twice: once with no scope and once with `scope
    other`. Examples: "females / ivacaftor/tezacaftor/elexacaftor: very common 16.3% (combination; **scope other**)",
    and the same for 13.6, 20.5, 5.8 and 10.9 %. The label gives them as all-severity incidences.
  - **Transaminase elevations.** "ivacaftor in a combination regimen with ivacaftor/tezacaftor/elexacaftor-treated
    patients: very common 10.9% (**alone; product**)" stands beside the correct `combination` copy. This is the
    regimen-typing failure Part B ranked first, now on one entry instead of 13.
- **Entry problems (2 rows):**
  - **Rash:** 22 entries for about 11 facts.
    - 32.4 % appears three times and 9.8 % three times.
    - Part B's 13 `unstated; product` IVA/TEZ/ELX rates are gone. Every IVA/TEZ/ELX rate is now `combination`, which
      is better.
    - "males … in combination with ivacaftor: 32.4%" (445-111) now has a twin aged "2 to less than 6 years".
  - **Transaminase elevations:**
    - All Table 5 rates (27.8 / 11.1, 8.3 / 4.2, 14.7, 15.0 / 2.5), the 770-102/103 rates (3.7 / 8.3 %), 12.8 %,
      15.0 % and serious 1.8 % are present.
    - **Missing:**
      - TEZ/IVA "0.2%, 1.0%, and 3.4%" (p15);
      - IVA/TEZ/ELX "1.5%, 2.5%, and 7.9%" (p15);
      - 445-106 "0.0%, 1.5%, and 10.6%" and 445-111 "1.3%, 2.7%, and 8.0%" (p17). Both were present in Part B, so
        this is a new loss;
      - 661-113 "1.4%, 4.3%, and 10.0%" (p16).
    - Part B's twin "maximum transaminase" row carried the 661-113 rates. It is gone, and so are those rates.

## 5. Rybelsus (oral semaglutide), EMEA/H/C/004953, p7–10

### Points to check

- **The six p9 headlines: confirmed against Table 1 (image p9).**

  | Row | Band in Table 1 | Snapshot |
  |---|---|---|
  | Flatulence | common | common |
  | Fatigue | common | common |
  | Increased lipase | common | common |
  | Increased amylase | common | common |
  | Cholelithiasis | uncommon | uncommon |
  | Weight decreased | uncommon | uncommon |

- **"Gastro-oesophageal reflux disease": one row, common, right.**
  - The cell is cut across the page break: "Gastro- / oesophageal" on p8, "reflux / disease" on p9.
  - The label gives one reaction, GORD, common.
  - In this snapshot it is joined, with agreement 0.67, and there is no separate `Gastro-oesophageal` stub. Part B's
    name defect is fixed.
- **Null headlines: 4 of 42, all right.**
  - Burning skin sensation, Pain of skin, Paraesthesia and Sensitive skin are named only in the Dysaesthesia
    paragraph: "Events related to a clinical picture of altered skin sensation such as paraesthesia, pain of skin,
    sensitive skin, dysaesthesia and burning skin sensation were reported in 2.1% and 5.2%".
  - The label gives no band of their own, and they are not table members, so `parentBand` does not apply.
- **GLP-1 class statement: still no trace.**
  - "Increased heart rate has been observed with GLP-1 receptor agonists" (p10) has no context. The snapshot has only
    the two p8 Table 1 contexts, both `product` uncommon.
  - The row is right as a Table 1 reaction, but the class statement is not recorded.
  - No other class sentence is in 4.8.
- **Hypoglycaemia: the conditions are separate entries now, and the common band is kept.**
  - The row is `combination`, very common, "with insulin or sulfonylurea".
  - Entries:
    - "when used with insulin or sulfonylurea: very common";
    - "when used with other oral antidiabetic products: **common**";
    - severe "used with insulin: 1.1%";
    - severe "used with a sulfonylurea: <0.1%".
  - All these are as the label gives them. Part B's regimen defect is fixed.
  - **Still missing:** "Few episodes (0.1% of subjects …) were observed with semaglutide in combination with oral
    antidiabetics other than sulfonylurea" (severe).
  - The two unconditional bands are each entered twice, once with and once without "patients with type 2 diabetes
    mellitus".
  - **Consequence:** `combination` follows the definition (the label states it only with partners). But Rybelsus's
    most-cited reaction is then out of the default view.

### Counts

- **42 rows:** 31 reactions and 11 manifestations. **37 correct, 2 wrong, 0 missed.**
- **Wrong (2), unchanged:**
  - `Anti-semaglutide antibodies`, uncommon from "low (0.5%)". This is immunogenicity, not a reaction.
  - `Diabetic retinopathy`, common from "adverse events related to diabetic retinopathy were reported in similar
    proportions in subjects treated with semaglutide (4.2%) and comparators (3.8%)".
- Part B's grouping row `adverse events related to diabetic retinopathy` and `Treatment with intravitreal agents` are
  gone. Retinal photocoagulation, a procedure, is also gone, and I do not count it as missed.
- **Wrong attribution: 0.**
- **Wrong headline (3):** all three take their band from footnote b. It reads: "Diabetic retinopathy complications
  are a composite of retinal photocoagulation, treatment with intravitreal agents, vitreous haemorrhage and
  diabetes-related blindness (uncommon). **Frequency is based on the cardiovascular outcomes trial with subcutaneous
  semaglutide**, but it cannot be excluded that the risk … also applies to Rybelsus."
  - **Diabetic retinopathy complications, common.** Part B counted it wrong; this is unchanged.
    - The other-product 3 % is now `other_product`, which fixes Part B's `alone` typing.
    - But the Table 1 cell gives the same subcutaneous frequency as Rybelsus's (`alone`, caption).
    - Under the rule that another product's rate never sets the headline, it should be null, with a footnote scope.
  - **Diabetes-related blindness, uncommon.** This is new: Part B had it null and judged that right. The footnote's
    "(uncommon)" is the subcutaneous trial's.
  - **Vitreous haemorrhage, common.** This is new, from `parentBand`: it copies the composite's borrowed band.
  - If the reading is that the band is the label's own Table 1 band, all three are right. I keep Part B's call for
    consistency.
- **Wrong regimen or scope (2 rows):**
  - **Dysaesthesia.** The 2.1 % and 5.2 % entries are still `scope other`. They are all-severity rates, so this is
    unchanged.
  - **Acute pancreatitis.**
    - "Acute pancreatitis confirmed by adjudication has been reported in phase 3a trials, semaglutide (< 0.1%)" is
      entered as "semaglutide **25 mg and 50 mg**: rare <0.1%".
    - The phase 3a trials are the 3/7/14 mg pool. The dose came from the PIONEER PLUS sentence, which the model put in
      `headingText` (see scope).
- **Entry problems (6 rows):**
  - **Nausea, Diarrhoea and Vomiting.** Each PIONEER PLUS rate is now in **three** wordings: "PIONEER PLUS,
    semaglutide 25 mg", "semaglutide 25 mg and 50 mg" and "semaglutide 25 mg in PIONEER PLUS". Part B had two.
  - **Acute pancreatitis:**
    - PIONEER 6 0.1 % appears twice (once with no trial named);
    - SOUL 0.4 % has no trial named;
    - the phase 3a dose is wrong (above).
  - **Hypoglycaemia:** the 0.1 % with other OADs is missing, and the unconditional bands are entered twice.
  - **Diabetic retinopathy complications:** the subcutaneous 3 % is entered twice, under two population wordings.

---

## Totals

| Label | Rows | Correct | Wrong or duplicate | Missed | Wrong attribution | Wrong headline | Wrong regimen or scope | Entry problems |
|---|---|---|---|---|---|---|---|---|
| Ibrance | 59 | 56 | 3 | 0 | 0 | 0 | 0 | 0 |
| Kaftrio | 45 | 41 | 1 | 0 | 3 | 3 | 3 | 2 |
| Ultibro | 40 | 39 | 1 | 0 | 0 | 0 | 0 | 0 |
| Kalydeco | 44 (1 rejected) | 42 (+1 rightly rejected) | 1 | 0 | 0 | 0 | 2 | 2 |
| Rybelsus | 42 | 37 | 2 | 0 | 0 | 3 | 2 | 6 |
| **Total** | **230** | **215** | **8** | **0** | **3** | **6** | **7** | **10** |

How the columns overlap:
- On Kaftrio, the three wrong-attribution rows are also the three wrong headlines.
- The wrong rows that carry a band are counted only as wrong rows: Ibrance `infestations`, Rybelsus antibodies and
  Diabetic retinopathy.

Against Part A and Part B:

| Label | Before | Part C R4 | Verdict |
|---|---|---|---|
| Ibrance | B: 57 correct, 3 dup, 10 regimen, 1 entry | 56 correct, 3 wrong/dup, 0 regimen, 0 entry | **Better.** The phantom `alone` entries, the creatinine 97.4 % and the shadowed Grade 4 0.2 % are fixed, and the "(laboratory)" duplicates are gone. **New:** an `infestations` row from the SOC name. Footnote members now carry the parent band (by design). |
| Kaftrio | A: 27 correct, 20 wrong attribution | 41 correct, 3 wrong attribution | **Much better.** The 19 unmarked rows are now `component`. Left over: the † post-marketing pair, and Behavioural changes. |
| Ultibro | A: 41 correct | 39 of 40 correct | **The same.** One compound is now a `reaction` row and not a grouping. |
| Kalydeco | B: 23 correct (+15 Part C), 5 wrong attribution, 4 wrong headline | 42 correct, 0, 0 | **Much better.** Every table row has the right attribution and band. Dizziness, the cross-page † and CPK are fixed, and the `maximum transaminase` row is gone. **Worse:** five study threshold sets for transaminase are missing, including the 445-106/111 rates Part B had. |
| Rybelsus | B: 33 correct (+6 Part C), 4 wrong, 1 wrong headline (+6), 2 regimen, 7 entry | 37 correct, 2 wrong, 3 wrong headline, 2 regimen, 6 entry | **Better.** The six p9 bands, GORD, the hypoglycaemia regimens and retinopathy 3 % as `other_product` are fixed. **New:** two footnote-b bands (blindness, vitreous haemorrhage), the PIONEER PLUS triplicates and the phase 3a pancreatitis dose. |

## Shares

| | Attribution right | Headline right |
|---|---|---|
| All rows | 227 / 230 (98.7 %) | 221 / 230 (96.1 %) |
| `product` rows | 189 / 189 (100 %) | 183 / 189 (96.8 %) |

| Label | Attribution right | Headline right |
|---|---|---|
| Ibrance | 59 / 59 | 58 / 59 |
| Kaftrio | 42 / 45 (93.3 %) | 42 / 45 (93.3 %) |
| Ultibro | 40 / 40 | 40 / 40 |
| Kalydeco | 44 / 44 (100 %) | 44 / 44 (100 %) |
| Rybelsus | 42 / 42 | 37 / 42 |
| **Kaftrio + Kalydeco** | **86 / 89 (96.6 %)** | 86 / 89 |

How these are counted:
- Headline right includes rightful nulls and duplicate rows whose band is right.
- A wrong row that carries a band counts as a wrong headline: Ibrance `infestations`, Rybelsus antibodies and Diabetic
  retinopathy.
- The `product` share leaves out the three Kaftrio rows that should be `product` but are not; they are in the
  per-label share.
- **Kaftrio and Kalydeco attribution gate (at least 90 %): passed, 96.6 %.**

## Patterns ranked by cost

1. **A post-marketing footnote that names a regimen does not scope its rows** (Kaftrio Liver injury† and Total
   bilirubin increase†: 2 attribution errors and 2 null headlines).
   - `footnoteSays = postmarketing` sets the source, but the scope falls through to the caption listing, so the rows
     become `component`.
   - **Fix:** when a resolved footnote names a regimen ("reported from post-marketing data with IVA/TEZ/ELX in
     combination with IVA"), type it as for a `combination_only` footnote, whatever `footnoteSays` is. The source
     stays `postmarketing`.
2. **A row whose product statement has no rate loses to a listed table cell** (Kaftrio Behavioural changes).
   - **Fix:** in `_rated_attribution`, a `product`, main-regimen, `row`-scoped context with no rate should keep the
     row `product`. The listed cell's band can then head it as `not known`.
3. **Another product's band sets the headline when a footnote names its source** (Rybelsus footnote b: Diabetic
   retinopathy complications, Diabetes-related blindness, and through `parentBand` Vitreous haemorrhage).
   - **Fix:** a footnote sentence "Frequency is based on … with <other product>" should scope the cell's band
     `other_product`, as the prose 3 % already is.
   - `parentBand` should not copy a band that is not the product's own.
   - (If the project reads Table 1's band as the label's own, this pattern costs nothing. It needs a decision.)
4. **Study rates lost or duplicated in prose** (Kalydeco transaminase thresholds missing in five studies; Rybelsus
   PIONEER PLUS ×3; Kaftrio and Kalydeco Rash twins).
   - Missing: the threshold triples "> 8, > 5, > 3 × ULN were a, b and c" in TEZ/IVA, 445-102, 445-106, 445-111 and
     661-113. Part B had the 445-106/111 rates, so this is a new loss to check against the contexts.
   - Duplicated: the treatment wordings "PIONEER PLUS, semaglutide 25 mg" / "semaglutide 25 mg and 50 mg" /
     "semaglutide 25 mg in PIONEER PLUS" do not fold.
   - **Fix:** fold entries that share rate, dose, population and regimen type when one treatment string contains the
     other's trial or dose tokens.
5. **"IVA/TEZ/ELX" typed `alone` on a label without drug-alone data** (Kaftrio Rash, Transaminase, CPK; Kalydeco
   Transaminase 10.9 % `alone; product`).
   - **Fix:** on a product with `hasDrugAloneData = False`, a treatment that names the product's own active substances
     is the main regimen (`combination`, `studiedWith`), never `alone`. On Kalydeco, a treatment naming "…tezacaftor
     /elexacaftor" is never `alone`.
6. **All-severity incidences scoped `other`** (Kalydeco Rash sex rates; Rybelsus Dysaesthesia 2.1 / 5.2 %).
   - **Fix:** `severityScope` should be `other` only when the sentence states a threshold or qualifier ("> 5 × ULN",
     "maximum"). A bare "incidence of rash events by patient sex" or "events related to …" is `all`.
7. **The model writes sentence phrases into `headingText`** (scope packets below). The regimens are almost always
   right, but `treatmentFrom` says `heading` when the sentence itself states the regimen. Once it carries a wrong dose
   (Rybelsus pancreatitis "semaglutide 25 mg and 50 mg").
   - **Fix:** accept a `headingText` only when it matches a heading line of the page, else treat the sentence as `row`.
     Never carry a `headingText` that has a dose onto a sentence that states its own treatment.
8. **Footnote and SOC fragments as rows** (Ibrance `infestations`; ILD/pneumonitis split three ways; Ultibro compound
   as `reaction`).
   - **Fix:** drop a member whose name is a substring of the parent's SOC header. Keep a written "X/Y" or "X and Y"
     compound as the row, with its parts as rate-less manifestations (D44).
9. **A footnote-member band is the grouped term's, not each PT's** (Ibrance's 24 members, now banded by `parentBand`).
   - This is a design question, not a bug. The band says how often the grouped term occurred, so "Aphthous stomatitis:
     very common" overstates the label.
   - **Proposal:** keep `parentBand` for display, but mark the headline as the parent's (`frequencyCategoryRegimen`-like
     provenance), or keep it out of the headline.
10. **The class statement is not extracted** (Rybelsus GLP-1 heart rate, unchanged since Part A). This is an
    extraction gap; the summary rules cannot fix it.

## Scope packets

Each label's packet has 40 scoped contexts. Kalydeco's also has 10 `unstated`; the other four have none listed.

| Label | Stated | Regimen right | Right with the right `treatmentFrom` | Wrong, by level |
|---|---|---|---|---|
| Ibrance | 40 | 40 | **40** | none |
| Kaftrio | 40 | 39 | **36** | heading ×3 (row), caption ×1 (footnote) |
| Ultibro | 40 | 40 | **0** | heading ×40 (section) |
| Kalydeco | 50 | 40 | **~27** | heading ×~13 (row), unstated ×10 (row) |
| Rybelsus | 40 | 38 | **35** | heading ×4 (row; one with a wrong dose), caption ×1 (footnote) |
| **Total** | **210** | **197 (93.8 %)** | **~138 (65.7 %)** | |

- **Ibrance, 40/40.**
  - Table 4 contexts are `pooled` from the caption "Adverse reactions based on pooled dataset from 3 randomised studies
    (N=872) …".
  - Table 5 contexts are `combination` from the column "IBRANCE plus letrozole or fulvestrant", or `comparator` from
    "Comparator arms*". The level and regimen are right each time.
  - `sourceFrom section` for "clinical_trial" is fair. The caption also says "and during post-marketing experience",
    but no row is marked as post-marketing.
- **Kaftrio, 36/40.**
  - The 21 `*` contexts are `footnote` with the right regimen.
  - The listed (unmarked) contexts are `caption`, with the lead-in as the scope. That is right, as is
    `regimenType pooled` for the three-regimen listing.
  - **Wrong:**
    - URTI, diarrhoea and headache on p11 are `heading` "IVA/TEZ/ELX in combination with IVA". p11 has no such
      heading; the sentence itself says "patients aged 12 years and older who received IVA/TEZ/ELX in combination
      with IVA", so the level is `row`.
    - Liver injury is `caption` but should be `footnote` (†).
  - Source: 11 `*` contexts have `source unspecified` although the footnote says "observed during clinical studies".
    I do not count it in the gate.
- **Ultibro, 0/40 strict, 40/40 on regimen.**
  - Every context is `alone`, "Ultibro Breezhaler", from `heading`. That is the right regimen.
  - No heading on p7–8 names the product. The model put the opening sentence ("The presentation of the safety profile
    is based on the experience with Ultibro Breezhaler…") in both `headingText` and `sectionText`, and heading wins.
  - The right level is `section` (or the main-regimen default). The table caption is only "Table 1 Adverse reactions".
  - This costs nothing in the summary.
- **Kalydeco, about 27/50 strict, 40/50 on regimen.**
  - Right:
    - the † / `*` footnote contexts (p14, p44);
    - the Table 5 `caption` contexts, "…treated with ivacaftor as monotherapy" (p16, p46).
  - **Wrong level:**
    - The p13 summary-sentence contexts are `heading` "ivacaftor", but the sentence states it: "experienced by patients
      aged 6 years and older who received ivacaftor are headache (23.9%)…", and "transaminase elevations (1.8%) in
      patients who received ivacaftor".
    - About 4 of the 15 drawn are from the "In patients aged 2 to less than 6 years…" sentence. It takes "ivacaftor"
      from the sentence before, so a carry above `row` is fair there.
    - The packet does not show quotes, so I estimate ~11 of 15 wrong.
    - The two p15 contexts are `heading` "ivacaftor as monotherapy" and "tezacaftor/ivacaftor", but each sentence names
      its regimen. Both are negated contexts.
  - **The 10 `unstated` are all misses.**
    - They are p43, the granules SmPC's copies of the same summary sentences: diarrhoea 12.8 %, rash 11.8 / 12.8 %,
      URTI 22.0 / 23.5 %, transaminase 14.7 %, nasal congestion, abdominal pain 15.6 %, dizziness 9.2 % and
      bacteria in sputum.
    - The sentence names ivacaftor, exactly as on p13. One SmPC gets a (mislabelled) scope and the other none.
- **Rybelsus, 35/40.**
  - Right:
    - Table 1 contexts are `caption` "Table 1 Frequency of adverse reactions of oral semaglutide" on p8 and on p9 (the
      caption is carried across the page break);
    - footnote d post-marketing (Intestinal obstruction, Ileus) is right;
    - the summary's nausea, diarrhoea and vomiting bands are `section`, `pooled`, from "5 707 patients were exposed to
      semaglutide alone or in combination with other glucose-lowering medicinal products". That is right.
  - **Wrong:**
    - Acute pancreatitis ×3 is `heading`, but each sentence names "semaglutide". One carries the PIONEER PLUS
      paragraph's "semaglutide 25 mg and 50 mg" onto the phase 3a rate, so it has the wrong dose too.
    - Diabetic retinopathy p10 is `heading` "Rybelsus", but the sentence says "In clinical trials with Rybelsus…".
    - Diabetic retinopathy complications p8 is `caption` `alone`, but footnote b says its frequency is the
      subcutaneous semaglutide trial's (level: footnote).

The gate is 95 %. Strictly, this batch is at 66 %, almost all of it from `treatmentFrom` labelled `heading` where a
sentence states the regimen. On regimen alone, it is at 93.8 %. The regimen misses are:
- the Kalydeco granules summary sentences left `unstated`;
- the Kaftrio † footnote;
- the Rybelsus pancreatitis dose and footnote b.

SCOPE: 138/210

STATUS: DONE
