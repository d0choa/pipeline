# Plan 2d — Last fixes before the full EMA run

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Recover the footnote manifestations grounding drops for lack of a quote, clean `frequencyByPopulation`
(subset rates, comparator arms, fragmented labels), and teach the prompt sub-rows, "including" lists, split cells,
comparator arms and subset rates; check the gold and OnSIDES, then rerun the 100-product sample and compare with plan 2c.

**Architecture:** All code changes are in the pts `side_effects` package. Tasks 1–3 change grounding and the layers
only, so Task 1's gain is measured on the stored v6 extractions without spend. Task 4 adds prompt v7, which changes the
extraction revision: the benchmarks and the rerun re-extract. A dev pts image runs the sample DAG as in plan 2c.

**Tech Stack:** as plan 1 (Python 3.13, polars, pdfplumber, pypdfium2, Otter, Airflow 3, `anthropic[google-cloud]`).

**Spec:** `docs/side-effects/research/2026-12-12-sample-rerun-2c.md` ("What to fix before the full run") and its reader
appendices `2026-12-12-sample-rerun-2c/reading-batch-{a,b}.md`; decisions D1–D32 in `docs/side-effects/decision-log.md`
(D31: summary frequency and `frequencyByPopulation`; D32: prompt v6).

## Global Constraints

