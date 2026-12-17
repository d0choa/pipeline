# FDA side effects: extraction from US prescribing information (design)

Status: **approved by David, 2026-12-17**, with the answers in "David's answers" below (question 9 deferred). Evidence: `../research/2026-12-17-fda-scoping.md` (the
"research" below; section numbers point into it). Follows the EMA design (`2026-12-10-side-effects-mvp-design.md`), Part
A (D40–D48) and the Part C draft (`2026-12-17-part-c-table-structure-extraction-design.md`, on `se/plan-b`).

## Intent

Extract side effects from US labels, as we do from EMA SmPC section 4.8, so that:

- drugs EMA does not authorise centrally get side effects (the US has about 3,100 marketed NDA/BLA applications; EMA
  1,543 products);
- drugs in both get a second, independent reading, which a later consensus with EMA can use;
- FDA's per-arm percentages, with their placebo and comparator rates, reach the release.

## Goals

1. One extraction per US product (application), from the current label, with the provenance EMA rows have: label (set
   id, version, date), section and subsection, table, column, quote.
2. The same pipeline as EMA: the v8 schema and rules (Part C), batch Haiku with K=3, grounding, Part A attribution and
   regimen typing, judge, record store, staging DAG, unified-pipeline mapping. FDA adds a reader of SPL XML, a label
   selection and a few rules.
3. Per-arm rates kept as numbers, and a headline band derived from them, so EMA and FDA rows can be compared.
4. A TAC 2017 score through the production path, and agreement with OnSIDES and SIDEKICK.
5. A join to EMA on drug and effect that the consensus can build on.

## Non-goals

- Boxed Warning and Warnings and Precautions in phase 1. They are fetched and stored (D28) and extracted later, in one
  "warnings" workstream with EMA 4.4 and 4.6 (see Sections).
- OTC Drug Facts labels, homeopathic labels, unapproved drugs, medical gases.
- Label history (earlier versions), except for the TAC benchmark.
- Every repackager and generic label as its own extraction (see Selection).
- MedDRA anywhere outside the scorer (D3, D11).
- The consensus itself. This design only fixes the join keys and output shape it needs.

## Constraints

- Batch API only; Haiku 5.5 for extraction, Sonnet 5.5 for the judge, through `AnthropicGoogleCloud` as
  `clinical-staging-llm` (D4).
- Runs under $20 need no approval (D4); others do (D21).
- Model calls stay in the staging DAG; the release reads staged files (as EMA and the MoA staging).
- Licence: the label text must be reusable. openFDA publishes the same SPL under CC0 (research 2.1).

## Approaches considered

| | A. openFDA JSON (D7's plan) | **B. DailyMed SPL XML (proposed)** | C. Drugs@FDA PDFs |
| --- | --- | --- | --- |
| Text | section strings, tables flattened, table HTML apart | sections in a tree, tables in place with captions, spans, footnotes | PDF pages, as EMA |
| Coverage | no vaccines; 12% of marketed NDA/BLA applications have no harmonised label with their number | all current labels, vaccines included | CDER only; median 230 days behind the SPL |
| Selection data | `openfda` block (harmonised only) | marketing category, application number, labeler, UNII in the XML; Drugs@FDA for status and reference flags | Drugs@FDA |
| Size | 1.8 GB, weekly | Rx release 17 GB; monthly and weekly updates | one PDF per label |
| Licence | CC0 | same SPL; no DailyMed licence statement | US government |
| Spike result | simple tables read well; Benicar HCT's component columns came out as comparators | similar events where the request finished; structure kept | not tried |

Proposed: **B**. The spike shows the model reads both forms about equally on simple tables (research 6); B wins on
coverage (vaccines, unharmonised brands), structure (captions, footnotes, spans for v8, 6.1 vs 6.2) and selection
(application numbers on every label). openFDA stays the licence anchor and a cross-check (same set id and version for
600 of 600 labels checked).

## Design

### 1. Sources

| Input | From | Used for |
| --- | --- | --- |
| Current human Rx labels (doctype 34391-3) | DailyMed full release, 6 zips (55,611 files, 17 GB), then monthly updates | text and label metadata |
| Vaccine labels (53404-0, 119) | DailyMed "remainder" zip (0.67 GB) | text |
| RxCUI per set id | DailyMed `rxnorm_mappings.zip` | SIDEKICK and OnSIDES joins |
| Applications, marketing status, reference drug and reference standard flags | openFDA Drugs@FDA JSON, already in pis (`clinical_report`) | selection, drug mapping |
| Archived SPL versions | DailyMed archive (`getArchivalFile.cfm`) | TAC benchmark only |

### 2. Selection and dedup

Most labels are copies (research 4): in 32 complete ingredient groups, 64% of labels are not from original packagers
(mostly repackagers), one per application keeps 25%, and caching by unit content still leaves 9 times the units of the
selection below.

Rules, in order:

1. **One label per NDA/BLA application**: the newest version among the applicant's own labels (not repackagers or
   relabelers). Marketing categories NDA, BLA and NDA authorized generic count under their application number.
