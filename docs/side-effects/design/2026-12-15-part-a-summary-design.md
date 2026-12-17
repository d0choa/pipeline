# Part A: say whose side effect it is, on the stored extractions

2026-12-15 · design, approved approach B (David)

## Intent

The full EMA run (13–14 December, 112,451 summary rows for 1,530 products) extracts side effects well. What it loses
is whose side effect each one is and under what conditions. The summary's headline frequency is a vote across every
regimen, so Keytruda's chemotherapy column sets the band of its neutropenia. Rows the label ties to another product or
a component are dropped (Kyinsu's five semaglutide-alone rows). Source, dose and severity stop at the contexts.

Part A rebuilds the summary from the stored contexts so that every row and every rate says whose it is. It needs no
new extraction. The backlog items it takes are under "From reading labels" in `backlog.md`: regimens, provenance as a
field, source and dose, severity, normalisation, compound terms and term variants. It also takes the combination flag
(plan 3), `confidence` and the OnSIDES scoring fixes (plan 2).

The readers are the Open Targets platform, which shows a drug's side effects and needs a headline it can trust, and
our evaluations, which must score the same rows the platform shows.

## Goals

1. **The headline is the drug's own rate across all grades.** `frequencyCategory` comes only from contexts that are
   the product's own (`attribution` = `product`), for the drug alone or the label's main regimen, all grades.
2. **Every other rate is kept and scoped.** Each rate entry says its regimen, population, source, dose and severity.
3. **Rows the label does not give as the product's own stay, tagged** (decision D40 below), hidden by the default
   filter.
4. **Names merge before rows are counted**: punctuation, term variants, population and regimen wording, compound
   terms.
5. **A first `confidence`** on every summary row.
6. **Rescored and read**: the stored full run, rebuilt, is scored on the gold, OnSIDES (fixed scorer) and the judge,
   and about 10 labels are read against their PDFs.

## Non-goals

- No new extraction of pages. Losses that happened at extraction wait for the next extraction plan: Kaftrio's asterisks
  (which rows are ivacaftor alone), footnotes on another page (Tecentriq, Ultibro), table cells cut at a page break,
  severity columns a run did not extract.
- No input or reading fixes (the 31 dropped products, download retries, pdfium): next extraction plan.
- No EFO mapping changes: plan 3. Part A only adds what mapping will need (product-level ingredient list, combination
  flag).
- No new gold labels (D13): separate work with Ines.

## Anti-goals

These would make Part A a failure even if it ran:

- **Attribution we inferred.** A side effect is tied to a component, partner or class only when the label says so.
  Never split a combination product's rows by ingredient from other labels.
- **A headline from someone else's rate**: another regimen, a severity-restricted rate, another product, a class
  statement, a comparator or a subset.
- **Losing what the label states.** Every row of today's summary (bar merges of the same term) remains a row, under
  some attribution; every rate stays as an entry.
- **MedDRA in the output** (D11).

## Constraints

- Runs in the side-effects staging DAG, in the `side_effects_ema` transformer of pts. Claude calls live there; the
  unified pipeline only reads the staged snapshot.
- Reuses the record store: the stored extractions are read back at no cost. New model calls go through the same batch
  runner and are cached in the store, so a rerun pays nothing.
- Budget: under $20 of Claude for the whole of Part A (the main-regimen read, the regimen-typing pass and the judge on
  changed rows); ask first beyond that.
- Batch calls only. No compute on the devbox beyond what the stored-snapshot rebuild needs today.
- Snapshot tables stay write-once and versioned; a new staging tag holds the rebuilt snapshot.
- polars, as today; no new runtime dependency (the confidence fit happens offline, see below).

## Approaches

| | How | Trade-off |
|---|---|---|
| A | Extend `summary_frame` and `_population_entries` in place | Fewest new parts; `summary_frame` (about 140 dense lines) roughly doubles, and each rule is testable only through the whole summary |
| **B (chosen)** | A labelling step adds typed columns to each context; the summary only votes and gathers over them | Each rule is a small tested function; the labelled contexts serve the evaluations and plan 3; costs a contexts schema change |
| C | Do it in the unified pipeline's mapping step | Dropped: Claude calls belong in the staging DAG |

David chose B (2026-12-15): almost every rule acts on single contexts before any vote, and the readings showed rules
interacting (Keytruda's unstated-context vote, Thalidomide's syncope fallback), so each needs testing on its own.

## Design

### Pipeline

```
stored extractions ─► grounded ─► contexts ─► label contexts ─► summary ─► judge ─► summary / rejected
                                                  ▲
                                   main-regimen read (1 call per product, cached)
                                   regimen-typing pass (distinct strings, cached)
```

The snapshot keeps its five tables (`products`, `dropped`, `contexts`, `rejected`, `summary`). `contexts` gains the
labelled columns; `products` gains the product-level ones. No new table.

### Labelled contexts

New columns on each context, each set by one function:

| Column | Values | Rule |
|---|---|---|
| `attribution` | `product`, `combination`, `component`, `other_product`, `class` | From `assertion` (`other_product`, `class_effect`), the regimen type (`combination` when the context's regimen is not the drug alone or the main regimen) and a component statement in the context (`component`, Kyinsu "observed with monotherapy with subcutaneous semaglutide"). `negated`, `hypothetical`, `placebo_only` and `animal` contexts are not side effects and stay out of the summary, as today. |
| `regimenType` | `alone`, `combination`, `sequence`, `pooled`, `comparator`, `unstated` | Rules on `treatmentDescription` first, then the typing pass for strings the rules leave |
| `regimenPartners` | sorted list of canonical partner names | Same pass; Ibrance's three wordings of "letrozole or fulvestrant" become one |
| `isMainRegimen` | bool | Labels with drug-alone data: the `alone` contexts. Labels without: contexts whose partners match `studiedWith`. When the read returns no main regimen, false everywhere, and the summary falls back to `pooled` and `unstated` contexts for the headline, other regimens scoped |
| `severityScope` | `all`, `grade 3-4`, `grade 3`, `grade 4`, `grade ≥3`, `serious`, `severe`, `fatal`, `other` | Folds the 1,748 severity strings (`G3/4`, `Grade 3-4`, `any grade`); null and "all/any grade" are `all` |
| `populationKey`, `treatmentKey` | strings | `label_key`, as today, but computed here once |

The existing subset rule ("among patients with CRS", other events) and the comparator rule move here as columns
(`isSubset`, `isComparator`) so the summary reads them rather than recomputing.

A manifestation takes its parent's attribution on the same page (extends D38). A row of the product's own table
footnoted as seen with a component is `component` only when the context carries that statement; otherwise `product`.

### Product columns

| Column | Source |
|---|---|
| `activeSubstances` | `inn` split on `;` and ` / ` |
| `combinationProduct` | more than one active substance (158 products) |
| `studiedWith` | the main-regimen read, when the label has no drug-alone data (Ibrance "with letrozole or fulvestrant", Thalidomide "with melphalan and prednisone"); null otherwise |
| `regimenColumns` | the regimens the label reports rates for, structured, for display |

**Main-regimen read.** One small model call per product that has any context with a treatment (1,005 products). Input:
the text of the product's first section-4.8 unit and of its units with a table (`Unit.page_text`), which the DAG
run builds anyway. Output: whether the label has
drug-alone data, and the main regimen with canonical partners. The reason it is read and not counted: Thalidomide's
dexamethasone contexts (30) outnumber its MPT ones (25), and MPT is named only in a caption.

**Regimen-typing pass.** Rules type most of the 4,332 distinct treatment strings; the rest go, deduplicated per product,
to one small call each, with the product's active substances, so "with endocrine therapy" in Ibrance is typed against
the right partners.

### Summary

One row per product and event, as today, from the labelled contexts:

- **Row attribution.** The vote unit stays the page, as in `_observed_pages`: on each page the event's attribution
  is the one of its best-agreed contexts (`product` wins ties). The row is `product` when any page is `product`;
  otherwise the attribution of the most pages (ties in the order `component`, `combination`, `other_product`,
  `class`). The pages that today drop because `class_effect` or `other_product` wins now keep their rows under that
  attribution.
- **`component` from stored contexts.** Kyinsu's five rows are stored as `other_product` contexts whose quote names
  semaglutide, one of Kyinsu's active substances. Rule: an `other_product` context whose quote or treatment names one
  of the product's own active substances, alone, is `component`. Kaftrio's lost asterisks are not recoverable here.
- **Headline (`frequencyCategory`)**, among the row's `product` contexts with `severityScope` `all` and not subset or
  comparator:
  1. labels with drug-alone data: the `alone` contexts; `unstated` ones vote only when the event has no
     `combination` context;
  2. labels without: the `isMainRegimen`, `pooled` and `unstated` contexts;
  3. else, when the only contexts are another regimen's: the band of that regimen (largest agreement, ties to the
     higher band), with `frequencyCategoryRegimen` naming it. An event the main regimen names without a band takes the
     other regimen's band this way (Thalidomide syncope).
  4. Never from a severity-restricted rate (D41 below), another product, a class statement or a comparator.

  The existing rules for stated vs derived bands, `not known` for post-marketing, and the derived band from a
  percentage stay as they are.
- **`frequencyCategoryRegimen`**: null when the headline is the drug alone or the main regimen; else the regimen's
  display name.
- **Rate entries.** `frequencyByPopulation` keeps its name (so readers of the current snapshot keep working) and each
  entry gains `regimenType`, `regimenPartners`, `source`, `dose`, `doseUnit`, `severityScope` and `attribution`.
  Severity-restricted, subset and other-attribution rates become entries (today they are set aside). Entries group by
  population key, structured regimen, severity and attribution, so Keytruda's alone entry is listed as such.
- **Dose.** An entry with a dose above the label's maximum (Onbrez tremor at 600 microgram) keeps its band in the
  entry; the headline does not take it when the only rate is at that dose. *Builder:* the label's maximum dose is not
  extracted; use "the row's only banded contexts carry a dose" as the test, and check it on Onbrez.
- **`confidence`**: see below.

### Normalisation before merging

- `eventKey` folds punctuation (Keytruda "Sjogren's syndrome", straight and curly apostrophes) and known spelling
  variants (`dyspnea`/`dyspnoea`), with a small curated variant table for laboratory forms ("ALT increased" /
  "Increased ALT"). *Builder's call* how far the table goes; stop where a merge could join two concepts.
- **Compound table terms.** When a term joins parts with "and", "or", "/" or "including" and its parts are also rows of
  the same table on the same page, the parts are reactions with the table's band and the whole stays a row with
  `eventRole` `grouping` (the existing role value). Only existing rows are re-tagged; no row is created (Onbrez
  "Hyperglycaemia and diabetes mellitus", Thalidomide "Hearing impaired or deafness").
- Population and regimen wording fold through `populationKey` and the structured regimen. When a label names a study,
  it stays in the population label.

### Default filter

Consumers take `attribution = 'product'` by default. That is the whole filter: a scoped headline (step 3) only arises
on rows with no `product` context of the drug alone or the main regimen, which are `combination` rows. The filter is
documented with the snapshot; the staging tables hold everything.

By design the default view hides side effects the label reports only with a combination outside the main regimen
(Keytruda febrile neutropenia, Thalidomide's 15 dexamethasone events). Gold and OnSIDES annotate those, so default-view
recall falls by that much; see Acceptance.

### Confidence, first version

A logistic model per summary row, fitted offline in `experiments/side_effects/confidence/` (the fit adds no runtime
dependency). Its coefficients go in `pts/config.yaml`, and the summary step applies them. Features: `agreement`
(event-level), table vs prose, role, `quoteFromPage`, the number of pages, and attribution. Labels: OnSIDES matches on
its 136 labels (current text), and the 8 gold medicines still in the run, fitted and checked with cross-validation
grouped by label (5 folds), so no label is scored by a model fitted on it. The judge's verdicts are a second check. No
release threshold yet. Refit when
the current-label gold lands; the release threshold is set then so D10 holds.

### Evaluation fixes (in `experiments/`)

- OnSIDES "two of three runs" filters on `eventAgreement` (`run_onsides.py`, line 256).
- Labels whose SmPC set changed since OnSIDES annotated them (Iasibon) are scored apart; annotations that do not occur
  as a phrase in the label are dropped (Zirabev, Abevmy).
- Every scorer applies the default filter, and reports the full table too.

## Acceptance

Baseline: today's full-run snapshot rescored with the fixed scorers. Gates on the full table (every attribution) must
not be worse than that baseline: nothing the label states may be lost. The default view is scored and reported beside
it, with the recall it gives up by design (combination-only events) counted and named.

On the rebuilt full-run snapshot:

| Check | Expect |
|---|---|
| Keytruda headlines against the monotherapy column | 106 of 106 |
| Ibrance lab rows (WBC, neutrophils, platelets decreased) | very common |
| Thalidomide BMS and Lipomed | MPT bands unchanged; 15 dexamethasone events scoped "with dexamethasone"; `studiedWith` "with melphalan and prednisone" |
| Kyinsu's five semaglutide-alone rows | present, `component` |
| Keytruda lymphocytes decreased | no headline; Grade 3–4 entries 9.9% alone, 31.7% with chemotherapy |
| Sjogren's syndrome in Keytruda | one row |
| Today's summary rows | each still a row (merges of one term aside), under some attribution |
| Gold, full table | not worse than the baseline (0.79 / 0.85 before the scorer fixes, 8 medicines) |
| OnSIDES, full table, fixed scorer | not worse than the baseline (0.85 / 0.86, two of three) |
| Judge precision | not worse than 0.982; the judge sees changed rows only (cache) |
| Default view | precision not worse than the full table; the recall it drops is all `combination`, `component`, `other_product` or `class` rows |
| `confidence` | filled on every row; higher bins more precise on the OnSIDES and gold rows |

Then read about 10 labels against their PDFs: Keytruda, Ibrance, Thalidomide BMS, Kyinsu, Kaftrio, Onbrez, Ultibro,
Afstyla, Kalydeco and Rybelsus.

## Decisions to record

- **D40** Rows the label does not give as the product's own stay as summary rows with `attribution`, hidden by the
  default filter (David, 2026-12-15).
- **D41** The headline is never set from a severity-restricted rate; those rates are entries with `severityScope`
  (David, 2026-12-15).
- **D42** Part A labels contexts in a step of their own before the summary (approach B) (David, 2026-12-15).
- **D43** The regimen rules (backlog "Regimens"), as written there (David, 2026-12-15).

## Left to the builder

- Function and module layout of the labelling step (a new module beside `layers.py` is the obvious place).
- The regimen-typing rules and the prompt of the two small calls; the model (Haiku 5.5 unless it cannot do it).
- How far the term-variant table goes.
## Rebuild route (my call, revised in the plan)

The rebuild is a normal staging DAG run over the full manifest with `logic_version` bumped, so it writes a new tag. It
pays nothing for extraction (every unit record is in the store) but re-reads the PDFs, about 4.5 hours on the DAG's VM.
A rebuild-from-snapshot mode was considered and dropped: the judge and the main-regimen read need the page units, so
it would read the PDFs anyway. During development the rules run on the stored full-run `contexts` locally, through an
experiments script, with the main-regimen reads fetched from the record store once they exist. The snapshot's tables
gain columns and struct fields under the new tag; nothing downstream reads them yet (only the staging DAG configs name
the dataset), so no reader changes.

## Budget (my call)

"No new extraction" means no page is extracted again. The new calls are the main-regimen read (about 1,005 small
calls, about $2), the regimen-typing pass (under $2) and the judge on changed rows (capped by `max_judge`; under $10).
Under $20 in all; ask before more.
- Updating the evaluation scripts, the research note and the findings artifact.
