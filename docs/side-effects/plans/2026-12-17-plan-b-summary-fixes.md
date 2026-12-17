# Plan B: summary fixes on the stored extractions

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild the side-effects summary from the stored extractions with these fixes:
- quotes widened to their sentence or table row;
- the Part A readers' voting rules;
- an indication read of section 4.1;
- version fields for each PDF;
- rate entries merged across wording variants of population and treatment, and marked when outvoted;
- term variants within a label folded into one row.

Then rescore against Part A and re-read 5 labels.

**Architecture:**
- **Widening** happens in `grounding.py`, called from `layers._ground` when a quote misses its event. A
  `quoteWidened` column runs from the contexts to the summary, and the judge samples those rows as a stratum of their
  own.
- **The reader rules** are label and summary rules in `labels.py`, `regimens.py` and `layers.py`.
- **The 4.1 read** follows the main-regimen read: one Haiku batch per product, cached in the record store. A new
  module, `side_effects/indications.py`, holds it, and its answers add to the product's `studiedWith`.
- **Version fields:** pts computes `pdfSha256` and `downloadedAt` while it reads each PDF.
- **Entries** merge on keys normalised in `terms.py` (`population_key`, `treatment_key`), and each entry carries the
  study its quote names and an `outvoted` flag.
- **Term variants** fold within one product in a new module, `side_effects/variants.py`. It gives each context a
  `variantKey`, and the summary keys its rows on that.
- **The rebuild** is one staging DAG run with `logic_version` 8 → 9 and no extraction computed.

**Tech Stack:** as plan A (Python 3.13, polars, pdfplumber, pypdfium2, Otter, Airflow 3, `anthropic[google-cloud]`).

**Spec:** `docs/side-effects/design/2026-12-17-part-b-summary-fixes-design.md` (approved by David 2026-12-17). Also
read the Readers section of `docs/side-effects/research/2026-12-16-part-a-rebuild.md`, with its
`reading-batch-a.md` and `reading-batch-b.md`, and decisions D40–D48 in `docs/side-effects/decision-log.md`. The
previous plan is `plans/2026-12-15-plan-a-attribution-and-scoped-rates.md`: its Tasks 9–10 show the run, the image
tags and the gates.

## Global Constraints

- **Earlier constraints still hold:**
  - Haiku 5.5 reads, Sonnet 5.5 judges.
  - Every Claude call goes through Message Batches (`run_records`), through `AnthropicGoogleCloud` as
    `clinical-staging-llm`.
  - No MedDRA in any output.
  - Bucket `gs://side_effects_staging`.
  - `--frozen` on every uv command.
- **Budget for the whole plan: $6 of Claude.**
  - The 4.1 read is Haiku, about 1,550 requests, under $1.
  - The rest is the judge, at about $0.0075 a row: `max_judge` 40 on the sample run and 550 on the full run. Merged
    entries and folded terms change the record text of more rows, so more rows lack a stored verdict.
  - Stop and ask David before anything that would pass $6.
  - Readers run as Claude Code subagents in herdr and are not part of this budget.
- **No extraction is computed.** `EXTRACT_PROMPT` (`extract_v7`), `EXTRACT_MAX_TOKENS`, `EXTRACT_EFFORT` and
  `UNIT_RENDER_VERSION` do not change. Units do not change.
  - Both DAG runs set `max_compute: 0` for `side_effects_ema`, so any extraction aborts the run.
  - Restore the standing `max_compute` 38000 and `max_judge` 2000 in the final task.
- **Snapshots are write-once.** A compute change bumps `logic_version` 8 → 9, once, in Task 8. That means
  `staged_outputs.SIDE_EFFECTS_EMA.logic_version`, its pinned test in `pts/tests/clinical_mira/test_staged_outputs.py`
  and `test_logic_version_is_8` in `test_side_effects_ema.py`.
- **Prompt digests are pinned by `test_regimen_and_judge_prompts_are_pinned`.**
  - `main_regimen.txt`, `regimen_type.txt` and `judge.txt` do not change.
  - The new `indication.txt` gets its digest added there.
- **Closed vocabularies are unchanged.** The attributions stay `product`, `combination`, `component`,
  `other_product` and `class`. The regimen types, severity scopes and the default filter `attribution = product`
  (D40) stay as they are. The headline never comes from a severity-restricted rate (D41).
- **Never infer from other labels.** A rule reads only the label's own text, as in plan A.
- **Test data:** terms and wordings from the run's own labels (Keytruda, Ibrance, Kalydeco, Kaftrio, Rybelsus,
  Afstyla, Myocet, Thalidomide BMS). No invented medical terms.
