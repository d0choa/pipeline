# Decision log

Newest last. Each entry: date, decision, who, why. Reversing a decision adds a new entry
that names the one it replaces.

## D1 — Project memory lives in `docs/side-effects/` on the fork

2026-12-10 · David · The fork's `mvp/side-effects` branch carries the brief, decisions,
progress and designs, so humans and agents work from one record. Not for upstream.

## D2 — Extraction and ontology mapping are separate steps

2026-06-02 · Safety 2.0 team · The LLM extracts free-text effects; mapping to EFO runs
afterwards, in the unified pipeline, with Open Targets' existing mapping. Keeps MedDRA
out, keeps mappings current, and lets each step be measured on its own.

## D3 — No MedDRA

2026-06-02 · Safety 2.0 team · MedDRA is licensed and labels are mostly free text.
Side effects map to EFO, with no separate adverse-event branch; terms EFO lacks stay
unmapped until added (synonyms, cross-references or new terms).

## D4 — LLM calls go through Claude on Google Cloud, in batches

2026-12-10 · David · Same path as the clinical indication extraction:
`AnthropicGoogleCloud`, Message Batches only, service account
`clinical-staging-llm@open-targets-eu-dev`. Runs under $20 need no approval.

## D5 — Staging DAG feeds the unified pipeline

2026-12-10 · David · LLM extraction runs in a staging DAG, outside the release, like
`clinical_staging`. The release copies a pinned staged snapshot, maps it and builds the
side-effects dataset.

## D6 — Project data lives in `gs://side_effects_staging`

2026-12-10 · David · Inputs (proposal, earlier prototype, SIDER code) and all project data
go in a dedicated bucket, not on the devbox. `inputs/` holds source material; staged
snapshots and record stores sit beside it. The devbox keeps only small working copies.

## D7 — EMA labels first; FDA second

2026-12-10 · David · The MVP extracts from EMA product information (section 4.8). The
only frequency gold (12 curated EMA labels) and the baseline to beat (prototype: AE
R 0.86 / P 0.79, frequency R 0.55 / P 0.60) are EMA. Frequency errors are mostly table
parsing, so EMA table handling is the main early work. TAC 2017 label text is scored as
a second, effect-only benchmark without building an FDA intake. FDA (openFDA, CC0)
follows as the second source.

## D8 — Two-layer output: summary and contexts

2026-12-10 · David · The dataset has two layers. **Summary:** one row per drug × side
effect × label, with the label's frequency category (from the 4.8 tabulated list),
confidence, EFO mapping and evidence pointers; this is what the Platform shows.
**Contexts:** one row per reported figure (frequency %, category, grade, dose, arm or
combination, population), each with its own quote and confidence. The summary layer
sets the MVP's quality bar; the contexts layer ships once its frequency scores pass an
agreed threshold, so it cannot hold up the summary. The 12-label gold supports both.

## D9 — PRs go to the fork's `main`

2026-12-10 · David · Project PRs target `d0choa/pipeline` `main` and are merged
straight away. (`mvp/side-effects` was the starting branch, at the same commit.)

## D10 — Shipping bar for the summary layer: recall ≥ 0.85, precision ≥ 0.85

2026-12-10 · David · On the benchmarks, the summary layer must find at least 85% of
gold effects (minimum) and at least 85% of extracted effects must be correct (baseline
for shipping). Every benchmark is imperfect (no true gold), so the bar is measured
against adjudicated gold: extractions the gold lacks go to a judge, and a human checks
a sample of the judge's calls (proposal, `moa/judge.py` pattern; to confirm in design).
Prototype today: recall 0.86, precision 0.79 on the 12 EMA labels.

## D11 — MedDRA allowed inside evaluation only

2026-12-10 · David · Evaluation reports both: string-level scores (MedDRA-free:
normalised strings, as TAC task 3) and concept-level scores that use MedDRA ids (TAC,
SIDER, OnSIDES) as a join key. MedDRA never reaches staged or released data (D3 holds
for outputs).

## D12 — EFO mapping coverage is reported, not a gate

2026-12-10 · David · Unmapped side effects ship in the summary layer as free text with
their confidence, flagged as unmapped. Each release produces a ranked list of missing
terms (by number of drugs) for the EFO team. MVP mapping: the existing exact lookup
(OnToma lookup tables) plus the extractor's canonical phrasing; embedding suggestions
come later. The 70% target stays a tracked metric.

## D13 — Gold: the 12 labels all usable, about 30 more pre-filled and validated by Ines; OnSIDES is agreement only

2026-12-10 · David · The prototype's dev/test split has no special status: all 12 gold
labels can be used. About 30 more EMA labels are added: the extractor pre-fills them and
Ines validates. Pre-filled gold is trusted from the start; Ines's later amendments
create a new gold version. OnSIDES (release and EU annotations) is an automated method
with its own errors: we report agreement with it, never evaluation against it, and do
not tune towards it.

## D14 — Build in pts; settle the input form with a bake-off

2026-12-10 · David · Extraction is built in `pts` on the `clinical_mira` plumbing
(batch runner, record store, snapshot tags) inside a `side_effects_staging` DAG. Before
the rest is built, a bake-off on the 12 gold labels compares (A) a table-aware parser
rendering 4.8 as structured Markdown chunks with (B) the 4.8 PDF pages sent to Claude
directly, same prompt and schema, Haiku 5.5 and Sonnet 5.5. Rules for the standard
SOC × frequency table (C) stay a fallback.

## D15 — Extract from the 4.8 PDF pages with Haiku 5.5

2026-12-10 · bake-off outcome under D14 (David chose "settle it by bake-off") · Over three
runs on the 12 gold labels, Haiku 5.5 reading the cropped 4.8 PDF pages scores events
0.85 / 0.91, frequency categories 0.89 / 0.89 and percentages 0.79 / 0.86 (recall /
precision), ahead of parsed text and level with or ahead of Sonnet at a fourteenth of the
cost (about $0.01 per label). No table parser is built; a light text-layer reader finds
4.8 and checks quotes. Provenance is page + verbatim quote. Sonnet or Opus only as a
judge. See `research/2026-12-10-input-bakeoff.md`.

