# Pre-flight scan: Plan B, summary fixes

Plan: `docs/side-effects/plans/2026-12-17-plan-b-summary-fixes.md`.
Spec (the authority): `docs/side-effects/design/2026-12-17-part-b-summary-fixes-design.md`.
Scanned 2026-12-17 on `se/plan-b`, read-only. I checked the plan against the code it touches: `grounding.py`,
`layers.py`, `labels.py`, `regimens.py`, `terms.py`, `judge.py`, `side_effects_ema.py`, `staged_outputs.py`,
`test_staged_outputs.py`, `experiments/side_effects/sample/evaluate.py`, `experiments/side_effects/partA/rebuild_local.py`,
otter's `stat()`, `pts/config.yaml` and the Part A snapshot schema.

Facts I checked along the way:
- `event_key` already joins "ALT increased" with "Increased ALT", and "bilirubin increased" with "blood bilirubin increased".
- `severe` and `serious` are already severity scopes (`terms._SEVERITY_WORDS`).
- otter's GCS `stat().mtime` is `blob.updated`.
- `test_staged_outputs.py:585` pins `SIDE_EFFECTS_EMA.params` exactly.
- The Part A snapshot's `products` holds `hasDrugAloneData` and `studiedWithPartners`. Its `contexts` holds
  `regimenType` and `regimenPartners`, but no `eventKey`.
- `labels.py` cannot import `layers.py`, because `layers.py` imports `labels.py`.
- The judge record text is `product|adverseEvent|unitKeys`.

## Table: pairs of tasks sharing a file or interface

