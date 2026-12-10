# Plan 2a — EMA sample run and evaluation before the full run

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stage a seeded, stratified sample of 100 EMA products through the production DAG and
images, and measure it (pipeline health, judge-estimated precision, a recall check, EFO exact
match), so prompt and system changes are decided before the full run (D24).

**Architecture:** The full download (`gs://side_effects_staging/ema/2026-12-10/input/ema/`) is
reused. A script picks the sample and writes a sample manifest next to the full one. A second
small DAG, `side_effects_sample`, runs only the pts step on that manifest with a larger judge
sample. Two experiment scripts then run a recall judge on a subset of pages and compute the
evaluation report. No pts code changes, so the plan-1 images are reused.

**Tech Stack:** as plan 1 (Python 3.13, polars, Otter, Airflow 3, `anthropic[google-cloud]`).

**Spec:** `docs/side-effects/design/2026-12-10-side-effects-mvp-design.md`; decisions D1–D24 in
`docs/side-effects/decision-log.md`; plan 1 for the interfaces it built
(`docs/side-effects/plans/2026-12-10-plan-1-ema-staging-extraction.md`).

## Global Constraints

- All of plan 1's Global Constraints hold (models, batches only through `AnthropicGoogleCloud` as `clinical-staging-llm`, no MedDRA, `gs://side_effects_staging`, provenance columns, commit prefixes, `--frozen`).
- Budget for the whole plan: $20 of Claude spend (D24); each script stops before a batch that would pass its share (sample stage $12, recall judge $5).
- Sample: 100 products, seed `20261210`, drawn only from manifest rows with `status == 'downloaded'`.
- Strata: era by `marketing_authorisation_date` (`< 2010`, `2010–2018`, `>= 2019`) × kind (`advanced_therapy`, `biosimilar`, `generic`, `vaccine` = ATC starting `J07`, `other`; first match in that order). Proportional allocation, at least 1 per non-empty stratum, largest remainders to reach 100.
- Experiment code lives under `experiments/side_effects/sample/`; its tests run with the pts environment (`cd pts && uv run --frozen pytest ../experiments/side_effects/sample`).
- This VM does only orchestration and light analysis; extraction runs on the DAG's VM.

## Review Focus

1. A stratum with fewer downloaded products than its allocation gives all it has and the shortfall goes to the largest remainders, so the sample is still exactly 100 (Task 1: `test_select_sample_fills_short_strata`).
2. A product with no `marketing_authorisation_date` or ATC code falls in a defined stratum (`era unknown` counted as `< 2010`, kind `other`), never dropped (Task 1: `test_select_sample_missing_fields`).
3. The recall judge must not count as missed an event already extracted under another wording; it gets the extracted list and is told synonyms and spelling variants count as present (Task 3: prompt test `test_recall_prompt_mentions_synonyms` and `test_missed_excludes_extracted_case_insensitive`).
4. A two-page unit (context page first) is asked about its last page only, so a missed event is never attributed to the wrong page (Task 3: `test_recall_request_targets_last_page`).
5. Precision from judged rows is weighted by stratum (disagreement vs agreed sample) to the whole summary, not the raw yes share (Task 4: `test_weighted_precision`).

---

### Task 1: Sample selection and the sample DAG

**Files:**
- Create: `experiments/side_effects/sample/select_sample.py`, `experiments/side_effects/sample/test_select_sample.py`
- Create: `orchestration/src/orchestration/dags/side_effects_sample.py`, `orchestration/src/orchestration/dags/config/side_effects_sample.yaml`, `orchestration/tests/test_side_effects_sample_config.py`
- Modify: `pts/config.yaml` (new step `side_effects_ema_sample`)

**Interfaces:**
- Consumes: the pis manifest rows (`emaProductNumber`, `status`, …) and EMA `medicines.json` rows; `build_staging_dag(dag_id, config, tags)` from `orchestration.utils.staging_dag`.
- Produces: `select_sample(manifest: list[dict], medicines: list[dict], n: int = 100, seed: int = 20261210) -> list[dict]` (manifest rows plus `sampleStratum: str`); CLI `select_sample.py <release_dir_uri> [--n 100]` writing `<release_dir>/input/ema/sample-100.jsonl` and printing the per-stratum counts; DAG `side_effects_sample`.

- [ ] **Step 1: Tests** — `test_select_sample_is_seeded_and_sized` (100 rows, same ids for the same seed, only `downloaded` rows), `test_select_sample_fills_short_strata`, `test_select_sample_missing_fields`, `test_select_sample_strata_proportional` (a stratum with 30% of the population gets 30 ± 1).
- [ ] **Step 2: Implement `select_sample`** with polars-free stdlib (`random.Random(seed)`), allocation as in Global Constraints.
- [ ] **Step 3: pts step** `side_effects_ema_sample` in `pts/config.yaml`: same transformer, `store_uri` and `snapshot` template as `side_effects_ema`; source manifest `input/ema/sample-100.jsonl`, pdf_dir `input/ema/pdf`; destination `side_effects: side_effects_sample`; settings `judge_sample_share: 0.1`, `max_judge: 600`, `max_compute: 3000`.
- [ ] **Step 4: DAG** `side_effects_sample` from `side_effects_sample.yaml`: `staging_version: '2026-12-10'`, bucket and versions as `side_effects_staging.yaml`, one step `pts_side_effects_ema_sample` (source `ema`, no `depends_on`, same machine, timeout, service account and env as `pts_side_effects_ema`). Test: config loads, one step, release URI `gs://side_effects_staging/ema/2026-12-10`, and `DagBag` on the file yields only `side_effects_sample` with no import errors.
- [ ] **Step 5: Commit** — `pts: side-effects sample step`, `orchestration: side_effects_sample DAG`, `chore: side-effects sample selection` (experiments).

