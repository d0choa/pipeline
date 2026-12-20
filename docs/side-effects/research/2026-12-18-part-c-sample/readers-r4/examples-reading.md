# Reader E: the example labels on the R4 snapshot (`3c6af1d4089c-p45779531`, logic 14, Task 12i)

Read 2026-12-19 by Reader E (Opus), read-only. The tables were read from page renders (pypdfium2, scale 1.6, in
`png/`): Revlimid p28–35, 37–38; Opdivo p27–28; Sprycel p13, p15; Ganfort p7–8; Biopoin p9. Row and context counts
come from the snapshot's `summary` and `contexts` parquet files. The R3 → R4 moves come from a diff against
`partC3-sample-snap` (scripts in `work/`).

A note on the rule used for (d). Under D43, on a label without drug-alone data (Qarziba, Oyavas, Paxlovid's fixed pair)
the label's main regimen (`studiedWith`) is the drug's own rate. So "with chemotherapy" on Oyavas and "with 13-cis RA
and IL-2" on Qarziba are `product`, not `combination`. I judged every moved row against that rule.

---

## (a) Revlimid (000717)

### Pages 30–32, block by block

| Block | Contexts | Partner named by | Ruling |
|---|---|---|---|
| p30–32 Table 2, `combination`, from caption | 85 + 51 + 18 | Caption (p29): "Table 2. ADRs reported in clinical studies in patients with multiple myeloma treated with lenalidomide **in combination with bortezomib and dexamethasone, dexamethasone, or melphalan and prednisone**". Introduced by "Tabulated summary for combination therapy in MM". | Right |
| p30–32 Table 2, `combination`, `footnoteSays` combination_only (◊, ◊◊) | 55 + 40 + 4 | Footnotes p32: "◊◊ Adverse reactions reported as serious in clinical trials in patients with NDMM who had received lenalidomide in combination with bortezomib and dexamethasone"; "◊ … treated with lenalidomide in combination with dexamethasone, or with melphalan and prednisone". | Right |
| **p32 Table 3, `combination`, from footnote** | **20 (6 terms)** | **None.** Table 3 is "ADRs reported in clinical trials in patients with myelodysplastic syndromes treated with lenalidomide#". It is introduced by "Tabulated summary from monotherapy". Its own ◊ footnote (p33) reads "Adverse events reported as serious in myelodysplastic syndromes clinical trials". The code joined the ◊ marks of Table 3's first rows (p32) to Table 2's ◊ footnote, printed just above Table 3's caption. | **Wrong**: should be `alone`/`product` |
| p32 Table 3, `alone` (Bronchitis, Leucopenia, unmarked) | 6 | "lenalidomide monotherapy" heading | Right |
| **p32, no table number, `unstated`** | **7** | The Table 2 cell "Influenza like illness syndrome (including pyrexia, cough, myalgia, musculoskeletal pain, headache and rigors)" (Table 2, General disorders, All ADRs, Very Common). The contexts lost `tableNumber`, so the table carry missed them and they voted. | **Wrong**: should be `combination` |

The six Table 3 terms typed `combination` are Anaemia, Bacterial, viral and fungal infections, Febrile neutropenia,
Neutropenia, Pneumonia and Thrombocytopenia. All six rows stay `product` because Tables 1 and 4 give them their own
rates, so no row changes. But their MDS bands (all-grade and grade 3-4) now sit in `frequencyByPopulation` as
`combination` entries, "Adverse reactions reported as serious in clinical trials in patients with multiple myeloma
treated with lenalidomide in combination with…". That puts monotherapy rates under a combination.

**Rows.** 148 summary rows carry a Table 2 context from p30–32, or one of the p32 unnumbered contexts:
- **89 `combination`: all right.** None has a rate of its own anywhere else in 4.8. Seven (Contusion, Ecchymosis,
  Gingival bleeding, Haematuria, Haemorrhoidal haemorrhage, Intracranial haemorrhage, Rectal haemorrhage) also appear
  in the p40 sentence "Haemorrhagic disorders are listed under several system organ classes…". That sentence is a
  cross-reference with no rate, so `combination` stands.
- **59 `product`: 58 right, 1 wrong.** The 58 each have a drug-alone rate in Table 1 (maintenance), Table 3 (MDS),
  Table 4 (MCL), Table 6 or the 4.8 prose. The wrong one is **Rigors**: its only context is the p32 unnumbered Table 2
  cell. Table 3's influenza-like-illness list has no rigors. It should be `combination`.

### Drug-alone headlines from a combination band

**0.** Each of the 111 `product` headlines has a drug-alone (`alone`/`unstated`) entry with the same band. Two
combination contexts still vote, unnoticed because the band is the same:
- Influenza like illness syndrome, very common: p32 Table 2, unnumbered. The `product` band also comes from Tables 3
  and 4.
- Peripheral oedema, very common: the p37 top of Table 5 (FL, "lenalidomide in combination with rituximab"),
  unnumbered and `unstated`. The `product` band also comes from Tables 3 and 4.

Neither changes a headline today. Both would leak on a label where the combination band differs.

**Grade 3-4 bands as all-grade headlines (not a combination leak, but the same family):**
- **Herpes zoster: headline `common`, wrong.** The only `common` is Table 1's Grade 3-4 column ("Herpes zoster◊",
  p28). Its all-grade statement is Table 6, "Viral infections, including herpes zoster…", Not Known (p37). The
  headline should be `not known`, or null.
