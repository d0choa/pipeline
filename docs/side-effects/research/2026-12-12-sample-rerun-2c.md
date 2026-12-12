# Sample rerun after plan 2c

2026-12-12. The `side_effects_sample` DAG on pts `27.3.0rc10.dev4.se-plan-1.9cd96fb` (prompt v6, D32; effort medium)
over the same 100 EMA products as plans 2a and 2b. Snapshot
`gs://side_effects_staging/ema/2026-12-10/side_effects_sample/cfe39e565c9d-p21cc3145`, recall `…/recall-v6`. A run on
prompt v5 (`…/1fa560f6f10a-p21cc3145`, pts `dev3`) was kept as evidence for D32 and not read. Appendices in
`2026-12-12-sample-rerun-2c/` (evaluate.py report, the two reading reports). Plan 2b: `2026-12-11-sample-rerun.md`.

## Result

**More correct rows, fewer duplicates and non-ADRs, same recall; footnote lists still mostly lost.** The readers find
about 95% of summary rows correct and unique (plan 2b about 85%), duplicates about 4% (6%), rows that are not ADRs of
the product under 1% (3%). Frequencies by population are right where the readers checked them (Cancidas, Capecitabine,
Afstyla, Brukinsa) and the class-effect blocks are out (Afstyla, Coagadex). The new footnote rule works on short lists
(Filgrastim, Lyvdelzi, Ziextenzo) but on long ones the model gives the terms without a quote and grounding drops them
(Yescarta about 190 terms). The run cost $7.84, $0.080 per extracted product (plan 2b $0.069).

| Measure | Plan 2b | Plan 2c (v6) |
| --- | --- | --- |
| Products extracted / no 4.8 / failed | 98 / 2 / 0 | 98 / 2 / 0 |
| Contexts / summary rows | 22,789 / 7,361 | 23,568 / 7,777 |
| … summary rows reaction / manifestation / grouping | 6,977 / 266 / 118 | 6,566 / 1,087 / 124 |
| Dropped rows (share of extracted) | 2,485 (10%) | 3,354 (12.5%) |
| … no quote / event not in quote / quote not on page | 26 / 2,334 / 125 | **824** / 2,511 / **19** |
| Judge weighted precision | 0.976 | **0.989** |
| … agreed sample (n) | 0.989 (90) | 1.000 (138) |
| … prose-only agreed rows (n) | 0.900 (90) | 0.920 (175) |
| … disagreements (n) | 0.920 (523) | 0.934 (592) |
| Page recall, micro / macro (300 units) | 0.971 / 0.962 | **0.977 / 0.964** |
| Summary frequencyCategory filled, all / reactions | 0.888 / 0.914 | 0.805 / **0.928** |
| EFO exact match, distinct terms / rows | 0.289 / 0.552 | 0.286 / 0.546 |
| Readers (20 products): correct and unique | ~85% (1,212 of 1,423) | **~95%** (about 1,290 of 1,355) |
| … duplicates | ~6% (88) | ~4% (about 55) |
| … not ADRs of this product | ~3% (38) | **<1%** (about 8) |
| … ADRs missed (reactions) | ~18 | 3 (serum sickness, loss of fingerprints, bronchospasm) |
| … footnote and sub-row manifestations missed | ~160 | ~210 (Yescarta ~190, Brukinsa 13 tagged reaction, Pavblu 4) |
| Claude spend, run (Haiku / Sonnet) | $6.80 (3.15 / 3.65) | $7.84 (3.87 / 3.97) |

The frequency fill falls over all rows because manifestations carry no frequency of their own (D31); among reactions
it rises. The judge's cap is 600 requests; it reports 905 judged rows because verdicts stored by the v5 run are reused
for identical rows. Reader counts are estimates: plan 2c's readers count manifestation and grouping rows apart, so
"correct and unique" covers reaction rows and correctly tagged ones.

## The five fixes

| Fix (plan 2c task) | Now |
| --- | --- |
| Prose paraphrases merge with table terms (Task 1) | **partly**: word-order variants merge (cerebral/brain oedema, tachycardias); left are qualifier variants (drug-related hypersensitivity), lay synonyms (fever/pyrexia, decreased potassium), "A and B" / "A/B" cells kept whole in some runs and split in others, prose under a "Description of selected adverse reactions" heading |
| Frequency by population (Task 2) | **works** on the products checked (Cancidas adult/paediatric, Capecitabine mono/combination, Afstyla PTPs/PUPs, Brukinsa); Capvaxive takes the children's band for 3 rows. New problems in the list: labels fragment by wording ("combination treatment" / "combination therapy"), comparator arms named without "placebo" leak in (Yescarta SOCT), and subset percentages (serious, grade ≥ 3, "among patients with CRS") read as overall rates (Yescarta, Tecartus, ~25 entries) |
| Grounding: pdfium soft hyphens, known abbreviations (Task 3) | **fixed**: quote_not_on_page 125 → 19; Filgrastim's and Capecitabine's table rows and Yescarta's CRS rates are kept |
| Footnote "includes" lists (Tasks 4, 4b) | **short lists work, long lists fail**: 824 no-quote drops (Yescarta 179, EMEA/H/C/004143 242, 004452 107, 004878 97, Opdivo 86); runs either skip the block or list the terms without quotes. Indented sub-rows (Brukinsa) and "reports of X included A, B" (Pavblu) are not read as manifestations |
| Class-effect blocks (Tasks 4, 4b) | **works**: Afstyla's and Coagadex's factor VIII paragraphs are class effects and out of the summary; table rows of the same terms stay |

The v6 benchmarks: gold events 0.85 / 0.81 (reactions only 0.80 / 0.89), percent 0.87 / 0.91
(`2026-12-11-gold-check-v3.md`); OnSIDES clean concept 0.85 / 0.84, 2.6 points of recall over v4
(`2026-12-11-onsides-benchmark.md`).

## What to fix before the full run

1. **Ground no-quote manifestations on the page.** A manifestation row with no quote is kept when its term and its
   parent are on the unit's page or context page; its quote becomes the footnote line. Layers only: the stored v6
   extractions can be rescored without spend. Expected: most of the ~800 no-quote drops come back.
2. **Keep subset percentages out of the population list.** Build `frequencyByPopulation` from contexts without a
   severity qualifier (serious, grade ≥ 3, fatal, prolonged) or a "patients who experienced X" population; exclude
   comparator arms the model names (SOC, standard of care, "alone", another medicine's name).
3. **Normalise population and treatment labels per product** (casefold, drop trial IDs and the product name, cluster
   near-identical labels) and fold "– / –" into the matching labelled entry.
4. Prompt: indented sub-rows and "reports of X included A, B" as manifestations; split "A and B" / "A/B" table cells
   always. One more gold and OnSIDES check (about $5).

The rest (lay synonyms, a continued table that loses its column headers, "such as" case narratives) can wait for the
mapping step or the full run's own evaluation.

## Full-run projection

At $0.080 per product the 1,000-odd EMA products with a 4.8 section would cost about $80 (Haiku about $40, judge
capped). Plan 2c spend: $22.37 of $22 (gold checks $1.28, OnSIDES $4.12, sample v5 $8.15, sample v6 $7.84, recall
$0.98).
