# Reading batch B: Part A rebuild (logic v8) checked against the PDFs

Labels: Ibrance, Kaftrio, Ultibro, Kalydeco, Rybelsus (reader B).

**Method.** I read the packets (summary rows, entries, and 4.8 text) against the PDFs in `pdf/`. I rendered every 4.8
table page to PNG with pypdfium2 from the pts venv (scale 1.6) and read the images: Ibrance p10–12, Kaftrio p12,
Ultibro p7–8, Kalydeco p13–14 and p43–44, and Rybelsus p8–9. That showed which column a band sits in (Rybelsus's
band-per-column table) and which rows carry a footnote mark (Kaftrio `*`/`†`, Kalydeco `*`/`†`/`^`). The prose pages
were read from the packet text. I followed the plan 2d conventions:
- "Correct" means a real ADR (or a correctly tagged manifestation or grouping) with the right attribution and the
  right headline.
- Manifestations are counted on their own.
- Attribution, headline, regimen or scope, and entry problems are counted apart.

Rubric note: the instructions say the headline is null when the label states only a combination rate. Design step 3
instead gives such rows a headline scoped to that regimen (`frequencyCategoryRegimen`). I scored to the instructions
and flagged where the two disagree (Kalydeco liver injury).

---

## 1. Ibrance (palbociclib), EMEA/H/C/003853, p9–12

- **58 rows:** 34 reactions, 23 manifestations and 1 grouping. **57 correct, 1 duplicate, 0 missed.**
- **Main-regimen read is right.** It finds no drug-alone data and gives `studiedWith` "with letrozole or
  fulvestrant". The safety profile "is based on pooled data from 872 patients who received palbociclib in combination
  with endocrine therapy (N=527 in combination with letrozole and N=345 in combination with fulvestrant)".
- **Headlines all come from Table 4** ("Adverse reactions based on pooled dataset from 3 randomised studies (N=872)"),
  the Frequency column. They are never taken from the Grade 3 or Grade 4 columns. `headline regimen` is null
  throughout, which the design allows because the headline is the main regimen. The 34 reaction headlines are right.
- **Lab rows are right.** WBC decreased, Neutrophils decreased and Platelets decreased are **very common**, from
  Table 5's "IBRANCE plus letrozole or fulvestrant" All-grades column (97.4 / 95.6 / 65.2 %). Blood creatinine
  increased keeps its Table 4 band, **common** (6.5 %), which is right because Table 4 is the ADR table.
- **The 23 null headlines are all right.** Every one is a manifestation from a Table 4 footnote, and the label gives
  none of them a band of its own:
  - footnotes e and g–j: Haemoglobin and Haematocrit decreased; the ten Stomatitis PTs (Aphthous stomatitis …
    Oropharyngeal pain); the seven Rash PTs; the five VTE PTs (Pulmonary embolism, Embolism, Deep vein thrombosis,
    Peripheral embolism, Thrombosis).
- **Duplicate.** "ILD/pneumonitis" is one Table 4 term ("ILD/pneumonitis^i 12 (1.4)", an SMQ). It gives `ILD`
  (→ Interstitial lung disease), `pneumonitis` and the grouping `ILD/pneumonitis`, so three rows for one term. The
  compound rule's condition ("its parts are also rows of the same table") does not hold here: the parts came from
  extraction runs, not the table. I count the grouping as the duplicate.
- **Wrong attribution: 0. Wrong headline: 0.**
- **Wrong regimen or scope: 10 rows**, all from one sentence: "The most common (≥20%) adverse reactions of any grade
  reported in patients receiving palbociclib in randomised clinical studies were neutropenia, infections, leukopenia,
  fatigue, nausea, stomatitis, anaemia, diarrhoea, alopecia and thrombocytopenia".
  - On each of those 10 rows the sentence gives two entries:
    - "patients receiving palbociclib: ≥20% (**alone**; product)". This is wrong: the label has no drug-alone data,
      and these are the pooled patients.
    - "palbociclib in combination with endocrine therapy: ≥20% (combination [endocrine]; **combination**)". This is
      also wrong: it is the main regimen, so the entry should be `pooled`/main regimen and `product`.
  - The headline is unaffected, but the full table shows a phantom "alone" rate.