## D16 — Summary rows per EMA product; conflicts keep the highest band, flagged

2026-12-10 · David · A product-information PDF holds one SmPC per strength or form (Xarelto:
six, 94–99.6% similar, none identical). Each distinct 4.8 is extracted and gets an SmPC id
(product number + strength/form); contexts carry it. The summary has one row per product ×
effect. When SmPCs give an effect different categories, the summary keeps the highest
frequency band and flags `category_varies_by_smpc`.

## D17 — Run it the way the other staging DAGs run

2026-12-10 · David · "The smoothest possible way": `side_effects_staging` follows
`clinical_staging` (Airflow run as in the `staging-dag-run` and `unified-pipeline-run`
skills, steps on short-lived GCE VMs, images from dev versions), and the unified pipeline
copies the snapshot as it copies clinical staging. `gs://side_effects_staging` must be
readable and writable by every service account those steps and the release use; the builder
lists the accounts and David grants them.

## D18 — Below the bar, keep iterating

2026-12-10 · David · The bar (D10) is judged on all EMA gold labels (12 + about 30, pre-filled
ones included). TAC 2017 is reported, not gated. If the summary layer falls short, quality
work continues until it passes; it does not ship flagged below the bar.

## D19 — The summary layer goes through publishing (pos)

2026-12-10 · David · `side_effect` gets a datamodel now and goes through the full pos
publication (ClickHouse, OpenSearch where relevant, BigQuery, FTP/AWS, Croissant), with the
EMA acknowledgement in its metadata. The contexts model is added only when its threshold is
agreed (datamodels publishes every model it discovers).

## D20 — Ines confirms the assertion field in the gold

2026-12-10 · David · The pre-fill proposes `assertion` (observed, negated, hypothetical, class
effect, animal, placebo only) and Ines confirms it while validating. `source` and
`patient_population` stay optional in the gold.

## D21 — Design approved; first full staging run authorised

2026-12-10 · David · The MVP design (`design/2026-12-10-side-effects-mvp-design.md`) is
approved. The first full EMA staging run (about $50: three Haiku runs over every distinct
4.8, plus the judge) is authorised in advance. Other runs over $20 still need approval.

## D22 — Full staging run budget raised to $120

