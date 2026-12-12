# Plan 2c — Fixes before the full EMA run, then rerun the sample and compare

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix the five failure patterns left after plan 2b (prose paraphrase duplicates, one frequency for
several populations, grounding of soft-hyphenated and abbreviated quotes, footnote "includes" lists, class-effect
blocks), check events recall on the 12 gold labels and OnSIDES, then rerun the 100-product sample and compare with
plan 2b.

**Architecture:** All code changes are in the pts `side_effects` package. Tasks 1–3 change the layers and grounding
only (no new extraction: the record store serves plan 2b's v4 records). Task 4 adds prompt v5, which changes the
extraction revision, so the benchmarks and the rerun re-extract. A dev pts image runs the sample DAG as in plan 2b.

**Tech Stack:** as plan 1 (Python 3.13, polars, pdfplumber, pypdfium2, Otter, Airflow 3, `anthropic[google-cloud]`).

**Spec:** `docs/side-effects/research/2026-12-11-sample-rerun.md` ("What to fix before the full run") and its
reader appendices `docs/side-effects/research/2026-12-11-sample-rerun/reading-batch-{a,b}.md` (the examples quoted
below); design `docs/side-effects/design/2026-12-10-side-effects-mvp-design.md`; decisions D1–D30 and D31 (added by
Task 2) in `docs/side-effects/decision-log.md`.

## Global Constraints

- All of plan 1's Global Constraints hold (Haiku 5.5 extraction, Sonnet 5.5 judge, batches only through `AnthropicGoogleCloud` as `clinical-staging-llm`, no MedDRA in any output, `gs://side_effects_staging`, provenance columns, commit prefixes `pts:` / `orchestration:` / `docs:` / `chore:`, `--frozen` on every uv command).
- Budget for the whole plan: $22 of Claude spend (raised from $15 on 2026-12-12 for the v6 rerun). Gold check at most $1; OnSIDES v5 run at most $5; sample rerun at most $8; recall judge $2. Each script stops before a batch that would pass its share.
- The rerun uses the same sample manifest (`input/ema/sample-100.jsonl`), the same 300 recall units' seed and the same 20 read products, so the numbers compare like for like with plan 2b.
- Test pages and terms are the sample's own (the reader appendices, or text pulled from the snapshot's `units` table); no invented medical terms where a real one is quoted.
- `staged_outputs.SIDE_EFFECTS_EMA.logic_version` 3 → 4, once, in Task 1 (Tasks 1–4 all change the layers; one bump covers the plan).
- This VM does orchestration and light analysis only. The gold (12 PDFs) and OnSIDES (134 PDFs) runs parse locally as in plan 2b; the sample runs on the DAG's VM.
- Branch `se/plan-1` (worktree `.worktrees/se-plan-1`), freshly merged with `origin/main`. pts tests: `cd pts && uv run --frozen pytest tests/clinical_mira/side_effects`; experiment tests: `cd pts && uv run --frozen pytest ../experiments/side_effects`.

## Review Focus

1. The order-free key must not merge events whose words differ: `Blood pressure increased` ≠ `Blood pressure decreased`, `Hepatitis B` ≠ `Hepatitis`, `Pain in extremity` ≠ `Pain` (Task 1: `test_event_key_keeps_distinct_events` gains these).
2. A minority run must not set the category: two runs `common`, one run `very common` → `common` (Task 2: `test_summary_category_agreement_weighted`).
3. `<1%` is below 1%: a derived category from `frequencyPrefix '<'` and `1.0` is `uncommon`, not `common` (Task 2: `test_summary_derived_below_threshold`).
4. An event that one run calls `observed` and two call `class_effect` stays out of the summary; an event observed in its own table and also named in a class-effect paragraph stays in (Task 4: `test_summary_assertion_majority`).
5. Removing U+FFFE must not join words across a real line break that has no hyphen: `Thrombocyto￾penia` grounds `Thrombocytopenia`, but `Rash\npruritus` still has two words (Task 3: `test_normalise_soft_hyphen_marks`).

---

### Task 1: Order-free event key merges prose paraphrases

