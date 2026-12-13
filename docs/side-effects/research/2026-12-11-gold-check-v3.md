# Gold check: prompt v3 and extraction effort (plan 2b, Task 8)

2026-12-11. `run_parity.py` on the 12 gold labels with plan 2b's code (prompt v3, term normalisation, new grounding),
3 Haiku 5.5 runs, no judge. Outputs: `work/side-effects/parity/2026-12-11-v3-{medium,low}/` (git-ignored). Spend
$1.08 ($0.58 medium, $0.51 low).

Pooled recall / precision, first SmPC, scored with the bake-off's `split_score.py`:

| Arm | Events | Category | Percent |
| --- | --- | --- | --- |
| Plan 1 union (r13, prompt v2) | 0.87 / 0.86 | 0.91 / 0.85 | 0.87 / 0.89 |
| **v3 medium, union** | **0.84 / 0.88** | **0.91 / 0.87** | **0.87 / 0.88** |
| v3 low, union | 0.84 / 0.90 | 0.91 / 0.89 | 0.83 / 0.89 |
| v3 medium, majority | 0.82 / 0.91 | 0.78 / 0.95 | 0.61 / 0.96 |
| v3 low, majority | 0.83 / 0.92 | 0.72 / 0.93 | 0.41 / 0.92 |

Precision rises 2 points on events and categories; events recall falls 3 points (0.87 → 0.84), past the plan's
2-point stop. Per label, the loss sits in three labels (WC500122958 −10 matched events, WC500108581 −7, WC500037050
−5); the others move by 0–3.

**Why recall fell.** The gold extracts what v3 now tells the model to leave out:

- Signs listed as the manifestations of another reaction: docetaxel's hypersensitivity "flushing, rash/erythema,
  chest tightness, bronchospasm"; bevacizumab's PRES "headache, seizures, visual disturbance, altered mental status".
- Grouping phrases: "Infections", "Haematologic adverse reactions".
- Qualified variants the gold keeps as separate events: "alopecia non-reversible", "persisting alopecia", "fatal
  sepsis", "severe skin reactions".

So the v3 rules on manifestations and grouping phrases trade gold recall for the precision the sample's readers asked
for: the readers counted these as wrong rows, the gold annotators as events.

**Effort.** Low effort saves only 12% of output tokens (1.78 M vs 2.05 M) and loses 4 points of percent recall; keep
medium.

Decision needed (David): keep the manifestation and grouping rules (precision, the readers' view) or drop them (gold
recall, the annotators' view), or extract manifestations tagged so the summary can keep or drop them.

## Prompt v4: manifestations and grouping phrases extracted and tagged (D30)

Same run on prompt v4 (effort medium, no judge, $0.61; `work/side-effects/parity/2026-12-11-v4/`):

| Arm | Events | Category | Percent |
| --- | --- | --- | --- |
| Plan 1 union (v2) | 0.87 / 0.86 | 0.91 / 0.85 | 0.87 / 0.89 |
| v3 union | 0.84 / 0.88 | 0.91 / 0.87 | 0.87 / 0.88 |
| **v4 union** | **0.86 / 0.88** | **0.91 / 0.87** | **0.88 / 0.89** |
| v4 union, reactions only | 0.83 / 0.89 | 0.90 / 0.88 | 0.87 / 0.89 |
| v4 majority | 0.84 / 0.90 | 0.84 / 0.92 | 0.71 / 0.92 |

v4 keeps v3's precision and recovers most of the recall: within 1 point of plan 1 on every number, and 2 points
better on events and category precision. Leaving out the rows tagged manifestation or grouping gives v3's trade-off
(recall 0.83, precision 0.89), so downstream users can pick either from one extraction. The v2 and v3 records cannot be
replayed with today's code: the schema change gives them new revisions.

## Prompts v5 and v6 on the plan 2c code (2026-12-12)

Plan 2c (`plans/2026-12-12-plan-2c-pre-full-run-fixes.md`) changed the layers (order-free event key, frequency by
agreement, grounding, page vote on assertions), so v4 is rescored with the same code. Effort medium, no judge;
`work/side-effects/parity/2026-12-12-2c-final-extract_{v4,v5,v6}/`. v5 and v6 cost $0.64 each.

| Arm | v4 | v5 | v6 |
| --- | --- | --- | --- |
| union, events | 0.85 / 0.89 | 0.84 / 0.82 | 0.85 / 0.81 |
| union, category | 0.91 / 0.87 | 0.91 / 0.88 | 0.91 / 0.88 |
| union, percent | 0.88 / 0.89 | 0.81 / 0.90 | 0.87 / 0.91 |
| union reactions only, events | 0.82 / 0.89 | 0.80 / 0.89 | 0.80 / 0.89 |
| majority, percent | 0.71 / 0.93 | 0.58 / 0.93 | 0.61 / 0.93 |

v5 tripped the plan's stop rule. Its new rows are footnote-included terms ("Extrapyramidal symptoms includes akinesia,
athetosis, …", +42 in one olanzapine label; Palbociclib's stomatitis terms, +26), which the gold does not annotate:
union precision falls, reactions-only precision does not. Its threshold rule ("seen in ≥ 1 %" is not a rate) removed
percentages the gold counts (Olanzapine 30 → 5, Palbociclib 134 → 116), and its class-effect rule dropped Agamree's
adrenal suppression. v6 (D32) keeps the footnote rule, stores thresholds again as `≥` percentages and needs another
product or the class named for a class effect: percent recall is back to 0.87, reactions-only precision holds at 0.89.
Union precision stays lower by the footnote terms the gold leaves out; OnSIDES, which annotates them, gains recall
(`2026-12-11-onsides-benchmark.md`). Still lost on Agamree: "asymptomatic adrenal suppression".

## Prompt v7 on the plan 2d code (2026-12-13)

Plan 2d (`plans/2026-12-12-plan-2d-last-fixes-before-full-run.md`): page quotes for footnote manifestations, a
cleaner population list, prompt v7 (D35). v6 rescored on the same code from the store; v7 cost $0.67.
`work/side-effects/parity/2026-12-13-2d-final-extract_{v6,v7}/`.

| Arm | v6 | v7 |
| --- | --- | --- |
| union, events | 0.85 / 0.81 | 0.83 / 0.78 |
| union, category | 0.91 / 0.88 | 0.88 / 0.84 |
| union, percent | 0.87 / 0.91 | 0.87 / 0.88 |
| union reactions only, events | 0.80 / 0.89 | 0.79 / 0.88 |
| majority, percent | 0.61 / 0.93 | **0.69 / 0.93** |

v7 is within the stop rule (2 points on union events recall, reactions-only precision and percent recall). The
precision fall is one label: WC500107728 (Eliquis, apixaban) goes from 26 to 54 false positives because v7 splits its
"Haemorrhage (including haematoma, and vaginal and urethral haemorrhage)" rows into the grouped term and tagged
manifestations, while the gold keeps the whole parenthesised string. Runs agree more: majority percent recall rises 8
points. The layer changes alone leave the gold unchanged (v6 scores identical on the plan 2c and 2d code).
