# Backlog

Work agreed for later plans. Plan 2 covers evaluation and gold; plan 3 the release integration.

Done in Part A (2026-12-16) and taken out: OnSIDES scoring fixes, a first `confidence`, attribution
(provenance as a field), regimens and scoped headlines, source, dose and severity in the rate entries, punctuation
variants, and from the reading items the pdfium locate and the faster PDF reading. See
`research/2026-12-16-part-a-rebuild.md`.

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
- **Judge cap** (ruling R14). `max_judge: 2000` in `pts/config.yaml` stands for `side_effects_ema` (the v8 rerun
  used 0, D47); set it from the calibration's needs. `max_judge` is not in the snapshot tag, so a judging-only change
  needs a `logic_version` bump to get a new tag.
- **Gold on current labels** (D13; David, 2026-12-15). The 12 gold labels came from the SIDER extraction, so five are
  2009–2012 label versions (Exelon, Invega, Thalidomide, Eliquis, Rivastigmine Actavis) and four of the twelve
  medicines are not in the full run (Sustiva, Docetaxel Mylan and Olanzapine Apotex withdrawn; Agamree, see the input
  join below). On the 8 still in the run the full run scores 0.79 / 0.85 against 0.81 / 0.89 for the gold run, and the
  gap is text added since curation (Thalidomide category precision 1.00 to 0.53). Build the ~30 new gold labels from
  the run's own current PDFs, and include labels that test the regimen rules (Keytruda, Ibrance, Thalidomide) and
  fixed-dose combinations.
- **Refit `confidence`.** Part A fitted a first logistic model (`experiments/side_effects/confidence/`); its bins
  order OnSIDES and gold precision (`research/2026-12-16-part-a-rebuild.md`). Refit when the current-label gold
  lands, with `attribution` as a feature, and choose the release threshold so the bar (D10) holds.

## Next extraction plan