2. **CBER products** (vaccines, plasma derivatives, cell and gene therapies) the same way, by BLA number from the SPL.
   They are not in Drugs@FDA.
3. **ANDA-only fallback**: for an ingredient set and route with no current NDA/BLA label, the label of the ANDA that
   Drugs@FDA flags as reference standard, else the newest original-packager ANDA label. This covers 16–19% of marketed
   Rx ingredient sets (research 4.4), almost all with a discontinued brand.
4. **Out**: OTC Drug Facts, homeopathic, unapproved drug and medical-gas categories, bulk ingredients.
5. **Membership, without extraction**: every other current Rx label is linked to the selected label of its application,
   else of its ingredient set and route, with the text similarity of its AR section. A user who looks up a generic's set
   id finds the extraction that stands for it, and how close its text is.

Expected size: about 3,500–3,900 labels (3,107 marketed NDA/BLA applications, some without a current label, about 500
ANDA-only ingredient-route keys, about 220 CBER labels). The builder reports the real counts before any LLM call.

### 3. Units and input form

- The SPL section tree is rendered to text (research 5.4; `spl_render.py` in the scoping scripts): headings, prose,
  lists, and each table as simplified HTML with caption, header rows and spans, footnotes numbered after it.
- **A unit is a subsection's prose of up to about 3,500 characters, or one table.** A long table is split by row groups,
  with its caption and header rows repeated. The spike's whole sections stopped at 32k output tokens in 6 of 15 requests
  (research 6), so units must be about EMA's page size.
- **Context instead of a previous page**: the heading path ("6 Adverse Reactions › 6.1 Clinical Trials Experience ›
  Pediatric Patients"), the sentence or paragraph that introduces the table or list, and the section's opening paragraph
  when it scopes the trials. The "described elsewhere" list at the start of section 6 is a unit of its own.
- Old-format labels (16% of NDA/BLA, 37% of ANDA) use the same section code for Adverse Reactions; their units are the
  same.
- **Unit key** = hash of the rendered unit and its context, so a unit shared by labels or versions is read once (record
  store). D36's split applies: a unit-run that stops at max_tokens is run again as two halves (by rows for a table, by
  paragraphs for prose).
- `source` (clinical trial, postmarketing) comes from the subsection title (6.1, 6.2, "Postmarketing Experience") when
  there is one; the model's value is kept for comparison.

### 4. Schema: v8 plus FDA fields

Build on Part C's v8 (`table_number`, `table_caption`, `column_header`, `row_marks`, `term_as_written`, `footnotes`,
`scope_statements`, `treatmentFrom` and `sourceFrom`). Changes for FDA:

| Field | Change | Why |
| --- | --- | --- |
| `table_number`, `table_caption`, `footnotes` | filled by code from the XML, not asked of the model | the XML has them; fewer output tokens |
| `column_header` | asked of the model, as in v8; code parses N from it ("Placebo N=125") | per-arm rates need the arm and N |
| `section`, `subsection` | new, from the unit | BW and W&P later; 6.1 vs 6.2 |
| `cross_reference` | new: the section number a "described elsewhere" item points to ("5.2"), else null | the spike missed these lists; TAC annotates them |
| `evidence_quote` | rule: at most about 200 characters, the shortest span with the term and its arm or list heading | whole-list quotes inflated output |
| product fields | `setId`, `splVersion`, `effectiveDate`, `applicationNumber`, `marketingCategory`, `labeler`, `brandName`, ingredients with UNII, routes, `documentType`, `plrFormat`, `selectedAs`, members | provenance and the drug join |

The rules prompt stays one prompt for both sources (Ines's point: the document handling lives in the task text, the
rules in the system prompt; the code already splits them). FDA adds three rules that also hold for EMA where they apply:
cross-reference lists, fixed-combination component columns, short quotes. The task text says "US prescribing
information, rendered from SPL" instead of "PDF pages".

### 5. Sections in scope

