# Plan 1 of 3 — EMA side-effect staging extraction

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A `side_effects_staging` DAG that downloads EMA product information, extracts side
effects from every distinct section 4.8 with Claude Haiku 5.5 (three runs, PDF pages), grounds and
merges them, judges disagreements, and publishes a write-once, revision-tagged snapshot with a
summary and a contexts table.

**Architecture:** A new pis task fetches the EMA reports and PDFs. A new pts transformer,
`clinical_mira.side_effects_ema`, cuts each 4.8 into page units, sends them through the existing
batch runner and record store (extended to PDF document blocks), and builds the two layers. A
new DAG reuses the `clinical_staging` DAG shape with its own config file.

**Tech Stack:** Python 3.13, polars, pydantic, Otter (pis/pts tasks), pdfplumber and pypdfium2
(both already locked in pts), `anthropic[google-cloud]` (pts `llm` extra), Airflow 3.

**Spec:** `docs/side-effects/design/2026-12-10-side-effects-mvp-design.md` (decisions in
`docs/side-effects/decision-log.md`). Spike to port from:
`experiments/side_effects/bakeoff/{prepare,run}.py`.

**Plans 2 and 3** (written after this one lands): evaluation and gold (scorer, adjudication,
calibration, review view, TAC); release integration (mapping, datamodel, pts release step, pos).

## Global Constraints

- Extraction model `claude-haiku-5-5`, effort `medium`, `max_tokens` 32000, K = 3 runs; judge model `claude-sonnet-5-5`.
- Claude only through Message Batches with `AnthropicGoogleCloud`, as `clinical-staging-llm@open-targets-eu-dev.iam.gserviceaccount.com` (D4).
- No MedDRA ids or names in any staged file (D3, D11).
- Data lives in `gs://side_effects_staging` (D6): store at `gs://side_effects_staging/store`, versions at `gs://side_effects_staging/ema/<staging_version>`.
- Every staged row carries `emaProductNumber`, `smpcId`, `documentUrl`, `documentDate`, `page` and `evidenceQuote`; snapshot metadata carries `"attribution": "Source: European Medicines Agency (EMA), https://www.ema.europa.eu"`.
- No new locked package: PDF reading with pdfplumber, cropping and slicing with pypdfium2 (pymupdf is AGPL and not used). pypdfium2 is locked only as pdfplumber's dependency, so Task 2 declares it in `pts/pyproject.toml` at the locked version and relocks with the pinned uv (`uvx uv@<pin> lock`).
- Run tests and lint with `--frozen` from the package directory (`uv run --frozen pytest …`); run `make dev-pts` / `make dev-pis` / `make dev-orchestration` first in a fresh worktree.
- Commit messages start with the package name (`pts: …`, `pis: …`, `orchestration: …`); no Co-Authored-By lines (user's global rule).
- Single runs over $20 need David's approval, except the first full EMA staging run (about $50, approved: D21).

## Review Focus

1. A PDF with no text layer, or no "4.8 Undesirable effects" heading, is recorded as `no_section` for that product and the run carries on (Task 2: `test_units_pdf_without_section`).
2. A 4.8 whose "4.9" heading is missing (malformed PDF) stops at the next SmPC's "1. NAME OF THE MEDICINAL PRODUCT" or after 15 pages, never runs into the next SmPC (Task 2: `test_section_stops_at_next_smpc`).
3. EMA document URLs that are not PDFs (`.xls`, `.pdf-0`) or not English are skipped and counted, not downloaded (Task 1: `test_select_products_filters_bad_urls`).
4. Quotes with ligatures, curly quotes, soft hyphens or line-break hyphenation still ground against the page text (Task 5: `test_ground_normalises_typography`).
5. A page whose only text is the "Reporting of suspected adverse reactions" boilerplate yields no events and no error (Task 7: `test_layers_empty_unit`).

---

### Task 1: pis task that fetches EMA product information

**Files:**
- Create: `pis/src/pis/tasks/ema_product_information.py`
- Modify: `pis/config.yaml` (new step `side_effects_ema`)
- Test: `pis/tests/test_ema_product_information.py`

**Interfaces:**
- Produces: under the step's release URI, `input/ema/medicines.json`, `input/ema/documents.json`,
  `input/ema/pdf/<ema_product_number with / replaced by _>.pdf`, and `input/ema/manifest.parquet` with columns
  `emaProductNumber: str, medicineName: str, activeSubstance: str, inn: str, atc: str, generic: bool,
  biosimilar: bool, documentUrl: str, documentDate: date, revisionNumber: int, pdfPath: str, status: str`
  (`status` ∈ `downloaded`, `skipped_url`, `failed`).
- Pure function `select_products(medicines: pl.DataFrame, documents: pl.DataFrame) -> pl.DataFrame` (manifest rows before download).

- [ ] **Step 1: Write the failing tests**

```python
def test_select_products_keeps_authorised_human_with_pi():
    # medicines: 3 rows (human authorised, human withdrawn, veterinary); documents: PI for all
    out = select_products(medicines, documents)
    assert out['emaProductNumber'].to_list() == ['EMEA/H/C/000001']
    assert out['documentUrl'][0].endswith('-epar-product-information_en.pdf')

def test_select_products_filters_bad_urls():
    # PI document_url values: '..._en.pdf-0', '..._en.xls', '..._de.pdf'
    out = select_products(medicines, documents)
    assert out.filter(pl.col('status') == 'skipped_url').height == 3
```

Fixtures are small inline frames with the JSON reports' field names (`ema_product_number`, `category`,
`medicine_status`, `type`, `document_url`, `last_updated_date`, `revision_number`, `inn_common_name`,
`active_substance`, `atc_code_human`, `generic`, `biosimilar`; check the live reports for exact names
before writing fixtures).