Input and reading (from the full run's follow-ups, checked 2026-12-15):

- **Formerly authorised medicines (D45).** `select_products` in `pis/src/pis/tasks/ema_product_information.py`
  keeps `medicine_status` in {Authorised, Withdrawn, Lapsed, Expired, Revoked, Suspended}; adds `medicineStatus`,
  `authorisationDate` and `endDate` to the manifest, `products` and the summary; tests for each status and for the
  two left out. About 384 more products (~1,850 units); the run needs approval (D21).
- **The input join drops 31 authorised products, Agamree among them.** pis joins EMA's documents report to the
  medicines report on `ema_product_number` as written (`pis/src/pis/tasks/ema_product_information.py`, line 72).
  - 4 products carry a trailing space in the documents report (Agamree `"EMEA/H/C/005679 "`, Elucirem, Vueway,
    Hympavzi).
  - 27 have their product-information PDF filed under the number of an earlier refused or withdrawn application of
    the same medicine (Cimzia 000740 refused, authorised as 001037; Mylotarg, Multaq, Liprolog, Vanflyta, Zynyz,
    Roctavian, Eladynos, Eurneffy as "Neffy"…).
  - Strip the number, and when an authorised product has no document under it, join on the EPAR page slug
    (`medicine_url` `…/EPAR/cimzia` to `cimzia-epar-product-information_en.pdf`). That resolves all 31 and changes
    none of the 1,543 already matched. Extracting them costs about $1.
- **Retry failed downloads.** Volibris, Puregon, Qinlock, Zoledronic acid Teva and NovoEight failed on EMA's 429
  throttling after 8 attempts; a retry the next day still got 429 for four (Puregon came through). Retry failures in
  a later pass with a longer wait, or with the incremental download above. Clopidogrel ratiopharm's URL ends in
  `_en.pdf-0`, which `ENGLISH_PDF` rejects: accept a `-<n>` suffix.
- **Split capped pages further.** Tecvayli failed: its half pages still stopped at `max_tokens`. Halve again
  (quarters) when a half caps, to a small depth, before failing the product.
- **Table captions from page text** (D46). About 1,700 product rows on drug-alone labels keep no headline because
  their unstated contexts sit in a combination table that `tableLocation` does not name ("All ADRs/Frequency, Cardiac
  Disorders, Common"), so the block falls back to the page. The PDF names the table every time ("Table 2. ADRs …
  lenalidomide in combination with …", "Table 3: Adverse reactions with cabozantinib in combination with
  nivolumab"). Read the caption above each table from the unit's `page_text`, set the block from it, and type the
  caption like a treatment; that separates combination tables from drug-alone tables with a few combination
  mentions without a count threshold (both count rules leaked 4 in 40 in the post-run sample).
- **Count SmPC starts when pdfium finds none before the first 4.8.** Pomalidomide Teva (EMEA/H/C/006302) reads
  `smpcId` #0 since the faster reading: pdfium missed its "1. NAME OF THE MEDICINAL PRODUCT" on page 1, so its one
  SmPC is numbered from 0 (pages, unit keys and 512 contexts unchanged). Count SmPC starts with pdfplumber on page 1,
  or fall back to it when pdfium finds no start before the first 4.8.

From reading labels:

From reading the full run's semaglutide (Ozempic, Rybelsus, Wegovy, Kayshild, Kyinsu), ivacaftor (Kalydeco,
Orkambi, Symkevi, Kaftrio, Alyftrek), pembrolizumab (Keytruda), tezepelumab (Tezspire) and indacaterol / glycopyrronium
(Onbrez, Ultibro, Seebri) labels against their PDFs (David, 2026-12-14).
Keytruda's three-column Table 2 (monotherapy / with chemotherapy, RT or CRT / with axitinib or lenvatinib) came out
right in about 40 cells checked against the rendered pages, and its footnote of grouped terms (about 135 members) is
complete with the right parents.

- **Keep which rows a fixed combination's table marks as its own.** The CFTR combinations' tables mix rows seen
  with the product (asterisked) with rows from ivacaftor monotherapy and related regimens; the asterisk is lost at
  extraction, so the ear, breast and gynaecomastia rows of ivacaftor alone read as Kaftrio's own. Part A tags
  attribution from the stored text, which no longer holds the marker; the next extraction must keep it.
- **Resolve footnote markers across pages.** Table footnotes are often on the next page, so the reader of the
  cell's page never sees them: Ultibro's footnote 2 (post-marketing) reached dysphonia, on the footnote's page, but
  not angioedema, a page earlier (`unspecified`); footnote 1 ("observed with Ultibro Breezhaler, but not with the
  individual components", glaucoma and pyrexia) has no `source` value at all. Give the reader the section's
  footnotes with every page, and add a provenance value for a combination-only event. The reverse case is the
  largest recall gap of the run: Tecentriq's footnote pages 23 and 89 start mid-list with markers whose rows are on
  the page before ("ac Includes reports of proteinuria, protein urine present…"), so they yield 4 and 16 member rows
  against 223 on page 22, and account for 129 of the 268 events the recall check found missing. Give the reader the
  previous page's marked rows (marker to term) with every footnote page.
- **Normalise population and treatment before merging.** Kalydeco's Rash carries 22 `frequencyByPopulation` entries
  (27 after Part A, which keeps more rates as entries) for about 7 facts ("males 2 to < 6 years, 32.4%" four times in
  different wording); a bare "males" holds both 32.4% and 5.8% from different studies. Keep the study when the label
  names one.
- **Conditions and populations written into the term move to their own fields.** Rybelsus "Hypoglycaemia when used
  with insulin or sulfonylurea" and "…with other oral antidiabetic products" collapsed into one row and the `common`
  one was lost; Wegovy and Kayshild have "Hypoglycaemia / Diabetic retinopathy in patients with type 2 diabetes".
- **Join table cells cut at a page break.** Rybelsus "Gastro-oesophageal" (+ "reflux disease" on the next page),
  Kyinsu "Non-arteritic anterior ischaemic" (+ "optic neuropathy").
- **Collapse term variants within a label.** NAION twice in Ozempic; Kayshild hypoglycaemia four ways; Kalydeco and
  Orkambi "ALT increased" / "Increased ALT" / "Aminotransferase increased" / "Transaminase elevations". Keytruda:
  laboratory names beside table names ("lymphocyte(s) decreased", "bilirubin increased" / "blood bilirubin
  increased"); "severe skin reactions" / "immune-mediated severe skin reactions". Punctuation and the dyspnoea /
  dyspnea spelling are folded since Part A.
- **One rule for compound table terms (D44).** Onbrez and Ultibro split them three ways: "Hyperglycaemia and diabetes
  mellitus" and "Bladder obstruction and urinary retention" give the whole term plus both parts (three rows);
  "Pruritus/rash" gives only the two parts; "Oropharyngeal pain including throat irritation" gives the whole, the
  first part, and "throat irritation" as a manifestation. Thalidomide: "Hearing impaired or deafness" and "Menstrual
  disorders including amenorrhea" give three rows each. Per D44: emit only the parts, each context with the term as
  written and a shared-rate flag that reaches the summary entry; no row for the whole term.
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

Out of scope for now (David, 2026-12-14); kept here for when it comes back.

Codeine, paracetamol, metamizole (Nolotil) and salbutamol (albuterol) are not in the EMA run: they are authorised
nationally (and mutual-recognition / decentralised procedures), not centrally, so EMA publishes no label. Many old,
widely used drugs are in that set. Sources if coverage becomes a priority: national agencies' product databases
(AEMPS CIMA has an open API; BfArM, MHRA/eMC and others), in national languages. Metamizole is not FDA-approved
either, so the FDA plan does not cover it (David, 2026-12-14).

## FDA plan

- Fetch `boxed_warning`, `warnings_and_cautions`, `warnings` with `adverse_reactions` (D28).
- SIDEKICK comparison on shared drugs (D29).
- Decide the ANDA scope (open question): measure how many Rx ingredients (+ route) have ANDA labels but no NDA/BLA label.
