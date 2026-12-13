# Sample rerun after plan 2d

2026-12-13. The `side_effects_sample` DAG ran on pts `27.3.0rc10.dev5.se-plan-1.1d6e3a1` (prompt v7, D35; effort medium)
over the same 100 EMA products as plans 2a to 2c.

- Snapshot: `gs://side_effects_staging/ema/2026-12-10/side_effects_sample/efc671f659fa-p6fd6c9c6`.
- Recall: `…/recall-v7` (same seed, 300 units).
- The DAG ran for 75 minutes. Every task succeeded, with no retries, and no VM was left behind.
- Appendices are in `2026-12-12-sample-rerun-2d/`: the evaluate.py report and the two reading reports.
- Plan 2c is in `2026-12-12-sample-rerun-2c.md`.

## Result

**The four fixes work, but v7 overflows `max_tokens` on long footnote pages, and two products fail.**

What improved:
- No-quote drops fell from 824 to 8.
- Subset rates and comparator arms are out of `frequencyByPopulation`.
- Multi-entry rows halved.
- Gold and OnSIDES recall rose under v7 (majority recall 0.61 → 0.69 on gold, 0.76 → 0.82 on OnSIDES).

What regressed:
- **Yescarta and Tecentriq are `failed`.** v7 asks for more rows (sub-rows, split cells, every "includes" term). On Yescarta's footnote page (page 13) the output passed the 32,000-token cap in all three runs, so its ~150 footnote terms are still lost, this time to the token cap rather than to grounding.
- Four other units failed in one or two runs.
- The readers rate about 91% of summary rows correct and unique, against about 95% in plan 2c. The fall comes from:
  - Afstyla's class-effect paragraph is back in the summary (16 rows).
  - Sub-rows are tagged as manifestations in the contexts but end up as reactions in the summary (Brukinsa, Jaypirca).
  - Split cells leave fragments ("Flutter").

| Measure | Plan 2c (v6) | Plan 2d (v7) |
| --- | --- | --- |
| Products extracted / no 4.8 / failed | 98 / 2 / 0 | 96 / 2 / **2** (Yescarta, Tecentriq: `max_tokens`) |
| Units failed at `max_tokens`, runs 1 / 2 / 3 | 0 | 1 / 3 / 3 (one unit in all three runs) |
| Contexts / summary rows | 23,568 / 7,777 | 24,400 / 8,034 |
| … summary rows reaction / manifestation / grouping | 6,566 / 1,087 / 124 | 6,541 / **1,382** / 111 |
| Dropped rows (share of extracted) | 3,354 (12.5%) | **2,588 (9.6%)** |
| … no quote / event not in quote / quote not on page | 824 / 2,511 / 19 | **8** / 2,555 / 25 |
| Contexts quoted from the page (`quoteFromPage`) | n/a | 46 |
| `frequencyByPopulation` entries / rows with more than one | 11,480 / 1,944 | **9,030 / 1,007** |
| Judge weighted precision | 0.989 | 0.983 |
| … agreed sample (n) | 1.000 (138) | 0.993 (147) |
| … prose-only agreed rows (n) | 0.920 (175) | 0.922 (180) |
| … disagreements (n) | 0.934 (592) | 0.917 (685) |
| Page recall, micro / macro (300 units) | 0.977 / 0.964 | 0.977 / **0.969** |
| Summary frequencyCategory filled | 0.805 | 0.810 |
| EFO exact match, distinct terms / rows | 0.286 / 0.546 | 0.291 / 0.547 |
| Readers (20 products): correct and unique | ~95% (about 1,290 of 1,355) | **~91%** (about 1,320 of 1,455) |
| … duplicates | ~4% (about 55) | ~4% (about 60) |
| … not ADRs of this product | <1% (about 8) | ~2% (about 25; Afstyla class block 16) |
| … ADRs missed (reactions) | 3 | ~4, plus Gardasil's 6 qHPV post-marketing terms excluded as `other_product` |
| … footnote and sub-row manifestations missed or mis-tagged | ~210 | ~170 (Yescarta ~150 to `max_tokens`, Brukinsa 9 and Jaypirca 4 tagged reaction, Cancidas 5) |
| Claude spend, run (Haiku / Sonnet) | $7.84 (3.87 / 3.97) | $7.50 (3.56 / 3.94) |

The two reading batches count differently. Batch A counts every wrong role and every duplicate. Batch B counts reactions apart from manifestation and grouping rows. Treat the reader shares as ±3 points.

