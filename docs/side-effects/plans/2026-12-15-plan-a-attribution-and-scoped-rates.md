# Plan A — Whose side effect it is: attribution and scoped rates

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild the side-effects summary from the stored extractions so that every row says whose side effect it is
and every rate says whose rate it is, then rescore the full EMA run and read 10 labels.

**Architecture:**
- A new module, `side_effects/labels.py`, adds typed columns to each context: regimen type and partners, main
  regimen, attribution, severity scope, subset and comparator flags.
- Two small Claude calls, cached in the record store, feed it: one main-regimen read per product, and a typing pass for
  the treatment strings the rules leave.
- `summary_frame` then only votes and gathers over these columns. `products` gains product-level columns.
- No page is extracted again. The rebuild is one staging DAG run with `logic_version` 6 → 7.

**Tech Stack:** as plan 2e (Python 3.13, polars, pdfplumber, pypdfium2, Otter, Airflow 3, `anthropic[google-cloud]`).

**Spec:** `docs/side-effects/design/2026-12-15-part-a-summary-design.md` (approved 2026-12-15), decisions D40–D43 in
`docs/side-effects/decision-log.md`, the backlog's "Regimens" item (`docs/side-effects/backlog.md`). Prototype of the
regimen rules: `experiments/side_effects/regimens/regimen_rules.py`.

## Global Constraints

- **Plan 1's constraints still hold:**
  - Haiku 5.5 extracts, Sonnet 5.5 judges.
  - Batches only, through `AnthropicGoogleCloud` as `clinical-staging-llm`.
  - No MedDRA in any output.
  - Bucket `gs://side_effects_staging`.
  - Commit prefixes `pts:`, `orchestration:`, `docs:`, `chore:`; no Co-Authored-By line.
  - `--frozen` on every uv command.
- **Budget for the whole plan: under $20 of Claude.** Main-regimen read (Haiku, about 1,005 calls) about $2;
  regimen-typing pass (Haiku) under $2; judge on changed rows under $10 (capped by `max_judge` 2000). Ask David before
  more.
- **No recomputation of extraction records:** `EXTRACT_PROMPT` (`extract_v7`), `EXTRACT_MAX_TOKENS`,
  `EXTRACT_EFFORT` and `UNIT_RENDER_VERSION` do not change.
- **`logic_version` bump:** `staged_outputs.SIDE_EFFECTS_EMA.logic_version` goes 6 → 7, once, in Task 6.
- **Attribution values, exactly:** `product`, `combination`, `component`, `other_product`, `class`.
- **Regimen types, exactly:** `alone`, `combination`, `sequence`, `pooled`, `comparator`, `unstated`.
- **Severity scopes, exactly:** `all`, `grade 3-4`, `grade 3`, `grade 4`, `grade ≥3`, `serious`, `severe`, `fatal`,
  `other`.
- **Default filter:** `attribution = 'product'` (D40). The headline never comes from a severity-restricted rate (D41).
- **Never infer attribution** from other labels; a component or partner only when the label's own text says so.
- **`frequencyByPopulation` keeps its name**; its entries gain fields.
- **Test data:** terms and wordings from the run's own labels (Keytruda, Ibrance, Thalidomide BMS, Kyinsu, Onbrez,
  Afstyla); no invented medical terms.
- **Compute:** this VM does orchestration and light analysis on the local snapshot copy only. The rebuild runs on the
  DAG's VM.
- **Branch:** `se/plan-1` (worktree `.worktrees/se-plan-1`), at `origin/main` after PR 18.
- **Tests:** pts `cd pts && uv run --frozen pytest tests/clinical_mira/side_effects`; experiments
  `cd pts && uv run --frozen pytest ../experiments/side_effects`.
- **Local data:** stored full-run snapshot at `/tmp/claude-1017/s/793619994082/scratchpad/full-snap/` (copy of
  `gs://side_effects_staging/ema/2026-12-10/side_effects/<tag>/`; re-copy from the bucket if the scratchpad is gone).

## Review Focus

1. A product with treatment contexts whose main-regimen read failed or returned nothing must still get a summary: no
   `isMainRegimen`, headline from `pooled` and `unstated` contexts, other regimens scoped (Task 4:
   `test_headline_without_main_regimen_read`).
2. An event with only `other_product` or `class` contexts on every page must stay a row with that attribution and no
   headline from them (Task 4: `test_class_only_event_kept_without_headline`).