- **Gastrointestinal perforation: headline `not known`, wrong by the rule the 13 rows below follow.** Table 6 lists
  it only in the Grade 3-4 column (p38), and the p41 sentence has no rate. Pancreatitis, Angioedema, SJS and TEN from
  the same column correctly have no headline.

### The 13 `product` rows with grade 3-4-only drug-alone rates

All 13 are right as `product`, and right without an all-grade headline:

| Row | Drug-alone statement (table, column) |
|---|---|
| Atrial fibrillation | Table 3 (MDS) Grade 3-4 "Common: … Atrial fibrillation◊" |
| Fall | Table 3 Grade 3-4 "Common: Fall" |
| Hyperglycaemia | Table 3 Grade 3-4 "Common: Hyperglycaemia◊" |
| Venous thromboembolic events | Table 3 Grade 3-4 "Common: Venous thromboembolic events, predominantly DVT and PE^,◊" |
| Renal failure | Table 3 Grade 3-4 "Common: Renal failure◊"; Table 4 Grade 3-4 "Common: Renal failure◊" |
| Sepsis | Table 1 (maintenance) Grade 3-4 "Common: Sepsis◊,b" |
| Pancytopenia | Table 1 Grade 3-4 "Common: Pancytopenia◊" |
| Deep vein thrombosis | Table 1 Grade 3-4 "Common: Deep vein thrombosis^,◊,d"; Table 4 Grade 3-4. The p40 prose names monotherapy with no rate. |
| Basal cell carcinoma | Table 4 (MCL) Grade 3-4 "Common: … Basal cell carcinoma^,◊" |
| Squamous skin cancer | Table 4 Grade 3-4 "Common: … Squamous skin cancer^,◊" |
| Hypocalcaemia | Table 4 Grade 3-4 "Common: … Hypocalcaemia" |
| Hyponatraemia | Table 4 Grade 3-4 "Common: … Hyponatraemia" |
| Lethargy | Table 4 Grade 3-4 "Common: … Lethargy" |

None should be `combination`: each has a drug-alone statement, and per D52 a row with any rate of its own stays
`product`. None should carry an all-grade headline: no drug-alone all-grade column or sentence names them.

One gap remains. The grade 3-4 band itself ("common") is not in `frequencyByPopulation` for these rows. Only the
`combination` entries are listed. Under C3, a band-only scoped context gets no band, so the drug's only stated rate is
lost from the entries. The headline is right, but the rate is not kept.

Also seen, outside the questions: Vomiting and Myalgia carry `common`. Table 3 (MDS) says Very Common for both, and
Table 4 (MCL) says so for Vomiting. The label says rows are placed "according to the highest frequency observed in any
of the main clinical trials". That makes both `very common`.

```
REVLIMID: 89 p30-32 rows combination right, 1 wrong
```
The wrong one is Rigors, left `product`, which should be `combination`. Separately, the p32 Table 3 block (6 terms,
20 contexts) is typed `combination` when it is MDS monotherapy. No row changes from it.

---

## (b) Opdivo (003985) and Sprycel (000709)

