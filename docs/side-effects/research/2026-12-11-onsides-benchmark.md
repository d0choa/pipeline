# OnSIDES-ANNOT EU benchmark: prompt v4 against v2 (plan 2b, Task 10)

2026-12-11. Code: `experiments/side_effects/onsides/` (`build_manifest.py`, `run_onsides.py`, `score_onsides.py`).
Outputs: `work/side-effects/onsides/2026-12-11-extract_{v4,v2}/report.json` (git-ignored). Spend $8.79 (v4 $4.26, v2
$4.53; 1,965 Haiku 5.5 requests each, effort medium, no judge).

## Result

**v4 beats v2 in every arm; on the cleaned annotations the union of three runs finds 0.83 of OnSIDES' events at 0.85
precision (MedDRA concept match), close to the 12-label gold (0.86 / 0.88).** The majority arm gains most (+0.10
recall): v4's quotes ground far more often (2,185 contexts dropped against v2's 9,046), so the runs agree more.

Pooled recall / precision over 134 labels (137 matched, 1 with no 4.8, 2 whose PDFs pdfminer cannot open), clean
annotations, concept match:

| Arm | v2 | v4 |
| --- | --- | --- |
| Union | 0.80 / 0.84 | **0.83 / 0.85** |
| Union, reactions only (no manifestation or grouping rows) | 0.75 / 0.85 | 0.78 / 0.86 |
| Majority (2 of 3 runs) | 0.67 / 0.89 | 0.77 / 0.89 |

Over all 136 scored labels (the two unreadable PDFs count as zero), v4: union 0.81 / 0.85, string match 0.79 / 0.83;
raw annotations 0.75 / 0.86 (concept), 0.72 / 0.82 (string). Median per-label recall (v4 union) 0.84.

Both prompts ran on today's code (grounding, term normalisation, units), so the difference is the prompt. The v2 run
also produced roles, because the role fields are in the shared response schema.

## The benchmark

OnSIDES-ANNOT EU: 200 EMA SmPC section 4.8 texts with annotated MedDRA terms (CC BY 4.0, OnSIDES v3.1.1, labels of
April 2026; our PDFs are of December 2026, so some drift is expected). 137 match a product we downloaded by name; the
other 63 are withdrawn or renamed products (61), one not downloaded, and Thalidomide BMS, which is in the 12-label gold.

The annotations are string matches reviewed by the OnSIDES authors, without word boundaries. The **clean** set drops
2,597 of 17,822 annotations: matches that start inside a word (852, e.g. "spect" in "suspected", 519 times), a word
read as part of a longer MedDRA name (147, "fatal" → "Fatal familial insomnia"), and generic terms and system organ
class headings (1,598, mostly "adverse reaction(s)"). 845 mentions stored as shifted slices ("oteinuria (") are read
as their MedDRA name or widened to the whole word.

Concept match: our term and the annotation's names are looked up in the OnSIDES MedDRA vocabulary (LLT or PT, singular
forms, a trailing abbreviation dropped); a match is a shared name or a shared id. There is no LLT→PT table in the
release, so two LLTs of one PT do not match: concept scores are a lower bound. MedDRA is used for evaluation only (D11).

## What the misses are

- Tagging pays: 411 annotated events are found only through rows v4 tags as manifestations and 71 only through grouping
  phrases (D30).
- Most frequent clean misses (v4 union): polyps 17, cyst NOS 16, death 14, hypersensitivity 11+11, pain, swelling,
  discomfort, immunogenicity 8 each. Many are words inside other terms or narrative ("deaths were reported").
- Most frequent "extras" are plurals or synonyms the string match misses and the concept match mostly recovers
  (hypersensitivity reactions 18, injection site reactions 15, infections 9).
- Low labels: Iasibon 0.22 and Retsevmo 0.24 recall (OnSIDES annotates far more terms than we extract; not yet read),
  Bemrist Breezhaler 0.38. Worth a look with the sample readers.
- Two PDFs (EMEA/H/C/004697 Zirabev, EMEA/H/C/006027 Abrysvo) fail in pdfminer ("No /Root object") in both runs; the
  full run needs a fallback to pypdfium2 for these.

## Prompt v6 on the plan 2c code (2026-12-12)

Same 136 labels (the two PDFs pdfminer cannot open are now read through pdfium's rewrite; their 16 units were
extracted under v4 for $0.10). v6 cost $4.02; `work/side-effects/onsides/2026-12-12-2c-extract_{v4,v6}/`.

| Clean set, recall / precision | v4 (plan 2b code) | v4 (plan 2c code) | v6 |
| --- | --- | --- | --- |
| union, string | 0.79 / 0.83 | 0.80 / 0.82 | **0.83 / 0.82** |
| union, concept | 0.81 / 0.85 | 0.82 / 0.85 | **0.85 / 0.84** |
| union reactions only, concept | 0.77 / 0.86 | 0.78 / 0.85 | 0.76 / 0.86 |
| majority, concept | 0.75 / 0.89 | 0.77 / 0.88 | 0.76 / 0.88 |

v6 adds 2.6 points of concept recall at the same precision: OnSIDES annotates the terms footnotes list as included
(Afinitor 86 → 101 found, Actraphane 31 → 42). Many footnote lists are still lost to grounding (no quote), so this is
not the ceiling (`2026-12-12-sample-rerun-2c.md`).

## Prompt v7 on the plan 2d code (2026-12-13)

Same 136 labels; v7 cost $4.62. `work/side-effects/onsides/2026-12-12-2d-extract_{v6,v7}/`.

| Clean set, recall / precision | v6 (plan 2c code) | v6 (plan 2d code) | v7 |
| --- | --- | --- | --- |
| union, string | 0.83 / 0.82 | 0.84 / 0.82 | **0.85 / 0.82** |
| union, concept | 0.85 / 0.84 | 0.85 / 0.84 | **0.87 / 0.85** |
| union reactions only, concept | 0.76 / 0.86 | 0.76 / 0.86 | 0.77 / 0.87 |
| majority, concept | 0.76 / 0.88 | 0.76 / 0.88 | **0.82 / 0.88** |

Page quotes for footnote manifestations (D33) add 0.7 points of concept recall to the stored v6 extractions at no
cost; v7 adds 1.2 more and 5.7 points of majority recall at the same precision.