| Pair | What one produces / what the other consumes | Finding |
|---|---|---|
| T1–T2 | T1: `quoteWidened` on summary rows / T2: the `widened` stratum | Consistent. T2 handles a summary without the column. |
| T1–T4 | Both change `summary_frame` (T1 rolls up `quoteWidened`, T4 changes the headline order and columns) | No conflict. Each change adds to the summary select. |
| T1–T8 | T1: `quoteWidened` contexts and rows / T8: counts `widened` and `widened_rows` | Consistent. |
| T1–T9 | T1: `widen_quote` and `summary_frame` / T9: rebuild from *stored* contexts, which lack `quoteWidened` | **F4** |
| T2–T8 | Both change `side_effects_ema.py` (T2: settings, T8: reading); T2 adds `staged_outputs` params, T8 bumps `logic_version` | **F5**: T2 breaks the params pin in `test_staged_outputs.py`, a file T2 does not list |
| T2–T10/T11 | T2: `cap_judging` takes widened rows first / T10–T11: `max_judge` 40 and 550 within $6 | Budget adds up: 590 × $0.0075 ≈ $4.4, plus under $1 of Haiku. **F7** (the spec's "changed rows") |
| T2–T12 | T2: `evaluate._groups` gains `widened` / T12: judge gate against Part A, whose summary has no `quoteWidened` | **F6** |
| T3–T4 | Both change `layers._population_entries` (T3: shadowed contexts give no entry, T4: scoped bands) | They are applied in order, with no clash. |
| T3–T5 | T3: `canonical_partners` / T5: canonical `indicationPartners` | Consistent. T5 has `inn` from `products` for the substances. |
| T3–T6 | T3: `abbreviates` in `regimens.py` / T6: `terms.treatment_key` uses it | **F10** (where `abbreviates` lives), **F11** (how far T6 uses it) |
| T3–T7 | T3: `isShadowed` keyed on "event key" in `label_contexts`; `_voted_pages` drops shadowed contexts / T7: `variant_keys` in `label_contexts`, and `_voted_pages` keys on `variantKey` | **F8**: no key exists in `label_contexts`, and the key must match `_voted_pages` |
| T3–T9/T12 | T3: shadowed contexts give no entry / T9 and T12: "no rate lost" gate | **F9** |
| T4–T6 | T4 leaves `_population_entries` with scoped bands / T6 adds `study`, `outvoted` and the unstated→alone fold | Consistent. T6's fold compares band after T4's rule. |
| T4–T9 | T4: block split, `statedTable`, entries-only rows / T9: headline gains and losses by rule; the Kalydeco null rows | **F12** |
| T5–T8 | T5: `pdf_indication`, `read_indications` and `merge_indications` / T8: `ProductRead.indication` and the order regimen → indication → merge → type | Consistent. |
| T6–T7 | Both change `label_contexts`; T6's entry keys group on `eventKey`, which T7 swaps for `variantKey` in `_voted_pages` | Consistent, because `kept.eventKey` comes from `_voted_pages`. This depends on F8's ruling. |
| T6–T9/T12 | T6: merged entries / T9 and T12: entries fall, no rate lost | Consistent apart from F9 and F13. |
| T7–T8 | T7: `variantKey` / T8: `variant_merges` = contexts whose `variantKey` differs from their event key | It depends on F8: it must be the same event key. |
| T7–T9 | T7: folds / T9: list every merge | Consistent. |
| T8–T10 | T8: logic_version 9 image content / T10: dev image, `max_compute: 0` | Consistent. |
| T10–T11 | T10: image tag pinned in `side_effects_sample.yaml` and `side_effects_staging.yaml` (both exist) / T11 runs on it | Consistent. |
| T10–T12 | T10 sets the run settings / T12 restores 38000/2000 and 200/600 | Consistent. The current `pts/config.yaml` values are 38000/2000 and 200/600. |
| T9–T12 | T9 writes `research/2026-12-17-part-b-rebuild/sdd-ledger.md` / T12 lists that folder as Create | **F19** (nit) |

## Table: each task against itself

| Task | Does its own text agree with itself? |
|---|---|
| T1 | **No: F1** (the line candidate crosses sentences, against Review Focus 1). Also **F2** ("holding the quote" is undefined), **F3** (context page against the spec's "same page") and **F21** (duplicated loop). The tests match the rule otherwise. `test_widen_respects_max_length` needs the long sentence on one line, or a shorter line candidate could pass it. |
| T2 | Yes, apart from F5. `test_summary_without_quote_widened_selects_as_before` passes before the change (F20). |
| T3 | Yes. `test_unstated_beside_prose_regimen_still_votes` and `test_class_word_without_main_partners_kept` are guards that may pass in Step 2 (F20). The stored Haiku typing gives the class words (`type_regimen` returns None for the "endocrine therapy" and "IVA" wordings), so `PARTNER_CLASSES` must come from stored `regimenPartners`, as the plan says. |
| T4 | **No: F12.** `statedTable` "whose primary contexts state no band" is vacuously true on a row with no primary contexts, so it gives Kalydeco ear pain a headline. `test_kalydeco_monotherapy_row_without_primary_stays_null` expects none. Also **F13**. `test_row_without_entries_keeps_its_attribution` is a guard (F20). |
| T5 | Yes. Adding to `units.py` must not touch `build_units`: units do not change. `load_prompt`'s Literal gains `'indication'`. |
| T6 | Yes in itself. **F11** against the spec. |
| T7 | Yes in itself. **F14** against the global constraint. `test_alt_word_order_variants_one_row` and `test_bilirubin_variants_one_row` already pass, because `event_key` joins both pairs today (F20). So the conditional `_LAB_VARIANTS` edit is not needed, and leaving `terms.py` out of the Files list is right. |
| T8 | Yes. `ProductRead` crosses a spawn process pool, so it must be a module-level dataclass. **F17** (mtime against creation time). |
| T9 | **No: F18.** `--rules-only` "relabels the stored contexts" with no PDF read. Part A's `rebuild_local --no-claude` path, which T9 reuses, replaces the main-regimen reads with an empty frame and the typing pass with `rule_typed`. That would move most rows for reasons that are not Part B rules, and spoil the row and headline gates. Also F4 and F9. |
| T10 | Yes. |
| T11 | Yes. |
| T12 | Yes. The D49-onward numbering agrees with plan C ("numbered after plan B's"). |

## Findings and rulings

The spec is the authority. "Cost if wrong" is what happens if the ruling turns out to be the wrong call.

**F1. T1: the line candidate can cross a sentence.** Important.
- The finding: candidate 1 is "each line holding the quote". A prose line often ends one sentence and starts the next
  ("…of patients. Nausea was"). That line names the event only in the next sentence and would be accepted. This
  breaks Review Focus 1 and the spec's "the sentence … around it".
- Ruling: line candidates are split at the same boundary as sentences (after `.` or `;` followed by whitespace). A
  candidate is then the part of a line inside one sentence, or the whole sentence. Table rows rarely hold `. `, so
  they stay whole. `test_widen_never_crosses_sentence` puts the next sentence on the same line as the quote.
- Cost if wrong: an abbreviation such as "incl. rash" splits a row, so a few rows fail to widen. That is a lost
  recovery, not a wrong row.

**F2. T1: "a line holding the quote" is not defined.** Minor.
- The finding: the quote may be stitched from table cells, which `_on_page` accepts word by word.
- Ruling: a candidate holds the quote when `_on_page(normalise(quote), normalise(candidate))` is true.
- Cost if wrong: a short band quote such as "Very common" is held by many rows. That is the intended behaviour of
  Review Focus 2: the first row that names the event wins.

**F3. T1 against the spec: widening on `context_text`.** Minor.
- The finding: the spec says to widen "on the same page". The plan also tries `context_text`, the previous page.
- Ruling: keep the plan's reading. "Same page" means the page that holds the quote. A candidate never joins text
  from two pages, and a context grounded this way already takes `context_page` as its page (current `_grounded`).
- Cost if wrong: a few widened rows come from the previous page. The 40-row widened read in T12 covers them.

**F4. T1 and T9: stored contexts have no `quoteWidened`.** Minor.
- The finding: the rules-only rebuild runs `summary_frame` on Part A contexts, which have no `quoteWidened`.
- Ruling: `summary_frame` treats a missing `quoteWidened` as false, as `confidence_features` does for
  `quoteFromPage`. Add a test.
- Cost if wrong: T9 Step 1 raises a ColumnNotFound. That is found at once.

**F5. T2: the params pin.** Minor.
- The finding: `SIDE_EFFECTS_EMA.params` is pinned at `test_staged_outputs.py:585`, and its tag test is
  parametrised. T2 adds `judge_widened_share` but does not list `test_staged_outputs.py`.
- Ruling: T2 updates the pin and adds `({'judge_widened_share': 0.2}, None)` to the parametrised tag test.
- Cost if wrong: the suite is red after T2.

**F6. T2 and T12: the `widened` group in `evaluate._groups`.** Minor.
- The finding: Part A's summary has no `quoteWidened`. `precision_too_few` loops over every group.
- Ruling: `widened` exists only when the summary has `quoteWidened`, and it is left out of `precision_too_few` when
  it has no rows.
- Cost if wrong: the Part A baseline is mis-scored, or always flagged as too few judged.

**F7. Global Constraints and T2 against the spec: the judge cap "aimed at widened and changed rows".** Note.
- The finding: `cap_judging` puts only widened rows first. The judge record text is `product|adverseEvent|unitKeys`,
  so merged entries do not change it. Only folded rows (new `adverseEvent` or `unitKeys`) and widened rows lose a
  stored verdict. The plan's claim that merged entries change the record text is wrong, in the safe direction: fewer
  requests than budgeted.
- Ruling: accept the plan's cap order. Record the corrected statement in the ledger.
- Cost if wrong: changed, unwidened rows are judged only as far as the sample reaches them. The judge gate is still
  weighted per stratum.

**F8. T3 and T7: the event key in `label_contexts`.** Important.
- The finding: `isShadowed` (T3) and `variant_keys` (T7) both work on an "event key" inside `label_contexts`. The
  contexts there have none: `_voted_pages` makes it later, with `_filled_canonical` and then `_event_key`, both in
  `layers.py`, which `labels.py` cannot import. `variant_keys` can compute `event_key(adverseEvent)` without the
  filled canonical term. Then `variantKey` differs from today's key for every context whose `termCanonical` fill
  joins it to another wording, and making `variantKey` the row key splits rows that Part A merged.
- Ruling:
  - Move `_filled_canonical` and `_event_key` to a module `labels.py` can import (`terms.py`, or `labels.py`
    itself, with `layers.py` importing it).
  - `label_contexts` sets `eventKey` once, as `_voted_pages` does now.
  - `variantKey` defaults to that `eventKey`.
  - `isShadowed` is computed on `variantKey` once T7 lands, so the shadowing page key equals the vote key.
  - T8's `variant_merges` compares against the same `eventKey`.
- Cost if wrong: rows split or lost silently. T9's row check would catch it, at the cost of a rework cycle.

**F9. T3 against the T9 and T12 "no rate lost" gate.** Medium.
- The finding: the spec says a shadowed `unstated` context "does not vote `product`". The plan goes further: no row
  and no entry. If its rate is not repeated by the typed context, the entry-level no-rate-lost check fails for a
  reason the rule intends. Keytruda's repeated SmPC is the intended case.
- Ruling: keep T3 as written, because `test_keytruda_repeated_smpc_unstated_does_not_vote` asserts that no
  `unstated; product` entry is left. T9 and T12 exempt the entries of shadowed contexts from the no-rate-lost check
  and list them apart, as they already do for T4's scoped bands.
- Cost if wrong: an unstated rate that is the only statement of a rate disappears from the entries. The list makes
  each one visible for David.

**F10. T3 and T6: where `abbreviates` lives.** Minor.
- The finding: if `abbreviates` is defined in `regimens.py`, `terms.py` (pure, imported by `grounding.py`) must
  import `regimens.py`, and through it `extract`, `record_store` and the Claude client. That is not a cycle today, but
  it makes a leaf module depend on the batch stack.
- Ruling: define `abbreviates` in `terms.py`, and have `regimens.py` import it. T3's interface names the function,
  not the module.
- Cost if wrong: none at runtime, only coupling.

**F11. T6 against the spec: `treatment_key` drops every own-drug word.** Medium.
- The finding: the spec says to fold "drug-name-only treatment wordings into one key, and drop a *leading* drug
  name". The plan drops every word that is, or abbreviates, an own substance, anywhere in the wording. It also applies
  the loose `abbreviates` test (first letter, then letters in order) to every 2–4-letter word. A mid-text word can
  match: "per" abbreviates pembrolizumab.
- Ruling: follow the spec. Drop the leading run of own-substance names or abbreviations (joined by `/`, `+`, `and`
  or `,`). A wording made only of them gets the drug-name-only key. Every planned test passes under this ruling.
- Cost if wrong: a few wordings that name the drug mid-text ("… followed by ivacaftor") stay separate entries. Fewer
  merges, and no rate lost.

**F12. T4: `statedTable` on rows with no primary context.** Important.
- The finding: "a drug-alone `product` row whose primary contexts state no band" is true when there are no primary
  contexts. Kalydeco ear pain (only `unstated` in a combination block) would get the table band, against
  `test_kalydeco_monotherapy_row_without_primary_stays_null` and D46.
- Ruling: the spec says "a stated table band outranks a band *derived* from a prose percentage". So `statedTable`
  applies only when the row has a primary context with a percentage (a non-null `derivedRank`) and no stated
  primary band.
- Cost if wrong: Kalydeco's 15 bandless monotherapy rows, and others like them, take a band from a table that may be
  the combination's. That is the leak D46 guards against, and the T9 leak gate would likely fail.

**F13. T4 against the spec: a scoped entry with no band of its own.** Minor.
- The finding: the spec says a scoped entry's band "comes from its own percentage, or is null". The plan drops the
  entry when it has no band, including a stated 0% grade 4 rate (the test says "no band and no entry").
- Ruling:
  - A scoped entry with a percentage, 0% included, is kept with `frequencyCategory` null when the percentage gives
    no band.
  - A scoped entry with neither percentage nor band of its own carries nothing and is dropped.
  - Change the 0% case of `test_ibrance_grade4_entry_band_from_own_percent` to "kept, band null".
- Cost if wrong: a handful of 0% grade-4 entries in the output that a reader may find noisy.

**F14. T7 against "a fold never joins two different tests".** Medium.
- The finding: `GENERIC_LAB_FORMS` includes "Hepatic enzyme increased". Hepatic enzymes cover ALP and GGT as well as
  the transaminases. Folding it into a label's only specific test (ALT) joins different tests. The spec names only
  the aminotransferase and transaminase forms.
- Ruling: `GENERIC_LAB_FORMS` holds only the transaminase forms ("Aminotransferase increased", "Transaminase(s)
  increased/elevations"). "Hepatic enzyme increased" keeps its own key. Note that `event_key` currently gives
  "aminotransferase increased" but "increased transaminase", so the set must list each key as `event_key` returns it.
- Cost if wrong: the hepatic-enzyme rows stay apart from ALT on labels with only ALT. That is a missed merge, not
  a wrong one.

**F15.** Merged into F20: T7 need not touch `terms.py`.

**F16. T5 against the spec: only a `combination_only` read adds to `studiedWith`.** Note.
- The finding: the spec says "what it names adds to `studiedWith`". The plan counts only combination-only reads.
- Ruling: accept the plan. A product indicated alone has drug-alone data, and `studiedWith` matters only without it
  (`_main_regimen`). Adding the partners of a mixed indication would turn combination rows into `product` rows,
  against D40.
- Cost if wrong: some products indicated both alone and in combination gain no `studiedWith`, which changes nothing
  in their attributions.

**F17. T8 against the spec: `downloadedAt` is the object's creation time.** Note.
- The finding: otter's GCS `stat().mtime` is `blob.updated`. For an object pis writes once, it equals creation
  time. A later metadata patch would move it.
- Ruling: accept the plan. Write it in the column's docstring.
- Cost if wrong: the timestamp of a metadata-patched PDF is later than its download.

**F18. T9: the rules-only rebuild must keep Part A's reads and typing.** Important.
- The finding: Part A's `rebuild_local --no-claude` uses empty reads (`hasDrugAloneData` null everywhere) and
  `rule_typed`. Both differ from the stored run.
- Ruling:
  - `--rules-only` takes the main-regimen reads from the snapshot's `products` (`hasDrugAloneData`, `studiedWith`,
    `studiedWithPartners`).
  - It takes the typing pass from the stored contexts' `regimenType` and `regimenPartners` per product and
    treatment.
  - It drops the stored label columns before `label_contexts` relabels.
  - Import the rest from `partA/rebuild_local.py`, as the plan says.
- Cost if wrong: the T9 row and headline deltas mix Part B's rules with a different regimen read, and the gates
  measure nothing.

**F19. T9 and T12: the ledger folder.** Nit.
- The finding: T9 creates `research/2026-12-17-part-b-rebuild/` for its ledger, and T12 lists that folder as
  Create.
- Ruling: T12 creates only the note and adds to the folder.
- Cost if wrong: none.

**F20. Guard tests that pass at "Step 2: they fail".** Note, not a rubric defect: each one asserts something.
- The tests:
  - `test_alt_word_order_variants_one_row` and `test_bilirubin_variants_one_row`, both already joined by `event_key`;
  - `test_unstated_beside_prose_regimen_still_votes`;
  - `test_class_word_without_main_partners_kept`, if it runs through `label_contexts`;
  - `test_kalydeco_monotherapy_row_without_primary_stays_null`;
  - `test_row_without_entries_keeps_its_attribution`;
  - `test_summary_without_quote_widened_selects_as_before`;
  - `test_not_combination_only_changes_nothing`, which fails only on the import.
- Ruling: these are regression guards. The implementer reports which ones pass before the change, and the reviewer
  does not count that as a test failing to fail.
- Cost if wrong: none.

**F21. T1: `widen_quote` against `quote_from_page`.** Nit, a rubric risk.
- The finding: both loop over `page_text`, `alt_text` and `context_text`, cut candidates and call `ground`.
- Ruling: share the text loop and the segmenting (`_candidates`' segment split) rather than copy the block.
- Cost if wrong: a review round on duplication.

## Summary

- Important, to apply before or within the named task: F1 (T1), F8 (T3/T7), F12 (T4), F18 (T9).
- Medium: F9, F11, F14.
- The rest are minor, notes or nits.
- No task contradicts the Global Constraints except T7's hepatic-enzyme form (F14).
- No extraction, prompt-digest or vocabulary change is implied by any task.

STATUS: DONE