**Files:**
- Modify: `pts/src/pts/transformers/clinical_mira/side_effects/terms.py` (`event_key`), `pts/src/pts/transformers/clinical_mira/staged_outputs.py` (`logic_version=3` → `4` on `SIDE_EFFECTS_EMA`)
- Test: `pts/tests/clinical_mira/side_effects/test_terms.py`, `test_layers.py`

**Interfaces:**
- Produces: `event_key(term: str) -> str` unchanged in signature; its value becomes the sorted content words of today's key after the rules below. `layers._event_key` and the judge join need no change.

- [ ] **Step 1: Write the failing tests** in `test_terms.py`:

```python
@pytest.mark.parametrize(('a', 'b'), [
    ('Extremity pain', 'Pain in extremity'),
    ('increase in blood urea', 'Blood urea increased'),
    ('increase in blood creatinine', 'Blood creatinine increased'),
    ('decreased bone density', 'Bone density decreased'),
    ('At the injection site: pain', 'Pain at the injection site'),
    ('elevated blood pressure', 'Blood pressure increased'),
])
def test_event_key_merges_paraphrases(a, b): assert event_key(a) == event_key(b)
```

Add to `test_event_key_keeps_distinct_events`: `('Blood pressure increased', 'Blood pressure decreased')`, `('Pain in extremity', 'Pain')`, `('Leukaemia', 'Transformation to leukaemia')`. In `test_layers.py`: `test_summary_merges_prose_paraphrase` — a table context `Pain in extremity` (`frequencyWord='common'`, `tableLocation` set) and a prose context `Extremity pain` (no frequency) → one summary row, `adverseEvent == 'Pain in extremity'` (the table term wins over prose), `frequencyCategory == 'common'`.

- [ ] **Step 2: Run them** — `cd pts && uv run --frozen pytest tests/clinical_mira/side_effects/test_terms.py tests/clinical_mira/side_effects/test_layers.py -q`; expected: the new tests fail.
- [ ] **Step 3: Implement.** In `event_key`, after today's rules: rewrite a leading `at (the) (injection|infusion|application) site:? X` to `\2 site X`; map `increase`, `increased`, `elevated`, `elevation`, `elevations` to `increased`, and `decrease`, `decreased`, `reduced`, `reduction` to `decreased`; drop the words `in`, `of`, `the`, `at`, `on`; return the remaining tokens sorted and space-joined. Today's singularisation stays on the last token before sorting. In `summary_frame`, the label is the mode of `display_term(adverseEvent)` among table contexts (`tableLocation` set) when there are any, else among all (ties: sorted first). Bump `logic_version` to 4.
- [ ] **Step 4: Run the side_effects tests** — all pass (existing `test_event_key_*` expectations that compare keys to literal strings are updated to the sorted form).
- [ ] **Step 5: Commit** — `pts: side effects: order-free event key merges prose paraphrases of table terms`.

### Task 2: Summary frequency by agreement and by population

**Files:**
- Modify: `side_effects/layers.py` (`summary_frame`), `docs/side-effects/decision-log.md` (D31)
- Test: `test_layers.py`

**Interfaces:**
- Produces: summary column `frequencyByPopulation: list[struct{patientPopulation: str, treatmentDescription: str, frequencyCategory: str, frequencyPercent: f64, agreement: f64}]`, one entry per distinct lowercased (population, treatment) among the observed contexts with a stated or derivable band, sorted by agreement descending then population. `frequencyCategory` keeps its meaning (the main population's band) with the new choice rule below. Existing columns unchanged.

- [ ] **Step 1: Write the failing tests:**
  - `test_summary_category_agreement_weighted` — main contexts `common` at agreement 0.67 and `very common` at 0.33 → `'common'` (today: `'very common'`). Arthralgia in Olanzapine is the reader's case.
  - `test_summary_category_tie_takes_higher_band` — `common` 0.67 and `uncommon` 0.67 → `'common'`.
  - `test_summary_frequency_by_population` — `uncommon` (no population, 1.0), `common` (`paediatric patients`, 0.33), `very common` (`treatmentDescription='in combination with docetaxel'`, 1.0) → `frequencyCategory == 'uncommon'`, `frequencyByPopulation` has three entries in the order very common / uncommon / common with those populations and treatments.
  - `test_summary_derived_below_threshold` — only `frequencyPercent=1.0, frequencyPrefix='<'` → `'uncommon'`, source `'derived'`; `0.1` with `'<'` → `'rare'`; `frequencyPrefix='≥'` and `1.0` → `'common'`.
  - `test_summary_frequency_by_population_excludes_comparator` — a placebo context (`treatmentDescription='placebo'`) contributes no entry.
- [ ] **Step 2: Run them to verify they fail.**
- [ ] **Step 3: Implement.** The stated band of a group is the band with the largest maximum `agreement` among its contexts' words, ties to the higher band (replaces "highest band"); main contexts first, else all, as today. A percent with prefix `<` or `≤` derives the band of the value just below it (`percent × 0.999`). `frequencyByPopulation` entries: per (population, treatment), the agreement-weighted stated band, else the derived one; `frequencyPercent` the highest; `agreement` the largest; treatments naming a placebo or comparator (case-insensitive `placebo` or `comparator`) excluded. Write D31 in the decision log: the summary keeps one headline category (D26's main population, now agreement-weighted) and lists every population and regimen beside it; manifestations inherit no frequency from their parent (Task 4).
- [ ] **Step 4: Run the side_effects tests** — pass.
- [ ] **Step 5: Commit** — `pts: side effects: summary category by agreement, frequencies by population` and `docs: side-effects D31 summary frequencies`.