### Task 2: Run the sample (controller)

- [ ] **Step 1:** Once the full manifest exists, run `select_sample.py` against `gs://side_effects_staging/ema/2026-12-10`; record the strata counts.
- [ ] **Step 2:** Run `side_effects_sample` with `dag.test()` as in `.agents/skills/staging-dag-run`; watch to the end; check no VM is left.
- [ ] **Step 3:** Record products, `no_section`/failed counts, units, spend and the snapshot tag in the ledger.

### Task 3: Recall judge

**Files:**
- Create: `experiments/side_effects/sample/recall_judge.py`, `experiments/side_effects/sample/recall.txt`, `experiments/side_effects/sample/test_recall_judge.py`

**Interfaces:**
- Consumes: the sample snapshot (`summary`, `contexts` with `unitKeys`), `build_units`/`Unit` (`side_effects/units.py`), `run_batch_cached(..., contents=...)` (`moa/claude.py`), the record store.
- Produces: `missed_events(snapshot_dir, pdf_dir, out_dir, *, n_units: int = 300, seed: int = 20261210, client) -> pl.DataFrame` with columns `emaProductNumber, smpcId, page, unitKey, adverseEvent, evidenceQuote`, written to `out_dir/missed.parquet`, plus `out_dir/units_checked.parquet` (the sampled unit keys).

- [ ] **Step 1: Prompt** `recall.txt`: Sonnet 5.5 gets the unit PDF and the list of events extracted from its last page; it returns, as JSON (`{"missed": [{"adverse_event", "evidence_quote"}]}`), adverse reactions of this medicine stated on the last page that are not in the list; synonyms, spelling variants and broader/narrower terms of a listed event count as present; ignore events only named as part of another reaction's description.
- [ ] **Step 2: Tests** — `test_recall_prompt_mentions_synonyms`, `test_recall_request_targets_last_page` (the extracted list holds only events whose contexts have the unit's last page), `test_missed_excludes_extracted_case_insensitive` (a returned event equal to an extracted one up to case and whitespace is dropped), `test_units_sampled_seeded` (same seed, same 300 keys).
- [ ] **Step 3: Implement** with a seeded sample of `n_units` distinct unit keys, Sonnet 5.5, effort `medium`, `max_tokens` 8000, cached in the record store under model `side_effects_recall`; stop before submitting if the estimate (requests × $0.015) passes $5.
- [ ] **Step 4: Commit** — `chore: side-effects recall judge for the sample`.

### Task 4: Evaluation report

**Files:**
- Create: `experiments/side_effects/sample/evaluate.py`, `experiments/side_effects/sample/test_evaluate.py`

**Interfaces:**
- Consumes: the sample snapshot (four tables and metadata), `sample-100.jsonl` (`sampleStratum`), `missed.parquet`/`units_checked.parquet`, `work/side-effects/raw/efo/efo.obo`, the batch caches (cost as `run_parity.cost`).
- Produces: `weighted_precision(summary: pl.DataFrame) -> dict[str, float]`, `efo_exact(terms: list[str], obo_path) -> dict[str, str | None]`, and CLI `evaluate.py <snapshot_dir> <sample_manifest> <recall_dir> <out_dir>` writing `report.json` and `report.md`.

- [ ] **Step 1: Tests** — `test_weighted_precision` (yes share per `judgeReason`, weighted by that group's share of all summary rows; `unclear` counted separately, errors excluded), `test_efo_exact_names_and_exact_synonyms` (case- and whitespace-insensitive match on `name` and `EXACT` synonyms only; obsolete terms ignored), `test_recall_proxy` (found / (found + missed) on checked units).
- [ ] **Step 2: Implement** the report sections, each overall and by `sampleStratum`: products (downloaded / `no_section` / failed / truncated sections), units per product (min/median/max), dropped contexts by reason as a share of all, fill rates of `frequencyCategory`, `frequencyPercent`, `patientPopulation`, `severity`, assertion counts, judge verdicts and weighted precision, recall proxy, EFO exact-match rate on `adverseEvent` and on `termCanonical` (distinct terms and row-weighted), spend per model and per product.
- [ ] **Step 3: Commit** — `chore: side-effects sample evaluation report`.

### Task 5: Findings (controller)

- [ ] **Step 1:** Run Tasks 3 and 4 on the sample; read 20 products' outputs against their PDFs (a fresh subagent, seeded choice across strata) and list failure patterns with examples.
- [ ] **Step 2:** Write `docs/side-effects/research/2026-12-10-sample-evaluation.md` (numbers, patterns, proposed changes with expected effect and cost) and update the report artifact; commit — `docs: side-effects sample evaluation`. Bring the proposed changes to David before any full run.
