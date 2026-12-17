# Plan C: keep table structure at extraction, sample first

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Execution:** subagent-driven, with Claude agents in herdr panes (memory: herdr subagents). Plan C runs **after
plan B** (`plans/2026-12-17-plan-b-summary-fixes.md`) is merged. It builds on B's code and interfaces:
- `widen_quote` and `quoteWidened` (B Task 1);
- `canonical_partners`, `abbreviates` and `isShadowed` (B Task 3);
- the headline block of D46 (the named table, else the page) and `_combination_block`. B Task 4's table and prose
  block split and its `statedTable` band were dropped (D50); Task 8 here builds them on structured tables;
- `read_indications` (B Task 5) and the `study` and `outvoted` entry fields (B Task 6);
- `variant_keys` (B Task 7);
- `ProductRead`, `pdfSha256` and `downloadedAt` (B Task 8), and `logic_version` 10 (B Task 12b, D57);
- B's local rebuild and checks scripts (B Task 9).

Where a B name has changed by the time this plan runs, follow the code and note the change in the ledger.

### Plan B outcome (amendments)

Plan B ran after this plan was written (`research/2026-12-17-part-b-rebuild.md`, D49–D58). Where this section and a
task below disagree, this section wins.

- **logic_version is 10 on main** (D57: run 1's published v9 snapshot forced a tenth bump). Plan C's bump is
  **10 → 11**, once, in Task 9: `logic_version=11`, `test_logic_version_is_11` replacing `test_logic_version_is_10`,
  and `test_staged_outputs.py` asserting 11 and looping over `(6, 7, 8, 9, 10)`. Any plan C sample or full run that
  changes the summary computes under 11, so it cannot collide with a v10 snapshot.
- **`statedTable` and the block split do not exist (D50).** B's leak sample read 3 leaks in 40 against a bar of 2,
  and the code of both rules was removed. The headline block is D46's (`_combination_block`: the named table, else
  the page). Task 8 builds both on structured tables: the block split from `tableNumber`, its continuation pages and
  caption, and the stated table band from the column header. Task 10's leak sample (seed 11) reruns the leak read over the rows they give a headline,
  with B's bar (at most 2 of 40) and B's leak cases (Cabometyx Table 3 continuation, Libtayo) among the checks.
- **Fix the Libtayo column-group tie** in Task 8: a column-group header types the combination group `combination`,
  so Libtayo arthritis no longer takes the combination group's "common". Add it as a Task 8 test.
- **Shadowing keeps D51's agreement rule.** An `unstated` context is shadowed only by a typed column context whose
  agreement is at least its own (B 12a; `test_thiotepa_riemser_less_agreed_typed_cell_shadows_nothing`). Any plan C
  change to typing or shadowing (Tasks 7–8) keeps that condition and that test.
- **Start the preflight from `backlog.md` "Part B leaves to plan C"**, not from this header's B-era list. It holds the
  readers' open findings, the comparator-context scorer items, and `_retry_flagged` counting an attempt-2
  `max_tokens` record as pending (fix it before the first capped DAG run, Task 11).

**Goal:** Have the extraction keep each table's structure. That is:
- table number, caption, column header, row footnote marks and the term as written;
- a list of the page's footnotes;
- the treatment and source of every row, wherever the label states them, with where each came from.

The summary then uses them. The plan also widens the EMA intake. It runs a 130-product sample, checks the sample
gates, and asks David for the full run. **This plan's scope ends at that request.** Stage 5 (the full run) starts
only with David's approval (D21).

**Architecture:**
- **Intake (pis):** `ema_product_information.py` keeps the formerly authorised medicines and the 31 products the
  input join drops. It copies forward unchanged PDFs from the previous staging version, and retries failed downloads
  in a second pass.
- **Extraction (pts):** a new prompt `extract_v8` with its own response schema, `SideEffectExtractionV8`. The v2–v7
  prompts keep `SideEffectExtraction`, so their revision, and every stored v7 record, stay valid. A capped half-page
  is split again into quarters.
- **Structure (pts):** a new module, `side_effects/structure.py`, holds the deterministic parts:
  - the footnote join across pages;
  - the join of cells cut at a page break;
  - what a footnote says about where a row was seen.
- **Scopes (pts):** a second new module, `side_effects/scopes.py`, holds label-wide regimen and source.
  - The model lists each page's scope statements.
  - Code carries them in page order until a statement at the same level replaces them.
  - Label-level defaults fill what is left: the main-regimen read and section 4.1.
  - Each context gets its treatment and source by an 8-level precedence, nearest first. `treatmentFrom` and
    `sourceFrom` record where each came from.
- **Summary (pts):**
  - The regimen comes from the precedence's winning text, typed with the existing regimen typing.
  - The headline counts every context that is not combination (Ines), with a safety net per table. This replaces
    D46's block rule.
- **Run:** one pis run on a new staging version, one sample DAG run, then gates and readers. The full run waits for
  approval.

**Tech Stack:** as plan B (Python 3.13, polars, pdfplumber, pypdfium2, Otter, Airflow 3, `anthropic[google-cloud]`,
`requests` in pis).

**Spec:** `docs/side-effects/design/2026-12-17-part-c-table-structure-extraction-design.md`, as of commit `6eed91a0`.
That commit scopes regimen and source from anywhere in the label; it follows `b849445b`, which added Ines's carry-over
and headline rule. David's approval of the design is pending together with
this plan. Also read decisions D15–D48 in `docs/side-effects/decision-log.md` (D36 half pages, D44 joined terms, D45
withdrawn medicines, D46 blocks), the backlog's "Next extraction plan" section, and plan 2e Task 1 (half pages) and
plan 2d Task 4 (a prompt bump) for the pattern.

## Global Constraints

- **Earlier constraints still hold:**
  - Haiku 5.5 extracts, three runs (D15). Sonnet 5.5 judges.
  - Every Claude call goes through Message Batches (`run_records`), through `AnthropicGoogleCloud` as
    `clinical-staging-llm`.
  - No MedDRA in any output (MedDRA concept matching only inside the OnSIDES scorer, D11).
  - Bucket `gs://side_effects_staging`.
  - `--frozen` on every uv command.
- **Budget: $15 of Claude for the sample stage.**
  - The sample extraction is about $8–10, with the judge.
  - The Tecentriq recall check is about $1.50.
  - Typing the new caption, column, footnote and scope texts is under $0.50.
  - Re-reading section 4.1 with the new `monotherapy_only` field (Task 6) is under $0.20 on the sample. On the full
    run it is under $1, inside the full run's request.
  - Stop and ask David if the first sample run passes $10, or before anything that would take the plan past $15.
  - Readers run as Claude Code subagents in herdr and are not part of this budget.
- **Full run: about $70–80, only with David's written approval** (D21), asked with the sample's figures (Task 12).
- **Guards:** `max_compute` on every DAG run, set from the pending count (Task 11), and `max_judge` 300 on the
  sample. Restore the standing values in the last task of each stage:
  - `side_effects_ema`: `max_compute` 38000, `max_judge` 2000;
  - `side_effects_ema_sample`: `max_compute` 200, `max_judge` 600.