3. A row whose contexts are all severity-restricted keeps its entries and has a null headline, not a derived band
   from the Grade 3–4 percentage (Task 4: `test_severity_only_rates_give_no_headline`).
4. Two terms that differ only in apostrophe style or `dyspnoea`/`dyspnea` give one row; two different lab tests must
   not merge ("ALT increased" stays apart from "AST increased") (Task 1: `test_variant_table_never_joins_two_tests`).
5. A product with one active substance must never get `component` (Task 3: `test_single_substance_never_component`).

---

### Task 1: Normalise terms and severity

**Files:**
- Modify: `pts/src/pts/transformers/clinical_mira/side_effects/terms.py`
- Test: `pts/tests/clinical_mira/side_effects/test_terms.py`

**Interfaces:**
- Produces: `event_key(term: str) -> str` (existing, extended); `severity_scope(severity: str | None) -> str`.

- [ ] **Step 1: Write the failing tests**

```python
def test_event_key_folds_apostrophes():
    assert event_key("Sjogren's syndrome") == event_key('Sjogren’s syndrome')

def test_event_key_folds_lab_word_order_variants():
    assert event_key('ALT increased') == event_key('Increased ALT') == event_key('Alanine aminotransferase increased')

def test_variant_table_never_joins_two_tests():
    assert event_key('ALT increased') != event_key('AST increased')
    assert event_key('Neutropenia') != event_key('Neutrophil count decreased')

@pytest.mark.parametrize(('raw', 'scope'), [
    (None, 'all'), ('all grades', 'all'), ('any grade', 'all'), ('G3/4', 'grade 3-4'), ('Grade 3-4', 'grade 3-4'),
    ('grade ≥ 3', 'grade ≥3'), ('Grade 3', 'grade 3'), ('serious', 'serious'), ('severe', 'severe'),
    ('fatal', 'fatal'), ('mild to moderate', 'other'),
])
def test_severity_scope(raw, scope):
    assert severity_scope(raw) == scope
```

- [ ] **Step 2: Run them to see them fail.** `cd pts && uv run --frozen pytest tests/clinical_mira/side_effects/test_terms.py -k "apostrophe or variant or severity" -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Fold `’ ‘ ʼ` to `'` and drop it in `event_key`. Add a small curated table of laboratory
  variants (abbreviation ↔ full name; "increased X" ↔ "X increased") beside `ABBREVIATIONS`; add entries only for
  names seen in the full run's contexts, and never one that joins two different tests or a count with a diagnosis.
  `severity_scope` folds case, spaces, `G`/`Grade`, `/` and `-`; anything unmatched is `other`.
- [ ] **Step 4: Check on the stored run.** A short script (not committed) counts summary rows of the stored snapshot
  before and after the new `event_key`: report the number of merges and list the 30 largest. Every merge must be the
  same concept; drop table entries that are not.
- [ ] **Step 5: Run the tests; they pass.** Then the whole `tests/clinical_mira/side_effects` suite.
- [ ] **Step 6: Commit** `pts: side effects fold apostrophes and lab variants in event keys, fold severity scopes`.

### Task 2: Type regimens by rules

**Files:**
- Create: `pts/src/pts/transformers/clinical_mira/side_effects/regimens.py`
- Test: `pts/tests/clinical_mira/side_effects/test_regimens.py`

**Interfaces:**
- Consumes: nothing new.
- Produces: `type_regimen(treatment: str | None, substances: list[str]) -> tuple[str, list[str]] | None`. It returns
  `(regimenType, sorted canonical partners)`, or `None` when the rules cannot decide (sent to the model in Task 3).
  Also `canonical_partner(name: str) -> str`.

- [ ] **Step 1: Write the failing tests.** Wordings from the stored Keytruda, Ibrance and Thalidomide contexts:

```python
@pytest.mark.parametrize(('text', 'expected'), [
    (None, ('unstated', [])),
    ('monotherapy', ('alone', [])),
    ('pembrolizumab monotherapy', ('alone', [])),
    ('in combination with axitinib', ('combination', ['axitinib'])),
    ('in combination with letrozole or fulvestrant', ('combination', ['fulvestrant', 'letrozole'])),
    ('with dexamethasone', ('combination', ['dexamethasone'])),
    ('placebo', ('comparator', [])),
])
def test_type_regimen(text, expected):
    assert type_regimen(text, ['pembrolizumab']) == expected

def test_own_substance_is_not_a_partner():
    assert type_regimen('palbociclib plus letrozole', ['palbociclib']) == ('combination', ['letrozole'])

def test_undecided_wording_returns_none():
    assert type_regimen('with chemotherapy, RT or CRT', ['pembrolizumab']) is None
```

