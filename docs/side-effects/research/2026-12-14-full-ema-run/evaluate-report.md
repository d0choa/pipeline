# Sample evaluation: gs://side_effects_staging/ema/2026-12-10/side_effects/efc671f659fa-p2087b9a0

## products

| measure | overall | full |
|---|---|---|
| total | 1543 | 1543 |
| no_section | 6 | 6 |
| failed | 7 | 7 |
| extracted | 1530 | 1530 |
| missing_from_snapshot | 0 | 0 |

## units_per_product

| measure | overall | full |
|---|---|---|
| min | 1 | 1 |
| median | 4.000 | 4.000 |
| max | 35 | 35 |

## rows

| measure | overall | full |
|---|---|---|
| summary | 112451 | 112451 |
| contexts | 300356 | 300356 |
| dropped | 27215 | 27215 |

## dropped

| measure | overall | full |
|---|---|---|
| share | 0.083 | 0.083 |
| by_reason.event_not_in_quote | 26052 | 26052 |
| by_reason.no_quote | 102 | 102 |
| by_reason.quote_not_on_page | 1061 | 1061 |
| by_reason_share.event_not_in_quote | 0.080 | 0.080 |
| by_reason_share.no_quote | 0.000 | 0.000 |
| by_reason_share.quote_not_on_page | 0.003 | 0.003 |

## fill_rates

| measure | overall | full |
|---|---|---|
| contexts.frequencyPercent | 0.259 | 0.259 |
| contexts.frequencyWord | 0.587 | 0.587 |
| contexts.patientPopulation | 0.243 | 0.243 |
| contexts.severity | 0.210 | 0.210 |
| summary.frequencyCategory | 0.812 | 0.812 |

## assertions

| measure | overall | full |
|---|---|---|
| placebo_only | 995 | 995 |
| other_product | 3231 | 3231 |
| class_effect | 1398 | 1398 |
| negated | 1148 | 1148 |
| animal | 6 | 6 |
| hypothetical | 984 | 984 |
| observed | 292594 | 292594 |

## judge

| measure | overall | full |
|---|---|---|
| precision | 0.982 | 0.982 |
| unclear_share | 0.006 | 0.006 |
| sample_weight | 0.833 | 0.833 |
| sample_n_judged | 349 | 349 |
| sample_precision | 0.994 | 0.994 |
| sample_unclear | 0.003 | 0.003 |
| prose_only_weight | 0.070 | 0.070 |
| prose_only_n_judged | 463 | 463 |
| prose_only_precision | 0.907 | 0.907 |
| prose_only_unclear | 0.030 | 0.030 |
| disagreement_weight | 0.097 | 0.097 |
| disagreement_n_judged | 2245 | 2245 |
| disagreement_precision | 0.932 | 0.932 |
| disagreement_unclear | 0.019 | 0.019 |
| verdicts.yes | 2859 | 2859 |
| verdicts.unclear | 57 | 57 |
| verdicts.no | 141 | 141 |
| errors | 0 | 0 |
| precision_too_few | False | False |
| run.dropped_by_cap | 16484 | n/a |
| run.judged | 3057 | n/a |
| run.max_judge | 2000 | n/a |
| run.selected | 19541 | n/a |

## efo

| measure | overall | full |
|---|---|---|
| adverseEvent.rows | 112451 | 112451 |
| adverseEvent.null_rows | 0 | 0 |
| adverseEvent.distinct_terms | 11254 | 11254 |
| adverseEvent.distinct_rate | 0.156 | 0.156 |
| adverseEvent.row_rate | 0.541 | 0.541 |
| termCanonical.rows | 300356 | 300356 |
| termCanonical.null_rows | 275440 | 275440 |
| termCanonical.distinct_terms | 1757 | 1757 |
| termCanonical.distinct_rate | 0.319 | 0.319 |
| termCanonical.row_rate | 0.578 | 0.578 |

## recall

| measure | overall | full |
|---|---|---|
| status | run | run |
| units_checked | 300 | 300 |
| units_vacuous | 23 | 23 |
| found | 6725 | 6725 |
| missed | 268 | 268 |
| recall | 0.962 | 0.962 |
| recall_macro | 0.958 | 0.958 |

## cost

```json
null
```