2026-12-10 · David · The parity run measured about $0.007 per unit for extraction (three runs)
and $0.014 per judged row. A sample of EMA products gives about 7 units per product, about
10,800 units over the ~1,540 authorised human products: about $77 extraction plus the judge
capped at 2,000 rows (about $27). The first full run may spend up to $120 (replaces D21's $50).

## D23 — Dev images are built from the opentargets repo

2026-12-10 · David · The fork cannot publish images: the tag workflow authenticates to GCP
through the `opentargets` workload identity provider, and the devbox account cannot write to
Artifact Registry or use Cloud Build. The plan-1 branch is pushed to `opentargets/pipeline`
and `make build` there produces the pis and pts dev images, as for any staging run.

## D24 — A 100-product sample before the full run

2026-12-10 · David · Before scaling to every EMA product, stage a seeded, stratified sample of
100 products through the production DAG and measure it (pipeline health, judge-estimated
precision, a recall check, EFO exact match), so prompt and system changes are made once,
before the full run. The full download already in `gs://side_effects_staging/ema/2026-12-10`
is reused; the full run's extraction was stopped before any spend. Budget for the sample and
its evaluation: $20. Plan: `plans/2026-12-10-plan-2a-ema-sample-evaluation.md`.

## D25 — Fix the sample's failure patterns before the full run

2026-12-11 · David · The sample (D24) measured recall at about 0.97 per page and 0.99 per
product, but only about 0.81 of rows correct and unique when read against the PDFs (13%
duplicate labels, 5% non-ADR rows the runs agree on), and the judge cap left agreed rows
unjudged. Plan 2b makes nine changes (term normalisation, prompt v3, grounding, frequency
rules, page retry, judge reserve and `prose_only`, section-5 end, effort setting), checks
prompt v3 on the 12 gold labels, and reruns the same 100 products to compare. Budget $20.
Plan: `plans/2026-12-11-plan-2b-sample-fixes.md`; findings:
`research/2026-12-10-sample-evaluation.md`.

## D26 — The summary's category comes from the main population first (amends D16)

2026-12-11 · David · When an event's contexts state different frequency categories, the
summary takes the highest category among the main-population contexts (no subpopulation,
no comparator or combination arm), then the highest among all contexts, and flags the
variation (`categoryVariesByPopulation`). D16's "highest band wins" made adult rows carry
paediatric or subgroup categories in the sample (Cancidas, Brukinsa). A category may be
derived from a percentage of the product's own arm; "Unknown" and post-marketing lists
with no frequency are `not known`. Implemented in plan 2b, Task 4.

## D27 — HP phenotypes go through EFO; missing ones are listed for EFO

2026-12-11 · David · Map side effects to EFO. Where the term exists in HP but not in EFO,
put it on the ranked list of missing terms (D12) so its import into EFO can be requested;
do not ship HP ids instead. Plan 3 (mapping).

## D28 — FDA: fetch Boxed Warning and Warnings and Precautions with Adverse Reactions

2026-12-11 · David · When the FDA input is built, fetch `boxed_warning` and
`warnings_and_cautions` (and the older `warnings`) from the same openFDA records as
`adverse_reactions`, even though extraction starts with Adverse Reactions. (EMA's section
4.4 is already in the downloaded PDFs.)

## D29 — SIDEKICK is a comparison benchmark

2026-12-11 · David · Compare our output with SIDEKICK (LLM extraction over ~50k SPLs,
HPO/MONDO-mapped, CC BY) on the drugs both cover, alongside OnSIDES (D13): agreement, not
gold. FDA-side, so it comes with the FDA work.

## D30 — Extract manifestations and grouping phrases, tagged; benchmark on OnSIDES-ANNOT EU

2026-12-11 · David · Prompt v3 dropped symptoms listed as manifestations of another reaction and
grouping phrases, which cost 3 points of events recall on the 12 gold labels
(`research/2026-12-11-gold-check-v3.md`). Both the gold and OnSIDES-ANNOT EU annotate them as
events (checked on six OnSIDES labels, e.g. Neulasta's hypersensitivity signs). So extraction
keeps them and tags each event with a role (`reaction`, `manifestation` with its parent reaction,
`grouping`); the summary carries the role and downstream users choose. OnSIDES-ANNOT EU (200
EMA SmPCs, CC BY 4.0; 138 match our download by name) becomes the main events benchmark beside
the 12 gold labels: events only, no frequencies. Plan 2b's budget rises from $20 to $30.

## D31 — Summary frequency by agreement, listed by population

2026-12-12 · David · The summary keeps one headline category (D26's main population), now the
band with the largest maximum run agreement instead of the highest band, so one run's stray
`very common` cannot outvote two runs' `common` (Arthralgia in Olanzapine), even when that run
splits it over several contexts; summing would count contexts, not runs. `not known` counts only
when no other band is stated. The page vote of Task 4 compares the maximum agreement of the
observed contexts with that of the class-effect and other-product ones (observed wins ties). A percentage with
`<` or `≤` derives the band just below it (`<1%` is `uncommon`). `frequencyByPopulation` lists
the band of every population and regimen beside the headline, comparators aside, most agreed
first. Manifestations inherit no frequency from their parent (plan 2c, Task 4).

## D32 — Prompt v6: footnote manifestations, thresholds as percentages, narrow class effects

2026-12-12 · David · After v5 tripped plan 2c's gold stop rule, David chose a v6 and to let the v5 sample run finish as
evidence. v6 extracts each term a footnote lists as included in another ("X includes A, B, C") as a manifestation of X
with no frequency of its own; stores a listing threshold ("≥ 1%", "≥ 20%") as a percentage with its `≥` prefix, as
the gold and OnSIDES do; and sets `class_effect` only on paragraphs that name another product or the class and imply
the event was not seen with this medicine. Plan 2c's budget rose from $15 to $22 for a sample rerun on v6.

## D33 — Ground a footnote manifestation without a quote on its page

2026-12-12 · David · 88% of the v6 sample's no-quote contexts (1,421 of 1,588) are manifestations with a parent,
mostly long footnote lists where the model names the term and leaves the quote empty. A manifestation without a quote is
now kept when its term and its parent are both named on the unit's page (or its context page): its quote is the first
page line, or adjacent pair of lines, that names the term, and the context carries `quoteFromPage`. Reactions without a
quote stay dropped. `logic_version` of `SIDE_EFFECTS_EMA` 4 → 5. A page line is a candidate only when every word of
the term starts one of its words (a word under four letters must equal one), so `AST increased` is not found in `ALT
increased` nor `Flu` in `Fluid retention`. A merged context shows the model's quote over a page quote, and the summary's
quote choices prefer a model quote at equal agreement.

## D34 — Population list without subsets and comparators; labels fold by their words

2026-12-12 · David · `frequencyByPopulation` and the derived headline leave out rates that count a subset (a severity
other than all grades, `any grade` and `all grades` being overall; a population of patients who experienced, developed
or had another reaction or event, or `among` them) and comparator arms (placebo, comparator, SOC/SOCT, standard of care,
best supportive care, vehicle). Entries whose population or treatment labels differ only in wording share one entry
(`label_key`: sorted content words, stop words and a final plural `s` dropped), labelled as the most agreed context, with
the maximum agreement. The entry with neither label folds into a labelled one with the same band and percentage; with a
different value it stays.

Refined the same day after the final review: a comparator is a treatment that *starts* with comparator, placebo,
vehicle, SOC/SOCT, standard of care or best supportive care (so `sildenafil compared to placebo` and `Benlysta plus
standard of care` are active arms). A manifestation whose quote reads `among patients with/who …` is a subset, whatever
its population. `patients who had undergone/received/been/normal …` is no subset. The overall severities also include
`any severity`, `all severities`, `overall`, `total` and a leading hedge (`mostly`, `generally`, `usually`,
`predominantly`, `majority`). `label_key` binds each number, with its comparison sign and unit, to the content word
before it (`nivolumab 1 mg/kg … ipilimumab 3 mg/kg` ≠ the swapped doses), and drops `treated` only in `treated with` and
`-treated`.

## D35 — Prompt v7: footnote quotes, sub-rows, including lists, split terms, comparator arms, subset rates

2026-12-12 · David · v7 is v6 with the class-effect clause dropped from the other-product rule (the class-effect rule
covers it) and six rules added: a footnote manifestation's quote is the grouped and the included term, never empty;
a term indented under another, or listed after a colon, is its manifestation with its own row's frequency; terms a
sentence lists as making up a reaction ("reports of X included A and B") are manifestations of X; a term joining two
conditions with "and", "or" or "/" is two events with the same frequency and quote; an arm the medicine is compared
against goes in a context whose treatment_description starts "comparator: " (`placebo_only` when the incidence was
the same); a percentage counting only serious, severe, grade ≥ 3, fatal or prolonged cases sets severity, and one
among patients with another reaction makes the event a manifestation of that reaction.

## D36 — A unit-run that stops at max_tokens is extracted again as two half-pages

2026-12-13 · David · A unit-run that stops at max_tokens is extracted again as two overlapping half-pages and the
outputs concatenated; a half that also stops leaves the product failed. The page is cut at its vertical midpoint and each
half reaches 18 points past the cut, so a line on the cut is whole in one half (an event named by both halves merges to
one context, with agreement counted over runs). Half 1 follows the unit's context page; half 2 follows half 1's top half.
Seven unit-runs stopped in the plan 2d sample: Yescarta's footnote page in all three runs, and Tecentriq.

A unit-run that stops at max_tokens gets one attempt, not three: resubmitted at the same 32,000-token cap it mostly stops
again, so it is halved right after its first failure (`final_errors` in the record store; other errors keep their three
attempts, and the extraction revision is unchanged, so stored records stay valid). A unit-run whose max_tokens failure
an earlier run stored is halved too: the record store reports the latest stored error of a text it no longer computes, so
a rerun, and the plan 2d records, are not read as a plain `failed`.

## D37 — The summary role is the one with the largest single-context agreement

2026-12-13 · David · The summary's `eventRole` is the role whose observed contexts reach the largest single `agreement`
for the product and event, ties to the more specific role (reaction, manifestation, grouping). Taking the most specific
role of any context let one reaction context beat many manifestation contexts (Brukinsa Contusion: 13 manifestation
contexts, 2 reaction contexts). Summing the agreement of a role's contexts fixed that but let repeated prose outvote a
single table row: Tecartus (EMEA/H/C/005102) Hypotension, Hypoxia, Pyrexia and Tachycardias are Table 1 reactions and
each also appears twice in CRS prose as a manifestation of "Cytokine release syndrome", so all four were demoted. The max
counts a role once however many contexts repeat it, which restores Hypotension and Tachycardias. Hypoxia and Pyrexia stay
manifestation: their table contexts split over two `tableLocation` wordings (0.33 and 0.67), so the prose context at 1.0
wins. Fixing them needs a per-run role vote (run ids in contexts), left to a later plan. `parentEvent` is unchanged: the commonest parent of the manifestation
contexts, set only when the role is `manifestation`. `logic_version` of the EMA side effects output goes 5 → 6 and stays 6:
no v6 snapshot was used for anything but the sample check.

## D38 — A manifestation follows its parent's page vote

2026-12-13 · David · In the page vote (`_observed_pages`) a manifestation context is dropped when its `parentEvent` is not
observed on the same product, SmPC and page. The parent is voted on its stated term (`event_key(adverseEvent)`), not its
merge key: it is not observed when its `class_effect` and `other_product` contexts there reach a higher agreement than its
observed ones, or it is there only as `class_effect` or `other_product`. Keyed on the merge key, Afstyla's parent (canonical
"Hypersensitivity") merged with a separate observed "Hypersensitivity" at 1.0 on the same page and kept its symptoms. Afstyla's class paragraph (EMEA/H/C/004075, page
7): "Hypersensitivity or allergic reactions" is `class_effect` at agreement 0.67 and `observed` at 0.33, so the page vote
drops it, yet each symptom (Angioedema, Wheezing) is `observed` and `class_effect` at 0.33 and the tie went to observed.
The symptoms now follow the parent. A parent that is not an event on the page (named only on the previous page) leaves its
symptoms with today's vote.

## D39 — Rows the judge rejects go to a rejected table

2026-12-13 · David · The summary kept the rows the judge answered `no` to: Afstyla's 15 rows, Ziextenzo "serious adverse
reactions", Pavblu "Arterial thromboembolic events". They now go to a fifth snapshot table, `rejected`, with the summary's
schema and judge columns, and `summary` keeps every other row. `counts['rejected']` counts them and `counts['summary']`
counts the split summary. `evaluate.py` concatenates `rejected` to `summary` for the judge section only, so judged
precision still counts the `no` verdicts; a snapshot without `rejected` reads as before.

## D40 — Rows the label does not give as the product's own stay, tagged

2026-12-15 · David · Side effects the label ties to another product, a component alone, a class or a combination only
(Kyinsu's semaglutide-alone rows, Afstyla anaphylaxis, Keytruda febrile neutropenia) stay summary rows with an
`attribution` field (`product`, `combination`, `component`, `other_product`, `class`). The default filter for consumers
is `attribution = product`. Preferred to a separate table: one table, and the same rule as scoping regimens rather than
dropping them. Design: `design/2026-12-15-part-a-summary-design.md`.

## D41 — The headline never comes from a severity-restricted rate

2026-12-15 · David · `frequencyCategory` means the drug's own rate across all grades. Grade 3–4, serious or severe
rates are rate entries with `severityScope`; an event with only such rates (Keytruda lymphocytes decreased, 9.9%
Grade 3–4 alone) has no headline. A floor would often understate the all-grades rate and mixes two meanings in one
column.

## D42 — Part A labels contexts in a step of its own

2026-12-15 · David · Regimen type and partners, main regimen, attribution, severity scope and the subset and comparator
tests become columns of `contexts`, each set by one function, before the summary votes (approach B). Preferred to
extending `summary_frame` in place, because the rules interact (Keytruda's unstated-context vote, Thalidomide's syncope
fallback) and each must be tested alone.

## D43 — Regimen rules

2026-12-15 · David · As in the backlog's "Regimens" item: structure the treatment; with drug-alone data the headline
comes from it; without, the label's main regimen (read from the label, not counted) is the drug's rate; any other
regimen keeps its band scoped by `frequencyCategoryRegimen`; a product-level `studiedWith` holds the main regimen.

## D44 — Joined terms stay split; the label's wording and a shared-rate flag travel with them

2026-12-16 · David · From Ines's review ("nausea/vomiting (73%)" gives nausea 73% and vomiting 73%). In the full
run 478 products have a joined pair, 324 distinct pairs (nausea/vomiting 45 products, asthenia/fatigue 25,
SJS/TEN 24). MedDRA lists the halves as separate preferred terms, and OnSIDES's EU and UK annotators split them
(nausea/vomiting → Nausea + Vomiting in 8 of 8 clean EU cases), as does the gold. So the rows stay split. Each
context keeps the term as the label wrote it, and a flag says its rate is shared by the joined terms; the summary
entry carries the flag, so the rate is not read as the rate of one term alone. No row for the joint term. Synonym
pairs (weight decreased/weight loss) collapse in mapping. Grouped terms (ILD/pneumonitis, SJS/TEN) follow the same
rule for now. Replaces the backlog's "whole term as a grouping" proposal for compound table terms.

## D45 — Formerly authorised EMA medicines are in scope

2026-12-16 · David · From Ines's review: for safety, a withdrawn medicine's label matters most, and the intake kept
only `medicine_status == 'Authorised'`. On 2026-12-10, 412 non-authorised human medicines still list a
product-information PDF (409 in English). In scope from the next extraction: the 384 that were once authorised
(withdrawn 330, lapsed 26, expired 17, revoked 10, suspended 1). Left out: the 28 never authorised (application
withdrawn 24, refused 4), whose document is not an approved label *(controller's call)*. Each product keeps
`medicineStatus`, its authorisation date and its end date, through to the summary. Three gold labels come back
(Olanzapine Apotex and Sustiva, withdrawn; Docetaxel Mylan 002317, lapsed). EMA gives no withdrawal reason (210 of
the 412 share an active substance with an authorised product; many withdrawals are commercial); telling safety
withdrawals apart needs another source and is not part of this decision. Cost, about 1,850 units at plan 1's rate:
roughly $13 extraction plus the judge, so the run needs approval under D21.

## D46 — The unstated headline vote is decided per table block

2026-12-16 · controller, on David's "fix this next" · The first full Part A run lost 5,355 headlines against the
run before it: on drug-alone labels a context with no stated regimen could not vote when the event had a combination
context anywhere in the label (Isentress 9 → 199 product rows without a headline). The vote is now decided per
block: the "Table N" `tableLocation` names, on its SmPC, else the page. An unstated context votes unless its block
holds a won combination context of the product and no drug-alone context. "X alone or in combination with …" is
typed `pooled`. Lost headlines fell to 4,173 (4,102 after the rerun's re-typing), Isentress to 8. Two looser rules
(a count majority, 2,495 lost; the majority on pages only, 2,777) each leaked a combination band as the drug's own
in 4 of 40 sampled rows (10%, twice the 1-in-20 bar), all from combination tables `tableLocation` does not name. A
wrong headline is worse than a missing one, and the band stays an entry, so the stricter rule stays; about 1,700 rows
(about 85% right by the sample) wait for table captions read from the page text (backlog).
`research/2026-12-16-part-a-rebuild.md`.

## D47 — The Part A rerun sends no new judge requests

2026-12-16 · controller · The rerun after D46 set `max_judge` 0 (and `max_compute` 400) for `side_effects_ema`, for that one run only; the
standing values (`max_compute` 38000, `max_judge` 2000) are restored at merge (D48). Stored verdicts are reused,
no new row is judged. The sample run ($4.67) and the first full run ($12.84) had taken the plan to about $17.7 of
David's $20. The rerun cost $0.44. Cost: rows whose judge text changed go unjudged, and the judge's sample group
shrank from 349 to 103 judged rows, so the weighted judge precision (0.970 against 0.982) rests on a small sample;
settling it takes about $2.7 more (David's decision, `research/2026-12-16-part-a-rebuild.md`).

## D48 — Part A accepted with both gates narrowly failing

2026-12-17 · David · Part A is accepted although two gates missed by a hair:

- Gold reactions-only precision 0.8455 against 0.8505 (D40 class/other_product rows; recall +0.033; without them
  0.8497).
- Weighted judge precision 0.979 (95% 0.971–0.986) on a fresh 350-row sample against 0.982 (difference −0.003, 95%
  −0.013 to +0.007; fresh rows alone 0.994).

`research/2026-12-16-part-a-rebuild.md`.

## D49 — A quote that misses its event is widened to one sentence or one table row

2026-12-17 · David (Part B design), controller rulings in review · When an extraction's quote does not name its event,
grounding looks for the one sentence or one table row of the page that holds both the event and the quote. That
passage replaces the quote, and the context carries `quoteWidened`. The match is strict: the quote's normalised tokens
must occur in the passage as one contiguous run, or as one run of whitespace-squashed text anchored at word and digit
edges. A looser word-set match accepted 2 wrong passages in 10. Two passages are never joined.

The summary sets `quoteWidened` when every context of a row is widened, and the judge samples those rows as a stratum
of their own.

On the full run, 7,225 contexts and 167 rows are widened. A reader found 0 wrong in 40, and the judge 19 yes in 25.
`research/2026-12-17-part-b-rebuild.md`.

## D50 — The block split and the stated-table-band headline rules are dropped

2026-12-17 · controller, per plan B's own remedy · Part B was to bring back two headline rules:
- a combination table block split from the drug-alone rows on the same page;
- a band stated in a table preferred to one derived from a prose percentage.

The leak sample read 3 combination bands taken as the drug's own in 40 rows, against a bar of 2:
- Cabometyx: a continuation page of the combination's Table 3;
- Libtayo: column groups. This one was already in Part A.

Both rules and their code were removed. The headline block is Part A's again (D46): the named table, else the page.

Part B keeps what the rules carried with them:
- scoped entries take their own band;
- 0% has no band;
- the other-attribution rows (D52).

**Cost:** about 790 headlines that Part A also lacked stay missing, among them Rybelsus' six p9 headlines and Kalydeco
dizziness.

Plan C rebuilds both rules on structured tables (captions and column headers), and reruns the leak sample.

## D51 — The readers' voting rules that shipped, and shadowing by agreement

2026-12-17 · controller rulings (Part B Tasks 3, 4, 9, 12a) · Three label rules from Part A's readers ship.

- **Shadowing.** An `unstated` table context is shadowed by a typed column context on the same product, SmPC, page and
  `variantKey`, and does not vote. Three conditions must all hold:
  - the typed context states a rate for a side effect;
  - it is not negated or placebo-only (C5);
  - its agreement is at least the unstated context's own.

  The agreement condition came after run 1 (12a). There, a typed reading by 1 run of 3 shadowed 2-of-3 unstated
  readings: 84 of Thiotepa Riemser's rows moved to combination, and 443 rows across the table. A minority run's typing
  does not overrule the majority, which is the voting rule everywhere else.
- **Own-substance main regimen (C2).** On a label whose `studiedWithPartners` are all its own substances, a combination
  whose partners are all own substances is the main regimen. Kaftrio with ivacaftor is `product`.
- **Bands of scoped entries.** A scoped entry takes the band of its own percentage, and a 0% rate has no band.

## D52 — A row whose stated rates all belong elsewhere leaves `product`

2026-12-17 · controller ruling (Part B Task 4) · A `product` row becomes `class`, `component` or `other_product` when
every context in the row that states a rate is of those attributions. Comparators are aside, and the band or percent
may be of any severity. A row with any rate of its own stays `product`. Afstyla's anaphylaxis, stated only in the
factor VIII class paragraph, is `class`.

## D53 — Entry keys carry the rate, the study and an `outvoted` flag

2026-12-17 · David (Part B design), controller ruling C1 · Rate entries merge on normalised population and treatment
keys (`terms.population_key`, `treatment_key`). Each entry also carries:
- `study`, when its quote names one;
- `outvoted`, when only a minority of runs read it.

The key includes the rate: two different rates (the percent, else the band) never share an entry. That is the "no
rate lost" invariant, and the first full check broke it 32 times without this rule.

On the full run, 463 entries carry a study and 1,176 are outvoted. No Part A rate is lost. Entries per row go from
1.315 to 1.294.

Each product also carries the version fields `pdfSha256` and `downloadedAt`, computed while its PDF is read.

## D54 — The 4.1 indication read adds to `studiedWith` only without drug-alone data

2026-12-17 · controller (Part B Task 5, reversed in Task 12a) · One Haiku read of section 4.1 per product asks whether
the medicine is indicated only in combination, and with what. On a product without drug-alone data, a
combination-only answer adds its partners to `studiedWith`. On a product with drug-alone data, it changes nothing.

The Task 5 ruling ("studiedWith beside hasDrugAloneData changes nothing") was wrong in practice. Thiotepa Riemser and
Tepadina, the same drug, read true and false. 33 products read combination-only and have drug-alone data.

On the full run the read gave 128 true, 1,392 false and 23 null, with 3 errors at `max_tokens`. It added `studiedWith`
on 14 products.

## D55 — Term variants fold within one label and one attribution

2026-12-17 · David (Part B design), controller rulings · Within one product and one attribution, wording variants of
an event fold into one row through a `variantKey`:
- the generic laboratory form into the specific one (transaminases into ALT when the label gives only ALT);
- "severe", "serious" and "immune-mediated" prefixes into the base term.

Rules:
- **Severe or serious folds keep the variant's stated bands** as entries scoped `severe` or `serious` (12a).
  Immune-mediated folds stay at scope `all` (ruling, Task 7).
- **A folded row's canonical term is its own term's,** never the variant's (12a).
- **Folds never cross attributions** (12a). Run 1 folded Rixathon's product "severe late onset neutropenia" into a
  combination row and showed the combination's 25%. Per-attribution folds can leave a rateless remnant row beside the
  fold target (Enbrel "serious infections"), which is accepted.

Cross-label synonyms stay in plan 3. Missed variants (a "(laboratory)" suffix, "maximum transaminase (ALT or AST)") and
one wrong fold (Keytruda "immune-mediated adverse reactions" into "adverse reactions") go to plan C.

## D56 — A capped half is terminal

2026-12-17 · controller rulings C4, C4b · A unit-run whose first attempt stopped at `max_tokens` is done when both of
its half-page records are stored, each `ok` or itself failed at `max_tokens`. Part A did the same: the run is failed,
and the merge skips it. Without this, Tecvayli's p18, whose half 2 caps again, stayed pending forever, and
`max_compute` 0 aborted every rerun.

Splitting into quarters is in the backlog.

## D57 — logic_version 10 for the Part B fixes; the final rerun sends no judge requests

2026-12-17 · controller · Part B's compute bumped logic_version 8 → 9 once (Task 8), as planned. Run 1 published v9 as
`efc671f659fa-pffc5462b`.

The 12a fixes changed the compute again, so a rerun at v9 computed the same tag, and the write-once check refused it.
Nothing was written. The bump to 10 follows the write-once rule, and plan C's own bump becomes 10 → 11.

The v10 run set `max_judge` 0. The 1,100 verdicts bought by run 1 and the refused rerun are stored and reused.
- **Cost:** 459 rows whose judge record changed under 12a carry no verdict.

The standing values (`max_compute` 38000 and `max_judge` 2000; sample 200 / 600) are restored after the run.

## D58 — Part B accepted with gold percent-union precision 0.007 below Part A

2026-12-17 · controller, under David's "don't stop unless widely off" (to be confirmed by David) · On the v10 run
(`efc671f659fa-p14e16e13`) every gate passes but one:
- **OnSIDES** recall is at most 0.0009 below Part A, inside a −0.005 tolerance.
- **The judge** is at 0.9827 like for like, with a 95% interval of 0.978–0.987 that holds 0.979.
- **Gold percent-union precision is 0.9280 against 0.9350.** The cause is 2 more false positives among about 250
  percents. Both are comparator-arm contexts that widening (D49) recovered, which the contexts-based gold scorer
  counts: WC500034925 diabetes mellitus "0" is the placebo arm of a widened footnote, and WC500107728 bleeding 13.3%
  is from "apixaban vs placebo". Neither is a summary entry, and D53 plays no part. Recall on that arm is +0.0078.
  One false positive is worth about 0.004, so a −0.005 bar cannot separate two from noise.
- **Rescored with `isComparator` contexts dropped from both runs** (Part A → Part B, recall / precision):
  - percent, union (full and default): 0.7176 / 0.9531 → 0.7216 / 0.9534, ΔP +0.0002 (as scored −0.0070);
  - percent, reactions only (full and default): 0.7098 / 0.9628 → 0.7137 / 0.9630, ΔP +0.0002 (as scored −0.0037);
  - events and category, every arm: unchanged, and equal to Part A.

  Recall falls by about 0.19 on both runs, because the gold annotates comparator-arm rates; so dropping comparators is
  a reading, not the fix. OnSIDES, rescored without the rows whose every context is a comparator (90 and 92), keeps
  every arm's Δ against Part A to the fourth decimal. The scorer and `contexts` decisions are in the backlog.

The controller's own operationalisation of "widely off" was any precision drop beyond −0.005. This miss goes beyond it, so
it is flagged for David.

**Cost if wrong:** Part B merges with a small percent-precision dip that David may want reverted.
`research/2026-12-17-part-b-rebuild.md`.

## D59 — Schema and prompt v8: table structure on every context, and the drug alone recorded

2026-12-17 · David (Part C design), with Ines's review · Extraction prompt `extract_v8` adds these fields to each
context, as the page writes them:
- `table_number`, `table_caption` and `column_header`;
- `row_marks`;
- `term_as_written`, the term as printed whenever `adverse_event` differs from it.

Each page also gives two lists:
- `footnotes`, with marker, text and table number;
- `scope_statements`, with text, treatment, source and `applies_to`: a table, the `following text` or the `section`.

`treatment_description` also records the drug given alone ("capecitabine monotherapy"). A component of a fixed
combination (Akynzeo's "palonosetron alone") is never a drug-alone context. Conditions written into a term move to
the population, treatment or dose fields. The v7 revision stays pinned. On the sample, v8 costs $0.00327 per unit-run,
1.42 times v7. `research/2026-12-18-part-c-sample.md`.

## D60 — Scope statements are carried in page order; label defaults fill; provenance on every context

2026-12-17 · David (Part C design), controller rulings T6, T7 · The summary carries each scope statement over the
contexts it covers, on its page and the following ones, until a statement at the same level replaces it. Treatment
and source carry independently (T6 C2).

Precedence, nearest first:
1. the context's own text;
2. its row's footnote;
3. its column header;
4. its table's caption or lead-in;
5. a heading or following-text scope;
6. the section scope;
7. the main-regimen read;
8. section 4.1.

The last two fill a regimen and never override one that is stated. D54 still holds over them.

Every context records `treatmentFrom` and `sourceFrom`. A row that restates a structural level's scope is credited to
that level (T7 C1). A caption naming both sources gives `unspecified` (T6 C3).

## D61 — Footnote marks join to the page's footnotes in code

2026-12-17 · David (Part C design), rulings 12c · A row's marks join to the footnotes by marker and table number:
first on the page, then on the pages before and after in the same section. A null-keyed footnote off the page is
accepted from the nearest page, forward first. An "includes" footnote expands into manifestation contexts of its
parent, and a member must be a term ("fatal outcome" and "grade 3" are not). On the sample, 0.938 of marks are
resolved (bar 0.90).

## D62 — Typing precedence and what a footnote says

2026-12-17 · David (Part C design), controller rulings T7, T8 · Captions, column headers, resolved footnote texts and
scope statements are typed with the regimen typing, `regimen_type_v2` since R3. A footnote's `footnoteSays` is one of:
- `combination_only`;
- `component_alone`;
- `postmarketing`;
- `not_components`.

It sets the context's attribution or source. A footnote that says only `postmarketing` or `not_components` states no
regimen, and it is skipped in the treatment walk. Since R4 a footnote wins the treatment level only when it states a
regimen: a `combination_only` or `component_alone` reading, typed partners, a regimen word, or a substance of a fixed
combination.

## D63 — The headline counts every non-combination context (replaces D46's block rule)

2026-12-17 · Ines and David (Part C design) · Unstated, `alone` and main-regimen contexts vote for the headline.
Combination, sequence, comparator and component contexts do not.
- **Safety net:** an unstated context in a table, keyed `(smpcId, tableNumber)`, whose rated typed contexts are all
  combination follows the table.
- **No page fallback** (T8 rulings).
- The leak gate held at R4: 0 of 40.

On the sample, the 1,700-row set D46 left without a headline now has 0.869 with a product headline or a
combination-scoped band.

## D64 — Intake: formerly authorised medicines, the 31 dropped products, one document per medicine, incremental download

2026-12-17 · David (Part C design), controller ruling T1 · The EMA intake:
- keeps D45's statuses: Authorised, Withdrawn, Lapsed, Expired, Revoked and Suspended;
- adds `medicineStatus`, `authorisationDate` and `endDate`;
- strips document numbers and falls back to the EPAR slug, so the 31 dropped products join;
- accepts `_en.pdf-<n>` URLs;
- copies forward PDFs unchanged since the previous staging version, and retries failed downloads in a second pass.

**One document per medicine.** When two eligible rows resolve to one document, the row whose EPAR slug is the file's
keeps it, else the authorised one. The other row gets no document.

The 2026-12-18 intake has 1,958 labels: 1,574 authorised and 384 formerly authorised. 1,474 were copied and 484
fetched, in 71 minutes. Docetaxel Mylan 002317 is not in it: its label is filed under a never-authorised sibling.

**A never-authorised row's label goes to its slug-plus-N medicine** (Task 12j, `f8c9e49d`, a full-run prerequisite
David asked for). An eligible row with no document, whose slug is a base slug plus `-N`, takes the label of the one
ineligible row with that base slug, only when exactly one target and one donor share the base and no other row holds
the document. Each move is logged. On the 2026-12-18 manifest it recovers 2 rows, Docetaxel Mylan 002317 (from 001193)
and Vibativ 001240 (from 000864), so the Task 13 intake will have **1,960 labels**. It needs a new pis image and
intake, which copies from 2026-12-18 (`previous`, set in the final-review fix wave).

## D65 — A capped half is split into quarters; a capped quarter is terminal

2026-12-17 · Part C design, Task 4 (amends D56) · A half-page that stops at `max_tokens` is split again into quarters.
A unit-run is done when every leaf of its split tree is stored, `ok` or capped. A capped quarter is terminal. The
first-page SmPC count falls back to pdfplumber when pdfium finds no start (Pomalidomide Teva 006302). On the sample, 0
products failed, 58 of 2,181 unit-runs were capped (2.7%), and 1 was quartered.

## D66 — `regimenAmbiguous`: a table that lists several regimens gives no headline to unmarked rows

2026-12-19 · controller ruling (R3, Task 12f) · Kaftrio's and Symkevi's Table 4 lead-in names several regimens and no
column names a substance. In such a table, a marked row whose text repeats its footnote takes the footnote's regimen.
Any other row is `regimenAmbiguous`, a new Boolean context column:
- typed `pooled` from the caption;
- attributed `component` when every other listed regimen names only some of the product's substances, else
  `combination`;
- never in a headline.

Kaftrio and Kalydeco attribution is 96.6% at R3 and R4, against 76.4% at 12d. **Cost if wrong:** one schema
column.

## D67 — `parentBand`: a bandless table member shows its parent cell's band

2026-12-19 · controller (R4 S3, fix round 1) · A table member with no band of its own (a footnote "includes" member, an
"(including X)" item) carries its parent cell's band as a new context column, `parentBand`. The summary uses it only
when the row states no rate of the product's own, as a band or a percent. A parent band never overrides a row's own
percentage. The member's own `frequencyWord` stays empty.

Readers accepted the bands as the parent's. They asked that the headline say it is the parent's: 117 such rows on the
batch A labels, 24 Ibrance members, and Ines question 1. That display question is in the backlog.

## D68 — A scope naming only the product takes the main regimen, and never backs `hasDrugAloneData`

2026-12-19 · Ines (I2, 2026-12-18), refined by R4 S4a · A row, caption, heading or section text that names only the
product, its brand, or every substance ("insulin icodec/semaglutide") states the product, not a regimen. It takes the
label's main regimen at its own level:
- `alone` when `hasDrugAloneData` is true from other evidence;
- else `combination` with the read's partners (Myocet, with cyclophosphamide);
- nothing when the read is null.

Such a context never raises `hasDrugAloneData` itself. A product-only row yields to a nearer column, caption or
footnote that states a regimen.

The rule moved these rows to `product`: Qarziba 290, Paxlovid 11, Biopoin 7 and Oyavas 15. All are right by reader E.

## D69 — A caption-less table page continues the last table opened

2026-12-19 · controller (R4 S1) · A page with no caption continues the table opened last in page order: an earlier
page's table opens at the top of the page, and a new table opens where the page first prints its number. Before, an
unplaced quote at the page end let Table 1 win. When runs disagree on `tableNumber`, the table whose caption is nearest
before the context wins. Revlimid p30–32 now continue Table 2: 147 of 148 rows are right.

## D70 — A context that states nothing cannot make a row `product` beside stated combination contexts

2026-12-19 · controller (R4 S2) · A `product` context that is `unstated` with no `treatmentFrom` is muted: it gives
entries but no vote, when either:
- its cell (same page, table and row) has a caption-typed combination context; or
- every rate-stating context of its row is `combination`.

The row stays `combination`. D54 holds.

## D71 — No headline from a combination band when the row has a drug-alone context

2026-12-19 · controller (R4 S3) · On a label with drug-alone data, a product row with a `product` or `alone` context
takes no combination fallback: its headline is null rather than a partner table's band. Revlimid's combination
headlines went from 9 to 0, Opdivo's from 11 to 0, and Sprycel's decreased appetite is `common` from its own table.

## D72 — Term spelling variants merge on `termCanonical` before rows group

2026-12-19 · controller (R4 S5, deviation accepted) · Before rows group, the event key merges:
- leuco/leuko and poenia/penia spellings;
- abbreviation plurals (MDSs);
- "syndromes" with its singular;
- "(including …)" and "(incl. …)" suffixes, which `termAsWritten` keeps;
- "tumour flare reaction" with "tumour flare".

The design's guard against merging terms that ground to different EFO ids is not built, because the step has no EFO
ids. The merge keys on `termCanonical`, which keeps distinct canonical terms apart. **Cost if wrong:** judge verdicts
lost on merged rows, which the judge gate would show.

## D73 — The scope gate is scored on the regimen; the level is reported

2026-12-19 · David approved with R3 ("Go again with your recommendation") · The readers' scope gate (95%) counts a
context right when the regimen the label states for it is carried. Whether `treatmentFrom` names the right level is
reported but not gated. The model often writes the stating sentence into `headingText`, so a strict reading fails on
provenance with no summary cost: Ultibro 0 of 40, Kalydeco about 27 of 50. At R4: 395 of 413 = 95.6% on regimen.
Strictly, batch B is about 138 of 210.

## D74 — The Part C sample is accepted on David's bar readings; the full run is requested

2026-12-20 · controller, on David's bar readings of 2026-12-18 and 2026-12-19 · After R4 (snapshot
`3c6af1d4089c-p45779531`, logic 14) the sample's reader gates and rule-level gates pass. Under David's readings:
- `tableNumber` counts numbered tables only (0.981);
- a combination-scoped band counts as recovered in the 1,700-row set (0.869);
- Revlimid's combination tables are accepted under D46 once the readers confirm them. They did: 147 of 148.

Still failing:
- OnSIDES default-arm recall with Revlimid: 0.692 against 0.765. Without Revlimid it is 0.808, level with A.
- The concept arms without Revlimid, −0.016 and −0.012, from Akynzeo's components.
- Gold events and percent precision, which are extraction-level and wait for the deferred v9.
- The judge and Tecentriq recall, which were not measured.

All these go to David with the full-run request. Plan C spent $9.89 of $15. **Cost if wrong:** a full run whose
concept-arm or gold-precision shortfall David would not accept. `research/2026-12-18-part-c-sample.md`.

## D75 — D41 stands: a severity-restricted band never sets the headline; the R3 4c severity floor is withdrawn

2026-12-20 · controller, on the final whole-branch review (I1) · R3's Q8 4c (12f) let a grade 3–4 or other
severity-restricted band replace a "not known" headline, as a floor for all grades. That contradicted D41, which no
later decision amended, and the 12f ruling "the severity-column exclusion holds". Reader E marked its Revlimid herpes
zoster `common` wrong at R4. The floor is withdrawn. A "not known" headline gives way only to a band derived from the
product's own all-grade percentage, which D41 allows. Severity-restricted rates stay rate entries with their
`severityScope`. Rules only, logic_version 15 → 16. **Cost if wrong:** a few "not known" or bandless rows where only a
severity column states a band.
