# Backlog

Work agreed for later plans. Plan 2 covers evaluation and gold; plan 3 the release integration.

## Plan 2

- **Incremental EMA download** (David, 2026-12-10). The pis step re-downloads every product
  information PDF on each run: about 3 hours for ~1,540 PDFs, since EMA throttles with 429.
  Copy forward the PDFs whose `last_updated_date` (EPAR documents JSON) is unchanged since the
  previous staging version, and fetch only the changed ones. `latest_procedure_affecting_product_information`
  in the medicines JSON is a second change signal. Claude is already not re-paid: units are keyed
  by page content.
- **ePI coverage spike** (David, 2026-12-10). EMA's electronic product information (FHIR) would
  give section 4.8 as structured text instead of a PDF to cut. Check which products it covers,
  how it is accessed, its licence and whether 4.8 tables survive; if coverage is large, plan its
  use as an input alongside the PDFs. The JSON data files
  (https://www.ema.europa.eu/en/about-us/about-website/download-website-data-json-data-format)
  hold metadata and links only, no SmPC text.
- **Grounding as a confidence feature** (ruling R12, parity note). Grounding costs about 9 points
  of per-run recall and buys no precision; calibrate it into the confidence score instead of
  dropping rows, and consider observed-only agreement.
- **Judge cap** (ruling R14). `max_judge: 2000` in `pts/config.yaml` was set for the first full
  run; set it from the calibration's needs.

## Next extraction plan

From reading the full run's semaglutide (Ozempic, Rybelsus, Wegovy, Kayshild, Kyinsu), ivacaftor (Kalydeco,
Orkambi, Symkevi, Kaftrio, Alyftrek), pembrolizumab (Keytruda), tezepelumab (Tezspire) and indacaterol / glycopyrronium
(Onbrez, Ultibro, Seebri) labels against their PDFs (David, 2026-12-14).
Keytruda's three-column Table 2 (monotherapy / with chemotherapy, RT or CRT / with axitinib or lenvatinib) came out
right in about 40 cells checked against the rendered pages, and its footnote of grouped terms (about 135 members) is
complete with the right parents.

- **A row in the product's own table is the product's side effect; provenance is a field, not a filter.** Kyinsu lost
  five table rows (delayed gastric emptying, intestinal obstruction, angioedema, increased lipase, increased amylase)
  footnoted "observed with monotherapy with subcutaneous semaglutide": they were asserted `other_product` and dropped.
  The CFTR combinations' tables mix rows seen with the product (asterisked) with rows from ivacaftor monotherapy and
  related regimens; those were kept, but the asterisk is lost, so the ear, breast and gynaecomastia rows of ivacaftor
  alone look like Kaftrio's own. Keep every table row and record where it was observed (this product, a component
  alone, a related regimen, post-marketing of another product).