The judge's verdicts do not change the summary. The 15 Afstyla rows the judge rejected are still there.

## The four fixes

| Fix (plan 2d task) | Result |
| --- | --- |
| Page-grounding for manifestations that have no quote (Task 1, D33) | **Works.** Most of the gain comes from v7 itself: it now quotes its manifestations, so only 46 contexts needed a page quote. The readers found those quotes real and short, and they name the term (Lyvdelzi). The layer pass, grounding included, takes 72 s for the 100 products. Yescarta could not be checked because its footnote page failed. |
| Subset rates and comparator arms out of `frequencyByPopulation` (Task 2) | **Works.** Tecartus's CRS signs "among patients with CRS", Yescarta's SOCT arm, Brukinsa's obinutuzumab-alone arm, Conexxence's placebo and Pavblu's ranibizumab are out, and the active arms remain. |
| Population labels folded (Task 3, D34) | **Partly.** Case, punctuation and unlabelled variants fold, and nothing was wrongly merged: monotherapy vs combination, MCL vs ALL and `<65` vs `≥65` all stay apart. Different wordings of one population stay apart: Tecartus CRS has 7 entries that all read 91%, and Conexxence ONJ has 11 entries for about 3 populations. The capecitabine-in-combination and Twinrix schedule labels are not merged either. |
| Prompt v7: sub-rows, "reports of X included A, B", split "A and B" (Task 4, D35) | **Works in the contexts, with three costs.** "Includes" and "reports of" lists give parented manifestations (Ziextenzo, Conexxence, Pavblu, Lyvdelzi), and "A and B" cells split (Twinrix, Ziextenzo). The costs:<br>(1) Longer outputs overflow `max_tokens` on dense footnote pages.<br>(2) The summary's role resolution lets one `reaction` context beat a majority of `manifestation` contexts (Brukinsa 13 to 2).<br>(3) Split fragments lose their head noun ("Flutter"), and a minority run keeps the unsplit cell. |

Benchmarks (`2026-12-11-gold-check-v3.md`, `2026-12-11-onsides-benchmark.md`):

| Benchmark | Measure | v6 | v7 |
| --- | --- | --- | --- |
| Gold | Union events | 0.85 / 0.81 | 0.83 / 0.78 |
| Gold | Majority percent recall | 0.61 | 0.69 |
| OnSIDES, clean concept | Union | 0.85 / 0.84 | 0.87 / 0.85 |
| OnSIDES, clean concept | Majority recall | 0.76 | 0.82 |

The gold precision drop comes from Eliquis's "(including …)" terms. v7 tags them as manifestations, and the gold does not annotate them.

Plan 2d's final review replayed the stored v6 extractions on the final code (check A):
- 94 headline frequencies changed, 57 of them to null.
- `frequencyByPopulation` entries fell from 11,480 to 8,974.
- Rows with more than one entry fell from 1,944 to 1,154.

## What to fix before the full run

1. **Recover `max_tokens` failures.** Retry a unit that stops at `max_tokens` as two half-page units, or with a higher cap. Recompute only the failed units, about 7 here. Without this, about 2% of products will fail in the full run, and they are the ones with the longest footnote lists.
2. **Resolve the summary role by majority over contexts.** `reaction` should win only when the term is also its own unindented row (Brukinsa, Jaypirca, Tecartus `infections`).
3. **Make a manifestation inherit its parent's assertion within a run, and case-fold names before counting agreement.** This keeps Afstyla's class block out.
4. **Act on the judge's `no`.** Drop judged-no rows from the summary, or flag them so they are excluded by default.

All four are in the layers or the retry path. The stored v7 extractions can be rescored, and only the failed units cost anything (under $1).

Left for the mapping step or the full run's own evaluation:
- Population wordings (a per-product population dictionary).
- Lay synonyms.
- Continued tables that lose their headers (Capecitabine p18, Cancidas paediatric).
- "≥ 1%" thresholds read as rates (Olanzapine).
- The other-product policy for vaccines (Gardasil's qHPV table vs Twinrix's monovalent list).

## Full-run projection and spend

At $0.078 per extracted product, the 1,000-odd EMA products with a 4.8 section would cost about $80 (Haiku about $37, judge capped).

Plan 2d spent $13.84 of its $15 budget:

| Item | Spend |
| --- | --- |
| Gold and OnSIDES checks, v6 and v7 | $5.32 |
| Sample DAG | $7.50 |
| Recall judge | $1.02 |
