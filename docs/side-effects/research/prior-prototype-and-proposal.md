# The earlier prototype (safety2) and the proposal

Research note, 2026-12-10. Sources: `gs://side_effects_staging/inputs/` (`safety/safety.tar.gz`,
`proposal/OTAR3098_…Aug 2025.pdf`, `sider2/sider2.zip`). Working copies in
`work/side-effects/raw/{safety2_archive,proposal,sider2_code}/` (git-ignored).

## safety2 prototype (Ines Smit; last commit 2026-12-10)

**What it does** (`README.md`, `src/safety2/`):

- EMA product-information PDFs → parse to a section tree → **first** section 4.8 only
  (later 4.8s belong to other SmPCs in the same PDF and are skipped).
- Chunking strategies compared; `ema_headings` wins: split at the 4.8 subheadings
  (summary, tabulated list, selected reactions), max 3,000 characters, falling back to
  length splitting when the "Tabulated list" heading is missing.
- OpenAI Responses API with structured output, one call per chunk, merged per label.
  Models `gpt-5.4-nano` and `gpt-5.6-luna`. Not batched.
- Schema (`adverse_event_schema.py`): each adverse event with one or more contexts:
  `frequency_percent`, `frequency_prefix`, `frequency_word` (only if stated),
  `severity`, `dose`, `dose_unit`, `treatment_description`, `table_location`,
  `evidence_quote`. A separate context per column, grade, dose or group.
- Named runs that resume and refuse mixed settings; a parse cache shared across runs.
- Exact-match evaluation (`evaluation/exact.py`): AE name sets, and frequency tuples
  (AE, prefix, number, word) that match only when all four agree; miss reasons
  categorised; macro and pooled.
- Post-hoc OnToma mapping to the OT disease index and ChEMBL (`map_run.py`,
  `mapping/`); an HTML viewer with a frequency heatmap.
- TAC/XML path exists in `main.py` but no longer evaluates.
- Design specs and plans in `docs/superpowers/`; reports in `docs/reports/`.

**Gold standard** (`gold_standard/`): 12 EMA labels, one CSV each, a row per AE ×
context. Columns: `adverse_event, frequency_prefix, frequency_percent, frequency_word,
severity, dose, dose_unit, treatment_description, treatment_class, patient_population,
comments`. 1,015 distinct AEs and 1,467 frequency tuples. Split: `gold_dev` 5,
`gold_test` 4 (the other 3 are in `all` only). Files are UTF-8 with a BOM. Drugs:
rivastigmine ×2, paliperidone, thalidomide, efavirenz, apixaban, docetaxel, vamorolone,
olanzapine, palbociclib, cholera vaccine, eravacycline.

**Results** (`docs/reports/2026-12-08-gold12-gpt-5.6-luna-evaluation.md`, pooled over 12):

| | Recall | Precision |
| --- | --: | --: |
| Adverse events | 0.86 | 0.79 |
| Frequencies (exact tuple) | 0.55 | 0.60 |

- Frequencies fail mostly on wrong number (30%) or wrong word (24%), on large
  multi-column tables (docetaxel 473 tuples, paliperidone 233: recall about 0.3).
- Apixaban is an outlier (AE recall 0.41, precision 0.22) from a granularity difference
  between gold and extraction.
- Known parser defect: some tables come out with the row label after its numbers, which
  shifts values onto the wrong AE (thalidomide Table 3).
- OnToma maps 815 of 1,246 predicted AE names (65%).
- Chunking comparison (9 docs, macro): `no_splitting` AE F1 0.76 / freq F1 0.57;
  `ema_headings` 0.91 / 0.72.

## Proposal (OTAR3098, Aug 2025), WP1

- WP1 is a Side Effect Resource from **drug labels and clinical-trial-associated
  publications**. The publications part (outcomes of 170k trial publications, AE
  enrichment vs placebo in ClinicalTrials.gov tables) is outside this project's brief.
- Label goals: ADRs mapped to EFO "and other relevant ontologies", **including MedDRA**
  in the proposal text (superseded by D3); drugs to ChEMBL; link to mechanisms of action
  for target-level use; metadata such as dose and route; benchmark against SIDER and
  OnSIDES; the TAC 200 labels as the starting gold.
- Named limitations of others: FDALabel has no bulk download; OnSIDES has limited
  chemical mapping and maintenance.
- Outputs feed WP3 and the Platform's Target Prioritisation "Known safety events"
  column, and must be ML-ready for partners.

## SIDER code (`sider2.zip`)

381 MB, 237 files under `sider/`. Not yet read; only needed if we reuse its frequency
or placebo rules.

## Implications for design

1. A working baseline exists on EMA: AE F1 about 0.82, frequency F1 about 0.57 on 12
   labels. The new extractor must beat it on the same gold and scorer.
2. Frequency errors concentrate in big multi-column tables. That supports table-aware
   rendering (cell ids, column headers repeated per row) over text chunks.
3. The prototype's schema and exact scorer are close to what the research recommends.
   Reuse the schema ideas and the scorer; replace parsing, the batch path and the
   provider (Claude through Google Cloud).
4. Only 4 test labels are held out. Too few to tell designs apart; any frequency claim
   needs more gold or a judge.
5. The target link (via ChEMBL mechanisms of action) is the end use. Drug → ChEMBL
   mapping quality matters as much as effect mapping.