**Opdivo.** 196 `product` rows, 188 with a headline. Every context that votes is scoped to nivolumab monotherapy:
- Table 18 (SmPC 1, p26–28), column "Nivolumab monotherapy", caption "Table 18: Adverse reactions with nivolumab
  monotherapy";
- Table 12 (SmPC 2, p164–174);
- Table 21 and Table 14 "Nivolumab monotherapy %";
- the selected-reactions prose (p37–41, 172–176), each context's own text "nivolumab monotherapy".

Every headline has an alone entry of the same band. I checked 11 against the p27 render (decreased appetite,
hyperglycaemia, metabolic acidosis, tumour lysis syndrome, uveitis, atrial fibrillation, myocarditis, pericardial
disorders, vasculitis, lung infiltration, coeliac disease), and all match the monotherapy column.
- **Product headlines from a column or table naming a partner: 0 of 188.**
- Cosmetic: Myocarditis-Myositis-Myasthenia Gravis Overlap Syndrome has headline regimen `pooled`. The band (uncommon)
  is the monotherapy column's. Footnote m ("reported with nivolumab and nivolumab in combination with other
  therapeutic agents") outranks the column under the footnote-first precedence, although it describes the reports,
  not the rate.

**Sprycel.** 294 `product` rows, 273 with a headline, and 0 `combination` rows.
- The voting blocks are Table 5 ("SPRYCEL used as single-agent therapy", from the sentence introducing Table 5),
  Tables 6a and 6b (dose optimisation, 100 mg and 140 mg once daily), Table 8 (imatinib-resistant or intolerant, by
  phase) and the "SPRYCEL"/"dasatinib" prose.
