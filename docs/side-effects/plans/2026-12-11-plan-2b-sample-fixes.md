# Plan 2b — Fixes from the 100-product sample, then rerun and compare

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix the failure patterns the sample evaluation found (duplicate labels, non-ADR rows, grounding
drops, whole-run page failures, frequency choice, judge coverage, section truncation, extraction cost), check
them on the 12 gold labels, then rerun the same 100-product sample and compare with plan 2a's numbers.

**Architecture:** All changes are in the pts `side_effects` package and its step driver, plus the sample
experiment scripts. A new term-normalisation module keys contexts and the summary, so duplicates merge before
agreement and judging. A new prompt (`extract_v3.txt`) changes the extraction revision, so the rerun
re-extracts the sample (the record store keeps plan 2a's v2 records). The judge gets a reserved sample share
and a `prose_only` reason. A dev pts image runs the sample DAG as in plan 2a.

**Tech Stack:** as plan 1 (Python 3.13, polars, pdfplumber, pypdfium2, Otter, Airflow 3,
`anthropic[google-cloud]`).

**Spec:** `docs/side-effects/research/2026-12-10-sample-evaluation.md` (the findings and the nine proposed
changes; its appendices hold the readers' examples); design `docs/side-effects/design/2026-12-10-side-effects-mvp-design.md`;
decisions D1–D24 in `docs/side-effects/decision-log.md`.

## Global Constraints

- All of plan 1's Global Constraints hold (Haiku 5.5 extraction, Sonnet 5.5 judge, batches only through `AnthropicGoogleCloud` as `clinical-staging-llm`, no MedDRA in any output, `gs://side_effects_staging`, provenance columns, commit prefixes `pts:` / `orchestration:` / `docs:` / `chore:`, `--frozen` on every uv command).
- Budget for the whole plan: $30 of Claude spend (D30; was $20). Gold check (Task 8) at most $3; v4 gold check (Task 9) at most $1; OnSIDES benchmark (Task 10) at most $10; sample rerun (Task 11) at most $12; recall judge $3. Each script stops before a batch that would pass its share.
- The rerun uses the same sample manifest (`input/ema/sample-100.jsonl`) and the same 20 read products, so the numbers compare like for like.
- Pages and terms in tests are taken from the sample (the evaluation's appendices); no invented medical terms where a real one is quoted.
- This VM does orchestration and light analysis only; extraction runs on the DAG's VM. The gold check (12 PDFs) runs locally as in plan 1's parity run.
- Work continues on branch `se/plan-1` (worktree `.worktrees/se-plan-1`). pts tests: `cd pts && uv run --frozen pytest tests/clinical_mira/side_effects`; experiment tests: `cd pts && uv run --frozen pytest ../experiments/side_effects/sample`.

## Review Focus

1. Normalisation must not merge distinct events that differ by a number, a letter or a qualifier word: `Type 1 diabetes mellitus` ≠ `Diabetes mellitus`, `Hepatitis B` ≠ `Hepatitis`, `Neutropenia` ≠ `Febrile neutropenia` (Task 1: `test_event_key_keeps_distinct_events`).
2. Abbreviations expand only as whole tokens: `ALT increased` → `alanine aminotransferase increased`, but `Malt` or `Saltiness` unchanged (Task 1: `test_event_key_abbreviation_whole_token`).
3. A category derived from a percentage ignores comparator and placebo contexts (`treatmentDescription` set) (Task 4: `test_summary_derived_category_ignores_comparator`).
4. The retry of a failed page runs once per unit and run, and a second staging run reuses its record (no repeated spend) (Task 5: `test_retry_is_one_shot_and_cached`).
5. A section with no 4.9 ends at `5. PHARMACOLOGICAL PROPERTIES`, and near-duplicate SmPC sections merge while distinct ones stay (Task 7: `test_section_ends_at_section_5`, `test_distinct_sections_two_smpcs` still passes).

---

### Task 1: Event-term normalisation keys contexts and the summary

**Files:**
- Create: `pts/src/pts/transformers/clinical_mira/side_effects/terms.py`
- Modify: `pts/src/pts/transformers/clinical_mira/side_effects/layers.py` (`_event_key`, `contexts_frame`, `summary_frame`)
- Test: `pts/tests/clinical_mira/side_effects/test_terms.py`, `test_layers.py`

**Interfaces:**
- Produces: `display_term(term: str) -> str` (label for output: footnote markers and cross-references removed, case kept); `event_key(term: str) -> str` (merge key: `display_term`, then casefold, UK spelling, abbreviation expansion, site reordering, last-token singular, whitespace collapsed). `layers._event_key` uses `event_key(coalesce(termCanonical, adverseEvent))`.

- [ ] **Step 1: Write the failing tests** in `test_terms.py`:

```python
@pytest.mark.parametrize(('a', 'b'), [
    ('Abdominal pain*', 'Abdominal pain'),
    ('Scleritis****', 'Scleritis'),
    ('Acute myeloid leukaemia1', 'Acute myeloid leukaemia'),
    ('Hypersensitivity†', 'hypersensitivity'),
    ('Neutropenia (see section 4.4)', 'Neutropenia'),
    ('Pure red cell aplasia (PRCA)', 'Pure red cell aplasia'),
    ('Diarrhea', 'Diarrhoea'), ('Paresthesia', 'Paraesthesia'), ('Hypomagnesemia', 'Hypomagnesaemia'),
    ('Edema peripheral', 'Oedema peripheral'), ('Gastroesophageal reflux disease', 'Gastro-oesophageal reflux disease'),
    ('Hemorrhage', 'Haemorrhage'), ('Anemia', 'Anaemia'),
    ('CRS', 'Cytokine release syndrome'), ('ALT increased', 'Alanine aminotransferase increased'),
    ('Pain at the injection site', 'Injection site pain'), ('Redness at the injection site', 'Injection site redness'),
    ('Bacterial infection(s)', 'Bacterial infection'), ('Anaphylactic reactions', 'Anaphylactic reaction'),
    ('pain in the extremity', 'Pain in extremity'),
])
def test_event_key_merges_variants(a, b): assert event_key(a) == event_key(b)

@pytest.mark.parametrize(('a', 'b'), [
    ('Type 1 diabetes mellitus', 'Diabetes mellitus'), ('Hepatitis B', 'Hepatitis'),
    ('Neutropenia', 'Febrile neutropenia'), ('Grade 3 neutropenia', 'Neutropenia'),
])
def test_event_key_keeps_distinct_events(a, b): assert event_key(a) != event_key(b)

def test_event_key_abbreviation_whole_token():
    assert event_key('Malt allergy') == 'malt allergy' and event_key('AST increased') == 'aspartate aminotransferase increased'

def test_event_key_keeps_words_ending_in_s(): # not singularised
    assert event_key('Herpes') == 'herpes' and event_key('Diabetes mellitus') == 'diabetes mellitus' and event_key('Abscess') == 'abscess'

def test_display_term_strips_markers_keeps_case():
    assert display_term('Acute myeloid leukaemia1') == 'Acute myeloid leukaemia'
    assert display_term('Abdominal pain* (see section 4.4)') == 'Abdominal pain'
```

In `test_layers.py`: `test_summary_merges_marker_variants_and_agreement_after_merge` — run 1 `Abdominal pain*`, runs 2–3 `Abdominal pain`, all grounded → one summary row, `adverseEvent == 'Abdominal pain'`, `agreement == 1.0`. `test_summary_keys_on_term_canonical` — `Pyrexia` (termCanonical `Pyrexia`) and `Fever` (termCanonical `Pyrexia`) → one row. Update `test_summary_groups_spellings_and_picks_most_common` only if its expected label now carries no marker.

- [ ] **Step 2: Run them to verify they fail** — `cd pts && uv run --frozen pytest tests/clinical_mira/side_effects/test_terms.py tests/clinical_mira/side_effects/test_layers.py -q`; expected: import error / assertion failures.

- [ ] **Step 3: Implement `terms.py`.** Rules, in order:
  - `display_term`: NFKC; remove a trailing `\s*\((see|refer to)[^)]*\)`; remove trailing markers `[*†‡§#¶¹²³⁴⁵⁶⁷⁸⁹⁰]+` and one or two digits glued to at least three letters (`(?<=[a-z]{3})\d{1,2}$`, case-insensitive, so `Vitamin B12` keeps its digits); strip whitespace.
  - `event_key`: `display_term`; drop a trailing parenthetical abbreviation `\s*\([A-Z0-9-]{2,8}\)$` (before casefold); casefold; hyphens to spaces; UK spelling by these regex substitutions on word boundaries: `diarrhea→diarrhoea`, `(?<![a])emia\b→aemia`, `\bedema→oedema`, `(?<![a-z])hem(?=at|or|ol|og|ang)→haem`, `esophag→oesophag`, `paresthes→paraesthes`, `leukemia→leukaemia`, `estrogen→oestrogen`, `fetal→foetal`, then `gastro\s+oesophag→gastrooesophag`; whole-token abbreviation map `{crs: cytokine release syndrome, ards: acute respiratory distress syndrome, onj: osteonecrosis of the jaw, icans: immune effector cell associated neurotoxicity syndrome, aml: acute myeloid leukaemia, mds: myelodysplastic syndrome, alt: alanine aminotransferase, ast: aspartate aminotransferase, ggt: gamma glutamyltransferase, gvhd: graft versus host disease, pres: posterior reversible encephalopathy syndrome, dic: disseminated intravascular coagulation, sjs: stevens johnson syndrome, ten: toxic epidermal necrolysis, prca: pure red cell aplasia, pml: progressive multifocal leukoencephalopathy, ild: interstitial lung disease, uti: urinary tract infection, urti: upper respiratory tract infection, dvt: deep vein thrombosis, pe: pulmonary embolism, hfs: hand foot syndrome, ppe: palmar plantar erythrodysaesthesia}`; `X at (the) (injection|infusion|application) site` → `\2 site X`; `in the extremity` → `in extremity`; `(s)` suffix removed; singularise the last token when it ends in `s` but not `ss`, `us`, `is`, `es`, and has more than 4 letters (`reactions→reaction`, `infections→infection`; `herpes`, `diabetes`, `abscess` kept); collapse whitespace.
  - `layers`: `_event_key(column)` becomes an expression over `coalesce(termCanonical, adverseEvent)` mapped with `event_key`; `contexts_frame` and `summary_frame` use it (agreement is computed on the merged key, as today on the old key); the summary's `adverseEvent` is the mode of `display_term(adverseEvent)` (ties: sorted first).

  - `staged_outputs.SIDE_EFFECTS_EMA.logic_version` 1 → 2 (the layers changed, so the snapshot tag changes).

- [ ] **Step 4: Run the side_effects tests** — all pass, including the existing `test_layers_do_not_depend_on_the_order_of_the_inputs`.

- [ ] **Step 5: Commit** — `pts: side effects: normalise event terms and key the layers on them`.

### Task 2: Extraction prompt v3 and the `other_product` assertion

**Files:**
- Create: `pts/src/pts/transformers/clinical_mira/side_effects/prompts/extract_v3.txt` (copy of v2 plus the rules below)
- Modify: `side_effects/schemas.py` (`SideEffect.assertion` Literal adds `'other_product'`; `load_prompt` accepts `'extract_v3'`), `side_effects/extract.py` (`extract_units` loads `extract_v3`)
- Test: `test_schemas.py`, `test_extract.py`

**Interfaces:**
- Produces: `load_prompt('extract_v3')`; the extraction revision changes (new prompt and schema), so every unit is re-extracted on the next run.

- [ ] **Step 1: Write the failing tests:** `test_extract_v3_prompt_rules` asserts `load_prompt('extract_v3')` contains each of: `footnote markers`, `section headings`, `signs or symptoms`, `similar rate`, `other_product`, `must contain the adverse event`, `continues from the previous page`, `"not known"`; `test_assertion_accepts_other_product` validates a `SideEffect` with `assertion='other_product'`; `test_extract_units_uses_v3` asserts the revision `extract_units` uses equals `side_effects_revision(model, load_prompt('extract_v3'), …)`.
- [ ] **Step 2: Run them to verify they fail.**
- [ ] **Step 3: Write the v3 rules** (appended to v2's rules, verbatim):
  - `Write adverse_event without footnote markers (*, †, ‡, §, #, superscript digits or letters) and without cross-references such as "(see section 4.4)". Use the term as the table writes it; do not paraphrase a table term from the prose.`
  - `Section headings, system organ class names (e.g. "Gastrointestinal disorders", "Infections and infestations") and grouping phrases (e.g. "neurologic adverse reactions", "cytopenias") are not adverse events when the text lists the specific terms.`
  - `Do not extract signs or symptoms that the text lists as manifestations of another adverse reaction (e.g. the symptoms of hypocalcaemia); extract the adverse reaction itself.`
  - `When the text says an event occurred at a similar rate to placebo or comparator, or that an imbalance was not confirmed, set assertion "placebo_only".`
  - `When the statement is about another medicine, formulation or product (e.g. "factor VIII products", "the quadrivalent vaccine", "monovalent"), set assertion "other_product"; when it is about the pharmacological class, "class_effect".`
  - `The evidence_quote must contain the adverse event term as written on the page; for a table row, quote the row including its term, not only the frequency cell.`
  - `When a table continues from the previous page, take its column headers (frequency categories, populations, arms) from the context page.`
  - `When the frequency column or cell says "Unknown", "Not known" or "frequency cannot be estimated", set frequency_word to "not known".`
- [ ] **Step 4: Run the side_effects tests** — pass.
- [ ] **Step 5: Commit** — `pts: side effects: extraction prompt v3 (markers, headings, manifestations, other products)`.

### Task 3: Grounding — second page text, context page, abbreviations, stems

**Files:**
- Modify: `side_effects/units.py` (`Unit` gains `page_text_alt: str = ''`, `context_text: str = ''`, `context_page: int | None = None`; `build_units` fills them; `UNIT_RENDER_VERSION` unchanged — the unit key and PDF do not change), `side_effects/grounding.py`, `side_effects/layers.py` (`units_frame`, `_grounded` pass the new texts; a context grounded on the context page takes `context_page` as its `page`)
- Test: `test_grounding.py`, `test_units.py`, `test_layers.py`

**Interfaces:**
- Produces: `ground(event: str, quote: str | None, page_text: str, *, alt_text: str = '', context_text: str = '', term_canonical: str | None = None) -> tuple[str | None, bool]` — the drop reason (or None) and whether the quote was found only on the context page. `units_frame` adds columns `page_text_alt`, `context_text`, `context_page`.

- [ ] **Step 1: Write the failing tests:**

```python
def test_ground_uses_alt_text_for_cells_split_across_lines():
    interleaved = 'skin, Pruritus, Hyperbilirubinaemi Skin Photosensitivity a reaction'
    in_order = 'Pruritus Hyperbilirubinaemi\r\na Photosensitivity reaction'
    assert ground('Hyperbilirubinaemia', 'Hyperbilirubinaemia', interleaved, alt_text=in_order) == (None, False)

def test_ground_quote_on_context_page():
    assert ground('Fatigue', 'Fatigue', 'Nausea', context_text='Fatigue very common') == (None, True)

def test_ground_event_via_page_defined_abbreviation():
    page = 'Cytokine release syndrome (CRS) occurred in 93% of patients. CRS was grade 3 in 13%.'
    assert ground('Cytokine release syndrome', 'CRS was grade 3 in 13%', page)[0] is None

def test_ground_event_via_term_canonical():
    page = 'increase in blood urea was common'
    assert ground('Blood urea increased', 'increase in blood urea', page)[0] is None
    assert ground('Brain oedema', 'cerebral oedema', 'cerebral oedema', term_canonical='Cerebral oedema')[0] is None

def test_ground_marker_on_event_only():
    assert ground('Acute myeloid leukaemia1', 'Acute myeloid leukaemia', 'Acute myeloid leukaemia')[0] is None
```

`test_build_units_alt_text_and_context` (vaxchora fixture): every unit's `page_text_alt` is non-empty; the second unit's `context_text` equals the first's `page_text` and `context_page` the first's `page`. `test_context_grounded_on_context_page_takes_that_page` in `test_layers.py`. Update existing `ground` call sites in tests to the tuple return.
- [ ] **Step 2: Run them to verify they fail.**
- [ ] **Step 3: Implement.** `page_text_alt`: pypdfium2 `PdfTextPage.get_text_range()` of the unit's last page cropped to its box (`get_text_bounded(left, bottom, right, top)`), with `￾` removed and `\r\n` / `\n` kept for `normalise`; quote found if `_on_page` matches `page_text` or `page_text_alt` (then not context-only) or else `context_text` (context-only). Event match, in order: today's rule on `display_term(event)`; then every word of `event` or of `term_canonical` reduced by `_stem` (`increased→increas`, `increase→increas`, `decreased→decreas`; strip `d`, `ed`, `s`, `es` at the end, keep at least 4 letters) is a prefix-match of a quote word; then an abbreviation the page defines (`full name (ABBR)` with regex `([A-Za-z][A-Za-z -]{3,80}?)\s*\(([A-Z][A-Za-z0-9-]{1,7})\)`) links event and quote in either direction.
- [ ] **Step 4: Run the side_effects tests** — pass.
- [ ] **Step 5: Commit** — `pts: side effects: ground on a second page text, the context page, stems and abbreviations`.

### Task 4: Summary frequency and evidence

**Files:**
- Modify: `side_effects/layers.py` (`summary_frame`)
- Test: `test_layers.py`

**Interfaces:**
- Produces: summary columns added: `frequencyCategorySource` (`'stated'`, `'derived'` or null), `categoryVariesByPopulation` (bool), `tableContext` (bool: any observed context has `tableLocation`). Existing columns unchanged.

- [ ] **Step 1: Write the failing tests** (replace `test_summary_no_category_from_percent`):
  - `test_summary_category_from_main_population` — contexts `common` with `patientPopulation='paediatric patients'` and `uncommon` with no population → `frequencyCategory == 'uncommon'`, `categoryVariesByPopulation is True`.
  - `test_summary_derived_category_from_percent` — only `frequencyPercent=12.0` → `'very common'`, source `'derived'`; `4.2` → `'common'`; `0.5` → `'uncommon'`; `0.05` → `'rare'`; `0.005` → `'very rare'`.
  - `test_summary_derived_category_ignores_comparator` — only `frequencyPercent=12.0` with `treatmentDescription='placebo'` → category null.
  - `test_summary_unknown_word_is_not_known` — `frequencyWord` in `('Unknown', 'Not known', 'frequency cannot be estimated from the available data')` → `'not known'`, source `'stated'`.
  - `test_summary_postmarketing_without_frequency_is_not_known` — `source='postmarketing'`, no word, no percent → `'not known'`, source `'stated'`.
  - `test_summary_quote_from_the_category_context` — the `evidenceQuote` comes from the context whose word set the category, not from a higher-agreement grade ≥3 context.
  - `test_summary_table_context_flag`.
- [ ] **Step 2: Run them to verify they fail.**
- [ ] **Step 3: Implement.** Word to band: strip, lowercase, map `unknown`, `not known`, and any word containing `cannot be estimated` to `not known`, else exact band. Main contexts: `patientPopulation` and `treatmentDescription` both null; the category is the highest band among main contexts' words, else among all contexts' words, else `not known` when every context is `postmarketing` with no percent, else derived from the highest `frequencyPercent` of contexts with null `treatmentDescription` (≥10 very common, ≥1 common, ≥0.1 uncommon, ≥0.01 rare, else very rare). `categoryVariesByPopulation`: more than one band among the stated words. Evidence quote: the highest-agreement context with the chosen band (or, derived, with the chosen percent), else today's rule.
- [ ] **Step 4: Run the side_effects tests** — pass.
- [ ] **Step 5: Commit** — `pts: side effects: summary category from the main population, derived from percent, not known conventions`.

### Task 5: Retry a run that returns a page without quotes

**Files:**
- Modify: `side_effects/extract.py` (`record_text(unit, run, attempt=1)`, `extract_units(..., attempt=1)`, new `needs_retry`), `side_effects_ema.py` (after the K runs, retry flagged unit-runs once and replace their output)
- Test: `test_extract.py`, `test_side_effects_ema.py`

**Interfaces:**
- Produces: `needs_retry(output: str | None, *, min_contexts: int = 4, max_unquoted: float = 0.5) -> bool` — true when the output has at least `min_contexts` contexts and more than `max_unquoted` of them have an empty `evidence_quote`. `record_text(unit, run, attempt)` is `f'{unit.unit_key}|run={run}'` for attempt 1 (plan 2a records stay valid) and `f'{unit.unit_key}|run={run}|attempt={attempt}'` otherwise.

- [ ] **Step 1: Write the failing tests:** `test_needs_retry` (10 contexts, 6 unquoted → True; 3 contexts all unquoted → False; null output → False); `test_record_text_attempt_one_unchanged`; `test_retry_is_one_shot_and_cached` (fake client: run 1 of a unit returns 6/10 unquoted, the attempt-2 request returns quoted output; the staged contexts use attempt 2; a second `stage_side_effects` on the same store sends no request; an attempt-2 output that still needs retry is kept, with no attempt 3).
- [ ] **Step 2: Run them to verify they fail.**
- [ ] **Step 3: Implement** in `stage_side_effects`: after the K runs, collect `(unit, run)` with `needs_retry(output)`; for each run, `extract_units(flagged_units, run=run, attempt=2, …)`; replace those rows' `output`/`error` where attempt 2 has output. Count the retries in the snapshot metadata (`counts.retried`). `max_compute` counts attempt-2 requests too.
- [ ] **Step 4: Run the side_effects tests** — pass.
- [ ] **Step 5: Commit** — `pts: side effects: retry a unit run that returns most contexts without a quote`.

### Task 6: Judge — reserved sample share, `prose_only`, sharper prompt

**Files:**
- Modify: `side_effects/judge.py` (`select_for_judging`, `cap_judging`), `side_effects/prompts/judge.txt`, `side_effects_ema.py` (settings `judge_prose_share: float = 0.5`, `judge_sample_reserve: float = 0.3`), `experiments/side_effects/sample/evaluate.py` (`GROUPS`), `pts/config.yaml` (`side_effects_ema_sample`: keep `max_judge: 600`)
- Test: `test_judge.py`, `experiments/side_effects/sample/test_evaluate.py`

**Interfaces:**
- Consumes: summary `tableContext`, `frequencyCategory` (Task 4).
- Produces: `select_for_judging(summary, sample_share, seed, prose_share=0.5)` — `judgeReason` is `disagreement` (agreement < 1), `prose_only` (agreed, `tableContext` false and `frequencyCategory` null; a seeded `prose_share` of them) or `sample` (a seeded `sample_share` of the other agreed rows). `cap_judging(..., sample_reserve=0.3)` — order: the first `round(cap × sample_reserve)` of the seeded `sample` and `prose_only` rows (sample takes the larger half; a short group's remainder goes to the other), then disagreements, then the remaining rows. evaluate `GROUPS`: `disagreement` = agreement < 1; `prose_only` = agreed & not tableContext & frequencyCategory null; `sample` = the other agreed rows (a snapshot without `tableContext` has no `prose_only` group).

- [ ] **Step 1: Write the failing tests:** `test_select_prose_only_rows`; `test_cap_judging_reserves_sample_share` (cap 10, 30 disagreements, 20 sample, 20 prose_only, reserve 0.3 → `round(10 × 0.3) = 3` reserved: 2 sample and 1 prose_only (sample takes the larger half), then 7 disagreements; the same seed gives the same rows); update `test_cap_judging_prefers_disagreements_and_is_seeded` to the new order; `test_judge_prompt_says_no_for_manifestations` (prompt contains `manifestation`, `grouping phrase`, `another product`, `placebo`); `test_weighted_precision_three_groups` in `test_evaluate.py`.
- [ ] **Step 2: Run them to verify they fail.**
- [ ] **Step 3: Implement**; add to `judge.txt` before the verdict list: `Answer "no" when the event is a sign or symptom the page gives as a manifestation of another adverse reaction, a section heading or grouping phrase rather than a reaction, a statement about another product or the class, or an event the page says occurred at a similar rate with placebo or comparator.` The judge revision changes (prompt), so judged rows are judged again. `SideEffectsEmaSettings.params()` includes `judge_prose_share` and `judge_sample_reserve`, so they are part of the snapshot tag.
- [ ] **Step 4: Run the side_effects and sample tests** — pass.
- [ ] **Step 5: Commit** — `pts: side effects: judge reserves a sample share and judges prose-only rows`.

### Task 7: Units — end at section 5, longer cap, near-duplicate SmPCs

**Files:**
- Modify: `side_effects/units.py` (`SECTION_END` also matches `^5\.?\s+PHARMACOLOGICAL\s+PROPERTIES`; `MAX_SECTION_PAGES = 40`; `distinct_sections` drops a section whose word 5-gram Jaccard with an earlier kept one is ≥ 0.95)
- Test: `test_units.py`, fixtures (`build_fixtures.py` gains a section with no 4.9 followed by `5. PHARMACOLOGICAL PROPERTIES`, and a near-duplicate SmPC pair differing by a header line)

**Interfaces:**
- Produces: `near_duplicate(a: str, b: str, threshold: float = 0.95) -> bool`.

- [ ] **Step 1: Write the failing tests:** `test_section_ends_at_section_5`; `test_distinct_sections_drops_near_duplicates`; `test_near_duplicate` (identical → True; one header line different in a 300-word text → True; two different 4.8 texts → False); `test_distinct_sections_two_smpcs` still passes; update `test_section_without_end_is_truncated` to the cap of 40.
- [ ] **Step 2: Run them to verify they fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run the side_effects tests** — pass. Then, locally (light: two PDFs), `build_units` on Opdivo (`EMEA/H/C/003985`) and Olanzapine Glenmark (`EMEA/H/C/001086`) from `gs://side_effects_staging/ema/2026-12-10/input/ema/pdf/`: no truncation warning for Opdivo; Olanzapine units fall from 21 to about 6. Record both counts in the commit message.
- [ ] **Step 5: Commit** — `pts: side effects: end 4.8 at section 5, cap at 40 pages, merge near-duplicate SmPCs`.

### Task 8: Extraction effort setting and the gold check

**Files:**
- Modify: `side_effects/extract.py` (`extract_units(..., effort: str = EXTRACT_EFFORT)`), `side_effects_ema.py` (setting `extract_effort: Literal['low', 'medium', 'high'] = 'medium'`, passed to `extract_units`), `experiments/side_effects/parity/run_parity.py` (`--effort`), `pts/config.yaml` (no change: the sample step keeps medium)
- Create: `docs/side-effects/research/2026-12-11-gold-check-v3.md`
- Test: `test_extract.py` (`test_effort_changes_revision`)

- [ ] **Step 1: Write the failing test** `test_effort_changes_revision` (low and medium give different revisions and record stores keep both).
- [ ] **Step 2: Run it to verify it fails; Step 3: implement; Step 4: run the side_effects tests — pass.**
- [ ] **Step 5: Gold check (spend, ≤ $3).** `run_parity.py` on the 12 gold PDFs twice, `--snapshot parity-v3` (effort medium) and `--snapshot parity-v3-low --effort low`, `--max-judge 0`. Compare with plan 1's parity scores (union arm 0.87/0.86 effects, 0.91/0.85 category, 0.87/0.89 %). Write the doc: a table of the three arms × the two efforts against plan 1, cost per arm, and the call: keep medium unless low is within 1 point on effects and category recall and precision. Stop and report to David if v3 medium falls more than 2 points below plan 1 on any of the six numbers.
- [ ] **Step 6: Commit** — `pts: side effects: extraction effort setting` and `docs: side-effects gold check of prompt v3 and effort`.

### Task 9: Tagged event roles and prompt v4 (D30)

The gold check of v3 (`research/2026-12-11-gold-check-v3.md`) lost 3 points of events recall: v3 drops manifestations and grouping phrases, which both the gold and OnSIDES count. Keep them, tagged.

**Files:**
- Modify: `side_effects/schemas.py` (`SideEffect.role: Literal['reaction', 'manifestation', 'grouping'] = 'reaction'`, `SideEffect.parent_event: str | None = None`; `load_prompt` accepts `extract_v4`), `side_effects/extract.py` (`EXTRACT_PROMPT = 'extract_v4'`; `extract_units(..., prompt: str = EXTRACT_PROMPT)`, in the revision like effort), `side_effects/layers.py` (context columns `eventRole`, `parentEvent`; summary `eventRole` = the most specific role any observed context gives, reaction > manifestation > grouping, and `parentEvent` = the mode among manifestation contexts), `side_effects_ema.py` (setting `extract_prompt: Literal['extract_v2', 'extract_v3', 'extract_v4'] = 'extract_v4'`, threaded like `extract_effort`), `staged_outputs.py` (revision follows the configured prompt), `prompts/judge.txt` (a manifestation or grouping phrase the page attributes to the medicine is "yes"; keep the other "no" cases), `experiments/side_effects/parity/run_parity.py` (`--prompt`; a `union_reactions` arm = union without manifestation and grouping rows)
- Create: `side_effects/prompts/extract_v4.txt` (v3 with its two exclusion rules replaced: extract each listed manifestation with `role: manifestation` and `parent_event` the reaction it belongs to; extract a grouping phrase with `role: grouping`; everything else `reaction`)
- Test: `test_schemas.py`, `test_extract.py` (`test_prompt_changes_revision`), `test_layers.py` (`test_summary_event_role_prefers_reaction`), `test_staged_outputs.py`

- [ ] **Step 1:** Failing tests: role and parent_event parse with defaults (a v3 record without them loads as `reaction`); v2, v3 and v4 give three revisions; a term seen as manifestation in one context and reaction in another is `reaction` in the summary, the manifestation's parent kept on its context.
- [ ] **Step 2:** Run them — fail. **Step 3:** implement. **Step 4:** side_effects and staged_outputs tests pass.
- [ ] **Step 5: Commit** `pts: side effects: tag manifestations and grouping phrases (prompt v4)`.
- [ ] **Step 6 (controller, spend at most $1):** `run_parity.py --snapshot parity-v4 --max-judge 0` on the 12 gold labels. Append to the gold-check doc the union and `union_reactions` arms against plan 1 and v3. Expected: union events recall back to at least 0.86 with precision at least 0.87; `union_reactions` close to v3. Commit `docs: side-effects gold check of prompt v4`.

### Task 10: OnSIDES-ANNOT EU benchmark (D30)

**Files:**
- Create: `experiments/side_effects/onsides/build_manifest.py` (match the labels of `work/side-effects/raw/onsides/x/annotations/eu-annot.json` to downloaded products of the EMA manifest by normalised medicine name, then by EMA number where the name fails; drop products in the 12-label gold; write `onsides-manifest.jsonl` with the PDF path and the annotated events per product), `experiments/side_effects/onsides/score_onsides.py` (events recall and precision: normalised string match, and MedDRA PT concept match through the OnSIDES release's own vocabulary, evaluation only per D11), `experiments/side_effects/onsides/run_onsides.py` (runs `side_effects_ema` locally on the manifest like `run_parity.py`, with `--prompt`, `--effort`, `--max-judge 0`, `--max-compute`; writes the arms and `report.json`), `experiments/side_effects/onsides/test_score_onsides.py`, `docs/side-effects/research/2026-12-11-onsides-benchmark.md`
- Test: `test_score_onsides.py` (string and concept matching on a hand-built fixture; a product with no 4.8 is left out of the denominators, not scored zero)

- [ ] **Steps 1–4:** TDD the scorer and the manifest builder (no spend). Report how many labels match and why the rest do not.
- [ ] **Step 5 (controller, spend at most $10 in all):** run v4 and v2 (`--prompt extract_v2`, today's code otherwise) on the matched products, effort medium, no judge. Each run stops before a batch that would pass its half.
- [ ] **Step 6:** Write the doc: per arm and prompt, pooled and per-label events recall / precision (string and concept), the share of misses that are manifestations or grouping phrases, and the 10 most frequent missed and extra terms. Precision against OnSIDES is indicative only (reviewed string matches; generic terms such as "adverse reaction" are annotated). Commit `docs: side-effects OnSIDES-ANNOT EU benchmark`.

### Task 11: Rerun the sample and compare

**Files:**
- Modify: `pts/pyproject.toml` (dev version `27.3.0rc10.dev2`), `orchestration/src/orchestration/dags/configs/side_effects_sample.yaml` (`pts_version` pin), the sample step's `extract_effort` if Task 8 chose low
- Create: `docs/side-effects/research/2026-12-11-sample-rerun.md`

- [ ] **Step 1:** Bump the pts dev version, `make build` in `pts/` (tag pushed to `opentargets/pipeline` as in plan 1; needs David's go-ahead if not already given for plan 2b), wait for the image, pin it in `side_effects_sample.yaml`, commit `orchestration: side effects sample on pts <version>`.
- [ ] **Step 2:** Run the `side_effects_sample` DAG (`run-se-sample.sh`, herdr tab `se-run`); check every task succeeded and no VM is left; record the tag, counts, retries and spend (batch usage) in the ledger. `max_compute 3000`, `max_judge 600`.
- [ ] **Step 3:** `recall_judge.py` on the new snapshot into `side_effects_sample/recall-v3` (same seed, 300 units; the unit set differs where Task 7 changed units).
- [ ] **Step 4:** `evaluate.py` on the new snapshot with `recall-v3`; and the same 20 products read by two Opus agents in herdr with plan 2a's prompts (scratchpad `sample-snap/read20/prompt-{A,B}.md`) pointed at the new snapshot.
- [ ] **Step 5:** Write the comparison doc: plan 2a vs 2b for every headline measure of the evaluation (judge precision by group, readers' correct-unique share, duplicates, non-ADR rows, page and product recall, frequency fill, EFO exact match, drops by reason, cost per product), and per pattern whether it is fixed. Report judge precision and the readers' non-ADR share for all rows and for `eventRole = reaction` rows only. Update the report artifact. Commit `docs: side-effects sample rerun after plan 2b`. Bring the result to David with a recommendation on the full run.