### Task 3: Grounding — pdfium soft hyphens and known abbreviations, pinned on real drops

**Files:**
- Modify: `side_effects/grounding.py` (`normalise`, `ground`)
- Test: `test_grounding.py`

**Interfaces:**
- Consumes: `terms._ABBREVIATIONS` (make it public as `ABBREVIATIONS`; update `terms.py`'s uses).
- Produces: `ground` signature unchanged.

- [ ] **Step 1: Pull the real drops.** From the plan 2b snapshot (`gs://side_effects_staging/ema/2026-12-10/side_effects_sample/ced8281f66a7-pe1aee928`, tables `dropped` and `units`), copy each table with its own `gcloud storage cp` (a recursive copy of the snapshot silently did nothing in plan 2b). Take the dropped rows of Filgrastim (`Thrombocytopenia`, `Aspartate aminotransferase increased`, `Pseudogout`, `Constipation`), Capecitabine (`Skin hyperpigmentation`, the 11-item skin cell) and Yescarta (`Cytokine release syndrome`, quotes saying `CRS`), with their unit's `page_text`, `page_text_alt` and `context_text`. Save the minimal page excerpts each case needs as test constants.
- [ ] **Step 2: Write the failing tests** from those excerpts, one per case: `test_ground_pdfium_soft_hyphen` (alt text carries `￾` inside the word), `test_ground_capecitabine_skin_cell`, `test_ground_glued_footnote_letter`, `test_ground_known_abbreviation` (`ground('Cytokine release syndrome', 'In ZUMA-1 and ZUMA-7, CRS occurred in 92% of patients.', page)` with no `(CRS)` definition on the page → `(None, False)`), and `test_normalise_soft_hyphen_marks` (`normalise('Thrombocyto￾penia') == 'thrombocytopenia'`; `normalise('Rash\npruritus') == 'rash pruritus'`). Run them and record in the report which fail and why; a case that already passes is reported, not fixed.
- [ ] **Step 3: Implement** the smallest change per failing case: `normalise` removes `￾` as it removes U+00AD; an event is named when a quote token is a key of `ABBREVIATIONS` whose expansion's `event_key` equals the event's `event_key`; a glued trailing footnote letter on a page word is tolerated by the word-by-word fallback only (a quote word missing from the page matches a page word that is the quote word plus one lowercase letter). Any other cause found in Step 2 gets a ruling in the report, not a fuzzy rule.
- [ ] **Step 4: Run the side_effects tests** — pass.
- [ ] **Step 5: Commit** — `pts: side effects: ground through pdfium soft hyphens and known abbreviations`, with the per-case findings in the message.

### Task 4: Prompt v5 — footnote "includes" lists, class-effect blocks, upper bounds; summary assertion majority

**Files:**
- Create: `side_effects/prompts/extract_v5.txt` (v4 plus the rules below)
- Modify: `side_effects/schemas.py` (`ExtractPrompt` adds `'extract_v5'`), `side_effects/extract.py` (`EXTRACT_PROMPT = 'extract_v5'`), `side_effects/layers.py` (`summary_frame` assertion rule), `experiments/side_effects/parity/run_parity.py` and `experiments/side_effects/onsides/run_onsides.py` (accept `extract_v5` in `--prompt`)
- Test: `test_extract.py`, `test_schemas.py`, `test_layers.py`

**Interfaces:**
- Produces: `load_prompt('extract_v5')`; a new extraction revision (every unit is re-extracted on the next run).

- [ ] **Step 1: Write the failing tests:** `test_extract_v5_prompt_rules` asserts `load_prompt('extract_v5')` contains `includes`, `footnote`, `other medicines of the class`, `"<"`; `test_prompt_changes_revision` covers v2–v5 (four revisions); `test_summary_assertion_majority` — event A: one context `observed` at 0.33 and one `class_effect` at 0.67 on the same page → no summary row; event B: `observed` 1.0 on a table page and `class_effect` 1.0 on another page → one row.
- [ ] **Step 2: Run them to verify they fail.**
- [ ] **Step 3: Write the v5 rules** (appended verbatim to v4's):
  - `A footnote or parenthetical that says a term includes, comprises or groups other terms (e.g. "Fever includes hyperthermia, pyrexia", "Sedation (including: hypersomnia, lethargy, somnolence)") defines manifestations: extract each included term with role "manifestation" and parent_event the grouped term. Give an included term no frequency unless the text states one for it. The footnote may be on this page for a table on the context page.`
  - `A paragraph about reactions seen with other medicines of the class or other products (e.g. "observed rarely with factor VIII products", "with treatment of other haemophilias") is a class effect: set assertion "class_effect" on every event it names, including the signs it lists, unless the text says the event was seen with this medicine.`
  - `For "<1%" or "less than 1%", set frequency_percent to "1" and frequency_prefix to "<". A threshold that selects which reactions are listed (e.g. "seen in ≥ 1% of patients") is not a frequency of any one event: leave frequency_percent null.`

  In `summary_frame`, compare per page: on a page, the event is observed when the maximum `agreement` of its `observed` contexts is at least the maximum `agreement` of its `class_effect` and `other_product` contexts there. The event is kept when it is observed on at least one page, and only that page's contexts feed its summary row.
- [ ] **Step 4: Run the side_effects and experiment tests** — pass.
- [ ] **Step 5: Commit** — `pts: side effects: prompt v5 (footnote includes, class-effect blocks, upper bounds) and assertion majority`.
- [ ] **Step 6 (controller, spend at most $6):** `run_parity.py --snapshot parity-v5 --prompt extract_v5 --max-judge 0` on the 12 gold labels, and `run_onsides.py --prompt extract_v5` on the 134 OnSIDES products (effort medium, no judge). Append to `research/2026-12-11-gold-check-v3.md` and `research/2026-12-11-onsides-benchmark.md` the v5 rows beside v4 (union, majority, `union_reactions`; string and concept for OnSIDES), the share of new rows that are footnote manifestations, and cost. Stop and report to David if v5 union events recall or precision falls more than 2 points below v4 on either benchmark. Commit `docs: side-effects gold and OnSIDES check of prompt v5`.

### Task 4b: Prompt v6 (amendment, 2026-12-12)

The gold check of v5 tripped the stop rule (union events precision 0.886 → 0.816, % recall 0.882 → 0.810). Causes:
footnote-included terms the gold does not annotate (kept: tagged manifestations, reactions-only precision unchanged);
the listing-threshold rule nulling "≥ 1%" / "≥ 20%", which the gold and OnSIDES count as percentages; the class-effect
rule over-applied on Agamree (adrenal suppression, Cushingoid features). David chose a v6 and to let the v5 sample DAG
finish as evidence.

**Files:**
- Create: `side_effects/prompts/extract_v6.txt` (v5 with the two changes below)
- Modify: `side_effects/schemas.py` (`ExtractPrompt` adds `'extract_v6'`), `side_effects/extract.py` (`EXTRACT_PROMPT = 'extract_v6'`)
- Test: `test_extract.py` (`test_prompt_changes_revision` covers v2–v6; `test_extract_v6_prompt_rules`), `test_staged_outputs.py` (default prompt)

- [ ] **Step 1: Failing tests:** `test_extract_v6_prompt_rules` asserts `load_prompt('extract_v6')` contains `includes`, `"<"`, `names another medicine, product or the class` and `was not seen with this medicine`, and does not contain `is not a frequency of any one event`.
- [ ] **Step 2: Write v6.** Replace v5's class-effect rule by: `A paragraph that names another medicine, product or the class as the source of the reactions (e.g. "observed rarely with factor VIII products", "with treatment of other haemophilias") and says or implies the event was not seen with this medicine is a class effect: set assertion "class_effect" on every event it names, including the signs it lists. Reactions the label lists for this medicine, even if typical of its class (e.g. adrenal suppression with a corticosteroid), are "observed".` Replace v5's upper-bound rule by: `For "<1%" or "less than 1%", set frequency_percent to "1" and frequency_prefix to "<"; for "≥ 1%", frequency_percent "1" and frequency_prefix "≥".` (the threshold sentence is removed). The footnote rule stays as in v5.
- [ ] **Step 3: Run the side_effects and experiment tests** — pass. **Step 4: Commit** — `pts: side effects: prompt v6 (class effects need another product named; thresholds kept as percentages)`.
- [ ] **Step 5 (controller, at most $1 gold, $5 OnSIDES):** as Task 4 Step 6 with `extract_v6`, against v4 and v5 on the plan 2c code. Stop rule as Task 4, but compare `union_reactions` precision and all-roles recall (union precision is expected to fall by the footnote terms the gold does not annotate).

### Task 5: Rerun the sample and compare

**Files:**
- Modify: `pts/pyproject.toml` (dev version `27.3.0rc10.dev3`), `orchestration/src/orchestration/dags/config/side_effects_sample.yaml` (`pts_version` pin)
- Create: `docs/side-effects/research/2026-12-12-sample-rerun-2c.md` and its appendix folder `2026-12-12-sample-rerun-2c/`

- [ ] **Step 1:** Bump the pts dev version, push the `pts@v27.3.0rc10.dev3.se-plan-1.<sha>` tag to `opentargets/pipeline` (David approved dev-image tag pushes for this work in plan 2b; confirm before pushing if he has not approved plan 2c's), wait for `tag.yaml`'s image, pin it, commit `orchestration: side effects sample on pts <version>`.
- [ ] **Step 2:** Run the `side_effects_sample` DAG (`run-se-sample.sh`, herdr tab `se-run`), `max_compute 3000`, `max_judge 600`; check every task succeeded and no VM is left; record the snapshot tag, counts, retries and spend.
- [ ] **Step 3:** `recall_judge.py` on the new snapshot into `side_effects_sample/recall-v5` (same seed, 300 units).
- [ ] **Step 4:** `evaluate.py` on the new snapshot with `recall-v5`; the same 20 products read by two Opus agents in herdr with plan 2b's reader prompts (scratchpad `sample-snap/read20-v4/prompt-{A,B}.md`) pointed at the new snapshot, asked in addition to check `frequencyByPopulation` on Cancidas, Capecitabine and Afstyla, footnote manifestations on Yescarta and Filgrastim, and the Afstyla and Coagadex class-effect paragraphs.
- [ ] **Step 5:** Write the comparison doc: plan 2b vs 2c for every headline measure of `2026-12-11-sample-rerun.md` (judge precision by group, readers' correct-unique share, duplicates, non-ADR rows, page recall, frequency fill, drops by reason, cost per product), each of the five patterns fixed or not, and the full-run projection. Update the report artifact. Commit `docs: side-effects sample rerun after plan 2c`. Bring the result to David with a recommendation on the full run.

## Not in this plan

- "X and Y" and "X/Y" terms kept whole beside their split forms (`thrombosis/embolism`, `Toxic epidermal necrolysis and Stevens-Johnson syndrome`); synonym abbreviation pairs such as HFS and PPE.
- Other-product post-marketing tables the label presents as relevant (Gardasil 9's qHPV table): they stay out, as `other_product` contexts.
- `event_not_in_quote` metadata sentences that name the event only by a pronoun or a parameter (Olanzapine weight gain %).
- Deferred minors from plan 2b: the unclosed `PdfPage`, the order-dependent `FakeBatches` helper.