- [ ] **Step 2: Run them; they fail.**
- [ ] **Step 3: Implement.** Port the classifier in `experiments/side_effects/regimens/regimen_rules.py` (`regimen()`),
  without its Keytruda-only partner map. Partners are drug names found by pattern after "with", "plus", "+" and
  "in combination with", lower-cased, with the product's own substances removed. Return `None` for class words
  ("chemotherapy", "endocrine therapy", "RT", "CRT") and for anything the patterns do not cover, rather than guessing.
- [ ] **Step 4: Measure coverage.** On the stored contexts, report the share of the 4,332 distinct
  `treatmentDescription` strings the rules type, and the number of `(product, string)` pairs left as `None`. That number
  sizes Task 3's typing pass.
- [ ] **Step 5: Run the tests; they pass. Commit** `pts: side effects type regimens by rules`.

### Task 3: Main-regimen read and typing pass (the Claude calls)

**Files:**
- Create: `pts/src/pts/transformers/clinical_mira/side_effects/prompts/main_regimen.txt`, `prompts/regimen_type.txt`
- Modify: `side_effects/schemas.py` (two response models), `side_effects/regimens.py`
- Test: `pts/tests/clinical_mira/side_effects/test_regimens.py`

**Interfaces:**
- Consumes: `run_records(...)` from `side_effects/extract.py` (as `judge()` uses it), `Unit`, `type_regimen`.
- Produces:
  - `MainRegimen(BaseModel)`: `has_drug_alone_data: bool`, `main_regimen: str | None`, `partners: list[str]`,
    `regimen_columns: list[str]`.
  - `RegimenType(BaseModel)`: `regimen_type: Literal[<the six types>]`, `partners: list[str]`.
  - `read_main_regimens(units, products, *, store_uri, snapshot, config, client=None) -> pl.DataFrame`. One row per
    product: `emaProductNumber`, `hasDrugAloneData`, `studiedWith`, `studiedWithPartners`, `regimenColumns`,
    `regimenReadError`.
  - `type_regimens(contexts, products, *, store_uri, snapshot, config, client=None) -> pl.DataFrame`. One row per
    `(emaProductNumber, treatmentDescription)`: `regimenType`, `regimenPartners`.

- [ ] **Step 1: Write the failing tests**, with a fake client as in `test_judge.py`:
  - `test_main_regimen_read_only_for_products_with_treatments`: a product with no treatment context sends no request.
  - `test_main_regimen_input_is_first_unit_and_table_units`: the request holds the `page_text` of the product's first
    unit and of its units with a table.
  - `test_studied_with_null_when_drug_alone_data`: `has_drug_alone_data` true gives null `studiedWith`.
  - `test_failed_read_leaves_error_not_raise`: a failed request gives `regimenReadError` and null fields.
  - `test_typing_pass_only_for_rule_misses`: strings `type_regimen` decides send no request.
  - `test_records_reused`: a second call with the same store sends nothing.
- [ ] **Step 2: Run them; they fail.**
- [ ] **Step 3: Write the prompts.** `main_regimen.txt`: given section 4.8's opening page and its table pages, say
  whether the label gives rates for the drug alone; if not, the regimen its rates are for (from the opening or the
  table caption, never by counting mentions), with partner drug names. `regimen_type.txt`: type one treatment string
  of a product with known active substances into the six types and name partners. Both are Haiku 5.5, effort low,
  small `max_tokens`. The revision covers model, prompt text and schema, as in `judge_revision`.
- [ ] **Step 4: Implement** both functions with `run_records`, batch names
  `side_effects_regimen-{snapshot}-{revision[:16]}` and `side_effects_regtype-…`.
- [ ] **Step 5: Run the tests; they pass. Commit** `pts: side effects read the main regimen and type leftover regimens with Haiku`.

### Task 4: Label contexts and rebuild the summary

**Files:**
- Create: `pts/src/pts/transformers/clinical_mira/side_effects/labels.py`
- Modify: `side_effects/layers.py` (`summary_frame`, `_population_entries`, `_observed_pages`, `_POPULATION_ENTRY`;
  `_subset` and `_comparator` move to `labels.py`)
