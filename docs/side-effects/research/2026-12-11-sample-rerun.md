# Sample rerun after plan 2b

2026-12-11. The `side_effects_sample` DAG on pts `27.3.0rc10.dev2.se-plan-1.98a62e9` (prompt v4, effort medium) over the
same 100 EMA products as plan 2a. Snapshot `gs://side_effects_staging/ema/2026-12-10/side_effects_sample/ced8281f66a7-pe1aee928`,
recall `…/side_effects_sample/recall-v3`. Appendices in `2026-12-11-sample-rerun/` (evaluate.py report, the two
reading reports). Plan 2a: `2026-12-10-sample-evaluation.md`.

## Result

**Same recall, half the dropped rows, half the duplicates, cheaper.** The two readers find about 85% of summary rows
correct and unique (plan 2a about 81%), duplicates fall from about 13% to about 6%, and rows that are not ADRs of the
product from about 5% to about 3%. Judge precision and page recall hold. Spend $6.80 for the run (plan 2a $7.10).

| Measure | Plan 2a | Plan 2b |
| --- | --- | --- |
| Products extracted / no 4.8 / failed | 98 / 2 / 0 | 98 / 2 / 0 |
| Page units (median, max per product) | 602 (4, 30) | 533 (4, 35) |
| Contexts / summary rows | 23,640 / 7,492 | 22,789 / 7,361 |
| Dropped rows (share of extracted) | 6,717 (22%) | **2,485 (10%)** |
| … no quote / event not in quote / quote not on page | 2,484 / 3,928 / 305 | 26 / 2,334 / 125 |
| Retried page-runs | n/a | 3 |
| Judge weighted precision | 0.978 | 0.976 |
| … agreed sample (n) | 0.987 (616, separate run) | 0.989 (90) |
| … prose-only agreed rows (n) | not measured | **0.900 (90)** |
| … disagreements (n) | 0.938 (600) | 0.917 (471 rows, 422 requests) |
| Page recall, micro / macro (300 units) | 0.971 / 0.961 | 0.971 / 0.962 |
| Summary frequencyCategory filled | 0.846 | **0.888** |
| Contexts frequencyPercent filled | 0.291 | 0.305 |
| EFO exact match, distinct terms / rows | 0.275 / 0.552 | 0.289 / 0.552 |
| Readers (20 products): correct and unique | ~81% | **~85%** (1,212 of 1,423) |
| … duplicates | ~13% | **~6%** (88) |
| … not ADRs of this product | ~5% | ~3% (38; 18 are one class-effect block) |
| … ADRs missed | few | ~18 (plus ~160 footnote-listed manifestations, 150 in Yescarta) |
| Claude spend, run (Haiku / Sonnet) | $7.10 (3.66 / 3.44) | $6.80 (3.15 / 3.65) |
| Cost per extracted product | $0.072 | $0.069 |

The summary of this snapshot carries 52 duplicate rows (7,309 distinct): the judge result was joined back on the
event label, and 90 events were split into two keys when one run gave a canonical term and another did not. The
disagreement row above counts each event once; with the duplicates it read 0.920 (523). Fixed in code after the rerun
(fill a missing canonical term within the event, join on the event key).

The judge's agreed-sample precision in plan 2a came from a separate run of 616 rows (ruling R3 of plan 2a); in plan 2b
the judge reserved 30% of its 600-row cap for it (90 sample, 90 prose-only), so the agreed rows are judged inside the
run. The weighted precision uses the same weights in both.

Recall judge: 216 missed events in 55 of 300 units (plan 2a 185 in 64); $1.22.

## Per pattern (plan 2a's list)

| Pattern in plan 2a | Fix | Now |
| --- | --- | --- |
| Duplicate labels (~13%) | term normalisation (Task 1) | **halved** (~6%): what remains is prose paraphrases of table terms, "X and Y" kept whole and split, abbreviations (HFS/PPE) |
| Grounding drops true table rows | grounding (Task 3) | **dropped 22% → 10%**; left: soft hyphens and hyphenated line breaks (Filgrastim, Capecitabine), event-by-abbreviation quotes (CRS, ONJ) |
| Pages returned without quotes (2,484 no_quote) | retry (Task 5) | 26 left |
| Judge never saw agreed rows | reserve and prose_only (Task 6) | measured: agreed 0.989, prose-only 0.900 |
| Long 4.8 truncated (Opdivo, Revlimid) | section 5 end, 40-page cap (Task 7) | no truncation; max 35 units |
| Near-duplicate SmPCs (Olanzapine ×4) | near_duplicate merge (Task 7) | partly: 21 → 12 units; Olanzapine still the worst product (30 duplicates) |
| Frequency from the wrong population | main population first (Task 4, D26) | better fill (0.888); readers still see one category for adult + paediatric or mono + combination (Cancidas, Capecitabine, Afstyla, Capvaxive, Brukinsa) |
| Other-product and placebo rows | `other_product`, sharper judge (Tasks 2, 6) | 274 contexts asserted other_product; few left (Pavblu comparator, one placebo quote) |
| Haiku thinking 88% of cost | effort setting (Task 8) | kept medium: low saves 12% and loses 4 points of % recall |

## New with v4 (D30)

Manifestations and grouping phrases are extracted and tagged. Readers: all 37 manifestation and 6 grouping rows in
batch B are genuine. Two faults:
- the summary takes `eventRole` and `parentEvent` from different contexts, so rows read `reaction` with a parent:
  ~40 in the 20 read products, 221 across the snapshot. Fixed in code after the rerun (the parent is kept only on
  `manifestation` rows, and a context takes role and parent from one run);
- footnote lists ("X includes A, B, C") are not read as manifestations (Yescarta ~150 terms, Filgrastim, Pavblu).

## What to fix before the full run

1. Summary: ~~set `parentEvent` only when `manifestation` wins~~ (done after the rerun); key duplicates on a
   casefolded, footnote- and parenthetical-stripped term; split frequencies by population or regimen instead of
   picking one.
2. Grounding: soft hyphens (U+00AD) and `-\n` are already removed before matching, and abbreviations defined on the
   page are already accepted (Task 3); only U+FFFE is new (stripped from pdfium's text, not in `normalise`). Pin each
   remaining drop (Filgrastim, Capecitabine, CRS, ONJ) to a failing `ground()` call before planning work on it.
3. Prompt: read "X includes A, B, C" footnotes as manifestations; drop class-effect blocks the label attributes to the
   class (Afstyla, 18 rows); parse "<1" as an upper bound, not 1%.
4. ~~PDFs pdfminer cannot open (2 of 137 in the OnSIDES set): fall back to pypdfium2 text.~~ Done after the rerun:
   such a PDF is read through pdfium's rewrite of it.

## Full-run projection

At $0.069 per product the 1,000-odd EMA products with a 4.8 section would cost about $70 with today's code (Haiku about
$32, judge capped). The OnSIDES benchmark (`2026-12-11-onsides-benchmark.md`) and the gold check
(`2026-12-11-gold-check-v3.md`) give events recall 0.83–0.86 at precision 0.85–0.88.

Plan 2b spend: $18.50 of $30 (gold checks $1.69, OnSIDES $8.79, sample $6.80, recall $1.22).