- **Phase 1: Adverse Reactions (34084-4)**, PLR and old format, with its cross-reference list.
- **Later: Boxed Warning and Warnings and Precautions**, in one workstream with EMA 4.4 and 4.6. Reasons (research 7):
  - the AR section already names the W&P reactions in 54% of NDA/BLA labels, with section numbers;
  - for methotrexate, EMA 4.8 already holds the hepatic, renal, pulmonary, neurological and malignancy classes;
  - the real gap, embryo-fetal toxicity, is outside AR and 4.8 on both sides (FDA boxed warning, 5.1 and 8.1; EMA 4.4
    and 4.6), and needs its own rules (risk statements, contraindications, monitoring) rather than the AR rules;
  - W&P is longer than AR (median 6.3k vs 4.6k characters) and would about double the cost.
- D28's fetch stays: the units of BW, W&P, Warnings, Precautions and 8.1 are rendered and stored in phase 1, with no LLM
  call.

### 6. Attribution

Part A's labels carry over (product, combination, comparator, placebo, class effect, component, other product).
FDA-specific cases from the spike and the table survey (research 5.2, 6):

- Placebo columns in 32% and other arms in 26% of NDA/BLA labels: the column header is typed with the regimen typing;
  "placebo" and "comparator: placebo" are normalised in code.
- Add-on arms ("JARDIANCE 10 mg + Basal Insulin +/- Metformin") are the product given with background therapy, not a
  combination product. Regimen typing must tell them apart; the gate checks it.
- Fixed-combination labels report component arms (Benicar HCT: olmesartan alone, hydrochlorothiazide alone). These are
  `component`, never comparator or other product. The spike split on this, so it is a rule and a gate item.
- Dose columns (18% of labels) go to `dose`; the headline uses the label's usual dose (as EMA's `_dosed_only`).
- Postmarketing lists with no attribution problem stay `product`, source postmarketing.

### 7. Frequencies

- **Keep the numbers**: each context keeps its percentage, prefix (≥, <), arm (`column_header`), N and severity scope.
  Placebo and comparator rates stay as their own contexts.
- **Headline band, derived**: from the product's own all-grade arm at the usual dose, with the EMA cut points
  (`_PERCENT_BANDS`: 10, 1, 0.1, 0.01) and `frequencyCategorySource = derived`. A stated band ("≥10%", "3% to <10%")
  derives from its lower bound. No placebo subtraction.
- Postmarketing items without a rate: `not known` (D26). Severity-only rates (grade ≥ 3) never set the headline.
- The derived band is not the MAH's EU category: EMA bands pool trials; FDA tables are often one trial. The consensus
  compares them as bands, flags differences of two or more bands, and never averages.

### 8. Evaluation

| Benchmark | How | Role |
| --- | --- | --- |
| TAC 2017 (200 labels) | archived SPL versions from DailyMed (173 with a 2016–2017 version), through the production units and prompt; scored on the AR section against TAC's reference standard | effect recall and precision, string level and (in the scorer only) MedDRA PT level (D11) |
| Small FDA gold | about 10 labels, pre-filled by the extractor, checked by Ines (as D13): tables with placebo and comparators, a fixed combination, an old-format label, a vaccine | frequencies and attribution, which TAC does not annotate |
| Judge | Sonnet, stratified sample, capped as EMA | precision on the full run |
| OnSIDES (US) | by set id | agreement only (D13) |
| SIDEKICK | by set id or RxCUI, effects only | agreement only (D29) |
| EMA | drugs in both, by ChEMBL id and mapped effect | consistency, and the consensus's first numbers |

TAC scoring rules, from its guidelines (research 8.1):

- "Fatal" and "death" are reactions in TAC; ours keep "fatal" in `severity`. The scorer counts a fatal-severity row as
  the TAC reaction too.
- TAC marks placebo-arm reactions as negated; ours are placebo contexts. The scorer counts our events with a product
  context, and leaves placebo-only events out, as TAC leaves out negated ones.
- TAC keeps hedged reactions ("may cause") in its reference standard unless the hedge is an animal or a drug class; ours
  are `hypothetical`. The scorer reports both with and without them.
- TAC annotates the cross-reference lists; phase 1 extracts them.
- TAC splits coordinated terms ("renal failure and impairment" is two reactions) and annotates umbrella phrases
  ("hematologic laboratory abnormalities"). The PT-level score absorbs most wording differences; the string score is
  a floor.

### 9. Consensus with EMA (what this design fixes)

- **Drug key**: ChEMBL parent molecule. EMA: the EPAR cross-reference, then INN names (MVP design, section 8). FDA: UNII
  from the SPL to ChEMBL (the UNII cross-references in `utils/unii.py`), then names through `drug_label_lut`, as the
  Drugs@FDA provider does. A combination product joins only to the same combination.