- Test: `pts/tests/clinical_mira/side_effects/test_labels.py`, `test_layers.py`

**Interfaces:**
- Consumes: `severity_scope`, `type_regimen`, the two frames of Task 3.
- Produces:
  - `label_contexts(contexts: pl.DataFrame, products: pl.DataFrame, regimens: pl.DataFrame, typed: pl.DataFrame) -> pl.DataFrame`.
    It adds `regimenType`, `regimenPartners`, `isMainRegimen`, `severityScope`, `isSubset`, `isComparator`,
    `attribution`, `populationKey` and `treatmentKey`. `products` must hold `activeSubstances` (Task 6 adds it; tests
    build it).
  - `summary_frame(contexts, products)`: it reads the labelled contexts and adds the row columns `attribution` and
    `frequencyCategoryRegimen`. `_POPULATION_ENTRY` gains `regimenType`, `regimenPartners`, `source`, `dose`,
    `doseUnit`, `severityScope` and `attribution`.

The rules are those of the design's "Labelled contexts" and "Summary" sections; follow them exactly. Order of the
headline steps: drug-alone data, then main regimen, then another regimen's band scoped, never 4 (design list).

- [ ] **Step 1: Write the failing tests.** Small frames built from the labels named; each asserts one rule:
  - `test_keytruda_headline_from_alone_column`: neutropenia `alone` common and `combination` (chemotherapy) very
    common gives headline `common` and `frequencyCategoryRegimen` null.
  - `test_combination_only_event_scoped`: febrile neutropenia with only chemotherapy contexts gives
    `attribution` `combination`, headline `very common`, `frequencyCategoryRegimen` naming the regimen.
  - `test_unstated_votes_only_without_combination`: Keytruda "immune-mediated severe skin reactions", unstated
    contexts only, gives `common`, `attribution` `product`.
  - `test_ibrance_main_regimen_counts_as_drug`: `studiedWith` "with letrozole or fulvestrant"; a lab row whose
    treatment is that column heading gives `very common`, scope null.
  - `test_thalidomide_dexamethasone_scoped`: MPT main; fatigue only "with dexamethasone" gives
    `attribution` `combination`, scope "with dexamethasone"; syncope named by the main regimen without a band takes the
    dexamethasone band, scoped.
  - `test_headline_without_main_regimen_read` (Review Focus 1).
  - `test_kyinsu_component`: Kyinsu (`insulin icodec; semaglutide`), an `other_product` context quoting "observed
    with monotherapy with subcutaneous semaglutide" gives `component`, and the row is kept.
  - `test_single_substance_never_component` (Review Focus 5).
  - `test_class_only_event_kept_without_headline` (Review Focus 2): Afstyla anaphylaxis, `class_effect` only.
  - `test_severity_only_rates_give_no_headline` (Review Focus 3): Keytruda lymphocytes decreased, Grade 3-4 9.9% alone
    and 31.7% with chemotherapy: headline null, two entries with `severityScope` `grade 3-4`.
  - `test_manifestation_takes_parent_attribution`.
  - `test_product_wins_row_attribution`: a row with one `product` page and two `other_product` pages is `product`.
  - `test_onbrez_dose_only_band_not_headline`: tremor `common` only with dose 600 gives a null headline and an
    entry carrying the dose.
  - `test_compound_term_becomes_grouping`: Onbrez "Hyperglycaemia and diabetes mellitus" with both parts as rows of
    the same table on the page gives the whole `eventRole` `grouping` and the parts `reaction` with the table's band;
    no new row.
  - The existing `test_summary_*` tests keep passing on frames whose contexts are all `product` and `unstated`.
- [ ] **Step 2: Run them; they fail.**
- [ ] **Step 3: Implement `labels.py`**, one function per column, composed in `label_contexts`.
- [ ] **Step 4: Rework `summary_frame`.** The page vote in `_observed_pages` now sets each page's attribution and
  drops nothing for `class_effect` or `other_product`. `negated`, `hypothetical`, `placebo_only` and `animal` stay
  out. Update the docstrings to the new rules.
- [ ] **Step 5: Run the side-effects suite; it passes. Commit** `pts: side effects label contexts and say whose each summary row and rate is (D40-D43)`.

### Task 5: Check the rules on the stored full run