- [ ] **Step 2: Run them to verify they fail** — `cd pis && uv run --frozen pytest tests/test_ema_product_information.py -v` → FAIL (module not found).
- [ ] **Step 3: Implement `select_products` and an Otter `Task` `EmaProductInformation(spec: EmaProductInformationSpec)`** with spec fields `medicines_url: str`, `documents_url: str`, `destination: str`, `max_concurrency: int = 8`, following `spreadsheet_download.py`'s shape. It downloads both JSON reports, writes them, selects products, downloads PDFs (retrying 3 times, `status='failed'` after), and writes the manifest.
- [ ] **Step 4: Add the step to `pis/config.yaml`:**

```yaml
  side_effects_ema:
    - name: ema_product_information side effects
      medicines_url: https://www.ema.europa.eu/en/documents/report/medicines-output-medicines_json-report_en.json
      documents_url: https://www.ema.europa.eu/en/documents/report/documents-output-epar_documents_json-report_en.json
      destination: input/ema
```

- [ ] **Step 5: Run tests** → PASS; `uv run --frozen ruff check && uv run --frozen ty check` → clean.
- [ ] **Step 6: Commit** — `pis: fetch EMA product information for side-effect staging`

### Task 2: Units — locate every 4.8, crop its pages

**Files:**
- Create: `pts/src/pts/transformers/clinical_mira/side_effects/__init__.py`, `.../side_effects/units.py`
- Create fixture: `pts/tests/clinical_mira/side_effects/fixtures/vaxchora_4_8.pdf` (pages 1–6 of the Vaxchora PI, sliced with pypdfium2; EMA reuse with acknowledgement, noted in a `README` beside it) and `two_smpcs.pdf` (the first SmPC's 4.8 pages of two Xarelto SmPCs)
- Test: `pts/tests/clinical_mira/side_effects/test_units.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class Section: smpc_index: int; smpc_name: str; pages: list[tuple[int, tuple[float, float, float, float]]]; text: str` (page index, crop box in PDF points; `text` = normalised 4.8 text).
  - `@dataclass(frozen=True) class Unit: unit_key: str; ema_product_number: str; smpc_id: str; page: int; pdf: bytes; page_text: str; has_context: bool`.
  - `find_sections(pdf: bytes) -> list[Section]`
  - `distinct_sections(sections: list[Section]) -> list[Section]` (drops sections whose `text` equals an earlier one's)
  - `build_units(pdf: bytes, ema_product_number: str) -> list[Unit]`
  - `UNIT_RENDER_VERSION = 1`
- `smpc_id` = `f'{ema_product_number}#{smpc_index}'`; `unit_key` = sha256 of `f'{UNIT_RENDER_VERSION}|{page_text}|{crop box}|{context page_text}'`.

- [ ] **Step 1: Write the failing tests**

```python
def test_find_sections_vaxchora():
    sections = find_sections(read('vaxchora_4_8.pdf'))
    assert len(sections) == 1 and sections[0].smpc_name.startswith('Vaxchora')
    assert 'Undesirable effects' not in sections[0].text.split('\n')[0][20:]  # starts at the heading
    assert 'Overdose' not in sections[0].text

def test_heading_split_over_two_lines(): ...  # "4.9" and "Overdose" as separate lines → found (spike bug)
def test_section_stops_at_next_smpc(): ...     # 4.9 removed from first SmPC → stops before second SmPC's "1. NAME"
def test_units_pdf_without_section():
    assert build_units(read('no_section.pdf'), 'EMEA/H/C/1') == []
def test_distinct_sections_two_smpcs():
    assert len(distinct_sections(find_sections(read('two_smpcs.pdf')))) == 2
def test_build_units_context_page():
    units = build_units(read('vaxchora_4_8.pdf'), 'EMEA/H/C/003876')
    assert [u.has_context for u in units] == [False] + [True] * (len(units) - 1)
    assert all(u.pdf.startswith(b'%PDF') for u in units)
    assert len({u.unit_key for u in units}) == len(units)
```

- [ ] **Step 2: Run** `cd pts && uv run --frozen pytest tests/clinical_mira/side_effects/test_units.py -v` → FAIL.
- [ ] **Step 3: Implement** with pdfplumber `extract_text_lines()` for headings (match each line, and each line joined to the next, against `^4\.8\.?\s+Undesirable\s+effects` and `^4\.9\.?\s+Overdos`; SmPC starts at `^1\.\s+NAME OF THE MEDICINAL PRODUCT`, its name is the next non-empty line) and pypdfium2 to copy pages and set the crop box (`PdfDocument.new()`, `import_pages`, `page.set_cropbox`). Text normalisation: NFKC, soft hyphen removed, whitespace collapsed. Port the logic of `experiments/side_effects/bakeoff/prepare.py::locate`, with the line-level fixes.
- [ ] **Step 4: Run tests** → PASS.
- [ ] **Step 5: Commit** — `pts: cut EMA section 4.8 into cropped page units`

### Task 3: Batch runner takes document blocks

**Files:**
- Modify: `pts/src/pts/transformers/clinical_mira/moa/claude.py` (`_params`, `run_batch_cached`)
- Test: `pts/tests/clinical_mira/moa/test_claude.py` (extend the existing fake-client tests)

**Interfaces:**
- Produces: `run_batch_cached(requests, *, …, contents: dict[str, list[dict]] | None = None)` — when `contents` has a request id, the message content is `contents[request_id]` (blocks) instead of the request's text; the cache key is still built from the request's text (pass the unit key as the text). All other behaviour unchanged.

- [ ] **Step 1: Failing test** `test_document_blocks_sent_and_cached`: fake client records params; one request `('u1', 'key-1')` with `contents={'u1': [doc_block, text_block]}` → sent `messages[0]['content'] == [doc_block, text_block]`; a second call with the same args sends nothing (cache hit).
- [ ] **Step 2: Run** `uv run --frozen pytest tests/clinical_mira/moa/test_claude.py -v` → the new test FAILs.
- [ ] **Step 3: Implement** the `contents` parameter.
- [ ] **Step 4: Run the whole `tests/clinical_mira` suite** → PASS (no regressions in callers).
- [ ] **Step 5: Commit** — `pts: let the Claude batch runner send document blocks`

### Task 4: Schema v2 and prompt

**Files:**
- Create: `pts/src/pts/transformers/clinical_mira/side_effects/schemas.py`, `.../side_effects/prompts/extract_v2.txt`, `.../side_effects/prompts/judge.txt`
- Test: `pts/tests/clinical_mira/side_effects/test_schemas.py`

**Interfaces:**
- Produces pydantic models: `SideEffectContext` (the prototype's `AdverseEventContext` fields — `frequency_percent`, `frequency_prefix`, `frequency_unit`, `frequency_word`, `severity`, `dose`, `dose_unit`, `treatment_description`, `table_location`, `evidence_quote` — plus `patient_population: str | None`, `source: Literal['clinical_trial','postmarketing','unspecified']`), `SideEffect(adverse_event: str, term_canonical: str | None, assertion: Literal['observed','negated','hypothetical','class_effect','animal','placebo_only'], contexts: list[SideEffectContext])`, `SideEffectExtraction(adverse_events: list[SideEffect])`; `JudgeVerdict(verdict: Literal['yes','no','unclear'], reason: str)`.
- Copy the prototype's field descriptions verbatim (`work/side-effects/raw/safety2_archive/safety2/src/safety2/adverse_event_schema.py`, also in `experiments/side_effects/bakeoff/schema.py`); they encode the gold's conventions.
- `extract_v2.txt` = the prototype prompt (`experiments/side_effects/bakeoff/system_prompt.txt`) plus rules: set `assertion` (definitions as in the schema), set `source` from the subsection (post-marketing lists → `postmarketing`), excipients and the treated indication are not adverse events.

- [ ] **Step 1: Failing tests** `test_schema_is_structured_output_ready` (`patch_schema(SideEffectExtraction.model_json_schema())` has `additionalProperties: false` on every object) and `test_prompt_mentions_assertion_values` (each `assertion` literal appears in the prompt).
- [ ] **Step 2–4:** run → FAIL, implement, run → PASS.
- [ ] **Step 5: Commit** — `pts: side-effect extraction schema v2 and prompts`

### Task 5: Grounding

**Files:**
- Create: `pts/src/pts/transformers/clinical_mira/side_effects/grounding.py`
- Test: `pts/tests/clinical_mira/side_effects/test_grounding.py`

**Interfaces:**
- Produces: `normalise(text: str) -> str` (NFKC, curly quotes → straight, soft hyphens dropped, `-\n` joins, whitespace collapsed, lowercase) and `ground(event: str, quote: str | None, page_text: str) -> str | None` returning `None` when grounded or a drop reason: `'no_quote'`, `'quote_not_on_page'`, `'event_not_in_quote'`. Event-in-quote passes when the normalised event, or every word of it longer than 3 letters, occurs in the normalised quote.

- [ ] **Step 1: Failing tests:**

```python
def test_ground_ok():
    assert ground('Nausea', 'Very common: nausea, vomiting', PAGE) is None
def test_ground_quote_not_on_page():
    assert ground('Nausea', 'nausea was frequent', PAGE) == 'quote_not_on_page'
def test_ground_event_not_in_quote():
    assert ground('Headache', 'Very common: nausea, vomiting', PAGE) == 'event_not_in_quote'
def test_ground_normalises_typography():
    page = 'Patient’s ﬂushing and hyper-\ntension'
    assert ground('flushing', "Patient's flushing and hypertension", page) is None
```

- [ ] **Step 2–4:** run → FAIL, implement, run → PASS.
- [ ] **Step 5: Commit** — `pts: ground side-effect quotes against the page text`

### Task 6: Extraction runs through the record store

**Files:**
- Create: `pts/src/pts/transformers/clinical_mira/side_effects/extract.py`
- Test: `pts/tests/clinical_mira/side_effects/test_extract.py`

**Interfaces:**
- Consumes: `Unit` (Task 2), `run_batch_cached(…, contents=…)` (Task 3), `SideEffectExtraction` (Task 4), `map_texts` from `record_store.py`.
- Produces: `extract_units(units: list[Unit], *, run: int, store_uri: str, snapshot: str, config: Config, client: Any = None, model: str = 'claude-haiku-5-5') -> pl.DataFrame` with one row per unit: `unit_key, run, output (str JSON | null), error (str | null)`. The record store's text is `f'{unit.unit_key}|run={run}'`, so the three runs are separate records and a rerun computes nothing it has. `model_revision` = sha256 of prompt + schema digest + `UNIT_RENDER_VERSION` + effort + max tokens (as `extraction_v2_revision`).
- User content: `[{'type': 'document', 'source': {'type': 'base64', 'media_type': 'application/pdf', 'data': …}}, {'type': 'text', 'text': PDF_TASK}]`, `PDF_TASK` copied from `experiments/side_effects/bakeoff/run.py`.

- [ ] **Step 1: Failing tests** with a fake client (as in `tests/clinical_mira/moa`): `test_extract_three_runs_are_separate_records` (3 calls with run 0, 1, 2 → 3 batches; a fourth call with run 0 → no batch) and `test_extract_systemic_failure_retried` (first batch result `expired` → no attempt used, resubmitted).
- [ ] **Step 2–4:** run → FAIL, implement, run → PASS.
- [ ] **Step 5: Commit** — `pts: extract side effects from page units through the record store`

### Task 7: Build the two layers

**Files:**
- Create: `pts/src/pts/transformers/clinical_mira/side_effects/layers.py`
- Test: `pts/tests/clinical_mira/side_effects/test_layers.py`

**Interfaces:**
- Consumes: extraction rows (Task 6), `Unit` metadata, `ground` (Task 5), manifest columns (Task 1).
- Produces:
  - `contexts_frame(extractions: pl.DataFrame, units: pl.DataFrame, manifest: pl.DataFrame) -> pl.DataFrame` — one row per grounded context merged across runs, columns: `emaProductNumber, smpcId, page, adverseEvent, termCanonical, assertion, source, frequencyPercent (f64), frequencyPrefix, frequencyWord, severity, dose, doseUnit, treatmentDescription, patientPopulation, tableLocation, evidenceQuote, agreement (f64 = runs with this context / 3), documentUrl, documentDate`. Merge key: normalised event + percent + prefix + word + severity + dose + treatment + population + smpcId.
  - `dropped_frame(...) -> pl.DataFrame` — `emaProductNumber, smpcId, page, run, adverseEvent, dropReason`.
  - `summary_frame(contexts: pl.DataFrame) -> pl.DataFrame` — one row per `emaProductNumber` × normalised event with `assertion == 'observed'` in at least one context: `adverseEvent` (most common verbatim spelling), `termCanonical`, `frequencyCategory` (highest band among stated words; never from a percent), `categoryVariesBySmpc: bool`, `agreement` (max over its contexts' event-level agreement), `pages: list[int]`, `evidenceQuote` (from the highest-agreement context), `documentUrl`, `documentDate`, `confidence: f64 | null` (null until plan 2's calibration).
  - `BANDS = ('very common', 'common', 'uncommon', 'rare', 'very rare', 'not known')`, highest first.
- Event-level agreement = share of the 3 runs whose output names the event (normalised) on the product.

- [ ] **Step 1: Failing tests:**

```python
def test_summary_highest_band_and_flag():
    # same event: SmPC#1 'common', SmPC#2 'uncommon'
    row = summary_frame(contexts).row(0, named=True)
    assert row['frequencyCategory'] == 'common' and row['categoryVariesBySmpc'] is True
def test_summary_no_category_from_percent():
    # only context: frequencyPercent 12.0, frequencyWord None
    assert summary_frame(contexts)['frequencyCategory'][0] is None
def test_summary_excludes_non_observed():
    # event only with assertion 'class_effect' → absent from summary, present in contexts
def test_agreement_two_of_three_runs():
    assert summary_frame(contexts)['agreement'][0] == pytest.approx(2 / 3)
def test_layers_empty_unit():
    # extraction output '{"adverse_events": []}' → no rows, no error
def test_ungrounded_context_dropped_with_reason(): ...
```

- [ ] **Step 2–4:** run → FAIL, implement, run → PASS.
- [ ] **Step 5: Commit** — `pts: build side-effect summary and contexts layers`

### Task 8: Judge disagreements

**Files:**
- Create: `pts/src/pts/transformers/clinical_mira/side_effects/judge.py`
- Test: `pts/tests/clinical_mira/side_effects/test_judge.py`

**Interfaces:**
- Consumes: `summary_frame` output, units, `run_batch_cached(…, contents=…)`, `JudgeVerdict`, `judge.txt`.
- Produces: `select_for_judging(summary: pl.DataFrame, sample_share: float = 0.05, seed: int = 0) -> pl.DataFrame` (every row with `agreement < 1`, plus a seeded `sample_share` of the rest, column `judgeReason ∈ {'disagreement','sample'}`) and `judge(selected, units, *, store_uri, snapshot, config, client=None, model='claude-sonnet-5-5') -> pl.DataFrame` adding `judgeVerdict`, `judgeRationale`. The judge sees the unit PDF(s) of the event's pages and the question "Does this page state '<event>' as an observed adverse reaction of this medicine (not negated, hypothetical, a class effect, an animal finding, or placebo only)?".

- [ ] **Step 1: Failing tests** `test_select_all_disagreements_and_seeded_sample` (10 rows, 3 with agreement < 1, sample_share 0.25 → 3 disagreements + 2 samples, same rows on rerun) and `test_judge_verdict_joined` (fake client).
- [ ] **Step 2–4:** run → FAIL, implement, run → PASS.
- [ ] **Step 5: Commit** — `pts: judge side effects the runs disagree on`

### Task 9: The transformer, its tag and its pts step

**Files:**
- Create: `pts/src/pts/transformers/clinical_mira/side_effects_ema.py`
- Modify: `pts/src/pts/transformers/clinical_mira/staged_outputs.py` (add `SIDE_EFFECTS_EMA`), `pts/config.yaml` (step `side_effects_ema`)
- Test: `pts/tests/clinical_mira/side_effects/test_side_effects_ema.py`, extend `pts/tests/clinical_mira/test_staged_outputs.py`

**Interfaces:**
- Consumes: Tasks 1–8.
- Produces: `side_effects_ema(source: dict[str, str], destination: dict[str, str], settings: dict[str, Any], config: Config) -> None` with `SideEffectsEmaSettings(store_uri: str, snapshot: str, runs: int = 3, max_products: int | None = None, judge_sample_share: float = 0.05, max_compute: int | None = None, workspace_id_env: str = 'ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID')`. Source keys `manifest`, `pdf_dir`; destination key `side_effects`. Publishes with `publish_snapshot` to `<destination>/<tag>/`: `summary.parquet`, `contexts.parquet`, `dropped.parquet`, `products.parquet` (manifest + `units`, `status` ∈ `extracted`, `no_section`, `failed`) and `metadata.json` (`kind: 'side_effects_ema'`, `tag`, `model_revisions`, `attribution`, counts).
- `SIDE_EFFECTS_EMA.release_tag()` as `ExtractionV2Output.release_tag()`: model, prompt, schema digest, `UNIT_RENDER_VERSION`, effort, max tokens, runs, judge model.
- `pts/config.yaml`:

```yaml
  side_effects_ema:
    - name: transform side_effects_ema
      transformer: clinical_mira.side_effects_ema
      source:
        manifest: input/ema/manifest.parquet
        pdf_dir: input/ema/pdf
      destination:
        side_effects: side_effects
      settings:
        store_uri: gs://side_effects_staging/store
        snapshot: '{{snapshot}}'
```

- [ ] **Step 1: Failing tests** `test_end_to_end_with_fake_client` (manifest of the two fixture PDFs, fake client returning fixed JSON → snapshot files exist, `summary` non-empty, metadata has `attribution` and `tag`, no column or value contains "MedDRA"), `test_rerun_publishes_nothing_new` (second call: no batches, `publish_snapshot` returns False), and `test_release_tag_stable` in `test_staged_outputs.py`.
- [ ] **Step 2–4:** run → FAIL, implement, run → PASS; then `uv run --frozen pytest tests/clinical_mira -q` → all PASS, ruff and ty clean.
- [ ] **Step 5: Commit** — `pts: side_effects_ema staging transformer and snapshot tag`

### Task 10: The `side_effects_staging` DAG

**Files:**
- Modify: `orchestration/src/orchestration/dags/config/clinical_staging.py` (constructor takes `config_file: str = 'clinical_staging.yaml'`)
- Modify: `orchestration/src/orchestration/dags/clinical_staging.py` (move the DAG body into `build_staging_dag(dag_id: str, config: ClinicalStagingConfig, tags: list[str]) -> DAG`; the module still defines `clinical_staging` exactly as before)
- Create: `orchestration/src/orchestration/dags/side_effects_staging.py`, `orchestration/src/orchestration/dags/config/side_effects_staging.yaml`
- Test: `orchestration/tests/test_side_effects_staging_config.py`; `test_dag_validation.py` must still pass

**Interfaces:**
- `side_effects_staging.yaml`: `staging_version`, `bucket: 'gs://side_effects_staging'`, `pis_version`, `pts_version`, and two steps, `pis_side_effects_ema` (source `ema`) and `pts_side_effects_ema` (depends on it; `machine_type: 'n1-highmem-8'`, `execution_timeout_hours: 30`, `service_account: clinical-staging-llm@open-targets-eu-dev.iam.gserviceaccount.com`, `container_env` with `ANTHROPIC_GOOGLE_CLOUD_WORKSPACE_ID: wrkspc_01PEuYsbEifFUZBttcpwP49Q` and `ANTHROPIC_GOOGLE_CLOUD_PROJECT: open-targets-eu-dev`). Release URI `gs://side_effects_staging/ema/<staging_version>`.

- [ ] **Step 1: Failing test** `test_side_effects_staging_steps` (config loads, two steps in order, the pts step runs as `clinical-staging-llm`, release URI as above) and the DAG imports in `test_dag_validation.py` with id `side_effects_staging`.
- [ ] **Step 2–4:** run → FAIL, implement, run `cd orchestration && uv run --frozen pytest -q` → all PASS (including `test_clinical_staging_config.py` unchanged).
- [ ] **Step 5: Commit** — `orchestration: side_effects_staging DAG on the clinical staging pattern`

### Task 11: Parity run on the 12 gold labels

**Files:**
- Create: `experiments/side_effects/parity/run_parity.py` (calls `side_effects_ema` locally on a manifest of the 12 gold PDFs, real batches, release URI `gs://side_effects_staging/parity/<date>`), `docs/side-effects/research/2026-12-<dd>-parity.md`

- [ ] **Step 1: Run it** (about $0.40 for 3 Haiku runs plus the judge; under $20): `cd pts && uv run --frozen --extra llm python -I ../experiments/side_effects/parity/run_parity.py <gold_pdf_dir> <gold_csv_dir>`.
- [ ] **Step 2: Score** the summary and contexts against the gold with `experiments/side_effects/bakeoff/split_score.py` (convert the snapshot to the prototype's `predictions.json` layout using only `smpcId` ending in `#1`, the gold's SmPC). Expected, within run-to-run noise of the bake-off's Haiku PDF arm: events recall ≥ 0.83 and precision ≥ 0.89, categories ≥ 0.86 / 0.86, percentages ≥ 0.74 / 0.83. Anything lower is a regression to fix before Task 12.
- [ ] **Step 3: Write the note** (scores, cost from usage, dropped-quote counts by reason, judge verdicts on disagreements) and commit — `docs: side-effect staging parity with the bake-off`.

### Task 12: Access, images and the first full staging run

- [ ] **Step 1:** List every service account that reads or writes `gs://side_effects_staging` (the pis and pts step VMs, `clinical-staging-llm`, the unified pipeline's copy step) by reading `orchestration` (`GCP_SERVICE_ACCOUNT`, `service_account_for`, the VM default). Send David the `gcloud storage buckets add-iam-policy-binding` commands; wait for him to confirm.
- [ ] **Step 2:** Set dev versions (`uv --directory pis version <base>.dev1`, same for pts) and run `make build` in each package; confirm the `<package>@v<version>.<branch>.<sha>` tags build images (`.github/workflows/tag.yaml`). If the fork cannot build or push images, stop and tell David.
- [ ] **Step 3:** Pin those versions and today's date in `side_effects_staging.yaml`, run the DAG as in `.agents/skills/staging-dag-run/SKILL.md` (approved, about $50: D21), and watch it to the end.
- [ ] **Step 4:** Record products extracted / `no_section` / failed, units, cost and the snapshot tag in `docs/side-effects/progress.md` and the report artifact; commit — `docs: first full EMA side-effect staging run`.
