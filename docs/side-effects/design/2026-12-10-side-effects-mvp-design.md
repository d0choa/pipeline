# Side effects from EMA labels: MVP design

2026-12-10 · status: approved by David 2026-12-10 · decisions D1–D21 in `../decision-log.md`

## Intent

Open Targets needs an open, current, commercially reusable resource of drug side effects,
to inform target safety (the Platform's "Known safety events", WP3 of OTAR3098) and to give
partners ML-ready data. SIDER is frozen since 2015 and licensed; OnSIDES has no frequencies
and errs; both are bound to MedDRA. LLMs can now read labels well enough to do better, and
to keep the context that changes what a side effect means: how often, at what dose, in which
regimen, in which population.

The MVP extracts side effects from section 4.8 "Undesirable effects" of EMA product
information, with full provenance and a confidence for every row, and publishes them through
the unified pipeline mapped to EFO (effects) and ChEMBL (drugs).

## Goals

1. A **summary layer**: one row per label × side effect, with the label's frequency category,
   a confidence, the EFO mapping (or a flag that there is none) and pointers to the evidence
   (page, verbatim quote). (D8)
2. A **contexts layer**: one row per reported figure (frequency %, prefix, category, grade or
   severity, dose, regimen or arm, population, page, quote), each with its own confidence. It is
   produced from the start but ships only once its scores pass a threshold agreed with David. (D8)
3. Meet the shipping bar on the summary layer: recall ≥ 0.85 and precision ≥ 0.85 against
   adjudicated gold, on all EMA gold labels (the 12 plus about 30, pre-filled ones included).
   TAC 2017 is reported, not gated. Below the bar, quality work continues; nothing ships
   flagged below it. (D10, D18)
4. An evaluation that reruns on demand and reports: strict and lenient event scores,
   frequency category and percentage scored separately, MedDRA concept-level scores where the
   benchmark has MedDRA ids, agreement with OnSIDES, EFO mapping coverage. (D10, D11, D13)
5. Each release: a ranked list of side-effect terms EFO lacks, by number of drugs. (D12)

## Non-goals (MVP)

- FDA labels (second source, after the MVP; D7). TAC 2017 is used as a benchmark only.
- Boxed Warning and Warnings and Precautions sections.
- Side effects from clinical-trial publications (the proposal's other WP1 strand).
- An embedding-based mapping tier, and new EFO terms (the missing-terms list feeds EFO's own work).
- A table parser (D15).
- Platform UI or API changes. The MVP produces release datasets and publishes the summary layer
  through pos (D19); how the Platform shows it is separate work.
- On/off-target flags.

## Anti-goals

- MedDRA ids or names in any staged or released file. (D3, D11)
- Tuning towards OnSIDES or SIDER: they are automated methods with their own errors. (D13)
- Releasing effects that are negated, hypothetical, class effects, animal findings or
  placebo-only as if observed for the drug.
- Releasing a row that cannot be traced to a quote on a page of a named document version.
- LLM calls inside the release pipeline (they stay in staging, as for clinical reports).

## Constraints

- **Licence:** EMA content may be reused, commercially too, with EMA acknowledged as the source
  in every copy. Dataset metadata and documentation carry the acknowledgement and the document URL.
- **LLM access:** Claude through `AnthropicGoogleCloud`, Message Batches only, as
  `clinical-staging-llm@open-targets-eu-dev`. Any single run under $20 needs no approval. (D4)
- **Data location:** `gs://side_effects_staging` (D6). The devbox is for code and small checks;
  bigger jobs run on short-lived VMs, as the staging DAGs do.
- **Repo rules:** `AGENTS.md` and each package's own; pis and pts are Otter task wrappers; the
  release reads staged snapshots pinned in `pis/config.yaml`; dataset models live in
  `datamodels` (a change there bumps pts and pos).

## Approaches considered (D14, D15)

- **A. Parse the PDF, send structured text.** A table-aware parser renders 4.8 as Markdown with
  row and column ids. Gives cell-level provenance; the parser is where the prototype's
  frequencies broke, and we would own it for good.
- **B. Send the 4.8 PDF pages.** Claude reads layout directly; provenance is page + quote.
- **C. Rules for the standard SOC × frequency table, LLM for the rest.** Two code paths;
  weakest exactly where frequencies fail (multi-arm tables).

A bake-off on the 12 gold labels (three runs, about $6.40) chose **B with Haiku 5.5**: events
0.85 / 0.91, categories 0.89 / 0.89, percentages 0.79 / 0.86 (recall / precision), against
0.83 / 0.91, 0.87 / 0.90 and 0.73 / 0.87 for parsed text, and the prototype's 0.86 / 0.79,
0.59 / 0.64 and 0.82 / 0.80. Sonnet 5.5 was no better at fourteen times the cost. Building the
spike's simple text renderer turned up two parser bugs in a day, which is the maintenance cost
B avoids. Details: `../research/2026-12-10-input-bakeoff.md`.

## Design

### 1. Where it runs

The same way the other staging DAGs and the release run (D17): Airflow as in the
`staging-dag-run` and `unified-pipeline-run` skills, each step on a short-lived GCE VM from a
pis or pts image built from a dev version (`make build`). If the fork cannot build and push
images, the builder raises it with David before working around it. The builder lists every
service account that reads or writes `gs://side_effects_staging` (the staging steps, the
release's copy step) and David grants the access.

```
side_effects_staging DAG (new, outside the release, like clinical_staging)
  pis_ema_labels         EMA reports + product-information PDFs  -> gs://side_effects_staging/ema/<staging_version>/input/
  pts_side_effects_ema   units -> Claude batches -> grounding -> agreement -> judge -> layers
                         -> gs://side_effects_staging/ema/<staging_version>/side_effects/<tag>/  (write-once)
unified_pipeline
  pis copies the pinned snapshot (pis/config.yaml), as for clinical_staging
  pts side_effect step: drug and EFO mapping, filters -> side_effect, side_effect_context datasets
                        + missing EFO terms list
evaluation (pts dev dependency group or experiments/, never in an image)
  scores a snapshot against the gold sets and benchmarks
```

Record stores (`gs://side_effects_staging/store/…`) and batch state are shared across staging
versions, so a label whose 4.8 pages have not changed is never paid for twice.

### 2. Intake (`pis_ema_labels`)

- Read the EMA medicines JSON report and the EPAR documents JSON report (both nightly). Keep
  human medicines that are or were authorised and have an English product-information PDF
  (D45): authorised, plus withdrawn, lapsed, expired, revoked and suspended (1,543 authorised and
  384 formerly authorised listed a product-information document on 2026-12-10). Medicines never
  authorised (application withdrawn, refused) are left out: their document is not an approved
  label. Join on `ema_product_number`.
- Download each PDF. Keep per product: product number, medicine name, INN / active substance,
  ATC, generic / biosimilar flags, the document URL, its `last_updated_date`, the medicines
  report's `revision_number`, `medicineStatus` (EMA's `medicine_status`), the authorisation date
  and the end date (EMA's withdrawal / expiry / revocation / lapse date, or the suspension date).
  The status and dates reach `products` and the summary, so users can filter or weight withdrawn
  labels. A withdrawn label stops at its last revision and can lag the current label of the
  same substance; the report gives no withdrawal reason, and many withdrawals are commercial.
- Write the staged copy under the staging version; the PDFs and reports are the record of what
  the date held (EMA keeps no history).

### 3. Units (`pts_side_effects_ema`, step 1)

- A product-information PDF holds one SmPC per strength or form (up to six). Locate every 4.8
  section (heading "4.8 Undesirable effects" to "4.9 Overdose", matched line by line, number and
  title possibly on separate lines).
- **SmPCs with the same 4.8 text are extracted once** (text-layer hash after whitespace
  normalisation); distinct 4.8 sections are each extracted. *(builder's call within this rule)*
- **Label = EMA product** (one PDF, one `ema_product_number`) (D16). Each distinct 4.8
  gets an SmPC id: product number + its position in Annex I + the SmPC's name line (strength
  and form, from its section 1). Contexts carry the SmPC id; the summary merges the product's
  SmPCs into one row per product × effect. When their categories conflict, the summary keeps
  the highest frequency band ("common" over "uncommon") and flags the row
  `category_varies_by_smpc`; the contexts show each SmPC's figure (D16). Every distinct 4.8 is
  extracted in full at first; extracting only the passages that differ is a later saving. The gold covers the
  first SmPC only, so scores are computed on first-SmPC rows.
- A unit is one page of a 4.8 section, cropped to the section, sent as a PDF document block
  with the previous 4.8 page as context ("extract from the last page only"). This is the
  bake-off's unit.
- The unit's key for the record store is a hash of its cropped PDF bytes' text layer plus the
  crop, so the same page in a new document version is not re-extracted unless it changed.

### 4. Extraction

- Claude Haiku 5.5, effort medium, 32k output tokens, structured output. Through the batch
  runner pattern of `clinical_mira/moa/claude.py` (ids recorded before polling, systemic
  failures retried without using an attempt), extended to document blocks.
- **Schema v2** = the prototype's schema (which the gold follows) plus:
  `term_canonical` (a standard clinical phrasing for mapping, as `broader` in the trial
  extraction), `assertion` (`observed`, `negated`, `hypothetical`, `class_effect`, `animal`,
  `placebo_only`), `source` (`clinical_trial`, `postmarketing`, `unspecified`),
  `patient_population`. Every context carries `evidence_quote`.
- The prompt keeps the prototype's rules (they encode the gold's conventions) and adds rules
  for assertion and source. Re-run the 12-label score after any prompt or schema change; it must
  not fall below the bake-off.
- Revision tag as `staged_outputs.py`: model, prompt, schema digest, unit renderer version,
  effort, max tokens.

### 5. Grounding (free)

- Each context's `evidence_quote` must occur in the unit's page text layer (whitespace and
  hyphenation normalised) and contain the event's verbatim name or its main words. Contexts
  that fail are dropped with a `drop_reason` and counted per label; an event with no grounded
  context is dropped. Adapt `clinical_mira/moa/quotes.py`.

### 6. Confidence

- **K = 3** independent Haiku runs per unit (about $0.03 per label in all). An event's
  agreement is the share of runs that extract it on that label (names compared after the
  normalisation the evaluation uses); a category's and a percentage's agreement likewise.
- **Judge** for events with agreement below 1, and for a stratified sample of the rest:
  Sonnet 5.5 (a different model from the extractor), pointwise, given the page: "does the page
  state X as an observed adverse reaction of this medicine, with this frequency?" yes / no /
  unclear. Pattern: `clinical_mira/moa/judge.py`.
- **Published confidence** = a probability calibrated on the gold labels (logistic model over
  agreement, judge verdict, verbalised confidence, table vs prose, assertion), cross-validated
  by label, separately for the summary and contexts layers.
- The release keeps summary rows at or above a confidence threshold chosen on the gold so the
  bar (D10) holds; rows below it stay in the staged output for review.

### 7. Building the layers

- **Contexts:** each grounded context of each run, merged across runs (same event, same
  numbers and words, same regimen and population → one row with its agreement).
- **Summary:** one row per label × event (`assertion = observed`), with:
  - the frequency category stated for it in the tabulated list; if several, the one from the
    main tabulated list, else the most frequent stated *(builder's call, recorded in docs)*;
  - no category when none is stated (never inferred from a %);
  - confidence, page(s) and the best quote.
- Effects the label names only as negated, hypothetical, class, animal or placebo-only are kept
  in the staged output with their assertion and excluded from the release.

### 8. In the unified pipeline

- **Drugs:** ChEMBL EPAR cross-reference first. `ontoma_lut` reads the medicine-name slug
  after `/EPAR/`, not `ema_product_number`, so the join goes product number → EPAR page slug
  (from the medicines report URL) → ChEMBL. Then INN / active-substance names through the drug label lookup used for clinical reports.
  Multi-ingredient products link to each ingredient, marked as from a combination product.
- **Effects:** the existing disease lookup (OnToma lookup tables, `map_entities`) on the
  verbatim name, then on `term_canonical`. Unmapped rows ship, flagged (D12).
- **Outputs:** `side_effect` (summary), with its model in `datamodels`, published through pos
  like the other release datasets: ClickHouse, BigQuery, FTP/AWS, the Croissant descriptor, and
  OpenSearch if the search index should include it (D19). `side_effect_context` is produced in
  the release but gets its datamodel, and so its publication, only once its threshold is agreed:
  datamodels publishes every model it discovers. Plus the missing-terms list (term, number of
  drugs, example quotes). Each row carries EMA product number, SmPC id where relevant, document
  URL and document date. Dataset metadata carries the EMA acknowledgement.

### 9. Evaluation

- **Gold:** the 12 curated labels plus about 30 more (D13), chosen to cover multi-arm oncology
  tables, grade columns, vaccines, paediatric sections, generics and biosimilars. Pre-filled by
  Sonnet 5.5 (not the Haiku extractor, so gold does not inherit its errors), validated by Ines in
  a review view adapted from the prototype's viewer, versioned, each label marked validated or
  pending. The gold gains an `assertion` column that the pre-fill proposes and Ines confirms
  (D20); `source` and `patient_population` are optional. The 12 existing labels get `assertion`
  the same way. This lets the evaluation check that non-observed effects stay out of the release.
- **Scores:** events strict (prototype scorer) and lenient; frequency category and percentage
  scored separately on matched events; four-field tuple for continuity; per-label tables.
  Adjudicated scores: unmatched predictions and unmatched gold items go to the judge; a random
  sample of judge calls is hand-checked by Ines or David; raw and adjudicated both reported.
- **TAC 2017:** the 99 test labels' Adverse Reactions text as text units (same prompt and
  schema), TAC task-3 macro-F1 on positive strings.
- **MedDRA concept level (D11)** *(my call)*: predictions get MedDRA ids only through the
  benchmark's own vocabulary (TAC's and OnSIDES' gold strings with their LLT/PT ids, exact then
  lenient match). No MedDRA or UMLS dictionary is needed, and EFO mapping stays out of the
  extraction score. It measures normalisation within that vocabulary and is labelled as such.
- **Agreement:** OnSIDES EU products by EMA product number; never used to tune.
- **Mapping:** share of distinct and of occurrence-weighted effects mapped, by tier.

### 10. Cost

Extraction: about $0.01 per label per run; K = 3 → about $0.03; 1,540 products → about $50
per full run before deduplication, then only changed pages. Judge on disagreements: estimate
after the first full run. Any single run over $20 needs David's approval (the first full
staging run, about $50, is approved in advance: D21).

## Left to the builder

- Module and step names, file layout, where the evaluation code lives (dependency group or
  `experiments/`).
- Unit details: crop margins, context-page handling at section starts, retry policy.
- The judge prompt and the calibration model's exact features.
- Which ChEMBL lookup tables to reuse for drug names, and how combination products are marked.
- How the review view for Ines works, provided it shows the page next to the pre-filled rows and
  writes the gold CSV format.

## Open, for David

- The contexts layer's shipping threshold (set once the 42-label gold exists).
- How the Platform will present the new datasets (outside the MVP).
- Access grants on `gs://side_effects_staging` for the accounts the builder lists.