**Files:**
- Create: `experiments/side_effects/partA/rebuild_local.py` (labels and summary from the stored snapshot) and
  `experiments/side_effects/partA/checks.py` (the acceptance table)

**Interfaces:**
- Consumes: `label_contexts`, `summary_frame`, the record store for Task 3's outputs (read-only; when a product has no
  stored read yet, run the step's Task 3 calls on the products named below only, about $0.10).

- [ ] **Step 1:** `rebuild_local.py SNAP OUT [--products ...]` writes `OUT/summary.parquet` and
  `OUT/contexts.parquet` from the stored snapshot. Units for the main-regimen read come from reading only the named
  products' PDFs (`gs://side_effects_staging/ema/2026-12-10/input/ema/pdf/`).
- [ ] **Step 2:** Run it for Keytruda (EMEA/H/C/003820), Ibrance (003853), Palbociclib Viatris (006624), Thalidomide
  BMS (000823), Thalidomide Lipomed (005715), Kyinsu, Onbrez, Afstyla and Kalydeco. `checks.py` prints the design's
  acceptance rows that need only these products: Keytruda 106 of 106 against the alone column (the prototype's list in
  `regimen_rules.py`), Ibrance lab rows, Thalidomide's 15 scoped events and `studiedWith`, Kyinsu's five `component`
  rows, Keytruda lymphocytes decreased, one Sjogren's row.
- [ ] **Step 3:** Every row of the stored summary for these products maps to a row of the new one (by the new
  `event_key`), under some attribution. List any that does not; each is a bug to fix in Task 4 before going on.
- [ ] **Step 4: Commit** `chore: side effects Part A local rebuild and checks`. Record the output in the ledger.

### Task 6: Wire into the step and the snapshot

**Files:**
- Modify: `pts/src/pts/transformers/clinical_mira/side_effects_ema.py`, `staged_outputs.py`
- Test: `pts/tests/clinical_mira/side_effects/test_side_effects_ema.py`

**Interfaces:**
- Produces: `products` gains `activeSubstances` (`inn` split on `;` and ` / `, stripped), `combinationProduct`
  (more than one), `hasDrugAloneData`, `studiedWith`, `studiedWithPartners`, `regimenColumns`, `regimenReadError`.
  `contexts` is the labelled frame. `summary` gains `attribution`, `frequencyCategoryRegimen` and a filled
  `confidence` (Task 8). Metadata `counts` gains `regimen_reads`, `regimen_types` and `by_attribution`, and the metadata names the default
  filter (`attribution = product`).

- [ ] **Step 1: Write the failing tests:** `test_snapshot_products_have_substances_and_combination_flag` (Ultibro's
  `indacaterol; glycopyrronium` gives two and true), `test_regimen_calls_run_after_contexts_before_summary` (fake
  client; order of batch names), `test_rerun_pays_nothing` (second run sends no request), and
  `test_logic_version_is_7`.
- [ ] **Step 2: Run them; they fail.**
- [ ] **Step 3: Implement.** In `stage_side_effects`, after `grounded_frames`: `read_main_regimens` → `type_regimens` →
  `label_contexts` → `summary_frame(contexts, products)` → judge, as now. Bump `logic_version` to 7.
- [ ] **Step 4: Run pts tests and `make lint-pts`; they pass. Commit** `pts: side effects stage labelled contexts and product regimen columns`.

### Task 7: Evaluation fixes and the full-run scorers

**Files:**
- Create: `experiments/side_effects/fullrun/score_onsides.py` and `score_gold.py`, from the scratchpad scripts
  `/tmp/claude-1017/s/793619994082/scratchpad/onscmp/score_full_ev.py` and `…/goldcmp/score_full.py`, made
  path-independent (arguments, no `sys.path` into a worktree)
- Modify: `experiments/side_effects/onsides/run_onsides.py` (line 256: `majority` filters on `eventAgreement`),
  `run_onsides.py` cleaning (drop annotations not found as a phrase in the label text)
- Test: `experiments/side_effects/onsides/test_run_onsides.py`, `experiments/side_effects/fullrun/test_score.py`

