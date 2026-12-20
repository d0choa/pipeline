# Reading the Part C sample against the PDFs (10 labels, two readers) — read only, no commits, no subagents

You check the rebuilt side-effects summary of five EMA labels against their PDFs, section 4.8, the way plan 2d's
reading batches did (`docs/side-effects/research/2026-12-12-sample-rerun-2d/reading-batch-{a,b}.md` in the
repository at `/home/dev/pipeline-side-effects/.worktrees/se-plan-1`: read one of them first for the tone and the
count conventions). The questions are Part A's (is each row's **attribution**, **headline**, **regimen**, **severity scope** and
**entries** what the label itself says?), on the Part C extraction (prompt v8: table numbers, captions, column
headers, footnotes and scope statements carried to each context). After the rows, check your labels' **scope
packets** (`../scope/<Label>.md`; see "Scope packets" below).

Snapshot: `gs://side_effects_staging/ema/2026-12-18/side_effects_sample/3c6af1d4089c-pee3513f2` (logic v11), local
copy `/tmp/claude-1017/s/012408006422/scratchpad/partC-sample-snap/` (parquet; `contexts` has the new columns
`tableNumber`, `tableCaption`, `columnHeader`, `rowMarks`, `rowFootnotes`, `scopedTreatment`, `treatmentFrom`,
`sourceFrom`). The packets hold what you need. Part A's and Part B's readings of the same labels are in the
repository: `docs/side-effects/research/2026-12-16-part-a-rebuild/reading-batch-{a,b}.md` and
`docs/side-effects/research/2026-12-17-part-b-rebuild/reading-batch-{a,b}.md`. Say where C differs from them.

## Your labels

| Reader | Labels (packet in this folder) |
|---|---|
| A | `Keytruda.md`, `Thalidomide-BMS.md`, `Kyinsu.md`, `Onbrez.md`, `Afstyla.md` |
| B | `Ibrance.md`, `Kaftrio.md`, `Ultibro.md`, `Kalydeco.md`, `Rybelsus.md` |

Each packet holds the label's summary rows (rejected ones marked), its `frequencyByPopulation` entries where there is
more than one or a scoped one, the main-regimen read (`hasDrugAloneData`, `studiedWith`, `regimenColumns`), and the
4.8 page texts (pdfplumber order, whitespace collapsed: tables lose their columns). The PDFs (2026-12-18 intake) are in `../pdf/`. Read the
tables from the PDF, not from the text: render the 4.8 pages to PNG with pypdfium2 from the pts venv
(`cd /home/dev/pipeline-side-effects/.worktrees/se-plan-1/pts && uv run --frozen python -I -c ...`) and read the
images, to see which column a band sits in.

## What the fields mean (design `docs/side-effects/design/2026-12-15-part-a-summary-design.md`)