- **Snapshots are write-once.**
  - The compute change bumps `logic_version` 10 → 11 once, in Task 9: `staged_outputs.SIDE_EFFECTS_EMA`,
    `test_staged_outputs.py` and `test_logic_version_is_*`.
  - `EXTRACT_PROMPT` becomes `extract_v8`. `test_regimen_and_judge_prompts_are_pinned` gains the digest of
    `extract_v8.txt` and the new digest of `indication.txt` (Task 6).
  - The v7 revision stays `efc671f659fab89beef1c6b47bbdfc42a27d193a89f25ab298ad9dd2c02ea5dc`, pinned by a test
    (Task 3).
  - `UNIT_RENDER_VERSION` and `EXTRACT_MAX_TOKENS` (32,000) do not change, so unit keys and judge record texts carry
    over.
- **Closed vocabularies:**
  - Attributions stay `product`, `combination`, `component`, `other_product` and `class`.
  - Regimen types and severity scopes are unchanged.
  - `source` stays `clinical_trial`, `postmarketing` and `unspecified`.
  - The new `footnoteSays` values are `combination_only`, `component_alone`, `postmarketing` and `not_components`.
  - `treatmentFrom` and `sourceFrom` are `row`, `footnote`, `column`, `caption`, `heading`, `section`,
    `main_regimen` and `indication`, or null when nothing states one. `sourceFrom` never takes the last two.
  - A scope's `applies_to` is a table number, `following text` or `section`.
- **Never infer from other labels.** A rule reads only the label's own text. A component is never a drug-alone
  context: Akynzeo's "palonosetron alone" stays `component`.
- **Test data:** wordings from the labels the design names (Capecitabine Accord, Sprycel, Revlimid, Tecentriq,
  Opdivo, Akynzeo, Kaftrio, Kalydeco, Ultibro, Rybelsus, Wegovy, Kyinsu, Keytruda). No invented medical terms.
- **Compute:**
  - The devbox does orchestration, code and light analysis of local snapshot copies only.
  - pis and pts run on the DAG's VMs.
  - The devbox may read a handful of named PDFs for fixtures.
- **Branch and commits:**
  - Branch `se/plan-c` from `main` after plan B's merge, worktree `.worktrees/se-plan-1`.
  - Commit prefixes are `pis:`, `pts:`, `orchestration:`, `docs:` and `chore:`.
  - No Co-Authored-By line and no Claude or Anthropic references in commit messages.
  - Push the branch after each task.
- **Docs** go in `docs/side-effects`. The ledger is `docs/side-effects/research/2026-12-18-part-c-sample/sdd-ledger.md`.
- **Tests:**
  - pis: `cd pis && uv run --frozen pytest tests/test_ema_product_information.py` (create it if absent, beside the
    other task tests).
  - pts: `cd pts && uv run --frozen pytest tests/clinical_mira/side_effects tests/clinical_mira/test_staged_outputs.py`.
  - experiments: `cd pts && uv run --frozen pytest ../experiments/side_effects`.
  - Lint: `make lint-pis lint-pts`.
- **Baselines:**
  - Part A's snapshot `efc671f659fa-p922902c3`, at `/tmp/claude-1017/s/793619994082/scratchpad/rerun-snap/` (copy it
    again from `gs://side_effects_staging/ema/2026-12-10/side_effects/` if gone).
  - Plan B's full snapshot (`partB-snap/`) is reported beside it, so C's own effect shows.

## Review Focus

1. **A scope stops where the label changes subject, and a default never overrides a stated regimen.** Opdivo's
   "Monotherapy" heading covers its tables until the "Combination with ipilimumab" heading, not past it. A
   `studiedWith` or 4.1 default fills only contexts that nothing in 4.8 scopes (Task 6:
   `test_heading_scope_ends_at_next_heading`, `test_default_never_overrides_stated`). A copied-forward PDF keeps its
   first download time (Task 2: `test_copied_pdf_keeps_downloaded_at`).
2. **The v8 schema must not change the v7 revision**, or the stored v7 records and plan B's rebuild stop matching
   (Task 3: `test_v7_revision_unchanged`).
3. **A footnote mark is joined across pages only by the same, non-null table number.** A context without a table
   number resolves on its own page only, and a page with two tables never lends a footnote to the other table (Task
   5: `test_cross_page_join_needs_same_table_number`, `test_two_tables_on_a_page_keep_their_footnotes`).
4. **The safety net checks the typed rows of one table only.** An unstated context in a table whose typed rows are
   all `combination` does not vote. In a table with both an `alone` and a `combination` column it votes (Task 8:
   `test_unstated_in_all_combination_table_does_not_vote`, `test_unstated_in_mixed_table_votes`).
5. **One component given alone is not the product alone.** Akynzeo "palonosetron alone" stays `component` and never
   gives the headline. Kaftrio's ivacaftor-monotherapy rows are `component` (Task 7:
   `test_akynzeo_palonosetron_alone_is_component`).

---

## Stage 1: intake (pis)

### Task 1: Formerly authorised medicines, the 31 dropped products, `_en.pdf-<n>`

**Files:**
- Modify: `pis/src/pis/tasks/ema_product_information.py` (`select_products`, `ENGLISH_PDF`, new helpers)
- Test: `pis/tests/test_ema_product_information.py`

**Interfaces:**
- Produces:
  - `STATUSES = ('Authorised', 'Withdrawn', 'Lapsed', 'Expired', 'Revoked', 'Suspended')`.
  - `ENGLISH_PDF = re.compile(r'[_-]en\.pdf(-\d+)?$')`.
  - `_ema_date(value: str) -> date | None`, which reads `DD/MM/YYYY`, the medicines report's format.
  - `_epar_slug(medicine_url: str) -> str | None`: the last path part after `/EPAR/`.
  - `select_products` gains these manifest fields:
    - `medicineStatus`;
    - `authorisationDate` (`marketing_authorisation_date`);
    - `endDate`, which is `withdrawal_expiry_revocation_lapse_of_marketing_authorisation_date`, or
      `suspension_of_marketing_authorisation_date` for `Suspended`;
    - `documentUpdated`, the document's raw `last_updated_date`, used by Task 2.
  - **The join.** The documents report's numbers are stripped of spaces before the join. An eligible medicine with
    no product-information document under its number takes the product-information documents whose URL file name
    starts with `{slug}-epar-product-information`. A medicine already matched never takes a slug match.

- [ ] **Step 1: Write the failing tests**, with rows built from the real reports' field names:
  - `test_formerly_authorised_kept`: a medicine of each of the six statuses gives a row.
  - `test_never_authorised_left_out`: `Application withdrawn`, `Refused`, `Opinion` and
    `Withdrawn from rolling review` give none.
  - `test_status_and_dates`:
    - Sustiva (EMEA/H/C/000249, Withdrawn, `28/05/1999`, `01/02/2024`) gives `medicineStatus` `Withdrawn`,
      `authorisationDate` 1999-05-28 and `endDate` 2024-02-01;
    - an Authorised product has a null `endDate`.
  - `test_suspended_end_date_from_suspension_field`.
  - `test_trailing_space_in_document_number_joins`: Agamree, document number `"EMEA/H/C/005679 "`.
  - `test_slug_fallback`: Cimzia, a medicine 001037 with `medicine_url` `…/EPAR/cimzia` and a document filed under
    000740 named `cimzia-epar-product-information_en.pdf`, gets that document.
  - `test_slug_never_replaces_a_number_match`: a medicine with a document under its own number keeps it, even when a
    slug match exists.
  - `test_en_pdf_numbered_suffix_accepted`: Clopidogrel ratiopharm `…_en.pdf-0` is `pending`, not `skipped_url`.