- **Regimens: a structured treatment, a scoped headline and a product note** (David, 2026-12-15). Today the
  headline is a vote over the contexts with no population and no treatment, else over every context, and
  `treatmentDescription` is free text (Keytruda: about 25 wordings for three regimens; 4,115 distinct strings in the
  full run). Keytruda's three-column table (monotherapy / with chemotherapy, RT or CRT / with axitinib or
  lenvatinib) lets the chemotherapy column set the headline of neutropenia, thrombocytopenia and leukopenia, and gives
  five events seen only with a combination a headline as pembrolizumab's own (febrile neutropenia, acute kidney
  injury, lipase increased, urinary tract infection, injection site reaction), against the footnote that they "may
  not be fully attributable to pembrolizumab alone". Some runs leave the regimen out of a table cell, and that context
  then votes as the drug's own rate. Rule, prototyped on the stored contexts
  (`experiments/side_effects/regimens/regimen_rules.py`):
  - **Structure the treatment.** Type each context's treatment (drug alone, combination, sequence, pooled across
    regimens, comparator, none stated) and canonicalise the partners (rules first, a cheap model pass for the rest);
    keep the free text.
  - **Labels with a drug-alone column** (Keytruda): the headline comes from the drug-alone contexts. An event without
    them takes its band from the combination contexts (largest agreement, ties to the higher band), scoped by a new
    `frequencyCategoryRegimen` naming the regimen. Contexts with no regimen vote only when the event has no
    combination context (Keytruda's immune-mediated severe skin reactions, 1.7% in prose, keeps `common`). Keytruda:
    106 of 106 headlines match the monotherapy column (103 today); neutropenia and thrombocytopenia very common to
    common, leukopenia common to uncommon; 20 events flagged as seen with a combination, among them the prose
    partner-drug reactions (dysphonia, palmar-plantar erythrodysaesthesia, proteinuria, stomatitis, weight decreased
    with axitinib or lenvatinib; rash maculo-papular with enfortumab vedotin).
  - **Labels without a drug-alone column** (Ibrance, Palbociclib Viatris: all data "in combination with endocrine
    therapy"): the label's main regimen is the drug's rate. Contexts stated with the main regimen, pooled ones and
    those with no treatment count as if no treatment were stated; `frequencyCategoryRegimen` stays empty. This gives a
    headline to the lab table rows that today have none because every Table 5 row carries its column heading as the
    treatment (WBC, neutrophils and platelets decreased, very common); nothing else changes, and the 23 footnote
    members of grouped terms (Rash, Stomatitis, Venous thromboembolism, Anaemia) rightly keep no headline of their
    own: the label gives only the group's rate.
  - **The main regimen comes from the label, not from counting contexts.** Thalidomide (BMS and Lipomed) has two:
    Table 3 is the pivotal study with melphalan and prednisone (MPT), named only in the caption, so its rows carry no
    treatment; the summary adds that thalidomide "in combination with dexamethasone in other clinical studies" led to
    15 reactions with bands (fatigue very common; transient ischaemic event, syncope, vertigo, hypotension, mood
    altered, anxiety, blurred vision, nausea, dyspepsia common; cerebrovascular accident, diverticular perforation,
    peritonitis, orthostatic hypotension, bronchitis uncommon). Contexts naming dexamethasone (30) outnumber those
    naming MPT (25), so counting picks the wrong one. Read the main regimen once per label (the 4.8 opening or the
    table caption, in the extraction prompt or a small model call); any other regimen keeps its band scoped by
    `frequencyCategoryRegimen` ("with dexamethasone" for the 15), and an event the main regimen names without a band
    (syncope, in a sentence covering both regimens) takes the other regimen's band, scoped. The prototype takes the
    main regimen as an argument in its place.
  - **Product note:** a product-level `studiedWith` holds that main regimen when the label has no drug-alone column
    ("with letrozole or fulvestrant" for palbociclib, "with melphalan and prednisone" for thalidomide), so a drug page
    can say none of the rates are for the drug alone. Needs the partner canonicalisation: Ibrance names one regimen
    family three ways.
  - **Population entries** group by the structured regimen, with the drug-alone entry listed as such (Keytruda: 458
    entries to 370, at most 10 per reaction instead of 14).
  - Consumers (the platform's display, the evaluations) filter `frequencyCategoryRegimen` to empty or `drug alone`
    by default. Same provenance field as above for reactions the label ties to a partner.
  - Size: about 159 products have drug-alone and combination contexts, about 270 combination contexts only (pattern
    counts); run the prototype over both and read about 10 before building.
- **Source and dose reach the summary.** Contexts already carry `source` (`clinical_trial`, `postmarketing`,
  `unspecified`) and `dose`, but `summary_frame` uses `source` only for the `not known` rule and drops `dose`.
  Post-marketing provenance is common: 750 of 1,526 products (49%) have at least one post-marketing context, 5% of
  observed product-event pairs. Assertions that today act as filters are as common: `other_product` in 171
  products, `class_effect` in 190. Onbrez tremor is "common" only at 600 microgram, twice the maximum dose; the
  context holds `dose` 600, the summary shows plain `common`. Add per-entry `source` and `dose` to
  `frequencyByPopulation` (or a provenance list), alongside the provenance field above.
- **Resolve footnote markers across pages.** Table footnotes are often on the next page, so the reader of the
  cell's page never sees them: Ultibro's footnote 2 (post-marketing) reached dysphonia, on the footnote's page, but
  not angioedema, a page earlier (`unspecified`); footnote 1 ("observed with Ultibro Breezhaler, but not with the
  individual components", glaucoma and pyrexia) has no `source` value at all. Give the reader the section's
  footnotes with every page, and add a provenance value for a combination-only event.
- **Severity-restricted rates reach the summary.** Keytruda's laboratory shifts give about 25 Grade 3 or 4
  percentages per regimen (lymphocytes decreased 9.9% monotherapy, 31.7% with chemotherapy). Contexts hold them with
  `severity`, but `summary_frame` sets subset rates aside, so those events have no frequency in the summary. Severity
  is a project goal (Ibrance's Table 4 gives Grade 3 and Grade 4 rates for 34 reactions, none in the summary): add
  severity-restricted entries (a `severity` field in `frequencyByPopulation`, or a list of
  their own).
- **Normalise population and treatment before merging.** Kalydeco's Rash carries 22 `frequencyByPopulation` entries
  for about 7 facts ("males 2 to < 6 years, 32.4%" four times in different wording); a bare "males" holds both 32.4%
  and 5.8% from different studies. Keep the study when the label names one.
- **Conditions and populations written into the term move to their own fields.** Rybelsus "Hypoglycaemia when used
  with insulin or sulfonylurea" and "…with other oral antidiabetic products" collapsed into one row and the `common`
  one was lost; Wegovy and Kayshild have "Hypoglycaemia / Diabetic retinopathy in patients with type 2 diabetes".
- **Join table cells cut at a page break.** Rybelsus "Gastro-oesophageal" (+ "reflux disease" on the next page),
  Kyinsu "Non-arteritic anterior ischaemic" (+ "optic neuropathy").
- **Collapse term variants within a label.** NAION twice in Ozempic; Kayshild hypoglycaemia four ways; Kalydeco and
  Orkambi "ALT increased" / "Increased ALT" / "Aminotransferase increased" / "Transaminase elevations"; "Dyspnoea" and
  "dyspnea". Keytruda: "Sjogren's syndrome" is two rows, straight and curly apostrophe (fold punctuation in
  `eventKey`, cheap); laboratory names beside table names ("lymphocyte(s) decreased", "bilirubin increased" / "blood
  bilirubin increased"); "severe skin reactions" / "immune-mediated severe skin reactions".
- **One rule for compound table terms.** Onbrez and Ultibro split them three ways: "Hyperglycaemia and diabetes
  mellitus" and "Bladder obstruction and urinary retention" give the whole term plus both parts (three rows);
  "Pruritus/rash" gives only the two parts; "Oropharyngeal pain including throat irritation" gives the whole, the
  first part, and "throat irritation" as a manifestation. Emit the parts as reactions with the table frequency and
  keep the whole as a grouping. Thalidomide: "Hearing impaired or deafness" and "Menstrual disorders including
  amenorrhea" give three rows each.
- **Smaller:** composite-endpoint parts that are procedures kept as symptoms (retinal photocoagulation, intravitreal
  treatment); prose phrases that are not side-effect terms (Orkambi "decline in ppFEV1", "worsening liver function");
  Rybelsus "anti-semaglutide antibodies" kept because the judge cap left it unjudged (Wegovy's was rejected); Keytruda: members of "severe skin
  reactions" listed as "Grade ≥ 3 of" lose the grade, counts in small cohorts are not turned into percentages (acute
  GVHD in 6 of 14 patients after HSCT), 23 of 286 rows judged under the cap, population variants up to 14 entries
  per reaction (one 51% anaemia under three wordings); 1 of 68 Onbrez and Ultibro rows judged.

## Plan 3 (mapping)

Baseline on the full EMA run: `research/2026-12-14-mapping-baseline.md`. pts's `disease_mapping` against the 26.12-3
lookup table maps 0.680 of summary rows and 0.346 of distinct terms (0.658 / 0.297 with the plain exact lookup).

- **Reference data** (David, 2026-12-14): map against platform run 26.12-3 (`gs://open-targets-pipeline-runs/do/platform-2612-3/`).
- **Fall back to `termCanonical`** when `adverseEvent` finds nothing (+0.8 points of rows, +3 of distinct terms), with
  the spelling retry on (+1.4 points of rows).
- **One id per term**: 10.7% of rows get several (Vomiting two HP ids; Anaemia EFO and MONDO; Depression three).
  Decide a rule (prefer EFO, then MONDO, then HP? or keep all).
- **Synonym layer** for pharmacovigilance and British forms the retry misses: paraesthesia, hypoaesthesia,
  dysaesthesia, anaphylactic reaction(s), "blood X increased" / "X count decreased", injection site terms, NAION.
  The 669 unmapped terms seen in 10 or more products are the place to start.
- **Combination products: report at product level, link every ingredient, never guess attribution** (David,
  2026-12-15). Section 4.8 of a fixed-dose combination (Ultibro, Trimbow, Biktarvy, Janumet) describes the product:
  its tables come from trials of the combination, so splitting them by ingredient would be our inference, not the
  label's. Keep each side effect on the product, link the product to all of its ChEMBL molecules, and flag the row
  as a combination naming the partner ingredients. 158 of the 1,530 extracted products list several active
  substances (`inn` split on `;`; Roclanda, Alyftrek and Voncento use ` / `), mostly antivirals (32), diabetes (28),
  inhaled asthma/COPD (24) and blood pressure (18).
  - Attribute to one ingredient only when the label itself says so (a footnote "observed with component X alone",
    Kaftrio's ivacaftor-monotherapy rows), through the provenance field of the next extraction plan, quoted from the
    label. Do not infer attribution from other labels: Ultibro against Onbrez (indacaterol) and Seebri
    (glycopyrronium) splits cleanly (ischaemic heart disease, tachycardia, muscle spasm only in Onbrez; dry mouth,
    urinary retention, dental caries only in Seebri; glaucoma and pyrexia in neither), but the single-ingredient
    labels already carry that evidence as their own rows.
  - Molecule-level views (an ingredient's drug page) show combination rows flagged, e.g. "as Ultibro, with
    glycopyrronium", so they do not read as single-ingredient evidence (elexacaftor must not appear to cause
    ivacaftor's gynaecomastia). Display is the platform's call.
  - Frequencies are per product (ischaemic heart disease common with Onbrez, uncommon with Ultibro): do not pool them
    by molecule.
  - Not the same case as co-administered regimens in a single-ingredient label (Keytruda with chemotherapy): those
    stay populations naming the partners, with the headline from the drug-alone column (see "Regimens" under Next extraction plan).
- **Restrict mapping to effect ontologies.** Tezspire "Hypersensitivity" maps to `GO_0002524` (a Gene Ontology
  process): the lookup table carries GO labels. Keep EFO, MONDO and HP for side effects, or flag other prefixes.
- **Ranked list of missing terms for EFO** (D12, D27), by number of products, from the same unmapped set.

## Coverage: nationally authorised products

Codeine, paracetamol, metamizole (Nolotil) and salbutamol (albuterol) are not in the EMA run: they are authorised
nationally (and mutual-recognition / decentralised procedures), not centrally, so EMA publishes no label. Many old,
widely used drugs are in that set. Sources if coverage becomes a priority: national agencies' product databases
(AEMPS CIMA has an open API; BfArM, MHRA/eMC and others), in national languages. Metamizole is not FDA-approved
either, so the FDA plan does not cover it (David, 2026-12-14).

## FDA plan

- Fetch `boxed_warning`, `warnings_and_cautions`, `warnings` with `adverse_reactions` (D28).
- SIDEKICK comparison on shared drugs (D29).
- Decide the ANDA scope (open question): measure how many Rx ingredients (+ route) have ANDA labels but no NDA/BLA label.
