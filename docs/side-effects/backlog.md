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

## FDA plan

- Fetch `boxed_warning`, `warnings_and_cautions`, `warnings` with `adverse_reactions` (D28).
- SIDEKICK comparison on shared drugs (D29).
- Decide the ANDA scope (open question): measure how many Rx ingredients (+ route) have ANDA labels but no NDA/BLA label.