- **Term variants fold within one product only.** Cross-label synonyms stay in plan 3. A fold never joins two
  different tests or a count with a diagnosis (plan A's rule for `event_key`).
- **Compute:**
  - The devbox does orchestration and light analysis of the local snapshot only. It may run the summary rebuild from
    stored contexts, and it may read the PDFs of the named products.
  - The rebuild runs on the DAG's VM.
- **Branch and commits:**
  - Branch `se/plan-b`, worktree `.worktrees/se-plan-1`.
  - Commit prefixes are `pts:`, `orchestration:`, `docs:` and `chore:`.
  - No Co-Authored-By line and no Claude or Anthropic references in commit messages.
- **Docs** go in `docs/side-effects`.
- **Tests:**
  - pts: `cd pts && uv run --frozen pytest tests/clinical_mira/side_effects tests/clinical_mira/test_staged_outputs.py`.
  - experiments: `cd pts && uv run --frozen pytest ../experiments/side_effects`.
  - Lint: `make lint-pts`.
- **Local data:** Part A's snapshot `efc671f659fa-p922902c3` at `/tmp/claude-1017/s/793619994082/scratchpad/rerun-snap/`.
  If the scratchpad is gone, copy it again from `gs://side_effects_staging/ema/2026-12-10/side_effects/efc671f659fa-p922902c3/`.

## Review Focus

1. **Widening must stay inside one sentence or one table row.** A widened passage that names the event only in the
   next sentence is not accepted (Task 1: `test_widen_never_crosses_sentence`).
2. **A quote that appears twice on a page.** The quote may be a repeated header or a cell text seen in two rows. Each
   place it occurs is tried, and the first whose sentence or row names the event wins (Task 1:
   `test_widen_tries_every_occurrence`).
3. **An abbreviation becomes a substance only for the product's own substances.** "TEZ" on a label whose only
   substance is ivacaftor stays a partner (Task 3: `test_abbreviation_only_of_own_substances`).
4. **A PDF with no 4.1, or a 4.1 heading the text only cites** ("see section 4.1"). No request is sent and the columns
   stay null (Task 5: `test_indication_heading_only_at_line_start`, `test_no_indication_sends_nothing`).
5. **A generic laboratory form on a label with both specific tests.** "Aminotransferase increased" on Kalydeco,
   which also has ALT and AST rows, must not fold into either of them (Task 7:
   `test_generic_form_with_two_specific_tests_stays_apart`).

---

### Task 1: Widen the quote to its sentence or table row

**Files:**
- Modify: `pts/src/pts/transformers/clinical_mira/side_effects/grounding.py`, `side_effects/layers.py` (`_GROUNDING`,
  `_ground`, `_grounded`, `_CONTEXT_COLUMNS`, `_contexts_from`, `summary_frame`)
- Test: `pts/tests/clinical_mira/side_effects/test_grounding.py`, `test_layers.py`

**Interfaces:**
- Produces:
  - `widen_quote(event: str, quote: str, page_text: str, *, alt_text: str = '', context_text: str = '', term_canonical: str | None = None) -> tuple[str, bool] | None`
    in `grounding.py`. It returns the widened passage and whether it came from `context_text`, or None.
  - Contexts gain `quoteWidened: bool`. Summary rows gain `quoteWidened: bool`, true when every in-row context of the
    row is widened.

**The rule (the spec leaves the boundary to the builder; this is the decision):**
- The candidates are tried on each text in turn: `page_text`, `alt_text`, then `context_text`. A text counts only when
  the quote is on it, by `_on_page`.
- On a text, the candidates are, in order:
  1. each line holding the quote (a table row in pdfplumber's text);
  2. each sentence holding the quote. Sentences come from the text with its line breaks joined, split after `.` or
     `;` followed by whitespace.
- A candidate is taken only when it is at most `MAX_PAGE_QUOTE` characters and `ground(event, candidate, …)` accepts
  it. The first taken wins.
- Only one line or one sentence is used, never two joined. A context grounded this way keeps the widened passage as
  its `evidenceQuote`.

- [ ] **Step 1: Write the failing tests** in `test_grounding.py`, with wordings from the stored drops (pick them from
  `rerun-snap/dropped` with `dropReason == 'event_not_in_quote'`):
  - `test_widen_to_sentence`: a prose quote cut before the event ("were reported in 2.1% and 5.2% of patients"). Its
    sentence on the page names the event, so the call returns that sentence.
  - `test_widen_to_table_row`: a quote holding only the band cell of a table line whose first cell is the event
    returns the line.
  - `test_widen_never_crosses_sentence` (Review Focus 1): the event is named only in the next sentence, so the call
    returns None.
  - `test_widen_tries_every_occurrence` (Review Focus 2): the quote occurs in two lines and only the second names the
    event, so the call returns the second.
  - `test_widen_none_when_quote_not_on_page`.
  - `test_widen_on_context_page_flags_it`: the quote is only on `context_text`, so the call returns `(…, True)`.
  - `test_widen_respects_max_length`: the only covering sentence is longer than 600 characters, so the call returns
    None.
- [ ] **Step 2: Run them to see them fail.**
  `cd pts && uv run --frozen pytest tests/clinical_mira/side_effects/test_grounding.py -k widen -v`. Expected: FAIL
  with ImportError on `widen_quote`.
- [ ] **Step 3: Implement `widen_quote`** in `grounding.py`, as the rule above says.
- [ ] **Step 4: Write the failing layer tests** in `test_layers.py`:
  - `test_event_not_in_quote_widened_is_kept`: an extraction whose quote misses the event is grounded, with
    `quoteWidened` true and `evidenceQuote` the widened passage. It is not in `dropped`.
  - `test_widened_context_merge_prefers_model_quote`: one run quotes the event and two runs need widening. The merged
    context has `quoteWidened` false and the model's quote.
  - `test_summary_quote_widened_only_when_every_context_is`: a row with one widened and one plain context has
    `quoteWidened` false. A row of widened contexts only has it true.
- [ ] **Step 5: Implement in `layers.py`.**
  - In `_ground`, when the reason is `event_not_in_quote`, call `widen_quote` (manifestation page quotes are as now).
    `_GROUNDING` gains `quoteWidened` and `widenedQuote`.
  - `evidenceQuote` becomes `coalesce(pageQuote, widenedQuote, evidenceQuote)`.
  - `quoteWidened` merges with `.all()`, like `quoteFromPage`. The model's quote is preferred over a page or widened
    quote when merging.
  - `summary_frame` rolls it up over the in-row contexts.
  - Update the docstrings.
- [ ] **Step 6: Run the side-effects suite; it passes. Commit**
  `pts: side effects widen a quote that misses its event to its sentence or table row`.

### Task 2: Judge the widened rows as a stratum

**Files:**
- Modify: `pts/src/pts/transformers/clinical_mira/side_effects/judge.py` (`select_for_judging`, `cap_judging`),
  `side_effects_ema.py` (settings field and its call), `staged_outputs.py` (`SIDE_EFFECTS_EMA.params` gains
  `judge_widened_share: 0.15`), `experiments/side_effects/sample/evaluate.py` (`_groups`)
- Test: `test_judge.py`, `test_side_effects_ema.py`, `experiments/side_effects/sample/test_evaluate.py`

**Interfaces:**
- Consumes: `quoteWidened` on summary rows (Task 1). A summary without that column has no widened rows.
- Produces:
  - `select_for_judging(summary, sample_share=0.05, seed=0, prose_share=0.5, widened_share=0.15)`. Rows with
    `quoteWidened` get `judgeReason` `widened`, a seeded share of them, and are in no other group.
  - `cap_judging` orders the `widened` rows needing a request first, then the reserved sample and prose rows, then
    the disagreements.
  - Setting `judge_widened_share: float`, which is in `params()` and so in the tag.
  - In `evaluate._groups`, `widened` stands for the rows with `quoteWidened`; the other groups exclude them.

- [ ] **Step 1: Write the failing tests:**
  - `test_widened_rows_are_their_own_stratum`: widened rows are never `sample`, `prose_only` or `disagreement`.
  - `test_widened_share_is_seeded`.
  - `test_cap_judges_widened_first`: with `max_requests` 3 and 3 widened rows needing requests, only widened rows are
    judged.
  - `test_summary_without_quote_widened_selects_as_before`.
  - `test_weighted_precision_reports_widened_group`: `widened_weight`, `widened_precision` and `widened_n_judged` are
    present, and the weights sum to 1.
- [ ] **Step 2: Run them; they fail.**
- [ ] **Step 3: Implement.** Update the docstrings of `select_for_judging`, `cap_judging` and `weighted_precision`.
- [ ] **Step 4: Run the tests; they pass. Commit**
  `pts: side effects judge widened rows as a stratum of their own`.

### Task 3: Canonical partners and shadowed unstated contexts

**Files:**
- Modify: `pts/src/pts/transformers/clinical_mira/side_effects/regimens.py`, `side_effects/labels.py`
  (`_main_regimen`, `page_vote`, `label_contexts`), `side_effects/layers.py` (`_voted_pages`,
  `_population_entries`)
- Test: `test_regimens.py`, `test_labels.py`, `test_layers.py`

**Interfaces:**
- Produces:
  - `PARTNER_CLASSES: dict[str, frozenset[str]]` in `regimens.py`. It holds `endocrine therapy`, `endocrine`,
    `hormonal therapy` and `aromatase inhibitor(s)`, mapped to their member drugs (letrozole, anastrozole, exemestane,
    fulvestrant, tamoxifen; the aromatase inhibitors are the first three). Add an entry only for a class word found
    in stored `regimenPartners` on a label without drug-alone data.
  - `canonical_partners(partners: list[str], substances: list[str], main: list[str] | None) -> list[str]` in
    `regimens.py`. It returns sorted, unique names:
    - A token of 2–4 letters that abbreviates one of `substances` becomes that substance. An abbreviation starts with
      the substance's first letter and has its letters in order in the name: IVA is ivacaftor, ELX is elexacaftor.
    - `abbreviates(token: str, substance: str) -> bool` makes this test, and Task 6 uses it too.
    - A class word of `PARTNER_CLASSES` becomes the members it shares with `main`, or stays as it is when it shares
      none.
    - Any other partner is unchanged.
  - `label_contexts` sets `regimenPartners` to `canonical_partners(..., studiedWithPartners)` before `_main_regimen`,
    and adds `isShadowed: bool`.
  - `isShadowed` is true for a `regimenType == 'unstated'` context whose product, SmPC, page and event key also hold
    a table context (`tableLocation` set) typed `alone`, `combination`, `sequence` or `pooled`.
  - A shadowed context keeps its attribution in `contexts` but takes no part in the summary: no page vote, no row,
    no entry. `_voted_pages` drops it.

- [ ] **Step 1: Write the failing tests:**
  - `test_iva_is_ivacaftor`: on Kaftrio (`ivacaftor; tezacaftor; elexacaftor`), `canonical_partners(['iva'], …)`
    gives `['ivacaftor']`.
  - `test_kaftrio_main_regimen_with_iva_is_product`: `studiedWithPartners` `['ivacaftor']`, and a table context
    "IVA/TEZ/ELX in combination with IVA" typed `combination ['iva']`. It gives `isMainRegimen` and attribution
    `product`.
  - `test_abbreviation_only_of_own_substances` (Review Focus 3): `['tez']` on a product of `ivacaftor` stays
    `['tez']`.
  - `test_endocrine_therapy_covers_letrozole_and_fulvestrant`: Ibrance, `studiedWithPartners`
    `['fulvestrant', 'letrozole']`, and "palbociclib in combination with endocrine therapy" are the main regimen,
    `product`.
  - `test_class_word_without_main_partners_kept`: "endocrine therapy" on a label with drug-alone data stays a
    `combination` partner.
  - `test_keytruda_repeated_smpc_unstated_does_not_vote`: Keytruda SmPC 2, p181. For urinary tract infection, a
    table context `combination ['axitinib', 'lenvatinib']` very common and an `unstated` table context very common.
    The row is `combination`, the headline "very common, with axitinib or lenvatinib", and no entry is
    `unstated; product`.
  - `test_kalydeco_marked_row_is_combination`: Kalydeco p14 flatulence, `combination` from the footnote plus an
    `unstated` context, gives a `combination` row.
  - `test_unstated_beside_prose_regimen_still_votes`: on a page whose only typed context of the event is prose, the
    `unstated` table context still votes.
- [ ] **Step 2: Run them; they fail.**
- [ ] **Step 3: Implement** `PARTNER_CLASSES`, `canonical_partners`, `isShadowed` and the exclusion in
  `_voted_pages`. Update the docstrings of `label_contexts`, `page_vote` and `_voted_pages`.
- [ ] **Step 4: Run the side-effects suite; it passes. Commit**
  `pts: side effects canonical partners against studiedWith; an unstated context beside a typed column does not vote`.

### Task 4: Stated bands, scoped entry bands, rows without product entries

**Files:**
- Modify: `pts/src/pts/transformers/clinical_mira/side_effects/layers.py` (`_combination_block`, `_headline_flags`,
  `_percent_rank`, `_population_entries`, `summary_frame`)
- Test: `test_layers.py`

**Interfaces:**
- Produces:
  - **Blocks.** `_combination_block` keys a block as before, by the "Table N" named on its SmPC. Without a name, the
    block is the page's table contexts or the page's prose contexts, taken apart.
  - **Stated table band.** A new flag, `statedTable`: own, won, all-grades `unstated` table contexts with a stated
    `frequencyWord`, on a drug-alone `product` row whose primary contexts state no band. The event must have no
    `combination` context in that block.
    - These contexts give `tableRank`.
    - The headline order becomes `statedRank`, `postmarketingRank`, `tableRank`, `derivedRank`.
    - `frequencyCategorySource` is `stated`.
  - **Bands of entries.** `_percent_rank` gives null for a percentage of 0 or below. An entry with `severityScope`
    other than `all` takes its band from its own percentage only (`derivedRank`), else none.
  - **Rows without product entries.** A `product` row whose `frequencyByPopulation` is not empty, and whose every
    entry is `class`, `component` or `other_product`, takes the commonest of those attributions (ties in
    `ATTRIBUTIONS` order). Its `frequencyCategory` and `frequencyCategoryRegimen` become null.

- [ ] **Step 1: Write the failing tests:**
  - `test_rybelsus_p9_table_votes_beside_prose_combination`: Rybelsus p9, flatulence `unstated` common with
    tableLocation "Gastrointestinal disorders row; Common column". On the same page sits a prose hypoglycaemia
    context "with sulfonylurea" `combination`. The headline is `common`.
  - `test_kalydeco_dizziness_stated_table_band_wins`: drug-alone label. Dizziness has a prose `alone` 9.2% and a
    Table 4 `unstated` very common, in a block holding other events' `combination` contexts. The headline is
    `very common`, `stated`.
  - `test_stated_table_band_not_taken_from_event_combination_block`: the same, but dizziness itself has a
    `combination` context in that block. The headline stays derived `common`.
  - `test_kalydeco_monotherapy_row_without_primary_stays_null`: ear pain, only `unstated` in that block, keeps a null
    headline (D46, waits for Part C captions).
  - `test_ibrance_grade4_entry_band_from_own_percent`: ALT increased, table band very common, grade 4 0.1%. The
    entry is `uncommon`, and a 0% grade 4 entry has no band and no entry.
  - `test_afstyla_anaphylaxis_is_class`: an `observed` bandless `product` context and a `class_effect` rare context
    on p7 give a `class` row with no headline.
  - `test_row_without_entries_keeps_its_attribution`: a `product` row with no entries stays `product`.
- [ ] **Step 2: Run them; they fail.**
- [ ] **Step 3: Implement.** Update the `summary_frame` and `_headline_flags` docstrings to the new order.
- [ ] **Step 4: Run the side-effects suite; it passes. Commit**
  `pts: side effects stated table bands outrank derived ones, scoped entries keep their own band, rows of other attributions`.

### Task 5: Read section 4.1

**Files:**
- Create: `pts/src/pts/transformers/clinical_mira/side_effects/indications.py`,
  `side_effects/prompts/indication.txt`
- Modify: `side_effects/units.py` (locate 4.1 on pdfium lines), `side_effects/schemas.py` (`Indication`;
  `load_prompt` accepts `'indication'`)
- Test: `pts/tests/clinical_mira/side_effects/test_indications.py`, `test_units.py`

**Interfaces:**
- Consumes: `run_records`, `regimen_revision` and `canonical_partner` from `regimens.py`, and `canonical_partners`
  (Task 3).
- Produces:
  - `INDICATION_START = re.compile(r'^4\.1\.?\s+Therapeutic\s+indications', re.IGNORECASE)` and
    `INDICATION_END = re.compile(r'^4\.2\.?\s+Posology', re.IGNORECASE)` in `units.py`.
  - `pdf_indication(pdf: bytes) -> str | None` in `units.py`. It returns the normalised text of the first SmPC's 4.1,
    from pdfium's lines, reading pages only until the end heading or page 15. The text is capped at 6,000 characters,
    and the function returns None when no heading starts a line.
  - `Indication(BaseModel)`:
    - `combination_only: bool`: every indication is in combination with other named drugs;
    - `regimen: str | None`: the "with …" short form, as `main_regimen.txt` writes it;
    - `partners: list[str]`.
  - `read_indications(texts: dict[str, str], products: pl.DataFrame, *, store_uri, snapshot, config, client=None) -> pl.DataFrame`.
    - The record model is `side_effects_indication`, and the batch is `side_effects_indication-{snapshot}-{revision[:16]}`.
    - The record text is `{product}|{sha256(text)[:16]}|indication={revision[:16]}`.
    - It returns one row per product with text: `emaProductNumber`, `indicationCombinationOnly`, `indicationRegimen`,
      `indicationPartners` (canonical) and `indicationReadError`.
  - `merge_indications(regimens: pl.DataFrame, indications: pl.DataFrame) -> pl.DataFrame` joins outer on the
    product. Only a `combination_only` read counts:
    - `studiedWith` is `coalesce(studiedWith, indicationRegimen)`.
    - `studiedWithPartners` is the sorted union.
    - `hasDrugAloneData` becomes false only where it was null.
    - Every other value is kept.
- **The prompt (left to the builder by the spec):** Haiku 5.5, effort low, `max_tokens` 500, from the section 4.1
  text and the active substances. Ask whether every indication is in combination with other named drugs, and if so
  for the regimen in the short "with" form and the partner drug names (drugs, not classes, and never the product's
  own name). Answer from the text alone.

- [ ] **Step 1: Write the failing tests:**
  - `test_pdf_indication_reads_until_posology`: a small PDF built with pypdfium2 (as `test_units.py` builds its
    fixtures). Its 4.1 is "Myocet, in combination with cyclophosphamide, is indicated for …", and the text stops
    before 4.2.
  - `test_indication_heading_only_at_line_start` (Review Focus 4): "see section 4.1" mid-line is not a heading.
  - `test_no_indication_sends_nothing` (Review Focus 4): a None text sends no request and gives no row.
  - `test_myocet_adds_studied_with`: a fake client answers `combination_only` true, "with cyclophosphamide",
    `['cyclophosphamide']`. Myocet has no main-regimen read, so it gets `studiedWith` "with cyclophosphamide",
    `studiedWithPartners` `['cyclophosphamide']` and `hasDrugAloneData` false.
  - `test_not_combination_only_changes_nothing`: Keytruda.
  - `test_indication_read_failure_is_an_error_not_a_raise`.
  - `test_indication_records_reused`: a second call with the same store sends nothing.
  - Use the fake client of `test_regimens.py`.
- [ ] **Step 2: Run them; they fail.**
- [ ] **Step 3: Write `indication.txt`** and implement.
- [ ] **Step 4: Run the tests; they pass. Commit** `pts: side effects read section 4.1 for the indicated regimen`.

### Task 6: Normalise rate entries and mark outvoted ones

**Files:**
- Modify: `pts/src/pts/transformers/clinical_mira/side_effects/terms.py`, `side_effects/labels.py`
  (`label_contexts`), `side_effects/layers.py` (`_POPULATION_ENTRY`, `_population_entries`)
- Test: `test_terms.py`, `test_layers.py`

**Interfaces:**
- Consumes: `abbreviates` (Task 3), `_population_entries` as Task 4 left it.
- Produces:
  - In `terms.py`:
    - `population_key(text: str | None) -> str`: `label_key` after `(n=…)` is removed (pattern
      `\(\s*n\s*=\s*[\d.,\s]+\)`, any case).
    - `treatment_key(text: str | None, substances: list[str]) -> str`: the same, and it also drops every word that
      is one of `substances` or `abbreviates` one. `label_key` already folds "X-treated patients" into "X". So
      "pembrolizumab in combination with axitinib or lenvatinib" and "In combination with axitinib or lenvatinib"
      share a key.
    - `study_of(quote: str | None) -> str | None`: the study id the quote names, from
      `(?i)\b(?:study|trial)\s+([A-Z]{0,8}-?\d[\w-]*)`, upper-cased, else None.
  - `label_contexts` sets `populationKey` and `treatmentKey` with these two functions, and adds a `study` column.
  - `_POPULATION_ENTRY` gains `study: String` and `outvoted: Boolean`. `outvoted` is true for the entries of
    contexts that lost their page vote (`~won`). The entry key gains `study`.
  - An `unstated` entry folds into an `alone` entry that has the same:
    - product and event;
    - `populationKey` and `study`;
    - `severityScope`, `attribution`, `isSubset`, `outvoted` and dose;
    - `frequencyPercent` and band.

    The `alone` entry keeps the larger agreement. Other `unstated` entries stay.

- [ ] **Step 1: Write the failing tests:**
  - `test_population_key_strips_n`: Thalidomide "MPT (n = 124)" and "MPT" share a key, and so do Keytruda
    "(n=909)" variants.
  - `test_treatment_key_drops_own_drug_name`: the Keytruda pair above shares a key; "with axitinib" and
    "with lenvatinib" do not.
  - `test_treatment_key_drops_own_abbreviations`: Kaftrio "IVA/TEZ/ELX-treated patients" and "IVA/TEZ/ELX" share a
    key.
  - `test_study_of`: "in study 445-102" gives `445-102`, and a quote without a study gives None.
  - `test_kalydeco_males_two_studies_stay_apart`: rash "males" 32.4% quoting study 445-111 and "males" 5.8%
    quoting study 445-102 give two entries, each with its study.
  - `test_unstated_entry_folds_into_alone_same_rate`: Kaftrio rash females 16.3% `alone` and `unstated` give one
    entry.
  - `test_unstated_entry_with_other_rate_kept`.
  - `test_outvoted_entry_flagged`: an entry from a context that lost its page vote has `outvoted` true, and the
    others have false.
  - `test_merging_loses_no_rate`: on a Kalydeco rash fixture of 8 contexts, the set of
    `(frequencyPercent, frequencyCategory, severityScope)` over the row's entries is the same before and after, and
    there are fewer entries.
- [ ] **Step 2: Run them; they fail.**
- [ ] **Step 3: Implement.** Update the `_population_entries` and `label_contexts` docstrings.
- [ ] **Step 4: Run the side-effects suite; it passes. Commit**
  `pts: side effects merge rate entries across population and treatment wordings, keep the study, flag outvoted entries`.

### Task 7: Fold term variants within a label

**Files:**
- Create: `pts/src/pts/transformers/clinical_mira/side_effects/variants.py`
- Modify: `side_effects/labels.py` (`label_contexts` calls it), `side_effects/layers.py` (`_voted_pages` keys on
  `variantKey`; `summary_frame` picks the display term)
- Test: `pts/tests/clinical_mira/side_effects/test_variants.py`, `test_layers.py`

**Interfaces:**
- Consumes: `event_key`.
- Produces, in `variants.py`:
  - `GENERIC_LAB_FORMS: frozenset[str]`: event keys of the generic transaminase forms ("Aminotransferase
    increased", "Transaminase elevations", "Hepatic enzyme increased", as `event_key` gives them).
  - `SPECIFIC_LAB_FORMS: frozenset[str]`: the event keys of "ALT increased" and "AST increased".
  - `PREFIXES = ('immune-mediated', 'immune mediated', 'severe', 'serious')`.
  - `variant_keys(contexts: pl.DataFrame) -> pl.DataFrame`. It adds `variantKey` to each context, computed within its
    product only, from the event keys of that product's contexts. The rules, in order:
    1. A generic lab form takes the product's one specific form when it has exactly one of them, else the commonest
       generic key of the product. Generic forms always fold with each other.
    2. A term starting with a prefix loses prefixes one at a time. It takes the first remainder whose event key is
       a row key of the product, without a prefix. When a `severe` or `serious` prefix was stripped on the way, its
       contexts with `severityScope` `all` take that word as their scope. An `immune-mediated` strip leaves the scope
       as it is.
    3. Any other term keeps its event key.
  - `label_contexts` calls `variant_keys` after setting `severityScope`. `_voted_pages` uses `variantKey` as the
    `eventKey` when the column is present.
  - The row's `adverseEvent` is chosen first from contexts whose own event key equals the `variantKey`, so the folded
    row shows its base term.

- [ ] **Step 1: Write the failing tests:**
  - `test_alt_word_order_variants_one_row`: "ALT increased" and "Increased ALT" (a regression check on `event_key`).
  - `test_aminotransferase_folds_into_the_only_specific_test`: a product with "ALT increased" and "Aminotransferase
    increased" gives one row, "ALT increased".
  - `test_generic_form_with_two_specific_tests_stays_apart` (Review Focus 5): Kalydeco has ALT increased, AST
    increased, "Aminotransferase increased" and "Transaminase elevations". That gives three rows, and the two generic
    forms are one row.
  - `test_keytruda_immune_mediated_severe_skin_reactions_folds`: it folds into the "severe skin reactions" row with
    scope unchanged.
  - `test_keytruda_severe_infusion_reaction_is_a_scoped_entry`: "severe infusion-related reactions" folds into
    "infusion-related reaction". Its entry has `severityScope` `severe`, and the headline comes from the all-grades
    contexts only.
  - `test_prefix_kept_without_base_row`: Thalidomide "Severe cutaneous reactions", with no "cutaneous reactions" row,
    stays its own row.
  - `test_folds_stay_within_product`: a second product's "Aminotransferase increased" does not fold into the first
    product's ALT row.
  - `test_bilirubin_variants_one_row`: Keytruda "bilirubin increased" and "blood bilirubin increased". If
    `event_key` does not already join them, add the form to `_LAB_VARIANTS`.
- [ ] **Step 2: Run them; they fail.**
- [ ] **Step 3: Implement `variants.py`** and the two call sites.
- [ ] **Step 4: Check on the stored run.** A short script, not committed, folds the stored contexts of
  `rerun-snap`. It reports the number of merges by rule and lists the 30 largest products by merges, with their
  pairs. Every merge must be the same concept, or a scoped form of it. Drop a form or prefix that joins anything
  else.
- [ ] **Step 5: Run the side-effects suite; it passes. Commit**
  `pts: side effects fold term variants within a label (lab forms, severe and immune-mediated prefixes)`.

### Task 8: Wire into the step, version fields, logic_version 9

**Files:**
- Modify: `pts/src/pts/transformers/clinical_mira/side_effects_ema.py` (`_read_product`, `_product_units`,
  `_products`, `stage_side_effects`), `staged_outputs.py` (`logic_version=9`)
- Test: `test_side_effects_ema.py`, `pts/tests/clinical_mira/test_staged_outputs.py`

**Interfaces:**
- Consumes: `pdf_indication`, `read_indications` and `merge_indications` (Task 5); the Task 1–4, 6 and 7 frames.
- Produces:
  - `_read_product` returns a `ProductRead` dataclass, or the error string. The dataclass has `units: list[Unit]`,
    `indication: str | None`, `pdf_sha256: str` (hex of the bytes read) and `downloaded_at: datetime | None`
    (`StorageHandle(uri).stat().mtime` as UTC, null when there is no mtime). For GCS, otter's mtime is the blob's
    `updated`, which equals its creation time for a PDF written once.
  - `products` gains `pdfSha256`, `downloadedAt` and the four `indication*` columns. The summary gains `pdfSha256`
    and `downloadedAt`, joined by product beside `documentUrl` and `documentDate`.
  - The order is `read_main_regimens` → `read_indications` → `merge_indications` → `type_regimens` →
    `label_contexts` → `summary_frame` → judge.
  - `contexts` gains `study`, `variantKey` and `isShadowed`. `frequencyByPopulation` entries gain `study` and
    `outvoted`.
  - Metadata `counts` gains `indication_reads`, `widened` (contexts), `widened_rows` (summary) and `variant_merges`
    (contexts whose `variantKey` differs from their event key).

- [ ] **Step 1: Write the failing tests:**
  - `test_products_and_summary_carry_pdf_sha256_and_downloaded_at`: the Ultibro fixture. The sha256 of the fixture
    bytes and the file's mtime are on both tables.
  - `test_downloaded_at_null_without_mtime`: `stat` monkeypatched to `mtime=None`; the column is null and nothing raises.
  - `test_indication_read_runs_after_regimen_read`: the order of batch names with the fake client.
  - `test_rerun_pays_nothing`: extend the existing test to the indication batch.
  - `test_logic_version_is_9` (renamed from `_is_8`). In `test_staged_outputs.py`, assert 9 and loop over
    `(6, 7, 8)`.
  - Add the `indication.txt` digest to `test_regimen_and_judge_prompts_are_pinned`.
- [ ] **Step 2: Run them; they fail.**
- [ ] **Step 3: Implement.** Bump `logic_version` to 9.
- [ ] **Step 4: Run the pts tests and `make lint-pts`; they pass. Commit**
  `pts: side effects stage the 4.1 read, quote widening, entry and term merges, PDF version fields (logic_version 9)`.

### Task 9: Check the rules on the stored run

**Files:**
- Create: `experiments/side_effects/partB/rebuild_local.py` and `experiments/side_effects/partB/checks.py`. Reuse
  `experiments/side_effects/partA/rebuild_local.py`, importing from it rather than copying.

**Interfaces:**
- Consumes: `label_contexts` (with Tasks 3, 6 and 7), `summary_frame` and `widen_quote`; the stored snapshot
  (read-only).

- [ ] **Step 1: Rules on the whole stored run.** `rebuild_local.py SNAP OUT --rules-only` relabels the stored
  contexts (canonical partners, `isShadowed`, entry keys, `variantKey`) and rebuilds the summary; no PDF is read.
  `checks.py` then prints:
  - **Rows:** rows by attribution against Part A. Every Part A row must still be a row under some attribution, unless
    a reader rule moved it or a variant merge folded it into another row of the same product. List the moves by rule,
    and every merge (product, folded term, target row).
  - **Entries:** entries per row on the 10 Part A reader labels (Keytruda, Thalidomide BMS, Kyinsu, Onbrez, Afstyla,
    Ibrance, Kaftrio, Ultibro, Kalydeco, Rybelsus), before and after. Then the no-rate-lost check: every
    `(frequencyPercent, frequencyCategory, severityScope)` of a Part A entry is in some entry of the row its event
    maps to. Band changes made by Task 4's scoped-entry rule are listed apart.
  - **Headlines:** gained and lost against Part A, by rule (block split, stated table band, shadowed,
    entries-only). Lost headlines must each have a reason.
  - **The 16 rows** of Part A's headline table, "no eligible own context" (13) and "not primary" (3): each listed
    with its before and after, and the rule that applies or "unchanged, why".
  - **Kaftrio:** the share of "IVA/TEZ/ELX in combination with IVA" entries now `product`, and the count of Ibrance
    `endocrine` entries now main regimen.
- [ ] **Step 2: The leak sample.** Draw 40 rows (seed 11) of those that gained a headline from the block split or
  the stated table band. An Opus reader checks each against its rendered page.
  - **Gate:** at most 2 combination bands taken as the drug's own (D46's 1-in-20 bar).
  - If more, drop the rule that leaked, rerun Step 1, and record it in the ledger.
- [ ] **Step 3: Widening on named products.** `rebuild_local.py SNAP OUT --products …` reads the PDFs of Keytruda
  (EMEA/H/C/003820), Ibrance (003853), Kalydeco (002494), Rybelsus (004953), Afstyla (004075), Kaftrio (005269) and
  Myocet (000297). It regrounds their stored extractions with widening. `checks.py` prints:
  - how many of their `event_not_in_quote` drops are recovered;
  - the new rows;
  - 10 widened quotes for a first look.
- [ ] **Step 4: Commit** `chore: side effects Part B local rebuild and checks`. Record the output in the ledger
  `docs/side-effects/research/2026-12-17-part-b-rebuild/sdd-ledger.md`.

### Task 10: Dev image and sample run

Use the `staging-dag-run` skill, with `dag.partial_subset` for the pts tasks only (memory: `dag.test` skipping).

- [ ] **Step 1: Set the run settings.** For `side_effects_ema_sample` in `pts/config.yaml`: `max_compute: 0`,
  `max_judge: 40`. For `side_effects_ema`: `max_compute: 0`, `max_judge: 550`.
- [ ] **Step 2: Build the image.** Build a pts dev image: `uv --directory pts version <base>.dev<N>` and `make build`
  in `pts/`. Pin its tag in `orchestration/src/orchestration/dags/config/side_effects_sample.yaml` and
  `side_effects_staging.yaml`. **Commit** `orchestration: side effects pin the Part B dev image`. Push the branch.
- [ ] **Step 3: Run the sample.** Run `side_effects_sample` (100 products). Expect:
  - no extraction;
  - about 100 indication reads;
  - widened contexts;
  - at most 40 judge requests.
- [ ] **Step 4: Check the cost** against the batch report (`batch_cost.py` in the plan A scratchpad). **Stop and ask
  David if the sample cost more than $0.75.** Check that `products` has `pdfSha256`, `downloadedAt` and the
  indication columns, that the summary has `quoteWidened`, and that the entries have `study` and `outvoted`.
- [ ] **Step 5: Record** the tag, counts and cost in the ledger.

### Task 11: Full rebuild

- [ ] **Step 1: Start the run.** Run `side_effects_staging` over the full manifest, pts only, on the image of
  Task 10. Expect:
  - about 1 h 15 min (Part A's rerun took 1 h 12 min);
  - about 1,450 new indication reads, the sample's 100 being stored;
  - judge requests capped at 550.
- [ ] **Step 2: Copy the snapshot.** Copy the new snapshot to the scratchpad (`partB-snap/`).
- [ ] **Step 3: Record** the tag, counts and cost in the ledger. The plan total must stay under $6.

### Task 12: Gates, readers, write-up

**Files:**
- Create: `docs/side-effects/research/2026-12-17-part-b-rebuild.md` and its folder `2026-12-17-part-b-rebuild/`
- Modify: `docs/side-effects/backlog.md`, `docs/side-effects/decision-log.md`, `docs/side-effects/progress.md`,
  `pts/config.yaml`

- [ ] **Step 1: Run the gates** against `efc671f659fa-p922902c3`, with `checks.py`, `fullrun/score_onsides.py`,
  `fullrun/score_gold.py` and `sample/evaluate.py`:
  - **Rows:** no Part A row is lost unless a reader rule moved it or a variant merge folded it into another row of
    the same product. Each one is explained, and the merges are listed.
  - **Entries:** entries per row on the 10 reader labels fall, and no rate is lost: every rate of a merged entry is
    still in one entry.
  - **OnSIDES and gold:** precision no worse than −0.005 and recall no lower, every arm. The baselines are in
    `2026-12-16-part-a-rebuild/scores_*.json`.
  - **Judge:** weighted precision no worse than Part A's 0.979. Report the `widened` stratum on its own.
  - **Widened quotes:** an Opus reader reads 40 (seed 0) against their pages. At most 2 may fail to be the product's
    rate for that event.

  **Any gate that fails stops here and goes to David with the numbers.**
- [ ] **Step 2: Re-read 5 labels.** Two Opus readers re-read Keytruda, Ibrance, Kalydeco, Rybelsus and Afstyla, as in
  plan A Task 10 (`experiments/side_effects/partA/reader_packets.py`). They check that goal 2's findings are fixed:
  - Keytruda: urinary tract infection, febrile neutropenia and injection-site reactions are `combination`.
  - Ibrance: grade 3 and grade 4 entries carry their own band; "with endocrine therapy" entries are the main regimen.
  - Kalydeco: dizziness is very common, and the 14 marked rows are `combination`.
  - Rybelsus: the six p9 headlines are back.
  - Afstyla: anaphylaxis is `class`.
  - Goals 5–7, on the same labels: Kalydeco's rash and transaminase entries merged, with no rate lost and each study
    apart; Keytruda's "immune-mediated severe skin reactions" and "severe infusion-related reactions" folded as
    scoped entries; Kalydeco's transaminase wordings as one generic row beside ALT and AST; outvoted entries
    flagged.

  Kalydeco's 15 bandless monotherapy rows and Kyinsu's anaphylactic reaction stay for Part C: they need the
  captions and footnote marks that the extraction loses.
- [ ] **Step 3: Restore the standing settings.** Set `pts/config.yaml` back to `max_compute: 38000`, `max_judge: 2000`
  for `side_effects_ema`, and `max_compute: 200`, `max_judge: 600` for the sample.
- [ ] **Step 4: Write up.** Write the research note:
  - result and gates;
  - rows moved by rule;
  - the widened stratum and its 40-row read;
  - the leak sample;
  - 4.1 reads (combination-only count, `studiedWith` added);
  - the readers' results;
  - runs and cost.

  Then update the docs:
  - Move the done items out of the backlog, and add what Part B leaves to Part C.
  - Add decisions D49 onward: the widening rule; table and prose blocks apart; stated table band over derived;
    shadowed unstated contexts; 4.1 adds to `studiedWith`; entry keys, the study and `outvoted`; term variants
    within a label (the generic lab form rule and the prefixes).
  - Update `progress.md`.

  **Commit** `docs: side effects Part B rebuild, scores and readings`.
- [ ] **Step 5: Open the PR.** Open a PR to the fork's main and merge it.