- All of plan 1's Global Constraints hold (Haiku 5.5 extraction, Sonnet 5.5 judge, batches only through `AnthropicGoogleCloud` as `clinical-staging-llm`, no MedDRA in any output, `gs://side_effects_staging`, provenance columns, commit prefixes `pts:` / `orchestration:` / `docs:` / `chore:`, `--frozen` on every uv command).
- Budget for the whole plan: $15 of Claude spend. Gold check at most $1; OnSIDES v7 run at most $4.50; sample rerun at most $8; recall judge at most $1.50. Each script stops before a batch that would pass its share.
- The rerun uses the same sample manifest (`input/ema/sample-100.jsonl`), the same 300 recall units' seed and the same 20 read products, so the numbers compare like for like with plans 2b and 2c.
- Test pages and terms are the sample's own (the reader appendices, or text from the stored v6 extractions); no invented medical terms where a real one is quoted.
- `staged_outputs.SIDE_EFFECTS_EMA.logic_version` 4 → 5, once, in Task 1.
- This VM does orchestration and light analysis only. Gold (12 PDFs) and OnSIDES (136 PDFs) parse locally as before; Task 1's replay parses at most 5 PDFs; the sample runs on the DAG's VM.
- Branch `se/plan-1` (worktree `.worktrees/se-plan-1`), first merged with `origin/main` (the squash of PR #6). pts tests: `cd pts && uv run --frozen pytest tests/clinical_mira/side_effects`; experiment tests: `cd pts && uv run --frozen pytest ../experiments/side_effects`.

## Review Focus

1. A manifestation without a quote must not be kept because its term occurs somewhere unrelated on the page: its parent must be named on the same text (Task 1: `test_page_quote_needs_parent_on_page`).
2. Excluding subsets must not empty the list of a product whose only rates are per arm with an all-grades column: `all grades`, `All grades`, `any grade` are overall rates (Task 2: `test_population_keeps_all_grades`).
3. Label folding must not merge different populations or regimens: `paediatric patients` ≠ `adults`, `capecitabine monotherapy` ≠ `capecitabine in combination therapy`, `patients with mantle cell lymphoma` ≠ `patients with mantle cell lymphoma treated with lenalidomide` (Task 3: `test_label_key_keeps_distinct_labels`).
4. The unlabelled entry is folded only into a labelled one with the same band and percentage; with a different value it stays (Task 3: `test_population_main_entry_kept_when_values_differ`).
5. A reaction (not a manifestation) without a quote stays dropped, even when its term is on the page (Task 1: `test_reaction_without_quote_stays_dropped`).

---

### Task 1: Ground a footnote manifestation without a quote on its page

Of the v6 sample's no-quote contexts, 88% are manifestations with a parent (1,421 of 1,588 across runs and attempts),
mostly long footnote lists (Yescarta, EMEA/H/C/004143, 004452, 004878, Opdivo).

**Files:**
- Modify: `pts/src/pts/transformers/clinical_mira/side_effects/grounding.py`, `side_effects/layers.py` (`_grounded`, `_CONTEXT_COLUMNS`, `contexts_frame`), `pts/src/pts/transformers/clinical_mira/staged_outputs.py` (`logic_version` 4 → 5 on `SIDE_EFFECTS_EMA`), `docs/side-effects/decision-log.md` (D33)
- Test: `pts/tests/clinical_mira/side_effects/test_grounding.py`, `test_layers.py`

**Interfaces:**
- Produces: `quote_from_page(event: str, parent: str, page_text: str, *, alt_text: str = '', context_text: str = '', term_canonical: str | None = None) -> tuple[str, bool] | None` in `grounding.py`: the quote found and whether it came from `context_text`, or None.
- Produces: contexts column `quoteFromPage` (Boolean, last column), true when the merged context's quote was found by code in every run that produced it.

- [ ] **Step 1: Failing tests** in `test_grounding.py`, on the page text `'Haemorrhages\nPetechiae, epistaxis\nª Haemorrhages includes contusion, haematoma,\nhaemorrhage intracranial and purpura.'`:
  - `test_quote_from_page_finds_footnote_line`: `quote_from_page('Purpura', 'Haemorrhages', page)` returns `('haemorrhage intracranial and purpura.', False)` — the first line, or else pair of adjacent lines joined by a space, that `ground()` accepts as naming the event, searched in `page_text`, then `alt_text`, then `context_text`.
  - `test_quote_from_page_from_context_page`: the same footnote as `context_text` with an unrelated `page_text` returns the line and `True`.
  - `test_page_quote_needs_parent_on_page`: `quote_from_page('Purpura', 'Thrombocytopenia', page)` is None (every long word of the parent, stemmed, must begin a word of the same text, as `_stems_in_quote`).
  - `test_quote_from_page_none_when_term_absent`: `quote_from_page('Ecchymosis', 'Haemorrhages', page)` is None.
- [ ] **Step 2: Failing tests** in `test_layers.py`:
  - `test_manifestation_without_quote_grounded_on_page`: a run's `Purpura` (role `manifestation`, parent `Haemorrhages`, empty quote) on a unit with the page above is a context with `evidenceQuote` the found line, `quoteFromPage` true, and no dropped row.
  - `test_reaction_without_quote_stays_dropped`: the same with role `reaction` is dropped with `no_quote`.
  - `test_quote_from_page_false_for_model_quotes`: a context with the model's quote has `quoteFromPage` false; two runs, one with a quote and one without, merging into one context, give false.
- [ ] **Step 3: Run them** — `cd pts && uv run --frozen pytest tests/clinical_mira/side_effects/test_grounding.py tests/clinical_mira/side_effects/test_layers.py -k "page_quote or quote_from_page or without_quote" -v`. Expected: FAIL (`quote_from_page` not defined).
- [ ] **Step 4: Implement.** `quote_from_page` in `grounding.py` reuses `ground()` per candidate line. In `_grounded`, a row with `dropReason == 'no_quote'`, `eventRole == 'manifestation'` and a non-null `parentEvent` calls it; when it returns, the row takes the quote, `dropReason` null, `contextOnly` from the result, and `quoteFromPage` true; every other row has `quoteFromPage` false. `contexts_frame` aggregates `quoteFromPage` with `.all()`. Bump `logic_version` to 5. Add D33 to the decision log: a manifestation the model gave no quote for is kept when its term and its parent are named on the unit's page (or context page); its quote is that page line, flagged `quoteFromPage`; reactions without a quote stay dropped.
- [ ] **Step 5: Run the side_effects and experiment tests, `ruff check`, `ty check`** — all pass.
- [ ] **Step 6: Commit** — `pts: side effects: ground a footnote manifestation without a quote on its page`.
- [ ] **Step 7 (controller, no spend): replay** the stored v6 extractions (record store runs `2026-12-10-run{1,2,3}*-20261212T13*/T14*`, attempt-aware as `extract_units` reads them) through `dropped_frame` and `contexts_frame` for Yescarta, EMEA/H/C/004143, 004452, 004878 and Opdivo, with units rebuilt from their PDFs by `build_units` (as plan 2c's Task 3). Record no-quote drops before and after and how many recovered contexts' quotes name a footnote. Gate: if fewer than half of these products' no-quote drops come back, stop and rule before Task 2.

### Task 2: Keep subset rates and comparator arms out of the population list and the derived headline

**Files:**
- Modify: `side_effects/layers.py` (`_population_entries`, `summary_frame`)
- Test: `test_layers.py`

**Interfaces:**
- Produces: `_subset() -> pl.Expr` (true when a context's rate counts a subset) and `_comparator() -> pl.Expr` (true when its treatment is a comparator arm) in `layers.py`, used by `_population_entries` and by `summary_frame`'s `main` and `derivable`.

Rules (case-insensitive, on stripped text):
- Comparator: `treatmentDescription` matches `placebo|comparator|\bsoct?\b|standard of care|best supportive care|\bvehicle\b`.
- Subset: `severity` is not null and does not match `^(all|any)( grades?)?$`; or `patientPopulation` matches `\b(who|that) (experienced|developed|had)\b|\bamong\b|\bwith (a|an) [\w -]*\b(reaction|event)s?\b`.
- Subset and comparator contexts are left out of `frequencyByPopulation`, of `main` and of `derivable`. Stated words of all contexts still feed `anyRank` (D31's fallback).

- [ ] **Step 1: Failing tests:**
  - `test_population_excludes_subsets`: an event with `all grades` 40% and `grade ≥3` 5% contexts (no population) has one entry, 40% `very common`, and headline `very common`.
  - `test_population_keeps_all_grades`: severities `All grades` and `any grade` each make an entry.
  - `test_serious_only_rate_gives_no_entry`: an event whose only context is `severity='serious'`, 3% (Yescarta's arrhythmia) has an empty `frequencyByPopulation` and a null `frequencyCategory`.
  - `test_population_excludes_comparator_arms`: treatments `SOCT`, `standard of care` and `comparator: chemotherapy alone` give no entry; `Combination with chemotherapy` gives one.
  - `test_population_excludes_patients_who_had_another_reaction`: population `patients who experienced CRS` gives no entry.
- [ ] **Step 2: Run** — `-k "population_ or serious_only"`. Expected: FAIL on the new tests.
- [ ] **Step 3: Implement** the two expressions and use them as stated above; update `summary_frame`'s docstring.
- [ ] **Step 4: Run the side_effects tests, `ruff check`, `ty check`** — all pass.
- [ ] **Step 5: Commit** — `pts: side effects: population list without subset rates and comparator arms`.

### Task 3: One entry per population and regimen, whatever its wording

**Files:**
- Modify: `side_effects/terms.py` (`label_key`), `side_effects/layers.py` (`_population_entries`), `docs/side-effects/decision-log.md` (D34, covering Tasks 2 and 3)
- Test: `test_terms.py`, `test_layers.py`

**Interfaces:**
- Produces: `label_key(text: str | None) -> str` in `terms.py`: `''` for None; else NFKC and casefold, the `\w+` words without the stop words `patients patient people subjects individuals in with the of and a an treated treatment therapy regimen aged years year age`, a final `s` dropped from words longer than three letters, unique, sorted, joined by one space.

- [ ] **Step 1: Failing tests** in `test_terms.py`:
  - `test_label_key_folds_wording`: equal keys for `capecitabine in combination treatment` / `Capecitabine in combination therapy`; `patients with follicular lymphoma` / `follicular lymphoma`; `adults` / `Adults` / `adult patients`; `adolescents aged 13-17` / `adolescent patients (aged 13-17 years)`.
  - `test_label_key_keeps_distinct_labels`: different keys for `paediatric patients` / `adults`; `capecitabine monotherapy` / `capecitabine in combination therapy`; `patients with mantle cell lymphoma` / `patients with mantle cell lymphoma treated with lenalidomide`.
- [ ] **Step 2: Failing tests** in `test_layers.py`:
  - `test_population_labels_fold`: contexts under `capecitabine in combination treatment` (agreement 1/3) and `Capecitabine in combination therapy` (2/3) give one entry labelled `Capecitabine in combination therapy`, agreement 2/3.
  - `test_population_main_entry_folded`: an unlabelled 12% `very common` entry (1/3) and a `capecitabine monotherapy` 12% `very common` entry (2/3) give one entry, the labelled one, agreement 2/3.
  - `test_population_main_entry_kept_when_values_differ`: with the unlabelled entry at 5% `common`, both entries stay.
- [ ] **Step 3: Run** — expected FAIL.
- [ ] **Step 4: Implement.** `_population_entries` keys on `label_key` of population and treatment; an entry's labels are those of its most agreed context (ties: first in the existing total order); its agreement is the maximum. Then drop the entry with both labels null when another entry of the event has the same `frequencyCategory` and `frequencyPercent` (nulls equal), raising that entry's agreement to the larger of the two. Add D34: subset rates and comparator arms are out of the population list and the derived headline (Task 2), labels fold by `label_key`, and the unlabelled entry folds into a labelled one with the same values.
- [ ] **Step 5: Run the side_effects tests, `ruff check`, `ty check`** — all pass.
- [ ] **Step 6: Commit** — `pts: side effects: fold population and regimen labels by their words`.

### Task 4: Prompt v7

**Files:**
- Create: `side_effects/prompts/extract_v7.txt` (v6 with the changes below)
- Modify: `side_effects/schemas.py` (`ExtractPrompt` adds `'extract_v7'`), `side_effects/extract.py` (`EXTRACT_PROMPT = 'extract_v7'`), `docs/side-effects/decision-log.md` (D35)
- Test: `test_extract.py` (`test_prompt_changes_revision` covers v2–v7; `test_extract_v7_prompt_rules`), `test_staged_outputs.py` (default prompt)

- [ ] **Step 1: Failing test** `test_extract_v7_prompt_rules`: `load_prompt('extract_v7')` contains `never leave it empty`, `indented under another`, `reports of`, `is two events`, `"comparator: "` and `among patients with`; and does not contain `when it is about the pharmacological class, "class_effect"`.
- [ ] **Step 2: Write v7.** In v6's other-product rule, drop `; when it is about the pharmacological class, "class_effect"` (the class-effect rule covers it). Append:
  - `For each term a footnote or parenthetical includes, the evidence_quote is the grouped term and the included term as the page writes them, with "..." between them when other words separate them (e.g. "Haemorrhages includes ... petechiae"); never leave it empty.`
  - `A term indented under another in a table, or listed under it after a colon, is a manifestation of that term, with the frequency its own row gives.`
  - `Terms a sentence lists as making up a reaction ("reports of X included A and B", "X, including A and B") are manifestations of X.`
  - `A term that joins two conditions with "and", "or" or "/" (e.g. "Thrombosis/embolism", "Toxic epidermal necrolysis and Stevens-Johnson syndrome") is two events, each with the same frequency and quote.`
  - `A frequency of an arm the medicine is compared against (placebo, standard of care, SOC or SOCT, chemotherapy alone, another medicine) goes in a context whose treatment_description is "comparator: " followed by the arm as written. When the text says the incidence was the same or similar in that arm, set assertion "placebo_only".`
  - `When a percentage counts only serious, severe, grade ≥ 3, fatal or prolonged cases, set severity to that qualifier as written. A percentage among patients with another reaction (e.g. "among patients with CRS") makes the event a manifestation of that reaction, with that percentage.`
  - Add D35: prompt v7, the rules above.
- [ ] **Step 3: Run the side_effects and experiment tests** — pass. **Step 4: Commit** — `pts: side effects: prompt v7 (footnote quotes, sub-rows, including lists, split terms, comparator arms, subset rates)`.
- [ ] **Step 5 (controller, at most $1 gold, $4.50 OnSIDES):** gold (`run_parity.py --prompt extract_v7`) and OnSIDES (`run_onsides.py --prompt extract_v7 --max-compute 2100`) on the plan 2d code, against v6 rescored on the same code. Stop rule: v7 union events recall below v6's by more than 2 points, union reactions-only precision below v6's by more than 2 points, union percent recall below v6's by more than 2 points, or OnSIDES clean concept recall below v6's: stop and bring the evidence to David. Append the rows to `research/2026-12-11-gold-check-v3.md` and `research/2026-12-11-onsides-benchmark.md`.

### Task 5: Rerun the sample and compare

**Files:**
- Modify: `pts/pyproject.toml` (dev version `27.3.0rc10.dev5`), `orchestration/src/orchestration/dags/config/side_effects_sample.yaml` (`pts_version` pin)
- Create: `docs/side-effects/research/2026-12-12-sample-rerun-2d.md` and its appendix folder `2026-12-12-sample-rerun-2d/`

- [ ] **Step 1:** Bump the pts dev version, push the `pts@v27.3.0rc10.dev5.se-plan-1.<sha>` tag to `opentargets/pipeline` (approved for this work since plan 2b), wait for `tag.yaml`'s image, pin it, commit `orchestration: side effects sample on pts <version>`.
- [ ] **Step 2:** Run the `side_effects_sample` DAG (herdr tab `se-run`), `max_compute 3000`, `max_judge 600`; check every task succeeded and no VM is left; record the snapshot tag, counts, retries and spend.
- [ ] **Step 3:** `recall_judge.py` on the new snapshot into `side_effects_sample/recall-v7` (same seed, 300 units).
- [ ] **Step 4:** `evaluate.py` with `recall-v7`; the same 20 products read by two Opus agents in herdr with plan 2c's reader prompts (scratchpad `sample-snap/read20-v6/prompt-{A,B}.md`) pointed at the new snapshot, asked in addition to check Yescarta's and Brukinsa's manifestations, `frequencyByPopulation` on Yescarta, Tecartus, Capecitabine, Brukinsa and Conexxence, and the Mepact and Pavblu comparator statements.
- [ ] **Step 5:** Write the comparison doc: plan 2c vs 2d for every headline measure of `2026-12-12-sample-rerun-2c.md` (judge precision by group, readers' correct-unique share, duplicates, non-ADR rows, missed manifestations, page recall, frequency fill, drops by reason, `frequencyByPopulation` entries per multi-population row and wrong entries, cost per product), each of the four fixes worked or not, and the full-run projection. Update the findings artifact. Commit `docs: side-effects sample rerun after plan 2d`. Bring the result to David with a recommendation on the full run.

## Not in this plan

- Lay synonyms (fever / pyrexia, decreased potassium / hypokalaemia): the EFO mapping step will merge them.
- A table continued on the next page without its headers losing its frequencies (Capecitabine p18).
- Dropping the product's own name from regimen labels (`capecitabine monotherapy` vs `Monotherapy` stay apart unless one is unlabelled).
- "such as" case narratives, and SOC names emitted as grouping rows.