- Table 7 ("Adverse reactions reported in ≥10% of paediatric patients with Ph+ ALL treated with SPRYCEL on a
  continuous dosing regimen **in combination with chemotherapy**") is `combination` and does not vote.
- **Product headlines from a column or table naming a partner: 0 of 273.**
- **Decreased appetite is right as `product`, common.** It is footnote a's member of Table 5's "Common: appetite
  disturbances^a" ("a Includes decreased appetite, early satiety, increased appetite", p15). Table 7's 10.3% stays a
  `combination` entry.
- Wrong outside the headline: on p19, three contexts carry Table 7's caption onto a page where Table 7 has ended. They
  are the newly diagnosed chronic phase CML cumulative grade 3-4 rates: anaemia 13%, neutropaenia 29%,
  thrombocytopaenia 22%, "In the Phase III newly diagnosed chronic phase CML study … in patients taking SPRYCEL".
  They are typed `combination [chemotherapy]`, and are monotherapy. No headline changes, because they are grade 3-4
  entries.

```
HEADLINES FROM COMBINATION BANDS: 0
```
Revlimid 0, Opdivo 0, Sprycel 0. Revlimid has 2 combination contexts that vote with no effect today, and 2 grade 3-4
headlines (Herpes zoster, GI perforation), listed under (a).

---

## (c) Kivexa (000581) and Ganfort (000668): `component` against `product`

**Kivexa.** The label scopes everything by substance:
- 4.8 opening: "The adverse reactions reported for Kivexa were consistent with the known safety profiles of abacavir
  and lamivudine when given as separate medicinal products."
- The table has the columns "Abacavir | Lamivudine" (p13), introduced by "adverse reactions considered at least
  possibly related to abacavir or lamivudine".
- The HSR list: "Abacavir hypersensitivity: The signs and symptoms of this HSR are listed below".
- The EM/SJS/TEN sentence: "where abacavir hypersensitivity could not be ruled out".

| Attribution | Rows | Right | Wrong |
|---|---|---|---|
| `component` | 56 | 56: every row comes from the Abacavir or Lamivudine column, or the abacavir HSR list | 0 |
| `product` | 8 (+1 judge-rejected, Blood glucose increased) | 8 as "not component" | 0 for this question |

The 8 `product` rows are not product-specific either:
- Weight increased, Blood lipids increased: "may increase during antiretroviral therapy".
- Immune reactivation syndrome, Inflammatory reaction, Autoimmune disorders, Graves' disease, Autoimmune hepatitis:
  "at the time of initiation of combination antiretroviral therapy".
- Osteonecrosis: "long-term exposure to CART".

These are the NRTI and CART class statements. **I would change all 8 to `class`** (D52's Afstyla precedent). They are
not counted as component errors below.

Nits:
- "Rises in serum amylase" and "Serum amylase rise" are two rows, and "Rash" and "rash (without systemic symptoms)"
  are two. Both pairs should fold.

**Ganfort.** Two tables, with different marks.
- **Table 1** "List of adverse reactions with all GANFORT formulations (multi-dose and single-dose)". Its marks are
  formulation marks: "¹adverse reactions only observed with Ganfort single-dose formulation", "²adverse reactions only
  observed with Ganfort multi-dose formulation" (p7). They are product either way, so all 61 Table 1 `product` rows
  are right.
- **Table 2** "List of additional adverse reactions seen with either of the active substances (bimatoprost or
  timolol)", footnotes "¹ adverse reactions observed with timolol" and "² adverse reactions observed with bimatoprost".
  Every one of its 46 terms carries ¹, ² or both (p8 render), so all are `component`:
  - the 47 `component` rows are right (LFT abnormal appears twice: "Liver function tests (LFT) abnormal" and "Liver
    function tests abnormal");
  - Nausea¹˒² and Asthenia¹˒² are right as `component`.
- **2 wrong `product` rows: Anaphylaxis and Systemic allergic reactions** (p19 only, SmPC 2). Both come from
  "Systemic allergic reactions including anaphylaxis¹" (timolol). On p19 the mark was lost and the caption ("either of
  the active substances") typed them `pooled` → `product`. They should be `component`, and #108 already holds the
  same term as `component`.
- Corneal calcification (`other_product`, "phosphate containing eye drops") is right.
- Cosmetic: Punctuate keratitis, Skin discolouration and Skin hyperpigmentation show headline regimen `pooled`
  ("all GANFORT formulations"). It should be null, since the formulations are the product.

| Label | `component` right / wrong | `product` right / wrong |
|---|---|---|
| Kivexa | 56 / 0 | 8 / 0 (8 → `class` proposed) |
| Ganfort | 47 / 0 | 61 / 2 (Anaphylaxis, Systemic allergic reactions → `component`) |

```
COMPONENT (KIVEXA, GANFORT): 172 right, 2 wrong
```

---

## (d) Rows moved to `product` on product-named scopes

| Label | Moved (R3 → R4) | Label's wording for the regimen | Partner named so the row should stay `combination`? | Moved right / wrong |
|---|---|---|---|---|
| Qarziba | 290 combination → product (now 300 product) | "The safety of dinutuximab beta has been evaluated in 795 patients … It was combined with 13-cis retinoic in most patients and with IL-2 in 307 patients" (p8). The table, "Tabulated list of adverse reactions", is scoped "dinutuximab beta". `studiedWith` is "with 13-cis retinoic and IL-2" and `hasDrugAloneData` false, so the main regimen is the drug's own (D43). | No. The only partner-named block is "Safety profile with and without IL-2" (p11, 5 contexts), and IL-2 is a main-regimen partner. Those entries stay scoped, and the 5 rows' headlines come from the table. | 290 / 0 |
| Oyavas | 15 combination → product (45 → 30) | 7 lab rows (Decreased haemoglobin, Decreased neutrophil count, Decreased WBC count, Hyperglycaemia, Hypokalaemia, Increased INR, Presence of urine protein): "may be associated with bevacizumab treatment … occurred in patients treated with bevacizumab with at least a 2% difference" (p20). Transient increases in serum creatinine: "associated with the use of bevacizumab" (p21). Osteonecrosis (non-mandibular): "in patients under the age of 18 years treated with bevacizumab" (p21). Post-operative bleeding: "being treated with bevacizumab at the time of surgery … 10% … 20%" (p16). Venous thromboembolic reactions: "2.8% to 17.3% of bevacizumab-treated patients" (p19). Transient ischaemic attacks: "patients treated with bevacizumab across indications" (p19). | Three name chemotherapy, the main regimen (`studiedWith` "with chemotherapy", no drug-alone data), so `product` is right by D43: hypertensive crisis, "patients treated with bevacizumab and chemotherapy" (p17); myocardial infarction, "bevacizumab in combination with chemotherapy … 1.4%" (p19); hypersensitivity reactions, "bevacizumab in combination with chemotherapy … up to 5% in bevacizumab-treated patients" (p20). None names a partner outside the main regimen. | 15 / 0 |
| Biopoin | 7 combination → product (9 → 2) | Asthenic conditions, Chills, Fever, Injection site reactions, Pruritus, Rash, Skin reactions: from the description paragraphs "Skin reactions such as rash, pruritus or injection site reactions may occur" and "Symptoms of influenza-like illness such as fever, chills and asthenic conditions have been reported" (p9). Both are under "associated with epoetin theta therapy". | No. These paragraphs carried Table 1's cancer column text ("…receiving chemotherapy") into prose, which is why R3 had them `combination`. Skin reactions is in Table 1 with one merged Common across both columns. | 7 / 0 |
| Paxlovid | 11 combination → product (all 15 product) | "Table 4: Adverse reactions with Paxlovid"; "treatment with Paxlovid (nirmatrelvir/ritonavir 300 mg/100 mg)" (p24–25). Ritonavir is a co-packaged component of the product. | No | 11 / 0 |

```
PRODUCT-NAMED: 323 right, 0 wrong
```

Rows R4 should have moved too, outside the count above:
- **Oyavas: all 30 remaining `combination` rows should be `product`.** Each is scoped only by the 4.8 section scope
  "bevacizumab in combination with chemotherapy", which is the main regimen (`studiedWith` "with chemotherapy"). None
  names a partner beyond it. The rows:
  - Table 3 co-manifestations (Chest pain, Difficulty breathing, Flushing, Hypotension, Oxygen desaturation, Rash,
    Redness, Rigors, Hypersensitivity reactions and infusion reactions, Gall bladder perforation);
  - the PRES symptoms (Altered mental status, Cortical blindness, Seizures, Visual disturbance), "bevacizumab-treated
    patients", p17;
  - Nephrotic syndrome (p17);
  - the fistulae (biliary, bronchopleural, non-GI, "fistulae that involve…", gastrointestinal fistula), "Bevacizumab
    use has been associated…", p15–16;
  - the haemorrhage rows (Gastrointestinal haemorrhage, Haemorrhagic reactions, Major or massive haemoptysis /
    pulmonary haemorrhage, Minor mucocutaneous haemorrhage, Tumour-associated haemorrhage), "bevacizumab treated
    patients", p18;
  - deep venous thrombosis and thrombophlebitis (p19);
  - Thromboembolism arterial (Table 2);
  - Aneurysms and artery dissections (Table 1).

  The cause: the section scope's typed partner is the generic ['chemotherapy'], which never matches the main regimen's
  partner list (capecitabine, carboplatin, cisplatin, …). The same mismatch puts a `combination` entry beside the
  `product` one on every Table 1 row.
- **Biopoin: Arthralgia and Thromboembolic events (2), debatable; I lean `product`.** Their only column is "Symptomatic
  anaemia in cancer patients with non-myeloid malignancies receiving chemotherapy". That is the indication's
  population: the rate is epoetin theta's against placebo in patients on chemotherapy, not a regimen of epoetin with a
  partner. I would record it as a population.

---

## Totals

| Question | Label | Rows judged | Right | Wrong | Wrong rows |
|---|---|---|---|---|---|
| (a) p30–32 rows | Revlimid | 148 | 147 (89 combination, 58 product) | 1 | Rigors (product → combination) |
| (a) p32 Table 3 block | Revlimid | 6 terms, 20 contexts | 0 | 20 contexts | MDS monotherapy typed `combination` from Table 2's ◊ footnote (rows unchanged) |
| (a) product headlines | Revlimid | 111 | 109 | 2 | Herpes zoster, GI perforation (grade 3-4 band as headline); 0 from combination |
| (a) grade 3-4-only product rows | Revlimid | 13 | 13 | 0 | |
| (b) product headlines | Opdivo | 188 | 188 | 0 | |
| (b) product headlines | Sprycel | 273 | 273 | 0 | (3 p19 entries mistyped `combination`, no headline effect) |
| (c) component / product | Kivexa | 64 | 64 | 0 | (8 product → `class` proposed) |
| (c) component / product | Ganfort | 110 | 108 | 2 | Anaphylaxis, Systemic allergic reactions → component |
| (d) moved to product | Qarziba | 290 | 290 | 0 | |
| (d) moved to product | Oyavas | 15 | 15 | 0 | (30 not moved that should be) |
| (d) moved to product | Biopoin | 7 | 7 | 0 | (2 debatable left `combination`) |
| (d) moved to product | Paxlovid | 11 | 11 | 0 | |

---

## Patterns, ranked by cost, with a proposed fix

1. **A generic "chemotherapy" scope does not match a main regimen listed by name (Oyavas, 30 rows `combination`
   instead of `product`, plus a spurious `combination` entry on about 100 Table 1 rows).** Fix: on a label without
   drug-alone data, a scope matches the main regimen when its partners are a subset of `studiedWithPartners`, or are
   the class word that `studiedWith` itself uses ("chemotherapy" when `studiedWith` is "with chemotherapy"). Or compare
   the scope's text with `studiedWith` after normalisation. This is the P2 idea (acronyms) extended to class words.
2. **A footnote mark resolves against the wrong table on a page with two tables (Revlimid p32: Table 3's ◊ joined to
   Table 2's ◊ footnote; 20 contexts, 6 MDS rows' rates under a combination).** Fix: join a row mark first to a
   footnote with the same `table_number`. A footnote printed above a later table's caption belongs to the earlier
   table. When the row's own table continues to the next page, prefer the footnote after the table's end (p33 here)
   over one on the same page from another table.
3. **Table cells that lost `tableNumber` escape the table carry (Revlimid p32 influenza-like-illness members, p37
   Table 5 "Peripheral oedema"; 1 wrong row, 2 combination bands that vote).** Fix: a context with no table number but
   a `columnText` (or caption text) shared with a numbered table's contexts on the same page takes that table. Or
   extend the safety net: an `unstated` context on a page whose table contexts with the same column header are all
   `combination` follows them.
4. **A grade 3-4 band becomes the all-grade headline in two rows (Revlimid Herpes zoster `common`, GI perforation `not
   known`).** The other 13 grade 3-4-only rows show the rule works elsewhere. Herpes zoster has an all-grade `not
   known` (as a member of "Viral infections…") and still takes the grade 3-4 `common`. Fix: find why severity-scoped
   contexts vote here, perhaps through the variant fold or the parent "Viral infections". Assert that a context with
   `severityScope` other than `all` never votes.
5. **A caption carries onto a page the table does not reach (Sprycel p19: Table 7's "in combination with chemotherapy"
   on the newly diagnosed CML monotherapy rates; 3 entries).** Fix: carry a caption to the next page only for contexts
   that the model gave the same `table_number`, or that sit under matching column headers. Never carry it to prose
   after the table's last row.
6. **A substance mark lost on a repeated SmPC (Ganfort SmPC 2 p19, 2 rows `product` instead of `component`).** Fix: a
   caption that says "seen with either of the active substances" types the table `component`, not `pooled`. An
   unmarked row in such a table follows the table.
7. **Antiretroviral class statements stay `product` (Kivexa, 8 rows).** Fix: a scope "during antiretroviral therapy",
   "combination antiretroviral therapy (CART)" or "long-term exposure to CART" is `class`.
8. **The grade 3-4 band is dropped from the entries of grade-3-4-only rows (Revlimid, 13 rows: the drug's only stated
   rate is missing from `frequencyByPopulation`).** Fix: keep a scoped band-only entry with its band and scope. It
   never votes, so the headline is unaffected.
9. **Small items:**
   - Biopoin's population column typed `combination` (2 rows, debatable).
   - Biopoin's prose contexts carry Table 1's column text (no effect after R4).
   - `frequencyCategoryRegimen` `pooled` on Ganfort formulation rows and Opdivo's MMMG overlap syndrome.
   - Qarziba "Qarziba without IL-2" typed `alone` (still with 13-cis RA).
   - Revlimid Vomiting and Myalgia headline `common` against the label's highest-frequency rule (`very common`).
   - Duplicate-term pairs in Kivexa and Ganfort.

---

```
REVLIMID: 89 p30-32 rows combination right, 1 wrong
HEADLINES FROM COMBINATION BANDS: 0
COMPONENT (KIVEXA, GANFORT): 172 right, 2 wrong
PRODUCT-NAMED: 323 right, 0 wrong
```

STATUS: DONE
