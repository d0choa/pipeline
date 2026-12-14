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

From reading the full run's semaglutide (Ozempic, Rybelsus, Wegovy, Kayshild, Kyinsu) and ivacaftor (Kalydeco,
Orkambi, Symkevi, Kaftrio, Alyftrek) labels against their PDFs (David, 2026-12-14).

- **A row in the product's own table is the product's side effect; provenance is a field, not a filter.** Kyinsu lost
  five table rows (delayed gastric emptying, intestinal obstruction, angioedema, increased lipase, increased amylase)
  footnoted "observed with monotherapy with subcutaneous semaglutide": they were asserted `other_product` and dropped.
  The CFTR combinations' tables mix rows seen with the product (asterisked) with rows from ivacaftor monotherapy and
  related regimens; those were kept, but the asterisk is lost, so the ear, breast and gynaecomastia rows of ivacaftor
  alone look like Kaftrio's own. Keep every table row and record where it was observed (this product, a component
  alone, a related regimen, post-marketing of another product).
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
  "dyspnea".
- **Smaller:** composite-endpoint parts that are procedures kept as symptoms (retinal photocoagulation, intravitreal
  treatment); prose phrases that are not side-effect terms (Orkambi "decline in ppFEV1", "worsening liver function");
  Rybelsus "anti-semaglutide antibodies" kept because the judge cap left it unjudged (Wegovy's was rejected).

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
- **Combination products and ChEMBL**: a combination product maps to several molecules. Use the provenance field
  (next extraction plan) so molecule-level aggregation does not give every component the others' side effects
  (elexacaftor inheriting ivacaftor's gynaecomastia).
- **Ranked list of missing terms for EFO** (D12, D27), by number of products, from the same unmapped set.

## FDA plan

- Fetch `boxed_warning`, `warnings_and_cautions`, `warnings` with `adverse_reactions` (D28).
- SIDEKICK comparison on shared drugs (D29).
- Decide the ANDA scope (open question): measure how many Rx ingredients (+ route) have ANDA labels but no NDA/BLA label.