- **Entry problems: about 30 rows.**
  - **Scoped Table 4 entries carry the row's all-grades band, not their own.** Examples: "ALT increased – / –: very
    common 0.1% (grade 4)", "Decreased appetite: very common 0% (grade 4)", "Leukopenia: very common 0.8% (grade 4)".
    This affects every Table 4 row with Grade 3 and 4 cells (30 rows). The Table 5 scoped entries do get derived
    bands (e.g. "common 2.5% grade 3"), so the two paths disagree.
  - **Wrong value:** Blood creatinine increased, "IBRANCE plus letrozole or fulvestrant: very common **97.4%**". Table
    5 reads "Blood creatinine increased 95.5 1.6 0.3"; 97.4 is the WBC row.
  - **Banded zero:** AST increased grade 4 "very rare 0%". A 0 % cell has no band.
  - **Missing:** Febrile neutropenia "in 1.7% of patients receiving palbociclib in combination with letrozole". The
    0.9 % with fulvestrant and the "about 2%" programme rate are present.
  - **Not entered (minor):** Table 5's comparator columns ("Comparator arms* … * letrozole or fulvestrant"). This may
    be by design, since comparators are flagged.

## 2. Kaftrio (ivacaftor/tezacaftor/elexacaftor), EMEA/H/C/005269, p11–14

- **48 rows:** 46 reactions and 2 manifestations. **27 correct, 2 wrong or duplicate, 0 missed. Wrong attribution on
  20.**
- **Main-regimen read is right.** It finds no drug-alone data and gives `studiedWith` "with ivacaftor". Kaftrio is
  always taken with an ivacaftor tablet ("IVA/TEZ/ELX in combination with IVA"), so that regimen is the product's
  own. `headline regimen` null on the product rows is right.