- [ ] **Step 2: Run them; they fail.**
- [ ] **Step 3: Implement.** Update the docstrings of `select_products` and the module.
- [ ] **Step 4: Check on the stored reports, with no download.** Run `select_products` on
  `/tmp/claude-1017/s/793619994082/scratchpad/ema-in/{medicines,documents}.json`. Expect:
  - about 1,958 rows;
  - the 1,543 earlier matches unchanged (same `documentUrl` per product);
  - 31 more authorised products;
  - about 384 formerly authorised ones.

  Record the counts in the ledger, and list any product whose match changed. Each change is a bug.
- [ ] **Step 5: Run the tests and `make lint-pis`; they pass. Commit**
  `pis: EMA intake keeps formerly authorised medicines, strips document numbers, falls back to the EPAR slug`.

### Task 2: Incremental download and a second retry pass

**Files:**
- Modify: `pis/src/pis/tasks/ema_product_information.py` (spec, `run`, `_download_pdf`), `pis/config.yaml`
  (`side_effects_ema` step)
- Test: `pis/tests/test_ema_product_information.py`

**Interfaces:**
- Consumes: `documentUpdated` (Task 1).
- Produces:
  - Spec field `previous: str | None = None`: the absolute URI of the previous staging version's `input/ema` folder.
  - `carried_forward(rows: list[dict], previous: list[dict]) -> dict[str, dict]`. It maps each product number to the
    previous manifest row whose:
    - `status` is `downloaded`;
    - `documentUrl` is equal;
    - `documentUpdated` is equal. A previous row without `documentUpdated` compares `documentDate`.
  - Each carried row is copied from `{previous}/pdf/{name}` through `StorageHandle` (read, then write) and keeps its
    status `downloaded`.
  - Manifest field `downloadSource`, `copied` or `fetched`.
  - Manifest field `downloadedAt` (ISO UTC). It is the time of the fetch, or the previous row's `downloadedAt` when
    copied. It is null when the previous row has none.
  - **The second pass.** After the first `gather`, rows still `failed` (not those cut off by
    `MAX_CONSECUTIVE_FAILURES`) are fetched once more, one at a time, after `RETRY_PASS_WAIT_SECONDS = 600`.
  - `pis/config.yaml`: `previous: gs://side_effects_staging/ema/2026-12-10/input/ema`, with a comment that each new
    staging version moves it to the last one.

- [ ] **Step 1: Write the failing tests**, with `_get` monkeypatched and a `tmp_path` release:
  - `test_unchanged_pdf_copied_not_fetched`: `_get` is never called for it, the bytes equal the previous PDF's, and
    `downloadSource` is `copied`.
  - `test_changed_date_fetched`.
  - `test_new_product_fetched`: a withdrawn medicine not in the previous manifest.
  - `test_copied_pdf_keeps_downloaded_at` (Review Focus 1).
  - `test_no_previous_fetches_everything`.
  - `test_second_pass_retries_failed_rows_once`: the first `_get` raises 429 for a row and the second pass succeeds.
    The row is `downloaded`, and `time.sleep` is monkeypatched and called with 600.
- [ ] **Step 2: Run them; they fail.**
- [ ] **Step 3: Implement.** Update the task docstring.
- [ ] **Step 4: Run the tests and `make lint-pis`; they pass. Commit**
  `pis: EMA intake copies forward unchanged PDFs and retries failed downloads in a second pass`.

## Stage 2: extraction (pts)

### Task 3: Schema v8 and prompt v8

