# EMA 100-product sample: evaluation (plan 2a, D24)

Run 2026-12-10/11. Snapshot `gs://side_effects_staging/ema/2026-12-10/side_effects_sample/150174c2c1d5-p6cd98760`
(Haiku 5.5 extraction ×3, Sonnet 5.5 judge). Sample: 100 products, seed 20261210, 17 strata of era × kind
(`input/ema/sample-100.jsonl`). Appendices in `2026-12-10-sample-evaluation/` (evaluate.py report, the two reading reports). Evaluation copy with the agreed-row verdicts: `…-p6cd98760-agreed`. Recall:
`…/side_effects_sample/recall`.

## Headline

| Measure | Value | Source |
|---|---|---|
| Products extracted | 98 / 100 (2 no 4.8 section, 0 failed) | snapshot |
| Page units | 602 (median 4 per product, max 30) | snapshot |
| Summary rows | 7,492 (median 56 per product) | snapshot |
| Row precision, judge (weighted) | **0.978** (agreed 0.987 n=616; disagreement 0.938 n=600) | Sonnet judge |
| Row precision, human reading (20 products, ~1,430 rows) | **~0.81 correct and unique**; ~13% duplicates or variant labels; ~5% not ADRs of the product | 2 Opus readers vs PDFs |
| Recall, page level | **0.971** (macro 0.961) on 300 pages; 185 missed in 64 pages | Sonnet recall judge |
| Recall, product level | ~0.99: 118 of the 185 page misses are extracted elsewhere in the same product | same, joined to summary |
| Tabulated-ADR recall, human reading | ~99%; ~15 ADRs missed over 20 products | readers |
| Frequency category filled | 0.846 of summary rows; ~3% wrong or blank where the PDF gives one (readers) | snapshot, readers |
| EFO exact match (name or exact synonym) | 0.275 of distinct terms, 0.552 of rows | `efo.obo` |
| Extractions dropped by grounding | 22% (event_not_in_quote 13%, no_quote 8%, quote_not_on_page 1%) | snapshot |
| Spend | Run $7.10 ($0.071/product); evaluation $7.25; total $14.35 of the $20 approved | batch usage |

The judge and the readers disagree because the judge scores each row on its own: a duplicate (`Abdominal pain*`
next to `Abdominal pain`) or a symptom of a listed ADR is still "stated on the page", so it says yes. The readers'
~0.81 is the precision of the dataset as a list of distinct product–ADR pairs; that is the number to improve.

## Run facts

- Wall time: 3 extraction runs of ~15 min each, judge ~13 min; 1 h 25 min including VM start.
- Haiku: 1,807 requests, 7.9 M input, 12.9 M output tokens (~7,100 per request, mostly thinking at effort medium),
  8.9 M cache reads: $3.66. Sonnet judge: 600 requests, 3.1 M input: $3.44.
- **Judge cap flaw.** 1,944 rows were selected (1,328 disagreement, 616 sampled agreed). `cap_judging` orders
  disagreements first, so the 600-slot cap judged no agreed row: the precision of 82% of the rows was unmeasured
  until `experiments/side_effects/sample/judge_agreed.py` judged the 616 separately (ruling R3, $3.7).
- Disagreement rows are mostly true (0.90 at agreement 0.33, 0.97 at 0.67): disagreement is driven by one run
  failing a page or writing a variant label, not by hallucination.
- Units stop 15 pages after a 4.8 heading with no 4.9 found: Opdivo (2 SmPCs) and Revlimid were truncated.

## Failure patterns (readers, 20 products, checked against the snapshot)

Ranked by cost. Products are EMA numbers without the `EMEA/H/C/` prefix.

1. **Duplicate and variant labels: ~13% of rows, every product with more than a handful of rows.** Footnote
   markers kept (`Abdominal pain*`, `Scleritis****`, `Acute myeloid leukaemia1`), US/UK spelling, case, singular/
   plural, abbreviation vs expansion (CRS, ARDS, ONJ), qualifier tails ("(see section 4.4)", "including …"),
   prose paraphrases of table terms ("Pain at the injection site" / "Injection site pain"). `termCanonical` is
   often right but the summary is keyed on `adverseEvent`. Side effects: a run keeping a marker splits agreement and
   sends a true row to the judge; a "no" on one twin leaves the other live.
2. **Non-ADR rows the runs agree on, so the judge never sees them: ~5%.** Signs of a listed ADR (006268
   hypocalcaemia signs ×13), umbrella phrases ("Neurologic adverse reactions", "infections", SOC names), events the
   text says are not drug-related ("similar in the placebo and denosumab groups"), footnote sentences as events
   (001086 "Changes in fasting glucose from borderline …"), statements about other products or the class (004075
   Afstyla 15 class-effect rows; 003852 Gardasil 9 rows from the quadrivalent vaccine). The extraction already tags
   220 contexts `class_effect`, 74 `negated`, 28 `hypothetical`, but the summary does not use the tag.