- **Table 4 mixes three regimens.** The label says: "Table 4 reflects adverse reactions observed with IVA/TEZ/ELX in
  combination with IVA, TEZ/IVA in combination with IVA, and IVA monotherapy". Only the starred rows are Kaftrio's
  own: "*Adverse reactions observed during clinical studies with IVA/TEZ/ELX in combination with IVA".
  - From the page image, 21 rows carry `*`: URTI, Rhinitis, Influenza, Hypoglycaemia, Headache, Dizziness, Nasal
    congestion, Rhinorrhoea, Abnormal breathing, Wheezing, Diarrhoea, Abdominal pain, Abdominal pain upper,
    Flatulence, ALT increased, AST increased, Rash, Acne, Pruritus, Blood CPK increased and Blood pressure increased.
  - Two carry `†` (post-marketing with IVA/TEZ/ELX + IVA): Liver injury and Total bilirubin increase.
  - These 23 rows, plus Transaminase elevations and Behavioural changes, which have Kaftrio-specific prose ("The
    incidence of adverse reactions of transaminase elevations was 10.9% in IVA/TEZ/ELX-treated patients"; "Most cases
    of behavioural changes have been reported in younger children aged 2-5 years"), are correctly `product` with the
    right band: **25 rows**.
  - The 2 manifestations of rash ("in rare cases, rash was associated with additional symptoms such as fever or
    facial swelling") are acceptable. The judge's rejection of `Fever` is debatable, because the label ties it to
    rash.
- **The 47 `product` and 1 `combination` split is not right.**
  - **19 unmarked rows are `product` with a Kaftrio headline**, but this label does not give them as Kaftrio's.
    The rows are Nasopharyngitis, Hypersensitivity, Depression, Ear pain, Ear discomfort, Tinnitus, Tympanic membrane
    hyperaemia, Vestibular disorder, Ear congestion, Oropharyngeal pain, Sinus congestion, Pharyngeal erythema,
    Nausea, Breast mass, Breast inflammation, Gynaecomastia, Nipple disorder, Nipple pain and Bacteria in sputum.
    - By the label's own caption, they come from TEZ/IVA + IVA or from IVA monotherapy, and the label does not say
      which. So they are not `product`. The wording supports `other_product` (TEZ/IVA) or `component` (ivacaftor
      alone) but cannot choose between them, and the rule forbids looking at Kalydeco or Symkevi to choose.
    - I would tag them `other_product`, with the partners left as the label's "TEZ/IVA in combination with IVA, and
      IVA monotherapy", and give them no Kaftrio headline.
    - Wrong attribution: 19. Wrong headline: 19.
    - The design lists "Kaftrio's asterisks (which rows are ivacaftor alone)" as a known extraction loss. These rows
      are that loss, still in the default view.
  - **`aminotransferase increased` (combination, very common, headline regimen "IVA/TEZ/ELX in combination with
    IVA")** comes from "aminotransferase increased (10.9%)" in the summary paragraph. That regimen is Kaftrio's main
    regimen, so the row should be `product` with a null headline regimen. It also duplicates `Transaminase
    elevations` (the same 10.9 %). I count it as a duplicate with wrong attribution.
  - **There are no statements about ivacaftor alone in 4.8.** Only the Table 4 caption names "IVA monotherapy", and it
    names no rows.
- **Wrong (1):** `Lenticular opacity`. The label's words are "One patient had an adverse event of lenticular opacity":
  an adverse event in one patient, not stated as a reaction, with no band. The null headline is right if the row
  stays.
- **Wrong regimen or scope: 46 rows.**
  - Every reaction row has a second entry "IVA/TEZ/ELX in combination with IVA: <band> (combination; **combination**)"
    copied from the caption. That regimen is the main regimen, so each should be `product`.
  - For the 19 unmarked rows this entry is plainly false: their band is not stated for IVA/TEZ/ELX.
  - Rash's IVA/TEZ/ELX-treated subgroup rates are typed **`alone`** ("females / IVA/TEZ/ELX-treated patients: 16.3%
    (alone)"). This label has no drug-alone data.
- **Paediatric subgroup rates:**
  - Present: rash in 2 to <6 years 20.0 %, males 32.4 % and females 9.8 % (study 445-111).
  - **Missing:** "patients between 6 and 11 years of age had an incidence rate of 24.2% (study 445-106)".
  - **Missing:** the transaminase thresholds "> 3 × ULN" of 10.6 % (445-106, 6 to <12 years) and 8.0 % (445-111),
    and the adult 7.9 % (445-102). Kalydeco does carry them, as `scope other`.
  - **Missing:** creatine phosphokinase "> 5 × the ULN was 10.4%".
- **Other entry problems:**
  - Serious rash 1.5 % ("patients aged 12 years and older … treated with IVA/TEZ/ELX in combination with IVA") is
    scoped `serious` correctly, but its attribution is `combination` where it should be `product`.
  - Every rash subgroup rate appears twice, once typed `alone` and once `unstated` (5 pairs).
- **Entry problems, total: about 22 rows** (Rash, Transaminase elevations, CPK, and the 19 unmarked rows' false
  combination entries).

## 3. Ultibro Breezhaler (indacaterol/glycopyrronium), EMEA/H/C/002679, p7–8

- **41 rows:** 39 reactions and 2 groupings. **41 correct, 0 wrong, 0 missed.**
- **All 41 are `product`; none are `component`. That is right.**
  - The component sentence is general: "Ultibro Breezhaler showed similar adverse reactions to the individual
    components. As it contains indacaterol and glycopyrronium, the type and severity of adverse reactions associated
    with each of these components may be expected in the combination."
  - 4.8 names no reaction for indacaterol alone or glycopyrronium alone.
  - The only component footnote points the other way: "^1 Adverse reaction observed with Ultibro Breezhaler, but not
    with the individual components" (Glaucoma, Pyrexia). Those two rows are `product`, which is right.
- **All Table 1 bands match** (single Frequency column, checked on the image). Paraesthesia is rare and Upper
  respiratory tract infection is very common. Dysphonia and Angioedema (footnote 2, "Reports received from
  post-marketing experience; frequencies calculated, however, on the basis of clinical trial data") correctly keep
  their trial band, uncommon, and not "not known".
- **Compound terms:**
  - "Hyperglycaemia and diabetes mellitus" and "Bladder obstruction and urinary retention" each give two reactions
    plus a grouping, with the band common.
  - "Pruritus/rash" gives Pruritus and Rash (uncommon) with no grouping row. This is inconsistent with the other two,
    but nothing is lost.
- **Wrong attribution: 0. Wrong headline: 0. Wrong regimen or scope: 0. Entry problems: 0.** No rates are stated.

## 4. Kalydeco (ivacaftor), EMEA/H/C/002494, p13–17 and p43–47

- **44 rows:** all 44 are reactions. **10 correct, 2 wrong or duplicate, 0 missed. Wrong attribution on 16; wrong
  headline on 18.**
- **The table layout is checked on the page images (p13–14).**
  - Table 4 "reflects the adverse reactions observed with ivacaftor monotherapy … Additional adverse reactions
    observed with ivacaftor in a combination regimen … are also provided in Table 4".
  - Unmarked rows are ivacaftor alone.
  - `*` = "Adverse reaction and frequency reported from clinical studies with ivacaftor in combination with
    tezacaftor/ivacaftor" (Nausea).
  - `†` = the same with ivacaftor/tezacaftor/elexacaftor (13 rows).
  - `^` = liver injury from post-marketing with IVA/TEZ/ELX.
  - In the granules SmPC (p43–44) the IVA/TEZ/ELX mark is `*`.
- **Monotherapy rows (26): attribution `product` is right on all 26.**
  - The headline is right on only 10: URTI, Nasopharyngitis, Headache, Oropharyngeal pain, Nasal congestion,
    Abdominal pain, Diarrhoea, Transaminase elevations, Rash and Bacteria in sputum (all very common).
  - All 10 are `derived` from the summary-paragraph percentages, not from the table: the table's stated bands never
    set a headline on this label.
  - **15 null headlines are wrong.** The label gives a drug-alone band for each:

    | Row | Band in Table 4 |
    |---|---|
    | Rhinitis | common |
    | Depression | not known |
    | Ear pain | common |
    | Ear discomfort | common |
    | Tinnitus | common |
    | Tympanic membrane hyperaemia | common |
    | Vestibular disorder | common |
    | Ear congestion | uncommon |
    | Sinus congestion | common |
    | Pharyngeal erythema | common |
    | Breast mass | common |
    | Breast inflammation | uncommon |
    | Gynaecomastia | uncommon |
    | Nipple disorder | uncommon |
    | Nipple pain | uncommon |

  - **Nipple disorder** (flagged in the post-run review) is an unmarked monotherapy row: `product` is right, and the
    headline should be **uncommon**, not null.
  - **Dizziness has the wrong band:** it gets **common** (derived from "dizziness (9.2%)"). The table states "Dizziness
    very common". The label is inconsistent with itself, but the stated table band should win over a derived one.
- **Combination-footnoted rows (14) are wrong `product`; they should be `combination`.**
  - The `†` rows (IVA/TEZ/ELX) are Influenza, Hypoglycaemia, Abnormal breathing, Rhinorrhoea, Wheezing, Abdominal
    pain upper, Flatulence, ALT increased, AST increased, Acne, Pruritus, Blood CPK increased and Blood pressure
    increased.
  - The `*` row (TEZ/IVA) is Nausea.
  - Each row has a correct combination entry, but also a spurious "– / –: <band> (unstated; product)" entry, and that
    entry wins the page vote.
  - The null headline is right under the reading rubric. It is null only because the unstated entry may not vote; it
    is not null because the row is known to be combination. Under design step 3 these rows would get a scoped
    headline ("common, with elexacaftor and tezacaftor").
- **Liver injury and Total bilirubin increase (`^`):** `combination` is right. The headline is "not known" with the
  regimen "with elexacaftor and tezacaftor". That follows design step 3 but breaks the rubric ("null when the label
  states only a combination … rate"), so I counted it as a wrong headline (2). Both rows also carry a spurious
  "unstated; product" entry.
- **Wrong or duplicate (2):**
  - `maximum transaminase (ALT or AST) → Transaminase elevations (ALT or AST)` duplicates `Transaminase elevations`.
    Its only entry, "patients aged 6 to less than 12 years: 10% (unstated; product)", is the tezacaftor/ivacaftor
    study 661-113 ("10.0%"), so it is also mis-attributed.
  - `lenticular opacity`: "One patient had an adverse event of lenticular opacity", under the "Ivacaftor in a
    combination regimen with ivacaftor/tezacaftor/elexacaftor" heading. It is not a stated reaction, and if kept it
    would be `combination`.
- **Wrong regimen or scope: 26 rows.** The monotherapy Table 4 entries are typed `unstated` although the caption says
  "ivacaftor monotherapy". I believe this is the root of the 15 null headlines, but see Pattern 1: on some rows the
  only entry is unstated and the design says it should still have voted.
- **Entry problems (about 20 rows):**
  - The 14 footnoted rows and the 2 liver rows: a spurious `unstated; product` entry each.
  - **Rash.**
    - The IVA/TEZ/ELX study-445-102 rates (10.9 %; females 16.3 %; with and without hormonal contraceptive 20.5 / 13.6
      %; males 5.8 %) each appear twice: once `combination` (right) and once `unstated; product` (wrong).
    - "patients aged 2 to less than 6 years: very common 20% (unstated; product)" is the IVA/TEZ/ELX study 445-111 rate
      typed as the product's. It appears 3 times, with males 32.4 % and females 9.8 % also triplicated.
    - **Missing:** the monotherapy rate "rash (11.8%)" in patients aged 2 to less than 6 years.
  - **Blood CPK increased:** "very common 10.4% (unstated; scope other; product)" is the IVA/TEZ/ELX study 445-102
    rate, and should be `combination`.
  - **Transaminase elevations.**
    - Present: 12.8 % (≥6 y), 14.7 % (2 to <6 y), 15.0 % (placebo-controlled paediatric, entered three times under
      three population wordings), serious 1.8 % (`alone`, right), and 10.9 % `combination` (right).
    - **Missing:** Table 5 per age group: "12 to < 24 months 18 27.8%", "1 to < 12 months 24 8.3%" and "6 to < 12
      years 15.0%" (> 3 × ULN).
    - **Missing:** the monotherapy "> 3 × ULN was … 8.3%" (≥6 y).
    - **Missing:** the TEZ/IVA "3.4%".
  - **Abdominal pain** serious 0.9 % (`alone`, scope serious) is right.

## 5. Rybelsus (oral semaglutide), EMEA/H/C/004953, p7–10

- **45 rows:** 32 reactions, 12 manifestations and 1 grouping. **32 correct, 4 wrong, 1 missed.**
- **Table 1 puts each band in its own column** ("Very common | Common | Uncommon | Rare | Very Rare | Not known").
  From the images (p8–9):
  - very common: Hypoglycaemia when used with insulin or sulfonylurea, Nausea, Diarrhoea;
  - common: Hypoglycaemia when used with other oral antidiabetic products, Decreased appetite, Dizziness,
    Dysaesthesia, Headache, Diabetic retinopathy complications, Vomiting, Abdominal pain, Abdominal distension,
    Constipation, Dyspepsia, Gastritis, GORD, Flatulence, Fatigue, Increased lipase, Increased amylase;
  - uncommon: Hypersensitivity, Dysgeusia, Increased heart rate, Eructation, Delayed gastric emptying,
    Cholelithiasis, Weight decreased;
  - rare: Anaphylactic reaction, Acute pancreatitis;
  - very rare: NAION;
  - not known: Intestinal obstruction.
- **18 null headlines:**
  - **6 wrong.** They are the six reactions on the table's continuation page (p9), and the label gives a drug-alone
    band for each:

    | Row | Band in Table 1 |
    |---|---|
    | Flatulence | common |
    | Fatigue | common |
    | Increased lipase | common |
    | Increased amylase | common |
    | Cholelithiasis | uncommon |
    | Weight decreased | uncommon |

    Every p8 row has its band; every p9 row lost it. The column assignment across the page break is the likely
    cause, together with the re-typing named in the instructions.
  - **1 wrong (manifestation):** `Diabetes-related blindness`. The label gives it a band of its own: "Diabetic
    retinopathy complications are a composite of retinal photocoagulation, treatment with intravitreal agents,
    vitreous haemorrhage and diabetes-related blindness (**uncommon**)". The null drops that band, and no entry holds
    it.
  - **11 right:**
    - Burning skin sensation, Pain of skin, Paraesthesia and Sensitive skin (manifestations of dysaesthesia);
    - Ileus and Small intestinal obstruction (footnote f PTs of Intestinal obstruction);
    - Rash and Urticaria (footnote c, "adverse events related to hypersensitivity such as rash and urticaria");
    - Retinal photocoagulation and Vitreous haemorrhage (composite parts);
    - Treatment with intravitreal agents, rejected, and rightly so: it is a treatment, not an event.
  - I could not tell from the packet which 9 rows had a headline after the post-run fix. The 6 p9 reactions are
    certainly among them; the other 3 may be manifestations, whose null I judge right.
- **Wrong (4):**
  - `Anti-semaglutide antibodies`, uncommon from "low (0.5%)": an immunogenicity finding, not a listed reaction.
  - `Diabetic retinopathy`, common from 4.2 %, and the grouping `adverse events related to diabetic retinopathy`,
    common from 4.2 %. Both come from "adverse events related to diabetic retinopathy were reported in similar
    proportions in subjects treated with semaglutide (4.2%) and comparators (3.8%)". These are adverse events with no
    excess over comparator, and the first duplicates `Diabetic retinopathy complications`.
  - `Treatment with intravitreal agents` (rejected).
- **Missed (1):** "Hypoglycaemia when used with other oral antidiabetic products" (**common**). It was merged into the
  insulin or sulfonylurea row (→ `Hypoglycaemia`), and its band is in no entry.
- **Wrong headline on a correct row (1): Diabetic retinopathy complications, common.** The table band is real, but the
  label says "Frequency is based on the cardiovascular outcomes trial with subcutaneous semaglutide, but it cannot be
  excluded that the risk … also applies to Rybelsus". That is another product's rate (anti-goal: "a headline from
  someone else's rate: another product").
  - The row may stay `product`, because the table lists it.
  - Its entry "insulin-treated patients with known diabetic retinopathy / subcutaneous semaglutide: common 3% (alone;
    product)" should be `other_product`, and the headline should be null or scoped to subcutaneous semaglutide.
- **Wrong regimen or scope (2):**
  - **Hypoglycaemia:** the very common band is stated "when used with insulin or sulfonylurea", which is a
    combination on a label with drug-alone data. The headline should at least name that regimen, and the common band
    with other oral antidiabetics should be a second entry.
  - **Dysaesthesia:** the 2.1 % and 5.2 % entries ("Events related to a clinical picture of altered skin sensation …
    were reported in 2.1% and 5.2% of patients treated with oral semaglutide 25 mg and 50 mg") are scoped `other`;
    they are all-severity rates. The dose rule is fine here: 25 and 50 mg are Rybelsus doses, and footnote e bases the
    table band on them.
- **GLP-1 class statement:** "Increased heart rate has been observed with GLP-1 receptor agonists". The row is
  rightly `product`, because Table 1 lists Increased heart rate as uncommon for Rybelsus. The class sentence produced
  no `class` row or entry. Nothing is lost, but the class statement leaves no trace. No other class statement
  appears in 4.8.
- **Entry problems (7 rows):**
  - Nausea, Diarrhoea and Vomiting: each PIONEER PLUS rate appears twice ("PIONEER PLUS semaglutide" and
    "… semaglutide 25 mg"; 27/27, 13/14, 17/18 %).
  - **Acute pancreatitis:**
    - "rare 0.4%" is the SOUL trial rate, and 0.4 % is an uncommon band. It is also the same as placebo ("0.4% for
      semaglutide and 0.4% for placebo").
    - The phase 3a "< 0.1%" that supports the table's rare band is not an entry.
    - The PIONEER 6 0.1 % is typed `unstated` with the trial name as treatment. That is acceptable.
  - **Hypoglycaemia:** severe "< 0.1%" with a sulfonylurea is present and right (combination, severe). **Missing:**
    severe "with … insulin (1.1% of subjects)" and "0.1% of subjects … with oral antidiabetics other than
    sulfonylurea".
  - **Diabetic retinopathy complications:** the subcutaneous-semaglutide entry is typed `alone; product` (see above).
  - **Diabetes-related blindness:** the uncommon band is missing.
- **Name:** `Gastro-oesophageal` is cut at the page break; it should be "Gastro-oesophageal reflux disease". I counted
  it as correct with a name defect.

---

## Totals

| Label | Rows | Correct | Wrong or duplicate | Missed | Wrong attribution | Wrong headline | Wrong regimen or scope | Entry problems |
|---|---|---|---|---|---|---|---|---|
| Ibrance | 58 | 57 | 1 | 0 | 0 | 0 | 10 | ~30 |
| Kaftrio | 48 | 27 | 2 | 0 | 20 | 19 | ~46 | ~22 |
| Ultibro | 41 | 41 | 0 | 0 | 0 | 0 | 0 | 0 |
| Kalydeco | 44 | 10 | 2 | 0 | 16 | 18 | 26 | ~20 |
| Rybelsus | 45 | 32 | 4 | 1 | 0 | 8 | 2 | 7 |
| **Total** | **236** | **167** | **9** | **1** | **36** | **45** | **~84** | **~79** |

How the columns overlap:
- Wrong attribution and wrong headline overlap on Kaftrio's 19 unmarked rows.
- Kalydeco's wrong headlines are 15 null monotherapy bands, Dizziness, and the 2 scoped liver headlines.
- Rybelsus's 8 wrong headlines are the 6 p9 bands, Diabetes-related blindness and Diabetic retinopathy complications.

## Shares

| | Attribution right | Headline right |
|---|---|---|
| All rows (236) | 200 (85 %) | 187 (79 %) |
| `product` rows (233) | 198 (85 %) | 186 (80 %) |

By label (attribution / headline right): Ibrance 58/58 and 58/58; Kaftrio 28/48 and 29/48; Ultibro 41/41 and 41/41;
Kalydeco 28/44 and 26/44; Rybelsus 45/45 and 33/45. The two tagged-combination rows on Kalydeco have the right
attribution but count against the headline (rubric). Kaftrio's one `combination` row has the right band but the wrong
attribution.

The labels where the read is clean (a single regimen, as in Ultibro, or a pooled main regimen, as in Ibrance) are
right on attribution and headline. All 36 attribution errors and 37 of the 45 headline errors are on the two CFTR
labels, whose tables mix regimens row by row with footnote marks.

## Patterns, ranked by cost

1. **Stated table bands do not set the headline on drug-alone labels (Kalydeco 15 + Dizziness; Rybelsus 6; 22
   headlines).**
   - On Kalydeco every headline is `derived` from a prose percentage. No row takes its Table 4 band, even rows whose
     only entry is the unstated table band (Ear pain, Nipple disorder). Design step 1 says that entry should vote.
   - On Rybelsus the same happens to every row of the p9 continuation page.
   - Either the `unstated` vote is gated more tightly than the design says (perhaps by a combination context with no
     band, or the caption context), or the p9 contexts lost their band.
   - **Fix:**
     - Check the stored contexts of Kalydeco `Ear pain` and Rybelsus `Flatulence` to see which.
     - Then type a table's unmarked rows from its caption: "observed with ivacaftor monotherapy" makes them `alone`.
     - Let a stated table band outrank a band derived from a percentage, which also fixes Kalydeco Dizziness.
2. **Per-row footnote marks are not applied (Kaftrio 19 + 1, Kalydeco 14 + 2; 36 attributions).** The two CFTR labels
   are mirror images:
   - Kalydeco's marked rows are combination-only, but a caption-level "unstated; product" context makes them
     `product`.
   - Kaftrio's unmarked rows are not Kaftrio's, but the caption makes them `product`.
   - **Fix (extraction, the next plan):**
     - Carry each row's footnote mark and resolve it against the footnote text.
     - Until then, on a table whose caption names several regimens and whose footnote names one of them, do not let a
       caption-derived `unstated` context vote `product` for marked rows.
     - Flag the label (`regimen marks lost`) so the default view does not present Kaftrio's 19 unmarked rows as its
       own.
3. **The main regimen is typed `combination` in entries (Kaftrio ~46 rows, Ibrance 10).**
   - Kaftrio: "IVA/TEZ/ELX in combination with IVA" matches `studiedWith` "with ivacaftor" and should be
     `isMainRegimen` → `product`.
   - Ibrance: "palbociclib in combination with endocrine therapy" is the main regimen, and "patients receiving
     palbociclib" is not `alone` on a label with no drug-alone data.
   - **Fix:**
     - Match partners against `studiedWith` after canonicalising ("endocrine therapy" ⊇ letrozole, fulvestrant;
       "IVA" = ivacaftor, a component of the product).
     - On labels with no drug-alone data, never type a product-only wording as `alone`: type it `pooled` or main
       regimen.
4. **Scoped entries carry the row's all-grades band (Ibrance ~30 rows; "very common 0.1% (grade 4)").** **Fix:** derive
   a scoped entry's band from its own percentage, as the Table 5 path already does, or leave it null. Never put a
   band on a 0 % cell.
5. **Duplicate and mis-owned entries from wording variants (Kalydeco rash ×3 and transaminase ×3, Kaftrio rash pairs,
   Rybelsus PIONEER PLUS ×2).**
   - Treatment keys "X-treated patients", "X" and "X in combination with IVA" do not fold.
   - On Kalydeco, IVA/TEZ/ELX study rates land as `unstated; product`.
   - **Fix:**
     - Fold "…-treated patients" and the drug-name-only variants into one treatment key.
     - When a rate's sentence names a regimen (study 445-102 or 445-111 is IVA/TEZ/ELX), take the regimen from that
       sentence, not from the page default.
6. **Conditional rows merged (Rybelsus hypoglycaemia; 1 missed band and 1 regimen).** "Hypoglycaemia when used with
   insulin or sulfonylurea" and "… with other oral antidiabetic products" become one `Hypoglycaemia` row that keeps
   only the very common band. **Fix:** merge the names, but keep each condition as its own entry, with
   `regimenType = combination` and its partners. Then the drug-alone headline is null, or scoped "with insulin or
   sulfonylurea".
7. **Another product's rate as headline (Rybelsus diabetic retinopathy complications).** **Fix:** when a footnote says
   "Frequency is based on … subcutaneous semaglutide", type that entry `other_product`, and do not take the headline
   from it.
8. **Rubric against design on combination-only rows (Kalydeco liver injury).** Design step 3 gives a scoped headline;
   the reading rubric wants null. **Fix:** decide once. A scoped headline outside the default view seems harmless,
   but then the rubric should say so.
9. **Small, one each:**
   - the Ibrance "ILD/pneumonitis" split into three rows (keep the single term, or the split pair, not both);
   - the Ibrance Blood creatinine value 97.4 (should be 95.5);
   - the Rybelsus name cut at the page break;
   - non-ADR rows from "adverse event" sentences (Rybelsus 4.2 % retinopathy AEs, antibodies 0.5 %, lenticular opacity
     ×2);
   - a missing Kaftrio paediatric rash rate (24.2 %, 6–11 y).

STATUS: DONE