- [ ] **Step 1: Tests:** `test_majority_uses_event_agreement` (Sylvant rash: three contexts at 1/3, event agreement 1,
  kept); `test_garbled_annotation_dropped` ("disordersdiarrhoea" not in the text, dropped);
  `test_changed_label_scored_apart` (an annotated label whose product's SmPC set changed, listed apart, not pooled);
  `test_default_filter_applies_to_summary` (a `combination` row is out of the default arm, in the full arm).
- [ ] **Step 2: Implement.** The full-run scorers read the `summary` table (rows, `attribution`) with two arms, full
  and default (`attribution = product`). A snapshot without `attribution` reads as all `product`. Iasibon is the
  changed label (list in a constant with the reason).
- [ ] **Step 3: Baseline.** Score today's full-run snapshot with the fixed scorers; write the numbers to the ledger.
  They are the "not worse than" gates of Task 10.
- [ ] **Step 4: Run experiments tests; they pass. Commit** `chore: side effects OnSIDES scoring fixes and full-run scorers`.

### Task 8: First confidence

**Files:**
- Create: `experiments/side_effects/confidence/fit.py`, `test_fit.py`
- Modify: `side_effects/layers.py` (apply), `pts/config.yaml` (coefficients under `side_effects_ema` settings),
  `side_effects_ema.py` (settings field `confidence_model: dict[str, float]`)

**Interfaces:**
- Produces: `confidence_features(summary: pl.DataFrame, contexts: pl.DataFrame) -> pl.DataFrame`, in `layers.py`,
  shared by the fit and the step. Features: `agreement`, `tableContext`, `eventRole` (one-hot), any context
  `quoteFromPage`, `n_pages`. `apply_confidence(summary, coefficients) -> summary` sets `confidence` in [0, 1].

- [ ] **Step 1: Tests:** `test_confidence_in_unit_interval`; `test_higher_agreement_raises_confidence` (with a
  positive agreement coefficient); `test_fit_groups_folds_by_label` (no product in both train and test of a fold).
- [ ] **Step 2: Fit** on the stored full-run summary (old snapshot; every row counts as `product`). Labels: a row is
  true when it matches an OnSIDES annotation (136 labels, fixed scorer of Task 7) or a gold row (8 medicines); rows
  of those labels not matched are false. Logistic regression with 5-fold cross-validation grouped by product, plain
  numpy (no new dependency). Report AUC and precision per confidence decile on the held-out folds, and against the
  judge's verdicts.
- [ ] **Step 3:** Coefficients go to `pts/config.yaml`; `summary_frame` applies them. **Commit**
  `pts: side effects first confidence from agreement, table, role, quote and pages`.

### Task 9: Sample run, then the full rebuild

Uses the `staging-dag-run` skill and `dag.partial_subset` for the pts tasks only (memory: `dag.test` skipping).

- [ ] **Step 1:** Build a dev image of pts (`uv --directory pts version <base>.dev<N>`, `make build` in `pts/`).
- [ ] **Step 2:** Run `side_effects_sample` (100 products). Expect no extraction calls, about 60 main-regimen reads,
  the typing pass, the judge on changed rows. Check cost against the batch report: stop and ask David if the sample
  costs more than $2.
- [ ] **Step 3:** Run `side_effects_staging` over the full manifest. Expect about 4.5 hours of reading, about 1,005
  main-regimen reads, judge capped at 2000. Copy the new snapshot locally.
- [ ] **Step 4:** Record tag, counts and cost in the ledger.

### Task 10: Rescore, read, write up

**Files:**
- Create: `docs/side-effects/research/2026-12-16-part-a-rebuild.md` and its appendix folder
- Modify: `docs/side-effects/backlog.md`, `docs/side-effects/progress.md`; the findings artifact
  `4b21ff42-38e2-4557-b913-186ba6fe293b` (public: `shared_live` "public", `artifact_title` "Side effects from drug
  labels")

- [ ] **Step 1:** Run `checks.py` on the new snapshot: the design's whole acceptance table, with the full-table gates
  against Task 7's baseline. Any gate that fails stops here and goes to David with the numbers.
- [ ] **Step 2:** Score the default view beside it; list the recall it drops by attribution.
- [ ] **Step 3:** Two Opus readers read the 10 labels (Keytruda, Ibrance, Thalidomide BMS, Kyinsu, Kaftrio, Onbrez,
  Ultibro, Afstyla, Kalydeco, Rybelsus) against their PDFs, as in plan 2d's reading batches.
- [ ] **Step 4:** Write the research note; move the done items out of the backlog; update the artifact (a Part A
  section and the headline numbers). **Commit** `docs: side effects Part A rebuild, scores and readings`; PR to the
  fork's main and merge.
