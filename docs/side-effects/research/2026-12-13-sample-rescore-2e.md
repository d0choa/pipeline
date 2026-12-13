# Sample rescore after plan 2e

2026-12-13. The `side_effects_sample` DAG ran on pts `27.3.0rc10.dev6.se-plan-1.173a740` (prompt v7, effort medium,
`logic_version` 6) over the same 100 EMA products, reusing the stored v7 extractions.

- Snapshot: `gs://side_effects_staging/ema/2026-12-10/side_effects_sample/efc671f659fa-pd05b8e9a` (now with `rejected`).
- The DAG ran for 39 minutes. Every task succeeded, and no VM was left behind.
- Recall was not rerun (only 2 unit-runs changed); evaluate.py used `…/recall-v7`.
- Appendices are in `2026-12-13-sample-rescore-2e/`: the evaluate.py report, the reading report, and the role-fix
  real-data check.
- Plan 2d is in `2026-12-12-sample-rerun-2d.md`; plan 2e is in `../plans/2026-12-13-plan-2e-before-the-full-run.md`.

## Result

**Three of the four fixes work. The fourth, the role vote, regressed and was changed after the run (D37); it is checked
on the stored contexts but not on a published snapshot.**

- **Half-page retry (D36):** both capped unit-runs were halved and replaced, and no product failed. Yescarta gains 172
  footnote manifestations with correct parents and real quotes; one term ("ventricular tachycardia") is lost at the cut.
  Tecentriq no longer fails, but its two footnote pages still yield almost no footnote terms (about 130–200 missing,
  per the reader).
- **Parent page vote (D38):** Afstyla's 15 class-paragraph symptoms left the summary; nothing the label attributes to
  Afstyla was removed. Anaphylaxis from the same sentence is still a reaction.
- **`rejected` table (D39):** 47 rows over 24 products. The two read (Ziextenzo "serious adverse reactions", Pavblu
  "Arterial thromboembolic events") are rightly not ADRs of the product.
- **Role vote (D37):** summing agreement fixed Brukinsa's sub-rows (9/9 right) but demoted Tecartus Table 1 ADRs
  (Hypotension, Hypoxia, Pyrexia, Tachycardias) to manifestations of CRS, because the CRS prose names them twice.
  Commit `10afc9c8` takes the largest single-context agreement instead. On the stored contexts, Hypotension and
  Tachycardias return to reaction and Brukinsa's sub-rows stay manifestation; Hypoxia and Pyrexia stay demoted
  (their table reaction is split over two `tableLocation` wordings, 0.33 and 0.67, below the prose's 1.0).

| Measure | Plan 2d | Plan 2e |
| --- | --- | --- |
| Products extracted / no 4.8 / failed | 96 / 2 / 2 | **98** / 2 / **0** |
| Unit-runs halved | n/a | 2 (2 replaced) |
| Contexts / summary rows | 24,400 / 8,034 | 24,575 / 8,144 |
| … summary reaction / manifestation / grouping | 6,541 / 1,382 / 111 | 6,437 / 1,587 / 120 |
| Rejected rows (judge `no`) | in summary | 47 (24 products) |
| Dropped rows | 2,588 | 2,588 |
| Judge weighted precision (sample / prose-only / disagreement) | 0.983 (0.993 / 0.922 / 0.917) | 0.986 (0.996 / 0.916 / 0.946) |
| Judge verdicts yes / no / unclear | 1,012 judged | 1,478 / 47 / 20 (1,545) |
| Recall, micro / macro (recall-v7) | 0.977 / 0.969 | 0.978 / 0.969 |
| Gold 12 labels, union events recall / precision | 0.832 / 0.784 | 0.832 / 0.784 |
| OnSIDES clean, concept recall / precision (union; majority) | 0.866 / 0.845; 0.818 / 0.876 | unchanged |

The summary role counts above are the published snapshot (summed rule). With the max rule the summary has 8,191 rows,
and against plan 2d 70 move reaction → manifestation and 19 reaction → grouping.

## Cost

$4.79 against a $4 budget: Haiku halves $0.01, Sonnet judge $4.78 (600 requests). The judge cost ran over because the
Task 2–4 changes altered the judged rows' texts, so 600 requests missed the judge cache; Yescarta's 172 new footnote rows
(agreement 0.33) alone took 172 judge calls. Gold and OnSIDES were rescored from the store at no cost.

## Full run: go, with known gaps

The pipeline is ready for the full EMA run (about 1,000 products), with these known gaps:

1. **Footnote "includes" lists** are still partial on some oncology labels (Tecentriq). Where halving rescues them
   (Yescarta) only 1 of 3 runs yields them, so their agreement is 0.33 and each costs a judge call.
2. **CRS-sign table ADRs** in CAR-T labels can stay tagged manifestation when the table wording varies across runs
   (Tecartus Hypoxia, Pyrexia). The rows are kept; only the role is wrong.
3. **Duplicates** from split "A/B" cells, prose against table wording, and parent-name case (a few per product).
4. **Class or comparison statements** kept as reactions (Afstyla Anaphylaxis, Tecentriq IMpower150 arm differences).

Expected cost, scaled from the sample: about $35 Haiku and $45–55 Sonnet judge, so **$80–90** for about 1,000
products, plus about $10 for recall. `max_compute` must be sized for the full manifest (the sample's 100 is far too low).