- **Effect key**: the mapped EFO/MONDO/HP id (D12, D27), else the normalised term.
- **Shape**: one `side_effect` dataset with a `source` column (EMA, FDA) and the source's product id, so the consensus
  is a group-by. Each source keeps its own product table.
- 84–87% of EMA products have every substance in an FDA product (research 9); the consensus starts there.

### 10. Pipeline fit

- **pis**: a step that downloads the DailyMed Rx release, the remainder zip and `rxnorm_mappings.zip` to the input
  bucket, monthly (weekly updates later). One FDA label intake can serve the FDA label indications design too (vault
  draft), which filters on the `openfda` block today and so misses brands such as Rocaltrol and Rybelsus.
- **pts**: `side_effects_fda`, next to `side_effects_ema`, reusing `side_effects/` (record store, extract, grounding,
  layers, labels, regimens, judge). New modules: SPL parsing and units, selection, product table.
- **Staging**: the `side_effects_staging` DAG gains a `source: fda` run; staged output under
  `gs://side_effects_staging/fda/<staging_version>/`, snapshot tables as EMA's.
- **Unified pipeline**: maps the staged FDA data as it maps EMA's (drug and effect lookups), into the same dataset.

### 11. Cost

Per unit-run: $0.002–0.003 (EMA $0.0023 a request on page units; the spike's requests $0.0017–0.0088 on whole sections,
almost all output). K=3. Sonnet judge about $13 (capped as EMA). Prices: research 11.

| Scenario | Labels | Units | Unit-runs | Total |
| --- | --- | --- | --- | --- |
| **A. Proposed: selection, AR only** | ~3,800 | 11–15k | 34–46k | **~$85–150** |
| B. A plus Boxed Warning and W&P | ~3,800 | 23–30k | 68–91k | ~$150–290 |
| C. Every current Rx label, AR, cached by unit | ~52,600 | 30–55k distinct | 90–165k | ~$200–500 |
| D. Every current Rx label, no cache | ~52,600 | ~200k | ~620k | ~$1.2–1.9k |
| Sample: 100 labels and TAC's 173 archived labels | 273 | ~1,000 | ~3,000 | ~$8–15 |

Units per label: 3–4 (NDA/BLA AR mean 7.7k characters; 2.7 units per selected label in the 32 groups). Scenario C's
distinct units are extrapolated from the 32 groups and are the least certain number here. There is no PDF stage, so a
run is mostly batch time: a few hours.

### 12. Risks

| Risk | Mitigation |
| --- | --- |
| Output overflow on dense units | bounded units, short quotes, D36 halves; the sample measures max_tokens stops |
| Component and add-on arms mislabelled | explicit rules; gate items on fixed combinations and add-on tables |
| Selection picks a stale or wrong label | report the selection counts and a reader check of 50 picks before the LLM run |
| DailyMed licence not stated | the same SPL text is CC0 on openFDA; record the source in metadata; ask NLM if needed |
| Derived bands read as EU categories | `frequencyCategorySource = derived`; consensus compares bands, not numbers |
| Part C slips, so v8 is not ready | intake, units and selection need no LLM and can start now |
| TAC conventions differ from ours | scorer mapping rules above; report both strict and mapped scores |
| Weekly label churn | snapshot per staging version; units re-read only when their text changes |

### 13. Phases

| Phase | What | Cost | Gate |
| --- | --- | --- | --- |
| 0. Spike | v7 on 15 FDA units | $0.094 (done) | failure modes found (research 6) |
| 1. Intake | pis download, SPL parser and renderer, selection, units, TAC archive fetch; counts and unit sizes | $0 | selection counts, 50 picks checked by a reader |
| 2. Sample | prompt v8 + FDA rules on 100 stratified labels and the 173 archived TAC labels | ~$8–15 | TAC recall and precision; no max_tokens stops after halving; judge precision; readers on 10 labels |
| 3. Full run | scenario A | ~$85–150 | judge precision near EMA's (0.979, D48) |
| 4. Consensus | join with EMA, agreement and conflicts | ~$0 | design of its own |
| 5. Later | warnings workstream (BW, W&P, EMA 4.4, 4.6, pregnancy); discontinued products; history | to be costed | |

## Decisions to record (if approved)