3. **Grounding drops true rows** (recall and agreement). Multi-column tables interleave cells in pdfplumber's
   `extract_text`, so words broken across lines inside a cell never meet ("Hyperbilirubinaemi / a",
   "Thrombocyto- / penia"): 002568 Capecitabine lost PPE syndrome and thrombocytopenia (both very common),
   hyperbilirubinaemia, AST increased; 004802 lost AML. Also: inflection ("increase in blood urea" vs "Blood urea
   increased"), abbreviation (quote "CRS"), curly apostrophes, and quotes from the neighbouring page of the unit
   (004802 p6→p7, 006268 p7→p8: ~45 drops).
4. **Whole-run page failures.** One run returns every row of a page with no quote (000379 Cancidas p7 ~100 rows,
   002568 p15 ~70, 004978 p10 and p36 ~39 each) or quotes only the frequency cell. No ADR is lost with 3 runs, but
   every row on the page drops to agreement 0.67 and floods the judge queue (~45 judge calls in one batch spent on
   plainly tabulated rows, all yes).
5. **Frequency collapsed across populations and regimens; blank where a convention applies.** One category per
   product × event, chosen inconsistently (Cancidas adult rows take the paediatric "common"); evidence quote often
   the grade ≥3 or fatal subset sentence. Blank when a table continues on a page without its header (002568 p18, 11
   rows), for "Unknown" cells, post-marketing lists, and prose with only a percentage.
6. **Context metadata does not merge across runs.** Free-text population, severity ("all grades"/"any grade"),
   tableLocation make three agreeing runs produce three 0.33 contexts; severity mixes grade, seriousness and
   fatality; dose is rarely filled (5.6% of contexts); "(<1)" stored as 1.0.
7. **Repeated SmPCs.** 001086 Olanzapine has 4 formulations with the same 4.8: 21 units × 3 runs for one text.

What worked: multi-SmPC PDFs merge, tables split across pages and multi-column frequency tables read correctly,
"Uncommon: a, b, c" lists split correctly, tabulated-ADR recall is high.

## Proposed changes before the full run

Expected effects are estimates from the 20 read products; each is checked by re-running this sample.

| # | Change | Where | Expected effect | Cost |
|---|---|---|---|---|
| 1 | Normalise the event term (NFKC, casefold, strip trailing markers `[*†‡§#0-9a-c]` glued to a term, UK spelling map, singularise last token, abbreviation map, strip "(see section …)"), key the summary on it, prefer `termCanonical`, and compute agreement after merging | `layers.py` summary | Duplicates 13% → ~2%; fewer false disagreements; EFO exact match up | none |
| 2 | Summary carries `assertion`; rows with only `negated`/`hypothetical`/`placebo_only` contexts are dropped, `class_effect`-only rows flagged | `layers.py` | ~1–2% of rows (Afstyla, Gardasil) | none |
| 3 | Prompt: no footnote markers or cross-references in the event; use the table term; do not extract signs of another ADR, umbrella/SOC phrases, events at placebo rate, or statements about other products; the quote must contain the term; a continued table takes its headers from the context page | `extract.txt` | Most of pattern 2 and the variant labels at source | re-extraction of the sample (~$3.7) |
| 4 | Grounding: normalise both sides (whitespace, hyphen and hyphenless line breaks, apostrophes, footnote digits), add a second page text from pypdfium2 (keeps cell order), match against the whole unit text and reassign the page, accept the event via `termCanonical` or a page-defined abbreviation, stem increase/increased | `grounding.py` | Recovers the lost very-common ADRs; drops 22% → ~10% | none |
| 5 | Retry a unit's run when more than half its rows have no quote; agreement over runs that produced grounded output | `extract.py`, `layers.py` | Removes pattern 4's false disagreements | ~2% more extraction |
| 6 | Judge: dedupe before selecting; reserve the sample share inside the cap (stratified, not disagreements first); add a `prose_only` reason (no table context, no category) sampled at a high rate; propagate a verdict to rows sharing the evidence sentence | `judge.py` | Precision measured on all strata; the judge finds pattern-2 errors | same judge budget |
| 7 | Frequency: category from table contexts of the main population; derive from `frequencyPercent` when no word; "Unknown" and post-marketing → `not known`; quote from the context that supplied the category; keep `categoryVariesByPopulation` | `layers.py` | Fill 0.85 → ~0.93; fewer wrong categories | none |
| 8 | Units: raise the 15-page cap (or end at section 5); dedupe repeated SmPCs on near-identical 4.8 text | `units.py` | Opdivo/Revlimid complete; fewer units on multi-formulation products | none |
| 9 | Cost: try Haiku effort `low` on this sample and compare | config | Output tokens (~88% of extraction cost) down by half if quality holds | ~$2 |

Deferred to plan 3 (mapping): EFO mapping beyond exact match (0.55 of rows today).

## Full-run projection with today's system

1,537 downloaded products × ~6 units ≈ 9,400 units. Extraction ≈ $0.0061 per unit ≈ $57. Judge: today's policy
would select ~19 rows per product (~29,000), so `max_judge: 2000` caps it at ~$11.5 and judges ~7% of selected
rows. Total ≈ $70, under the $120 cap (D22). Changes 1, 5 and 6 cut the judge queue; 9 could halve extraction.

## Next step

Implement changes 1–8 (plan 2b), re-run this same sample (extraction re-runs only where the prompt changed, ~$8
with the judge), compare with this report, then the full run.
