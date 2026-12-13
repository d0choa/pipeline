# Plan 2e — Four fixes before the full EMA run

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Plan 2d's sample rerun found four problems. This plan fixes them, rescores the stored v7 sample, and decides whether the full EMA run can go ahead.

The four fixes:
1. Recover page units that stop at `max_tokens`.
2. Decide the summary role by agreement, not by the most specific role.
3. Keep a parent's class-effect vote from letting its symptoms through.
4. Move rows the judge rejects out of the summary.

**Architecture:**
- **Task 1** is the only change that calls Claude. A unit-run that fails with `max_tokens` is extracted again as two half-pages, and the two outputs are concatenated into that unit-run's output.
- **Tasks 2–4** change only the layers and the snapshot's tables. The stored v7 extractions are rescored for free.
- The prompt and the extraction revision do not change, so every v7 record already in the store is reused.

**Tech Stack:** as plan 1 (Python 3.13, polars, pdfplumber, pypdfium2, Otter, Airflow 3, `anthropic[google-cloud]`).

**Spec:**
- `docs/side-effects/research/2026-12-12-sample-rerun-2d.md`, section "What to fix before the full run".
- Its reader appendices, `2026-12-12-sample-rerun-2d/reading-batch-{a,b}.md`.
- Decisions D1–D35 in `docs/side-effects/decision-log.md`.
- David approved these four fixes on 2026-12-13.

## Global Constraints

- **Plan 1's constraints still hold:**
  - Haiku 5.5 extracts, Sonnet 5.5 judges.
  - Batches only, through `AnthropicGoogleCloud` as `clinical-staging-llm`.
  - No MedDRA in any output.
  - Bucket `gs://side_effects_staging`; provenance columns on every row.
  - Commit prefixes `pts:`, `orchestration:`, `docs:`, `chore:`.
  - `--frozen` on every uv command.
- **Budget for the whole plan: $4 of Claude spend.**
  - Half-page extractions: at most $1.50.
  - Sample judge: at most $1.50.
  - Recall judge: at most $0.50.
  - Gold and OnSIDES rescoring: $0; they read the store only.
- **Like-for-like comparison with plan 2d:** same sample manifest (`input/ema/sample-100.jsonl`), same recall seed and 300 units, same prompt (`extract_v7`).
- **No recomputation of v7 records:** `EXTRACT_PROMPT`, `EXTRACT_MAX_TOKENS` (32,000), `EXTRACT_EFFORT` and `UNIT_RENDER_VERSION` do not change.
- **`logic_version` bump:** `staged_outputs.SIDE_EFFECTS_EMA.logic_version` goes 5 → 6, once, in Task 2.
- **Test data:** test terms are the sample's own (Contusion/Bruising from Brukinsa, Angioedema/"Hypersensitivity or allergic reactions" from Afstyla); no invented medical terms.
- **Compute:** this VM does orchestration and light analysis only. The sample runs on the DAG's VM.
- **Branch:** `se/plan-1` (worktree `.worktrees/se-plan-1`), already at `origin/main` (`29d515b8`).
- **Tests:**
  - pts: `cd pts && uv run --frozen pytest tests/clinical_mira/side_effects`.
  - Experiments: `cd pts && uv run --frozen pytest ../experiments/side_effects`.

## Review Focus

1. A half that also stops at `max_tokens` leaves its unit-run failed with error `max_tokens` (the product stays `failed`). It must not raise or loop (Task 1: `test_half_retry_still_capped_stays_failed`).
2. An event on the cut line can be extracted from both halves of one run. It must still give one context, with agreement counted over runs (Task 1: `test_halves_merge_duplicate_event_once`).
3. When a term's reaction contexts and manifestation contexts sum to the same agreement, the summary keeps `reaction` (Task 2: `test_role_tie_keeps_reaction`).
4. A manifestation whose parent is not an event on its page keeps today's vote. A parent named only on the previous page must not drop its symptoms (Task 3: `test_manifestation_without_parent_on_page_kept`).
5. A product whose every summary row is judged `no` has no summary rows and all of them in `rejected`. `evaluate.py`'s judge precision still counts the `no` verdicts (Task 4: `test_rejected_rows_counted_in_precision`).

---

### Task 1: Extract a unit-run that stops at `max_tokens` again as two half-pages