- `attribution`, one of:
  - `product`: this medicine's own reaction (alone, or in a regimen where the label gives it as this medicine's);
  - `combination`: stated only for this medicine with named partners (its table is a combination table);
  - `component`: stated for one active substance of a fixed combination alone (Kyinsu's semaglutide alone);
  - `other_product`: stated for another product (another formulation, a related medicine, post-marketing of a
    different vaccine);
  - `class`: a class statement ("have been reported with other GLP-1 receptor agonists", "factor VIII products").

  **Rule:** never inferred from other labels; a partner or component only when this label's text names it.
- **Headline** (`frequencyCategory`): the band of the drug-alone rate. It never comes from a severity-restricted
  rate (Grade 3–4, serious, fatal: decision D41). On a label with drug-alone data, a rate from a combination table
  does not set the headline. `headline regimen` names the regimen when the headline had to come from a pooled or
  combination rate ("with dexamethasone").
- **Entries:** every rate the label states for the event, each with its population, treatment, band or percent,
  `regimenType` (`alone`, `combination`, `sequence`, `pooled`, `comparator`, `unstated`), partners, severity scope
  and attribution.
- The default view shows only `product` rows; the full table keeps everything.

## For each row, decide

1. **Is it an adverse reaction stated in 4.8?** (As before: wrong, duplicate or missed.)
2. **Attribution right?** If not, say what it should be and quote the label.
3. **Headline right?** It should be the band of the drug-alone column or statement, or null when the label states
   only a combination, severity-restricted or comparator rate. Say which column it came from and which it should
   come from.
4. **Regimen and scope right?** `headline regimen`, and each entry's regimen type, partners and severity scope.
5. **Entries complete?** A rate the label gives for this event that no entry holds (another column, the Grade 3–4
   column, a subgroup), or an entry the label does not state.

You need not list every correct row: give counts, and list every wrong one with the label's words.

## Count conventions (as plan 2d)

- "Correct" means a real ADR of this medicine, with the right attribution and the right headline.
- Count manifestation and grouping rows on their own. A manifestation correctly tagged is not a duplicate of its
  parent.
- Count wrong attribution, wrong headline, wrong regimen or scope, and missing or wrong entries apart, so the totals
  say which part fails.
- Estimates are fine ("~40 correct"). Say when a table's layout makes a column uncertain.

## Points to check on your labels

Reader A:
- **Keytruda:**
  - every monotherapy-column headline (106 rows), and that the combination-with-chemotherapy column (Table 2)
    gives no headline;
  - lymphocytes decreased: no headline, Grade 3–4 9.9% alone and 31.7% with chemotherapy;
  - Sjogren's syndrome: one row;
  - the immune-related prose rates, and whether their entries carry the right regimen.
- **Thalidomide BMS:**
  - `studiedWith` "with melphalan and prednisone";
  - the MPT bands;
  - the 15 dexamethasone events scoped "with dexamethasone";
  - the Grade 3–4 percentages as scoped entries, never headlines.
- **Kyinsu:**
  - the five semaglutide-alone rows as `component` without a headline;
  - the icodec and semaglutide combination rows as `product`;
  - any class statement (GLP-1 receptor agonists, insulins).
- **Onbrez:** the dose rule. Rates stated per dose (150 / 300 / 600 µg) must not give a headline from a dose other
  than the label's; say whether the null headlines are right.
- **Afstyla:**
  - the factor VIII class paragraph ("…have been observed rarely with the use of factor VIII products…") should be
    `class` and out of the default view;
  - the table rows are `product`;
  - PUP and PTP rates.

Reader B:
- **Ibrance:**
  - the read says no drug-alone data and `studiedWith` "with letrozole or fulvestrant";
  - check that the headlines come from the label's pooled table (IBRANCE plus letrozole or fulvestrant);
  - WBC, neutrophil and platelet counts decreased are `very common`;
  - 23 of 58 rows have no headline: say for each whether the label gives a band.
- **Kaftrio** (gate: attribution at least 90% right, with Kalydeco):
  - the read says no drug-alone data and `studiedWith` "with ivacaftor" (Kaftrio is given with ivacaftor);
  - 47 rows are `product` and 1 `combination`: check that split, and any statement about ivacaftor alone (what
    attribution does the label's wording support?);
  - the paediatric subgroup rates.
- **Ultibro:**
  - all 41 rows are `product`, none `component`;
  - the label speaks of reactions of its components ("components may be expected in the combination"): check
    whether it states any reaction for indacaterol or glycopyrronium alone, which would make the row `component`.
- **Kalydeco** (gate: attribution at least 90% right, with Kaftrio):
  - Influenza† and Hypoglycaemia† (p13 → p14 footnote): the checks find them `product` common; the label's dagger
    footnote says whether they are ivacaftor's own or IVA/TEZ/ELX's (F23);
  - ivacaftor alone against ivacaftor with tezacaftor/ivacaftor or elexacaftor/tezacaftor/ivacaftor;
  - Table 4 mixes monotherapy rows with combination rows marked by footnotes (the post-run review flagged
    "nipple disorder"): check those rows' attribution and headline;
  - only 13 of 44 rows have a headline: say for each null whether the label gives a drug-alone band.
- **Rybelsus:**
  - 18 of 45 rows have no headline, and 9 of them had one after the post-run fix but lost it in this rebuild,
    when the treatment wordings were re-typed;
  - for each null, say whether the label gives a drug-alone band (then the null is wrong) or not;
  - GLP-1 class statements should be `class`;
  - the six p9 headlines (flatulence, fatigue, increased lipase, increased amylase `common`; cholelithiasis, weight
    decreased `uncommon`) now pass the checks: confirm against Table 1;
  - hypoglycaemia: its conditions (with insulin, with a sulfonylurea, severe) should be separate entries, and the
    `common` band kept;
  - "Gastro-oesophageal reflux disease" is cut across two cells on p9: the checks find it not joined. Say what rows
    the label gives.

## Scope packets (after the rows)

`../scope/<Label>.md` holds, per label, 40 contexts (seed 0) a scope statement or label-level default reached
(`treatmentFrom` not `row`) and 10 left `unstated`. Each shows the term, page, `regimenType`, `scopedTreatment`,
`treatmentFrom`, `source`, `sourceFrom` and the scope's text (`scopeText`). Against the rendered page:
- **each scoped context:** is the regimen the label states for it the one in `scopedTreatment`/`regimenType`? Does
  `treatmentFrom` name the sentence, heading, caption, column or footnote (or the 4.1 indication / main regimen) that
  states it? Is `source`/`sourceFrom` right?
- **each `unstated` context:** does the label state a regimen for it anywhere in 4.8 or in 4.1? If so, it is a miss.

Count, per label: contexts with a stated regimen; of those, carried right with the right `treatmentFrom`; wrong
scopes listed by level (row, footnote, column, caption, heading, section, main_regimen, indication). The gate is at
least 95% right over the contexts with a stated regimen (both readers pooled).

## Report

Write `reading-batch-a.md` (Reader A) or `reading-batch-b.md` (Reader B) in this folder:

- a method note (how you read the PDF);
- one section per label: rows, then correct / wrong / duplicate / missed, then wrong attribution, wrong headline,
  wrong regimen or scope, and missing or wrong entries, each with examples quoted from the label;
- a totals table with one row per label and columns:

  | Label | Rows | Correct | Wrong or duplicate | Missed | Wrong attribution | Wrong headline | Wrong regimen or scope | Entry problems |
  |---|---|---|---|---|---|---|---|---|

- patterns ranked by cost across your five labels, each with a proposed fix;
- the share of rows whose attribution is right and the share whose headline is right, for all rows and for the
  `product` rows (Reader B: Kaftrio and Kalydeco on their own too);
- the scope-packet counts per label, and a line `SCOPE: <right>/<stated>`.

End with `STATUS: DONE`.

Do not edit any file outside this folder (and `../scope/` is read only), and make no Claude API calls.