**Files:**
- Create: `pts/src/pts/transformers/clinical_mira/side_effects/prompts/extract_v8.txt`
- Modify: `side_effects/schemas.py`, `side_effects/extract.py` (`side_effects_revision`, `extract_units`,
  `merge_halves`, `needs_retry`), `staged_outputs.py` (`revisions` passes the prompt's schema)
- Test: `test_schemas.py`, `test_extract.py`, `test_staged_outputs.py`

**Interfaces:**
- Produces, in `schemas.py`:
  - `ExtractPrompt` adds `'extract_v8'`.
  - `SideEffectContextV8(SideEffectContext)` adds:
    - `table_number: str | None`;
    - `table_caption: str | None`;
    - `column_header: str | None`;
    - `row_marks: list[str] = []`;
    - `term_as_written: str | None`.

    Each field's description says the page writes it so, as in design goal 1. `treatment_description`'s description
    is overridden to name the drug alone too (design goal 3, with its examples).
  - `SideEffectV8(SideEffect)` with `contexts: list[SideEffectContextV8]`.
  - `Footnote(BaseModel)`: `marker: str`, `text: str`, `table_number: str | None`.
  - `ScopeStatement(BaseModel)`:
    - `text: str`, the sentence, heading or caption as written;
    - `treatment: str | None`, the treatment it names, as written;
    - `source: Literal['clinical_trial', 'postmarketing'] | None`;
    - `applies_to: str`, a table number ("Table 2"), `following text` or `section`.
  - `SideEffectExtractionV8(BaseModel)`:
    - `adverse_events: list[SideEffectV8]`;
    - `footnotes: list[Footnote] = []`;
    - `scope_statements: list[ScopeStatement] = []`.
  - `extraction_schema(prompt: ExtractPrompt) -> type[BaseModel]`: `SideEffectExtractionV8` for `extract_v8`, else
    `SideEffectExtraction`.
- Produces, in `extract.py`:
  - `side_effects_revision(model, system_prompt, render_version, effort, max_tokens, schema=SideEffectExtraction)`.
  - `extract_units` validates with and digests `extraction_schema(prompt)`.
  - `merge_parts(outputs: list[str], schema: type[BaseModel]) -> str` replaces `merge_halves`.
    - It concatenates the events, the footnotes and the scope statements, in part order.
    - It drops a footnote repeated with the same `(marker, text, table_number)`.
    - It drops a scope statement repeated with the same `(text, applies_to)`.
- **The prompt.** `extract_v8.txt` is v7 with these changes:
  - v7's continued-table rule also takes the caption and the table number from the context page.
  - v7's joined-term rule adds: record the cell text before splitting in `term_as_written`.
  - New rules, in the design's order (goal 3):
    1. the structure fields and the footnote list, every footnote on the page whether or not a row carries its
       marker;
    2. `treatment_description` records the drug alone too. It comes from the caption, the column header, the section
       heading or the introducing sentence, for every row of that table on every page. Give the five examples, and
       Akynzeo's "palonosetron alone" as a component, not the product alone;
    3. `source` carried the same way;
    4. `table_caption` covers the introducing sentence or heading;
    5. **scope statements.** List every sentence, heading or caption on the page that says which treatment or source
       the text after it, or a named table, comes from. That includes:
       - the 4.8 opening, as `section`;
       - a subsection heading such as "Monotherapy" or "Combination with ipilimumab", or a paragraph before or after a
         table, as `following text`;
       - a caption or introducing sentence, as its table number.

       List them in page order;
    6. conditions written into the term move to `patient_population`, `treatment_description` or `dose`, with the
       Wegovy and Rybelsus examples. Timing and setting qualifiers stay;
    7. the four smaller rules.
  - The wording is left to the builder; the v7 quote rules stay word for word.

- [ ] **Step 1: Write the failing tests:**
  - `test_v7_revision_unchanged` (Review Focus 2): `side_effects_revision('claude-haiku-5-5',
    load_prompt('extract_v7'), 1, 'medium', 32000)` equals `efc671f659fab89b…ea5dc` (the full hex in Global
    Constraints).
  - `test_v8_revision_differs_and_uses_v8_schema`.
  - `test_v8_parses_v7_shaped_output`: a v7 JSON validates as `SideEffectExtractionV8`, with no footnotes, no marks
    and null structure fields.
  - `test_extract_v8_prompt_rules`: the prompt contains `table_number`, `row_marks`, `term_as_written`, `footnotes`,
    `capecitabine monotherapy`, `SPRYCEL used as single-agent therapy`, `palonosetron alone`, `patient_population`,
    `retinal photocoagulation`, `Grade ≥ 3 of`, `scope_statements` and `following text`, and v7's
    `The evidence_quote must contain the adverse event term`.
  - `test_merge_parts_keeps_footnotes_once`.
  - `test_merge_parts_keeps_scope_order`: half 1's scope statement comes before half 2's, and a statement both halves
    give (the overlap) appears once.
  - `test_staged_revision_follows_prompt_schema`: `SIDE_EFFECTS_EMA.revisions(..., prompt='extract_v8')` equals
    `side_effects_revision(..., schema=SideEffectExtractionV8)`.
- [ ] **Step 2: Run them; they fail.**
- [ ] **Step 3: Write `extract_v8.txt` and implement.** Keep `EXTRACT_PROMPT = 'extract_v7'` here: Task 9 switches
  it with the `logic_version` bump.
- [ ] **Step 4: Run the pts tests; they pass. Commit** `pts: side effects schema and prompt v8 (table structure, footnotes, drug-alone treatment)`.

### Task 4: Quarter pages and the first-page SmPC count

**Files:**
- Modify: `side_effects/units.py` (`pages_to_read`), `side_effects_ema.py` (`_retry_capped`), `side_effects/extract.py`
  (the batch suffix for attempt 4)
- Test: `test_units.py`, `test_extract.py`, `test_side_effects_ema.py`

**Interfaces:**
- Consumes: `half_units`, `merge_parts` (Task 3).
- Produces:
  - `MAX_SPLIT_DEPTH = 2` in `side_effects_ema.py`.
    - A half whose run stops at `max_tokens` is halved again with `half_units(half)`, at attempt 4 and batch suffix
      `-quarter`. Its keys are `…|half=n|half=m`.
    - A unit-run is replaced when every leaf of its split has output; the leaves are merged in page order with
      `merge_parts`.
    - A leaf still capped at depth 2 leaves the product `failed` with `max_tokens`.
    - Quarters count towards `max_compute`.
    - `counts['quartered']` counts the unit-runs that needed quarters.
  - `pages_to_read` always includes page index 0, so pdfplumber reads the first page's "1. NAME OF THE MEDICINAL
    PRODUCT" (Pomalidomide Teva, 006302).

- [ ] **Step 1: Write the failing tests:**
  - `test_capped_half_split_into_quarters`: the fake client caps a unit's run 1 and its half 2. The product is
    `extracted`, the merged output holds half 1's and both quarters' events, and `counts['quartered'] == 1`.
  - `test_capped_quarter_fails_product`: also capping a quarter gives `failed`, `max_tokens`, and no raise.
  - `test_quarters_count_towards_max_compute`.
  - `test_pages_to_read_includes_first_page`.
- [ ] **Step 2: Run them; they fail. Step 3: implement. Step 4: run the pts tests; they pass. Commit**
  `pts: side effects split a capped half-page into quarters; read the first page for the SmPC count`.

## Stage 3: structure and summary (pts)

### Task 5: Structure columns and the footnote join

**Files:**
- Create: `pts/src/pts/transformers/clinical_mira/side_effects/structure.py`
- Modify: `side_effects/layers.py` (`_CONTEXT_FIELDS`, `_OUTPUT_DTYPE`, `_RENAMES`, `_CONTEXT_COLUMNS`,
  `_contexts_from`, `grounded_frames`)
- Test: `pts/tests/clinical_mira/side_effects/test_structure.py`, `test_layers.py`

**Interfaces:**
- Produces:
  - Context columns:
    - `tableNumber`, `tableCaption`, `columnHeader` and `termAsWritten`: the mode over the merged runs, ties sorted
      first;
    - `rowMarks: list[str]`: the mode of the sorted list, normalised by `marker_key`.

    They are null or empty for v7 records. They are not in the merge key.
  - `table_key(table_number: str | None) -> str | None`: `Table 2`, `TABLE 2.` and `table 2` give `table2`; text
    without a number gives None.
  - `marker_key(marker: str) -> str`: NFKC, stripped. Superscript digits become digits; the case is kept.
  - `footnotes_frame(extractions: pl.DataFrame, units: pl.DataFrame, runs: int) -> pl.DataFrame`. It gives one row per
    `(emaProductNumber, smpcId, page, tableKey, markerKey)`, with `text` (the mode of the normalised texts over runs)
    and `agreement` (share of runs).
  - `FOOTNOTE_REACH = 2` (pages).
  - `resolve_footnotes(contexts: pl.DataFrame, footnotes: pl.DataFrame) -> pl.DataFrame` adds:
    - `rowFootnotes: list[struct{marker: str, text: str, page: int}]`;
    - `unresolvedMarks: list[str]`.

    For each mark it tries, in order, and the first match wins:
    1. the context's page, any table key equal or null on either side;
    2. the pages after, then before, up to `FOOTNOTE_REACH` pages away in the same `smpcId`. Each needs the same
       non-null table key on both sides.
  - `grounded_frames` returns `(contexts, dropped, footnotes)`. Update its callers (the step and the experiment
    rebuild scripts).

- [ ] **Step 1: Write the failing tests:**
  - `test_table_key_forms`.
  - `test_marker_key_superscripts`: `¹` gives `1`, and `a` and `A` stay apart.
  - `test_footnote_on_same_page_resolves`: Kalydeco's asterisked row.
  - `test_tecentriq_footnote_on_next_page_resolves`: the row on page 22 marked `ac`, Table 3, and the footnote
    "ac Includes reports of proteinuria, protein urine present…" on page 23, Table 3.
  - `test_ultibro_footnote_on_later_page_resolves`: angioedema marked `2`, a page before the post-marketing footnote
    2 of the same table.
  - `test_cross_page_join_needs_same_table_number` (Review Focus 3): the same with a null table number on the
    context stays unresolved.
  - `test_two_tables_on_a_page_keep_their_footnotes`.
  - `test_v7_contexts_have_null_structure`: a v7 record gives null columns and empty lists, and nothing raises.
  - `test_structure_mode_over_runs`: two runs "Table 2" and one "Table 2." give `Table 2`.
- [ ] **Step 2: Run them; they fail. Step 3: implement. Step 4: run the side-effects suite; it passes. Commit**
  `pts: side effects structure columns on contexts and the footnote join across pages`.

### Task 6: Scope statements carried in page order, and label-level defaults

**Files:**
- Create: `pts/src/pts/transformers/clinical_mira/side_effects/scopes.py`
- Modify: `side_effects/indications.py`, `side_effects/prompts/indication.txt` and `side_effects/schemas.py`
  (`Indication` gains `monotherapy_only`)
- Test: `pts/tests/clinical_mira/side_effects/test_scopes.py`, `test_indications.py`

**Interfaces:**
- Consumes: `table_key` and the structure columns (Task 5); `ScopeStatement` (Task 3); plan B's `Indication`,
  `read_indications` and `merge_indications`.
- Produces, in `scopes.py`:
  - `LEVELS = ('row', 'footnote', 'column', 'caption', 'heading', 'section', 'main_regimen', 'indication')`, nearest
    first. This is the design's precedence list, and Task 7 applies it.
  - `scopes_frame(extractions: pl.DataFrame, units: pl.DataFrame, runs: int) -> pl.DataFrame`. It gives one row per
    `(emaProductNumber, smpcId, page, scopeKey, appliesTo)`, where `scopeKey` is the normalised text. Each row has:
    - `text`;
    - `treatment` and `source`, each the mode over the runs;
    - `agreement`;
    - `level`: `caption` for a table number, `heading` for `following text`, `section` for `section`;
    - `tableKey`, for a caption;
    - `position`: the index of the normalised text in the unit's normalised `page_text`, or 0 when it is not found
      (taken as the top of the page).

    A statement is kept when at least half of the runs give it.
  - `carry_scopes(contexts: pl.DataFrame, scopes: pl.DataFrame, units: pl.DataFrame) -> pl.DataFrame`.
    - **Order.** It orders each `smpcId` by `(page, position)`. A context's position is the index of its
      `evidenceQuote` in its page text, or the end of the page when the quote is not found.
    - **Section scope.** The latest `section` statement at or before the context.
    - **Heading scope.** The latest `heading` statement at or before the context, with no `section` statement after it
      and before the context. A later heading replaces an earlier one, so a heading covers what follows it until the
      next one.
    - **Caption scope.** The context's own `tableCaption`, else a `caption` statement with the context's `tableKey` in
      the same `smpcId`. When there are several, take the latest before the context, else the first after it (a
      paragraph after a table).

    It adds, for treatment:
    - `footnoteText`: the first `rowFootnotes.text`;
    - `columnText`: the `columnHeader`;
    - `captionText`, `headingText` and `sectionText`, from the scopes' `treatment`, or the caption's own text.

    It adds `captionSource`, `headingSource` and `sectionSource` from the scopes' `source`. For the model's own
    `tableCaption`, the source is read by `footnote_says`' post-marketing pattern, or by
    `clinical (?:trial|stud)` for `clinical_trial`.
  - `label_defaults(products: pl.DataFrame) -> pl.DataFrame`. It gives one row per product, with:
    - `mainRegimenText`: `studiedWith` when `hasDrugAloneData` is false. It is null otherwise: drug-alone data beside
      other regimens do not say which rows are which.
    - `indicationText`: `indicationRegimen` when `indicationCombinationOnly`, "monotherapy" when
      `indicationMonotherapyOnly`, else null.
- Produces, beside plan B's indication read:
  - `Indication.monotherapy_only: bool = False`: every indication is the drug given alone.
  - `indication.txt` asks for it. The prompt's digest and revision change, so the 4.1 reads are made again (under $1).
  - `read_indications` adds `indicationMonotherapyOnly`.

- [ ] **Step 1: Write the failing tests:**
  - `test_scopes_kept_by_run_majority`: a statement given by one run of three is dropped; one given by two is kept.
  - `test_section_scope_covers_later_pages`: Sprycel's 4.8 opening on page p covers a context on page p+2.
  - `test_heading_scope_ends_at_next_heading` (Review Focus 1): Opdivo's "Monotherapy" heading covers Table 18. The
    "Combination with ipilimumab" heading after it takes over for the next table.
  - `test_section_statement_ends_heading`.
  - `test_caption_scope_by_table_number_on_continued_page`: Capecitabine Accord's Table 5 caption,
    "capecitabine monotherapy", reaches Table 5's rows on the next page.
  - `test_caption_after_table_applies`: a paragraph after a table that names it.
  - `test_scope_on_another_smpc_not_carried`.
  - `test_label_defaults`: Ibrance (no drug-alone data) gets `mainRegimenText`, "with letrozole or fulvestrant", from
    its `studiedWith`. Keytruda (drug-alone data) gets none. A `monotherapy_only` 4.1 gives "monotherapy".
  - `test_indication_monotherapy_only`: a fake client's answer reaches `indicationMonotherapyOnly`.
- [ ] **Step 2: Run them; they fail. Step 3: implement. Step 4: run the side-effects suite; it passes. Commit**
  `pts: side effects scope statements carried in page order, label-level regimen defaults`.

### Task 7: Precedence, provenance, footnote effects, shared rates, cut cells

**Files:**
- Modify: `side_effects/structure.py` (`footnote_says`, `join_cut_cells`), `side_effects/regimens.py`
  (`type_regimens` takes a pairs frame, `regimen_candidate`), `side_effects/labels.py` (`_regimens`,
  `_attribution`, `label_contexts`), `side_effects/layers.py` (`_grounded` calls the cut-cell join on the per-run
  rows, before grounding splits them into contexts and drops; `_POPULATION_ENTRY`)
- Test: `test_structure.py`, `test_regimens.py`, `test_labels.py`, `test_layers.py`

**Interfaces:**
- Consumes: `abbreviates` and `canonical_partners` (plan B), `rowFootnotes` (Task 5), and Task 6's level columns,
  `LEVELS` and `label_defaults`.
- Produces:
  - `regimen_candidate(text: str | None) -> bool` in `regimens.py`. It is false for:
    - a frequency band word or a `frequency` heading;
    - a text whose `severity_scope` is not `other`;
    - `n = …`, numbers or `%` only;
    - "system organ class", "adverse reaction(s)" or "MedDRA".
  - `regimen_texts(contexts: pl.DataFrame) -> pl.DataFrame`: the distinct `(emaProductNumber, text)` pairs of every
    level's text (Task 6) that pass `regimen_candidate`. Each text is typed once. `type_regimens(pairs, products, …)`
    types them as it types treatments today. Its record text is unchanged, so stored typings carry over.
  - `component_alone(text: str, substances: list[str]) -> bool`. It is true on a product with more than one substance
    when the text names some but not all of them (or `abbreviates` one) with `alone`, `monotherapy` or
    `single-agent`.
  - `footnote_says(text: str, substances: list[str]) -> str | None`, tried in this order:
    1. `not_components` for `not (?:\w+ )?with (?:the )?(?:individual|single|mono)\w* components?`;
    2. `postmarketing` for `post-?marketing|spontaneous(?:ly)? report|since (?:the )?(?:market|authori)`;
    3. `component_alone` by `component_alone`;
    4. `combination_only` when the text types to `combination`;
    5. else None.
  - **Precedence, in `label_contexts`.**
    - **Treatment.** Walk `LEVELS` in order, using the context's `treatmentDescription` for `row`. The first level
      whose text types to something other than `unstated` or undecided wins.
      - It sets `regimenType`, `regimenPartners`, `scopedTreatment` (the winning text) and `treatmentFrom` (the
        level).
      - When no level wins, the context is `unstated` and `treatmentFrom` is null.
      - A default (`main_regimen`, `indication`) therefore fills only what nothing in 4.8 states.
    - **Source.** Walk `row` (the context's `source` unless it is `unspecified`), `footnote` (`footnote_says` gives
      `postmarketing`), `caption`, `heading`, then `section`. This sets `source` and `sourceFrom`. When no level
      states a source, it stays `unspecified`, with a null `sourceFrom`.
    - **Entries.** `treatmentKey` and the rate entries use `scopedTreatment`. Entries gain `treatmentFrom`.
  - **Footnote effects:** `footnoteSays` is the first non-null `footnote_says` over the context's `rowFootnotes`.
    - `component_alone`, and any winning text `component_alone` accepts, sets attribution `component`.
    - `combination_only` sets `combination`, unless it is the main regimen.
    - `not_components` sets `product`, whatever the regimen.
  - `sharedRate: bool` on contexts is true when `termAsWritten` is set, its `event_key` differs from the event's, and
    it matches `labels._COMPOUND`. Entries in `frequencyByPopulation` gain `sharedRate`, `termAsWritten` and
    `footnotes: list[str]`.
  - `join_cut_cells(rows: pl.DataFrame, units: pl.DataFrame) -> pl.DataFrame`, on per-run rows that carry an
    `eventIndex` (the event's position in its output). A pair joins when all of these hold:
    1. the fragment is the run's last event of table T on page p;
    2. its term grounds on its own nowhere, or its normalised term is within the last 200 characters of page p's
       normalised text;
    3. the continuation is the run's first event of table T on page p+1 of the same `smpcId`, with the same
       non-null table key;
    4. `ground(f'{a} {b}', f'{a} {b}', tail + ' ' + head)` gives no drop reason, where `tail` is page p's last 200
       characters and `head` page p+1's first 200.

    The joined row:
    - is on page p, with the term `f'{a} {b}'`;
    - takes the rate fields of whichever part has a band or a percentage (the continuation's when both have);
    - gets `cutCellJoined` true.

    The continuation row is removed.

- [ ] **Step 1: Write the failing tests:**
  - `test_regimen_candidate_skips_bands_and_grades`: `Very common`, `Grade 3-4`, `N=909` and `MedDRA System Organ
    Class` are rejected; "Atezolizumab monotherapy" is accepted.
  - `test_precedence_nearest_first`: a context with a combination column under an "alone" section scope is
    `combination`, from `column`.
  - `test_row_text_beats_caption`: Rybelsus "when used with insulin or sulfonylurea" in a drug-alone table gives
    `combination`, from `row`.
  - `test_default_never_overrides_stated` (Review Focus 1): an Ibrance context scoped "monotherapy" by its caption keeps
    `alone`, from `caption`. An unscoped one gets the main regimen, from `main_regimen`.
  - `test_indication_default_last`.
  - `test_source_precedence`: a context with an `unspecified` row source under a post-marketing heading gets
    `postmarketing`, from `heading`. A row stating `clinical_trial` keeps it, from `row`.
  - `test_tecentriq_column_header_types_alone`: `treatmentFrom` is `column`.
  - `test_sprycel_section_sentence_types_alone`: "SPRYCEL used as single-agent therapy" gives `alone`, from
    `caption` (it introduces Table 5).
  - `test_kaftrio_ivacaftor_monotherapy_footnote_is_component`.
  - `test_akynzeo_palonosetron_alone_is_component` (Review Focus 5): a treatment and a caption saying "palonosetron
    alone" on Akynzeo (netupitant; palonosetron) give `component`, and the row has no headline from them.
  - `test_ultibro_footnote_1_not_components`: "observed with Ultibro Breezhaler, but not with the individual
    components" gives glaucoma and pyrexia `product`, with `footnoteSays` `not_components`.
  - `test_ultibro_footnote_2_postmarketing`: `sourceFrom` is `footnote`.
  - `test_kalydeco_combination_only_footnote`.
  - `test_shared_rate_from_term_as_written`: nausea and vomiting from "nausea/vomiting" are `sharedRate`; a plain term
    is not.
  - `test_stored_typings_reused`: typing a stored `treatmentDescription` sends no request.
  - `test_rybelsus_gastro_oesophageal_joined`: "Gastro-oesophageal" at the end of page p and "reflux disease" at the
    start of p+1, same table, give one row "Gastro-oesophageal reflux disease" with the band.
  - `test_kyinsu_naion_joined`: "Non-arteritic anterior ischaemic" with "optic neuropathy".
  - `test_no_join_across_different_tables`.
  - `test_no_join_when_joined_term_not_on_pages`.
- [ ] **Step 2: Run them; they fail. Step 3: implement**, with the docstrings of `label_contexts` and
  `_attribution` updated. **Step 4: run the side-effects suite; it passes. Commit**
  `pts: side effects regimen and source by precedence with provenance; footnote effects; shared rates (D44); cut cells`.

### Task 8: The headline counts every non-combination context

**Files:**
- Modify: `side_effects/layers.py` (`_combination_block` becomes `_all_combination_table`; `_headline_flags`)
- Test: `test_layers.py`

**Interfaces:**
- Consumes: `regimenType`, `tableNumber`, `tableCaption` and `columnHeader`, and attribution after Task 7, and D46's
  block (`_combination_block`; B's block split was dropped, D50).
- Produces:
  - **The block** is `(emaProductNumber, smpcId, table_key(tableNumber))`. When `tableNumber` is null, it is D46's
    block: the "Table N" `tableLocation` names, else the page. A continuation page of a numbered table joins that
    table's block (B's Cabometyx leak).
  - `_all_combination_table() -> pl.Expr` is true for a context in a block whose own typed contexts (`regimenType`
    other than `unstated`) are all `combination`, at least one of them.
  - **Primary on a drug-alone label (`hasDrugAloneData` true):** own, won, eligible contexts whose `regimenType` is
    `alone`, `pooled` or `unstated`, or that are the main regimen. An `unstated` one does not vote when
    `_all_combination_table()` holds. `combination`, `sequence`, `comparator` and `component` contexts never vote.
  - Labels without drug-alone data, and unread labels, keep today's rule. The headline order stays.
  - **The stated table band** (rebuilt here, D50): a band stated in a numbered table's column, for the row's own
    regimen, is preferred to one derived from a prose percentage (Kalydeco dizziness: very common).
  - **Column groups:** a `columnHeader` that names a combination group types that group's cells `combination`
    (Libtayo arthritis).
  - Shadowing keeps D51's agreement condition.
  - Update `_headline_flags`'s docstring. D46 is replaced in the decision log in Task 12.

- [ ] **Step 1: Write the failing tests:**
  - `test_unstated_in_unnamed_page_with_combination_votes`: the Isentress case. The event's unstated context sits on
    a page holding another event's combination context and has no table number. It now votes.
  - `test_unstated_in_all_combination_table_does_not_vote` (Review Focus 4): a Revlimid "Table 2" whose typed rows
    are all combination.
  - `test_unstated_in_mixed_table_votes` (Review Focus 4).
  - `test_combination_and_component_never_vote`.
  - `test_kalydeco_ear_pain_gets_headline`: plan B's `test_kalydeco_monotherapy_row_without_primary_stays_null` is
    turned around. Ear pain in Table 4, captioned for ivacaftor alone, gets its band.
  - `test_no_drug_alone_rule_unchanged`: Ibrance's main regimen rule is as before.
  - `test_stated_table_band_wins_over_prose_band`: Kalydeco dizziness is very common.
  - `test_continuation_page_joins_its_table_block`: Cabometyx Table 3's continuation page is not its own block.
  - `test_libtayo_column_group_is_combination`: arthritis does not take the combination group's "common".
- [ ] **Step 2: Run them; they fail. Step 3: implement. Step 4: run the side-effects suite; it passes. Commit**
  `pts: side effects headline counts every non-combination context, with a per-table safety net (replaces D46)`.

### Task 9: Wire into the step, intake columns, v8 by default, logic_version 11

**Files:**
- Modify: `side_effects_ema.py` (`_products`, `stage_side_effects`, `ProductRead.downloaded_at`), `side_effects/extract.py`
  (`EXTRACT_PROMPT = 'extract_v8'`), `staged_outputs.py` (`logic_version=11`)
- Test: `test_side_effects_ema.py`, `pts/tests/clinical_mira/test_staged_outputs.py`

**Interfaces:**
- Consumes: Tasks 3–8.
- Produces:
  - `products` and `summary` gain `medicineStatus`, `authorisationDate` and `endDate`, taken from the manifest; they
    are null when the manifest lacks them.
  - `downloadedAt` is the manifest's when present, else plan B's blob mtime.
  - The order is:
    1. grounding, with the cut-cell join;
    2. `resolve_footnotes`, then `scopes_frame` and `carry_scopes`;
    3. the main-regimen read and the 4.1 read, then `label_defaults`;
    4. `type_regimens(regimen_texts(...))`;
    5. `label_contexts`, which applies the precedence;
    6. `summary_frame`;
    7. the judge.
  - `contexts` gains the Task 5–7 columns, `treatmentFrom` and `sourceFrom` among them. The summary gains
    `treatmentFrom` and `sourceFrom`, from the context that set the headline.
  - Metadata `counts` gains:
    - `footnotes`, `scope_statements`;
    - `marks`, `marks_resolved`;
    - `treatment_from`, `source_from`: contexts by level, nulls included;
    - `cut_cells_joined`;
    - `quartered`;
    - `capped_unit_runs` (first-pass `max_tokens`).

- [ ] **Step 1: Write the failing tests:**
  - `test_products_and_summary_carry_medicine_status`: a Withdrawn Sustiva manifest row.
  - `test_downloaded_at_prefers_manifest`: a copied PDF's blob mtime is the copy time, so the manifest's value wins.
  - `test_summary_headline_traceable`: a summary row's `treatmentFrom` and `sourceFrom` are those of the context that
    gave its band.
  - `test_structure_counts_in_metadata`.
  - `test_default_prompt_is_v8`.
  - `test_logic_version_is_11`, replacing plan B's `test_logic_version_is_10`. In `test_staged_outputs.py`, assert 11
    and loop over `(6, 7, 8, 9, 10)`.
  - Add the `extract_v8.txt` digest and the new `indication.txt` digest to `test_regimen_and_judge_prompts_are_pinned`.
- [ ] **Step 2: Run them; they fail. Step 3: implement. Step 4: run the pts tests and `make lint-pts`; they pass.
  Commit** `pts: side effects stage the v8 structure, intake columns and counts (logic_version 11)`.

## Stage 4: sample

### Task 10: Sample manifest and the Part C checks

**Files:**
- Create: `experiments/side_effects/partC/sample_manifest.py`, `experiments/side_effects/partC/checks.py`,
  `experiments/side_effects/partC/test_partC.py`
- Modify: `pts/config.yaml` (`side_effects_ema_sample` reads `input/ema/sample-c.jsonl`)

**Interfaces:**
- Produces:
  - `sample_c(manifest: list[dict], sample100: list[dict]) -> list[dict]` writes `<release>/input/ema/sample-c.jsonl`.
    It takes the 100 rows of `sample-100.jsonl` plus these numbers, those not already in it:
    - the readers' 10 labels: Keytruda 003820, Ibrance 003853, Thalidomide BMS 000823, Kyinsu, Onbrez, Ultibro,
      Afstyla 004075, Kaftrio 005269, Kalydeco 002494 and Rybelsus 004953;
    - the gold medicines of `fullrun/score_gold.py` still authorised, plus Olanzapine Apotex 001178, Sustiva 000249
      and Docetaxel Mylan 002317;
    - Orkambi 003954, Symkevi 004682, Alyftrek 006382, Tecentriq 004143 and Yescarta 004480;
    - Wegovy 005422 and Kayshild 006426;
    - the six labels of design goal 3: Capecitabine Accord 002386, Sprycel 000709, Revlimid 000717, Opdivo 003985
      and Akynzeo 003728, with Tecentriq already in;
    - Tecvayli 005865 and Pomalidomide Teva 006302, which test the intake fixes.

    Look up Kyinsu's and Onbrez's numbers in the manifest. It fails on a number not in the manifest.
  - `checks.py SAMPLE_SNAP PARTA_SNAP PARTB_SNAP OUT` prints, and writes `OUT/gates.json`:
    - **Fill rates:** `tableNumber` among table contexts; captions among numbered tables; table contexts with a null
      treatment and with `unspecified` source, beside Part A's and B's on the same products. A treatment from any
      level counts as stated.
    - **Provenance:** contexts by `treatmentFrom` and by `sourceFrom`, for each product and overall.
    - **The scope packets:** for each reader label, 40 contexts (seed 0) drawn from those a scope or default reached
      (`treatmentFrom` not `row`), plus 10 left `unstated`. Each one shows the term, page, `scopedTreatment`,
      `treatmentFrom`, `source`, `sourceFrom` and the scope's text. They are written to `OUT/scope-packets/`.
    - **Footnotes:** `marks_resolved / marks`, by product.
    - **The 1,700-row set:** `headline_wait_set(snap)` gives, from Part A, the `product` rows on drug-alone labels
      with a null headline whose own unstated contexts sit in a combination block. Report the share of those, on
      sample products, that now have a headline, and draw 40 of them (seed 11) for the leak read. The draw includes
      the rows Task 8's block split and stated table band give a headline (D50); the bar is B's, at most 2 of 40.
    - **Capped units:** capped unit-runs, halved, quartered, and failed products.
    - **Rybelsus:** hypoglycaemia's entries and bands.
    - **Rows:** rows gained and lost against Part A and B, by attribution.

- [ ] **Step 1: Write the failing tests:** `test_sample_c_includes_listed_and_sample100`,
  `test_sample_c_fails_on_unknown_number`, `test_headline_wait_set` on a small fixture, and
  `test_scope_packets_seeded`.
- [ ] **Step 2: Implement; the tests pass. Commit** `chore: side effects Part C sample manifest and checks`.

### Task 11: Intake run, image and the sample run

Use the `staging-dag-run` skill, with `dag.partial_subset` (memory: `dag.test` skipping tasks).

- [ ] **Step 1: Build the images.**
  - Set dev versions: `uv --directory pis version <base>.dev<N>` and the same for pts.
  - Run `make build` in `pis/` and in `pts/`.
  - Pin both tags in `side_effects_staging.yaml` and `side_effects_sample.yaml`. Set `staging_version` to the run
    date in both, `2026-12-18` or later.
  - **Commit** `orchestration: side effects Part C images and staging version`. Push.
- [ ] **Step 2: Run the intake.** Run `side_effects_staging` with only `pis_side_effects_ema` (`partial_subset`).
  - Expect about 1,958 manifest rows: about 1,540 copied and about 420 fetched.
  - Check that the 31 products, the formerly authorised ones, Clopidogrel ratiopharm and the earlier 429 failures
    are downloaded.
  - Record the counts and the time in the ledger.
- [ ] **Step 3: Write the sample manifest** with `sample_manifest.py` against the new release. Record its size, which
  should be about 130–140.
- [ ] **Step 4: Measure before you spend.** Count the pending extractions for the sample: the units of its PDFs ×
  3, without an `ok` v8 record. Estimate the cost at plan 2e's $/unit-run × 1.3 for v8's longer output.
  - Set `max_compute` to the pending count plus 25% for retries and splits.
  - Set `max_judge` 300.
  - **Stop and ask David if the estimate with the judge passes $10.**
- [ ] **Step 5: Run `side_effects_sample`.** Check:
  - every task succeeded and no VM is left;
  - no product failed at the output cap.

  Record the tag, counts and cost (`batch_cost.py`) in the ledger.
- [ ] **Step 6: Tecentriq recall.** Run `recall_judge.py` on every Tecentriq unit of the snapshot. That is about $1.50;
  stop if its estimate passes $2. Record found and missed per page.
- [ ] **Step 7: Copy the snapshot** to the scratchpad (`partC-sample-snap/`).

### Task 12: Sample gates, readers, the request for the full run

**Files:**
- Create: `docs/side-effects/research/2026-12-18-part-c-sample.md` and its folder
- Modify: `docs/side-effects/decision-log.md`, `docs/side-effects/backlog.md`, `docs/side-effects/progress.md`,
  `pts/config.yaml`

- [ ] **Step 1: Run the gates.** Use `checks.py`, `fullrun/score_onsides.py` and `fullrun/score_gold.py` restricted to
  the sample's products, and `sample/evaluate.py`. All are against Part A on the same products, with B beside it:
  - **Fill rates:**
    - `tableNumber` ≥ 0.95 of table contexts;
    - a caption or introducing sentence on ≥ 0.90 of numbered tables;
    - unstated treatment below 83% and unspecified source below 53% of table contexts;
    - on the reader labels, at least 95% of contexts whose regimen the label states anywhere in 4.8, or in 4.1,
      carry it with the right `treatmentFrom` (the readers' ruling in Step 3).
  - **Footnote marks** resolved ≥ 0.90.
  - **The 1,700-row set** on sample products: headline recovered on ≥ 0.80.
  - **Tecentriq** recall per page ≥ 0.95.
  - **OnSIDES and gold:** precision ≥ Part A − 0.005 and recall ≥ Part A, every arm. Withdrawn gold labels are
    scored on their own.
  - **Judge** weighted precision ≥ Part A's 0.979.
  - **The output cap:** no failed product at `max_tokens`. Report the share of capped unit-runs.
  - **Rybelsus:** hypoglycaemia's conditions are separate entries, and the `common` band is kept.
- [ ] **Step 2: Leak sample.** An Opus reader checks the 40 rows of Task 10 against their rendered pages.
  - **Gate:** at most 2 combination bands taken as the drug's own.
  - If more, tighten the safety net (Task 8), rescore from the stored records (`max_compute` 0), and record it.
- [ ] **Step 3: Readers.**
  - **Part A's labels:** two Opus readers read the 10 labels as in plan A Task 10
    (`experiments/side_effects/partA/reader_packets.py`).
    - **Gate:** Kaftrio and Kalydeco attribution ≥ 90% right.
  - **The six example labels:** one reader checks the drug-alone treatment on Capecitabine Accord, Sprycel, Revlimid,
    Tecentriq and Opdivo, and Akynzeo's component.
  - **The scope chain:** the readers check the scope packets (Task 10) against the rendered pages.
    - For each context: is the regimen the label states for it there? Does `treatmentFrom` name the sentence,
      heading, caption, column or footnote that states it?
    - For each `unstated` context: does the label state a regimen for it anywhere in 4.8 or 4.1?
    - The share right over the contexts with a stated regimen is the 95% gate. Wrong scopes are listed by level.
  - **Ines's open questions:** the readers rule on them on the sample:
    - pure symptom descriptions as manifestations (#4);
    - `placebo_only` without placebo named;
    - `grouping` rows with a headline;
    - mixed-source rows.

  **Any gate that fails stops here and goes to David with the numbers.** A second sample run, if a fix needs one, stays
  within the $15.
- [ ] **Step 4: Restore** the standing `max_compute` and `max_judge` (Global Constraints) in `pts/config.yaml`.
- [ ] **Step 5: Write up.**
  - **The research note:** gates, the leak read, the readers, Ines's questions, cost.
  - **Decisions D49 onward**, numbered after plan B's:
    - schema and prompt v8, and the drug-alone treatment;
    - scope statements carried in page order, the label-level defaults, the precedence and `treatmentFrom` and
      `sourceFrom`;
    - the footnote join;
    - the typing precedence and footnote provenance;
    - the headline rule, which replaces D46;
    - the intake changes, with D45's statuses;
    - quarter pages.
  - Move the done items out of the backlog, and update `progress.md`.
  - **The request for the full run**, a section ending the note:
    - about 1,958 labels;
    - the cost projected from the sample's $/unit-run (about $70–80);
    - the guards: `max_compute` from the pending count plus 25%, `max_judge` 2000;
    - the gates it will face.

    Also write it to `~/vault-outbox/2026-12-18-side-effects-part-c-full-run-request.md`.
  - **Commit** `docs: side effects Part C sample, gates and full-run request`. Open the PR to the fork's main and
    merge it.
- [ ] **Step 6: Ask David for the full run** with the sample's figures, and stop.

## Stage 5: full run (only after David approves it under D21)

### Task 13: Full run

- [ ] **Step 1: Record David's approval** in the decision log, with the amount.
- [ ] **Step 2: Set the guards.** In `pts/config.yaml`, set `side_effects_ema`'s `max_compute` to the pending count
  (measured as in Task 11 Step 4) plus 25%, and `max_judge` 2000. **Commit** and push.
- [ ] **Step 3: Run the pts step.** Run `side_effects_staging`, pts step only, on the Task 11 release and image.
  Expect about 1,958 products. Stop and ask if the spend passes the approved amount.
- [ ] **Step 4: Record and copy.** Record the tag, counts, capped share and cost in the ledger. Copy the snapshot to
  the scratchpad (`partC-snap/`).

### Task 14: Full-run gates and write-up

- [ ] **Step 1: Run the gates.** These are Part A's full-table gates against `efc671f659fa-p922902c3`, on the
  products both runs share, with B beside them. Score the withdrawn medicines and the 31 recovered products on their
  own. Run the sample's fill-rate and footnote measures on the whole run. **Any gate that fails goes to David with
  the numbers.**
- [ ] **Step 2: Write up.** Write the research note, update the decision log, backlog and progress, and restore the
  standing guards. **Commit** `docs: side effects Part C full run, scores`. Open the PR to the fork's main and merge
  it.
