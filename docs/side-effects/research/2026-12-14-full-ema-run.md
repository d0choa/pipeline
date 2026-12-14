# Full EMA run

2026-12-13/14. The `side_effects_staging` DAG (pts tasks only) ran on pts `27.3.0rc10.dev8.se-plan-1.b2c5897` (prompt
v7, effort medium, Haiku 5.5 K=3, Sonnet 5.5 judge capped at 2,000 requests) over all 1,543 authorised EMA products of
the 2026-12-10 input.

- Snapshot: `gs://side_effects_staging/ema/2026-12-10/side_effects/efc671f659fa-p2087b9a0`.
- The run took 7 h 46 min (19:49–03:35 UTC): about 4.5 h reading PDFs on the VM, then the batches. Every task
  succeeded and the VM was deleted.
- Claude spend: **$55.19** (Haiku $42.46 for 18,462 requests, Sonnet judge $12.73 for 1,998), plus $1.49 for the recall
  check. The six batches saved from the failed attempt were collected, not paid again.
- Appendix: `2026-12-14-full-ema-run/` holds the evaluate.py report (one stratum, `full`).

## Two failed attempts first

- **Download stage ran by mistake.** `dag.test(mark_success_pattern=...)` did not skip the pis tasks, which re-downloaded
  and overwrote 16 inputs (two JSON files, 14 PDFs). They were restored from the bucket's soft-deleted generations; the
  pts tasks are now run alone with `dag.partial_subset(...)`.
- **401 after six batches.** The 7th `batches.create` was rejected as unauthenticated: the GCE metadata server handed out
  a cached token with minutes left, and a 200 MB upload outlived it. Fix `6406872b`: a token provider that refreshes
  when under 15 minutes remain, one retry after a refresh on an authentication error, and 50 MB batches. The rerun had
  no authentication error.

## Result

**The full run reproduces the sample's quality.** Judge precision 0.982 (sample 0.986), recall 0.962 (sample 0.978).
Half of the missed events are one product, Tecentriq, the known footnote gap.

| Measure | Sample (plan 2e) | Full run |
| --- | --- | --- |
| Products | 100 | 1,543 |
| Extracted / no 4.8 / failed | 98 / 2 / 0 | 1,530 / 6 / 7 |
| Units (page-level requests per run) | 533 | 7,351 |
| Unit-runs halved at max_tokens (replaced) | 2 (2) | 42 (41) |
| Contexts / summary rows | 24,575 / 8,144 | 300,356 / 112,451 |
| … reaction / manifestation / grouping | 6,437 / 1,587 / 120 | 92,086 / 18,528 / 1,837 |
| Rejected rows (judge `no`) | 47 | 141 |
| Dropped rows (share) | 2,588 | 27,215 (0.083) |
| Judge weighted precision (sample / prose-only / disagreement) | 0.986 (0.996 / 0.916 / 0.946) | 0.982 (0.994 / 0.907 / 0.932) |
| Recall (micro / macro) | 0.978 / 0.969 | 0.962 / 0.958 |
| summary `frequencyCategory` filled | n/a | 0.812 (88,807 stated, 2,539 derived) |
| Distinct summary terms / exact EFO match (rows) | n/a | 11,254 / 0.541 |

- **Products not extracted.** No section 4.8 found: Norvir, Kaletra, Lumigan, Humira, Ganfort, Waylivra. Failed: five
  downloads (Puregon, Volibris, Zoledronic acid Teva, NovoEight, Qinlock), one skipped URL (Clopidogrel ratiopharm),
  and Tecvayli, whose half pages still stopped at max_tokens.
- **Judge cap.** 19,541 rows were selected for judging; the 2,000-request cap judged 3,057 rows (the rest of the cap
  plus stored answers from the sample) and left 16,484 unjudged. Precision is the stratum-weighted estimate.
- **Confidence.** The summary's `confidence` column is empty, as in the sample; nothing fills it yet. `agreement` (mean
  0.95 over the three runs) is the available signal.

## Recall check

The recall judge was changed (`a814237c`, `--n-products`) to read a seeded sample of 60 products and then sample 300
units among them, instead of re-reading all 1,537 PDFs (4.5 h) to sample units. The estimate is clustered by product,
so it is coarser than the sample's.

- 300 units checked, 23 vacuous, 6,725 events found, 268 missed: recall 0.962 (macro 0.958).
- Tecentriq accounts for 129 of the 268 misses (pages 22–23 and 88–89, its footnote pages); without it recall is about
  0.98. The next largest are Nordimet (14 on one page) and Rozlytrek (22 over two pages).
- The other misses are scattered: list items inside prose ("neutropenia, pneumonia"), a footnoted table term
  ("chorioretinal atrophy*"), and terms the extraction folded into a parent ("infusion-related reactions").

## Next

- Tecentriq footnotes, and Tecvayli's capped pages.
- Retry the five failed downloads and the skipped URL; look at the six labels without a 4.8 heading.
- Fill `confidence`.
- The PDF reading speed-up (locate 4.8 with pdfium, read only those pages, read in parallel, cache units by PDF hash).
- From the sample reader: per-run role vote, duplicates, class statements kept as reactions.