- FDA text from DailyMed SPL XML; openFDA as cross-check and licence anchor (amends D7 and D28's "openFDA records").
- FDA selection: one label per NDA/BLA application, CBER by BLA, ANDA-only fallback; other labels linked, not extracted.
- FDA phase 1 is Adverse Reactions with the cross-reference list; BW and W&P join EMA 4.4/4.6 later.
- FDA frequencies: per-arm numbers kept; headline band derived from the product's own arm.

## Left to the builder

- How to tell an original packager in the SPL (source NDC, labeler vs application holder).
- The unit size limit within 3,000–4,000 characters, and how a long table is split.
- Whether EMA's PDF units keep asking the model for `table_number` and `footnotes` while SPL units get them from code.
- The member-similarity measure.

## David's answers (2026-12-17)

| # | Question | Answer |
|---|---|---|
| 1 | Text source | Yes: DailyMed SPL XML ("might be the better option"); openFDA as cross-check. |
| 2 | Which labels | The selection. "No need to process very similar/overlapping labels." |
| 3 | Sections | Yes: Adverse Reactions only in phase 1; BW and W&P later with EMA 4.4/4.6. |
| 4 | Order | Yes: FDA on v8 after Part C's sample passes; the no-LLM intake can start now. |
| 5 | Frequencies | Yes: per-arm numbers kept, band derived from the product's own arm, no placebo subtraction. |
| 6 | CBER products | Yes, keep them. "We are particularly interested in cell therapies." |
| 7 | ANDA scope | Agreed: the ANDA-only fallback, not every ANDA. |
| 8 | Exclusions | Yes: OTC Drug Facts, homeopathic, unapproved drugs and medical gases out. |
| 9 | Discontinued products | Later. |
| 10 | Evaluation | Yes: TAC via archived SPL, small FDA gold checked by Ines, OnSIDES and SIDEKICK as agreement. |
| 11 | Budget | Yes. The sample needs no further approval; the full run needs David's approval. |
| 12 | One label intake | Yes, at a later phase: check how the current indications pipeline looks to understand the fit. No focus on indications now unless side effects need it. |

Consequences for the builder:
- Cell therapies (CAR-T and other CBER cellular products) are a named stratum of the sample and of the gold, so their
  labels' layouts (CRS and neurotoxicity tables, REMS) are checked early.
- The intake is designed for side effects alone; the shared-intake question returns when the indications work is looked at.

## Open questions for David (as asked, most important first)

1. **Text source.** DailyMed SPL XML instead of openFDA JSON? It changes D7's and D28's assumption. *Recommend yes*: it
   adds vaccines and the brands openFDA leaves without the `openfda` block (360 of 3,107 marketed NDA/BLA applications
   have no harmonised label under their number), keeps table structure for v8, and carries the application number on
   every label. openFDA stays as cross-check.
2. **Which labels.** One per application plus the ANDA-only fallback and CBER (~3,800, ~$85–150), or every current Rx
   label cached by unit (~$200–500)? The README says "process all labels by default, unless duplicates cost too much or
   harm data or model quality". *Recommend the selection*: the other labels are copies or older versions of the same
   text, and counting them would weigh drugs by their number of repackagers in the consensus. Link them as members
   instead.
3. **Sections.** Adverse Reactions only in phase 1, with the cross-reference list; BW and W&P later, together with EMA
   4.4 and 4.6? *Recommend yes* (methotrexate: the gap is embryo-fetal toxicity, which needs its own rules).
4. **Order.** Build FDA on v8 after Part C's sample passes, and start the intake (no LLM) now? *Recommend yes*.
5. **Frequencies.** Per-arm numbers kept, headline band derived from the product's own arm, no placebo subtraction?
   *Recommend yes*. This answers the open question "FDA frequencies as per-arm numbers, or reduced to EU categories?":
   both, with the band marked derived.
6. **CBER products** (vaccines, plasma derivatives, cell and gene therapies) in scope? *Recommend yes*: EMA includes
   them, and 110 of the 205 EMA products not found in FDA names (54%) are such products.
7. **ANDA scope** (open since the research phase). *Recommend the fallback only* (rule 3), not every ANDA.
8. **Exclusions.** OTC Drug Facts, homeopathic, unapproved drugs and medical gases out of phase 1? *Recommend yes*. OTC
   ingredients are covered through their Rx labels; Rx-to-OTC switches (fexofenadine) need archived Rx labels (phase 5).
9. **Discontinued products** (the D45 analogue). *Recommend later* (phase 5): their last labels are in the DailyMed
   archive and in openFDA, but they need their own selection.
10. **Evaluation.** TAC through archived SPL versions, a small FDA gold checked by Ines, OnSIDES and SIDEKICK as
    agreement? *Recommend yes*; Ines's time for about 10 labels is the constraint.
11. **Budget.** Phase 2 sample ~$8–15 now, full run ~$85–150 after the sample gate? *Recommend approving the sample*
    when phase 1 lands, and the full run on its gate.
12. **One FDA label intake** for side effects and the FDA label indications work? *Recommend yes*, if the indications
    work is still planned.