In the plan 2d sample, seven unit-runs stopped at `max_tokens` (Yescarta's footnote page in all three runs, and Tecentriq). The prompt asks for every "includes" term, and on these pages the output passes 32,000 tokens.

**Files:**
- Modify: `pts/src/pts/transformers/clinical_mira/side_effects/units.py`, `side_effects/extract.py`, `side_effects_ema.py`, `docs/side-effects/decision-log.md` (D36)
- Test: `pts/tests/clinical_mira/side_effects/test_units.py`, `test_extract.py`, `test_side_effects_ema.py`

**Interfaces:**
- Produces: `HALF_OVERLAP = 18.0` (points) and `half_units(unit: Unit) -> tuple[Unit, Unit]` in `units.py`.
  - The unit page's crop box is cut at its vertical midpoint, and each half reaches `HALF_OVERLAP` past the cut.
  - Half 1's `pdf` is the unit's context page, when it has one, followed by the top half.
  - Half 2's `pdf` is the top half as its context page, followed by the bottom half. Both match `PDF_TASK`'s "the last page; the first is context".
  - Each half's `unit_key` is `f'{unit.unit_key}|half={n}'`. Every other field is copied from `unit`.
- Produces: `merge_halves(first: str, second: str) -> str` in `extract.py`: one `SideEffectExtraction` JSON whose `adverse_events` are `first`'s followed by `second`'s.
- Produces: `extract_units(..., attempt=3)` names its batch and run tag with the suffix `-half`. Attempt 2 keeps `-retry`, and attempt 1 has no suffix.
- Produces: `_retry_capped(extractions, units, settings, revision, pending, config, client) -> tuple[pl.DataFrame, int]` in `side_effects_ema.py`.
  - It is called after `_retry_flagged`, on the rows whose `error` is `max_tokens`.
  - When both halves of a unit-run have output, it replaces that row's `output` with `merge_halves(...)` and nulls its `error`. Otherwise the row is unchanged.
  - It returns the number of rows it replaced, published as `counts['halved']`.
  - Half extractions still to compute count towards `max_compute`, as retries do, and raise `ComputeTooLarge` past it.

- [ ] **Step 1: Failing tests** in `test_units.py`, on a unit built by `build_units` from the test PDF the module already uses:
  - `test_half_units_cut_at_midpoint`: half 1's last page has crop box `(l, mid - 18, r, t)` and half 2's has `(l, b, r, mid + 18)`, where `(l, b, r, t)` is the unit's last-page crop box and `mid = (b + t) / 2`.
  - `test_half_units_context_pages`: for a unit with `has_context`, half 1 has 2 pages and its first is the unit's context page. Half 2 has 2 pages, and its first has half 1's top-half crop box.
  - `test_half_units_keys`: the keys are `unit_key + '|half=1'` and `'|half=2'`; `page_text` equals the unit's.
- [ ] **Step 2: Failing tests** in `test_extract.py`:
  - `test_merge_halves_concatenates_events`: merging two outputs with one event each gives an output that validates as `SideEffectExtraction` and holds both events, first's first.
  - `test_extract_units_half_attempt_names`: with a fake client, `attempt=3` gives a batch name ending in `-run1-half` and record texts ending in `|attempt=3`.
- [ ] **Step 3: Failing tests** in `test_side_effects_ema.py`, with the module's fake client returning `max_tokens` for one unit's run-1 record:
  - `test_capped_unit_run_retried_as_halves`: when both halves answer, the product is `extracted`, `counts['halved'] == 1`, and the halves' events are contexts of the original unit's page.
  - `test_half_retry_still_capped_stays_failed`: when a half also returns `max_tokens`, the product is `failed` with error `max_tokens`, `counts['halved'] == 0`, and no exception is raised.
  - `test_halves_merge_duplicate_event_once`: when both halves return `Contusion` with the same quote and values, the unit-run gives one context with `agreement` 1/3.
  - `test_half_retries_count_towards_max_compute`: `max_compute` equal to the first pass's pending count, with one capped unit-run, raises `ComputeTooLarge`.
- [ ] **Step 4: Implement** `half_units` (pypdfium2 on `unit.pdf`: copy the last page twice and set the crop boxes), `merge_halves`, the attempt-3 suffix, and `_retry_capped` and its call in `stage_side_effects`. Add D36 to the decision log: "A unit-run that stops at max_tokens is extracted again as two overlapping half-pages and the outputs concatenated; a half that also stops leaves the product failed."
- [ ] **Step 5: Run** the side_effects tests, `ruff check` and `ty check`. All pass.
- [ ] **Step 6: Commit** `pts: side effects: extract a unit that stops at max_tokens as two half-pages`.

### Task 2: Summary role by summed agreement

Today the summary takes the most specific role over all contexts, so one `reaction` context beats many `manifestation` contexts (Brukinsa Contusion: 13 manifestation contexts, 2 reaction contexts).

**Files:**
- Modify: `pts/src/pts/transformers/clinical_mira/side_effects/layers.py` (`summary_frame`), `staged_outputs.py` (`logic_version` 5 → 6), `docs/side-effects/decision-log.md` (D37)
- Test: `pts/tests/clinical_mira/side_effects/test_layers.py`, `test_staged_outputs.py`

**Interfaces:**
- Produces: summary `eventRole` is the role whose observed contexts have the largest sum of `agreement` for the product and event. Ties go to the more specific role in `_ROLES` order (reaction, manifestation, grouping).
- `parentEvent` is unchanged: the commonest parent of the manifestation contexts, set only when the role is `manifestation`.

- [ ] **Step 1: Failing tests** in `test_layers.py`:
  - `test_role_by_summed_agreement`: Contusion as a manifestation of Bruising in contexts with agreement 1.0, 1.0 and 0.67, and as a reaction in one context with agreement 0.67, gives a summary row with `eventRole` `manifestation` and `parentEvent` `Bruising`.
  - `test_role_tie_keeps_reaction`: one reaction context and one manifestation context, both 0.67, give `reaction` and a null `parentEvent`.
  - `test_role_majority_grouping`: "infections" in three grouping contexts at 1.0 and one reaction context at 0.33 gives `grouping`.
- [ ] **Step 2: Implement** the summed-agreement role in `summary_frame`, replacing `_role_rank().min()`. Bump `logic_version` to 6 and update `test_staged_outputs`' expected value. Add D37 to the decision log.
- [ ] **Step 3: Run** the side_effects tests and lint. All pass.
- [ ] **Step 4: Commit** `pts: side effects: summary role by summed agreement`.

### Task 3: A manifestation follows its parent's page vote

Afstyla's class paragraph:
- Its parent, "Hypersensitivity or allergic reactions", is `class_effect` at agreement 0.67 and `observed` at 0.33, so the page vote drops the parent.
- Each symptom is `observed` at 0.33 and `class_effect` at 0.33. The tie goes to observed, so 15 symptoms reach the summary.

**Files:**
- Modify: `pts/src/pts/transformers/clinical_mira/side_effects/layers.py` (`_observed_pages`), `docs/side-effects/decision-log.md` (D38)
- Test: `pts/tests/clinical_mira/side_effects/test_layers.py`

**Interfaces:**
- Produces: in `_observed_pages`, a manifestation context is dropped when its `parentEvent`'s event key is an event on the same product, SmPC and page, and that event's page vote is not observed. "Not observed" means `keep` is false, per the existing rule. Every other context keeps today's vote.

- [ ] **Step 1: Failing tests** in `test_layers.py`, with Afstyla's terms:
  - `test_manifestation_dropped_with_class_effect_parent`: the contexts above give no summary row for `Angioedema` or for the parent.
  - `test_manifestation_kept_with_observed_parent`: the same, with the parent `observed` at 0.67 and `class_effect` at 0.33, keeps `Angioedema` as a manifestation.
  - `test_manifestation_without_parent_on_page_kept`: `Angioedema` (observed 0.33, class_effect 0.33), whose parent is not an event on its page, is kept as today.
- [ ] **Step 2: Implement.** Join the page votes on the parent's event key, built with `event_key` as `_event_key` builds keys. Add D38 to the decision log.
- [ ] **Step 3: Run** the side_effects tests and lint. All pass.
- [ ] **Step 4: Commit** `pts: side effects: a manifestation follows its parent's page vote`.

### Task 4: Rows the judge rejects go to a `rejected` table

The summary keeps judged-`no` rows today (Afstyla's 15 rows, Ziextenzo "serious adverse reactions", Pavblu "Arterial thromboembolic events"). They move to a fifth snapshot table, so the summary is clean and the rows stay auditable.

**Files:**
- Modify: `pts/src/pts/transformers/clinical_mira/side_effects_ema.py`, `experiments/side_effects/sample/evaluate.py`, `docs/side-effects/decision-log.md` (D39)
- Test: `pts/tests/clinical_mira/side_effects/test_side_effects_ema.py`, `experiments/side_effects/sample/test_evaluate.py`

**Interfaces:**
- Produces: the snapshot table `rejected`. It has the summary's schema, judge columns included, and holds the rows whose `judgeVerdict` is `no`. `summary` keeps every other row.
- Produces: `counts['rejected']`. `counts['summary']` counts the summary after the split.
- Produces: `evaluate.py` reads `rejected` when the snapshot has it and concatenates it to `summary` for the `judge` section only. Every other measure uses the published summary. A snapshot without `rejected` (plan 2d and earlier) is read as today.

- [ ] **Step 1: Failing tests:**
  - `test_judged_no_rows_rejected` (`test_side_effects_ema.py`): with a fake judge saying `no` to one row, that row is in `rejected` and not in `summary`, and the `rejected` table is published.
  - `test_rejected_rows_counted_in_precision` (`test_evaluate.py`): a snapshot with 9 `yes` summary rows and 1 `no` rejected row in the `sample` group reports `sample_precision` 0.9. The same summary with no `rejected` table reports 1.0.
- [ ] **Step 2: Implement.** Add D39 to the decision log.
- [ ] **Step 3: Run** the side_effects and experiments tests and lint. All pass.
- [ ] **Step 4: Commit** `pts: side effects: rows the judge rejects go to a rejected table`.

### Task 5: Rescore the sample, check, decide the full run

**Files:**
- Modify: `pts/pyproject.toml` (dev version `27.3.0rc10.dev6`), `orchestration/src/orchestration/dags/config/side_effects_sample.yaml` (`pts_version` pin)
- Create: `docs/side-effects/research/2026-12-13-sample-rescore-2e.md` and its appendix folder

- [ ] **Step 1: Build the dev image.**
  1. Bump the pts dev version to `27.3.0rc10.dev6`.
  2. Push the `pts@v27.3.0rc10.dev6.se-plan-1.<sha>` tag to `opentargets/pipeline` (approved since plan 2b).
  3. Wait for `tag.yaml`'s image, then pin it.
  4. Commit `orchestration: side effects sample on pts <version>`.
- [ ] **Step 2: Run the `side_effects_sample` DAG** in herdr tab `se-run`, with `max_compute 100` and `max_judge 600`.
  - Expected: only the half-page extractions (about 14) are computed.
  - Check: every task succeeded, Yescarta and Tecentriq are `extracted`, and no VM is left.
  - Record: the snapshot tag, counts (`halved`, `rejected`), and spend from the batch list for the run's time window.
- [ ] **Step 3: Run `recall_judge.py`** on the new snapshot into `side_effects_sample/recall-v7e` (same seed, 300 units), then `evaluate.py` with it.
- [ ] **Step 4: Rescore gold and OnSIDES** from the stored v7 records with `experiments/side_effects/parity/run_parity.py` and `onsides/run_onsides.py` (`--max-compute 0`). Report union, majority and reactions-only beside plan 2d's v7 rows.
- [ ] **Step 5: One Opus reader in herdr** reads 8 products against their PDFs, using plan 2d's reader prompt pointed at the new snapshot. The products:
  - Yescarta and Tecentriq: are the footnote symptoms back, correctly parented?
  - Afstyla: is the class block out?
  - Brukinsa, Jaypirca and Tecartus: are the role fixes right, with no wrongly demoted reactions?
  - Ziextenzo and Pavblu: are the rejected rows really wrong, and are any good rows rejected?

  The reader also counts summary rows whose role changed from plan 2d to 2e and checks 20 of them at random.
- [ ] **Step 6: Write the comparison doc** (plan 2d vs 2e on the same measures as `2026-12-12-sample-rerun-2d.md`, plus halved units and rejected rows). Then:
  - Give a full-run go or no-go, with its projected cost.
  - Update the findings artifact.
  - Commit `docs: side-effects sample rescore after plan 2e`.

## Not in this plan

- Population wordings (a per-product population dictionary).
- Lay synonyms.
- Continued tables that lose their headers (Capecitabine p18, Cancidas paediatric).
- "≥ 1%" thresholds read as rates.
- Split-cell fragments ("Flutter").
- The other-product policy for vaccines.
