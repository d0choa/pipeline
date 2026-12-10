# Prior art and benchmark datasets

Research note, 2026-12-10. Covers SIDER 4.1, OnSIDES, TAC 2017 ADR / SPL-ADR-200db, and
other label ADR corpora. For each one: method, coverage, format, licence, what it can
benchmark, and how to align it to our EMA and FDA labels.

**Evidence markers.** **[V]** means I opened the data or file myself. The download sits
under `work/side-effects/raw/<source>/` and the script under `work/side-effects/scripts/`.
**[P]** means a paper or web page claims it; the URL is given. **[S]** means it comes
from search snippets or summaries only.

## Summary table

| | SIDER 4.1 | OnSIDES v3.1.1 | TAC 2017 / SPL-ADR-200db | OnSIDES-ANNOT EU |
| --- | --- | --- | --- | --- |
| Built by | MedDRA dictionary + rules | MedDRA string match + PubMedBERT | manual annotation | manual review of string matches |
| Labels | 27,336 (2006–2014, mostly US) | 41,119 (US 35,340, EU 1,021, UK 2,874, JP 1,884), April 2026 | 200 FDA SPLs (101 train, 99 test), 2017 | 200 EMA SmPCs (§4.8) |
| Frequency | yes, 59,542 drug–PT pairs; placebo flagged | no | no (placebo is negated) | no |
| Severity / context | no | no | Severity, Factor, Negation, DrugClass, Animal + relations | no |
| Vocabulary | MedDRA 16.1 LLT/PT via UMLS CUI | MedDRA PT + LLT | MedDRA 18.1 LLT/PT + UMLS CUI | MedDRA PT |
| Drug key | STITCH/PubChem CID, ATC | RxNorm ingredient; label: SPL set id.version, EMEA/H/C number | brand name (XML); SPL set id (OSF) | lowercase product name |
| Licence | CC BY-SA 4.0 (MedDRA terms) | data CC BY 4.0, code and model MIT | CC0 (OSF); none stated on the TAC page | CC BY 4.0 (part of the OnSIDES release) |

## 1. SIDER 4.1

**Source.** Kuhn et al., NAR 2016, https://pmc.ncbi.nlm.nih.gov/articles/PMC4702794/ .
Downloads are at https://sideeffects.embl.de/download/ ; local copies in
`work/side-effects/raw/sider/`.

**Method [P, paper "Data collection and quality control"]**
- *Parsing.* SPL XML is parsed directly. PDF-only labels are converted to HTML. Section
  headings are found by formatting heuristics, and a stop-title list ends the ADR section.
- *Dictionary.* NER uses UMLS 2014AA synonyms of MedDRA 16.1 terms. It is filtered by
  semantic type and a manual exclusion list, and every name with 100 or more hits was
  checked by hand.
- *Negation.* Sentences with negation or speculation are dropped.
- *Indications.* An ADR-section term is discarded if it is an indication on any label of
  the same drug (Stanford dependency rules). This filter does not apply to frequency tables.
- *Frequencies.* Taken from tables and from text patterns ("frequent: …", "headache
  (12%)"). The table header decides drug vs placebo, and a heuristic drops
  discontinuation tables.
- *Evaluation.* No precision or recall is reported. 20% of pairs overlap drugs.com.

**Coverage [V, `scripts/sider_stats.py`]**
- `meddra_all_se`:
  - 309,849 rows covering 1,430 drugs (STITCH flat CIDs).
  - 145,321 drug–PT pairs over 4,251 distinct PTs. The paper's figure is 140,064 pairs.
- `meddra_freq`:
  - 291,632 rows covering 968 drugs; 59,542 drug–PT pairs have a frequency.
  - 37,900 rows are placebo rows.
  - 195,980 rows are percentages, including ranges such as "8-10%".
  - The rest are words: postmarketing 41,655, infrequent 13,089, rare 12,600,
    uncommon 10,054, common 9,178, very rare 3,564, frequent 3,069, very common 2,395.
  - Each row has lower and upper bounds, and one drug–effect can have several
    frequencies (README).
- `meddra_all_label_se` has 4,753,141 rows over 27,336 labels. By source prefix:
  - `prescription/`: 19,865. File names are `YYYYMMDD_<SPL setid>.zip`, i.e. DailyMed
    SPL zips dated 2006–2014, 87% of them from 2011–2014.
  - `dpdonline/` (Health Canada): 2,736.
  - `fda/` (Drugs@FDA PDFs): 1,556.
  - `aus/`: 949; `nz/`: 773; `safety/`: 753.
  - `EMA/WC500…html`: 565. These are old EMA document ids.
  - `rld/`: 74; `bccancer/`: 65.

**Formats [V, `raw/sider/README`]**
- `meddra_all_se`: STITCH flat, STITCH stereo, label CUI, LLT|PT, MedDRA CUI, name.
- `meddra_freq`: the same columns plus placebo, frequency description, lower bound and
  upper bound.
- `*_label_*`: add the source label path as a first column.
- There is no `label_mapping` file in 4.1; the URL returns 404 [V].

**Release and licence [V, download page]**
- SIDER 4.1 was released 2015-10-21 and has not been updated since.
- The download page puts the MedDRA-derived files under **CC BY-SA 4.0**, and
  drug_names/drug_atc under CC0.
- The paper notes that biobyte "handles commercial licensing of SIDER for EMBL" [P].
- BY-SA is share-alike, so anything we derive from it and redistribute inherits BY-SA.
- MedDRA term names in the files raise their own licence question (D3).

**Can benchmark**
- *Effect presence per drug.* Useful for recall on old, stable drugs. It is
  dictionary-bound and noisy, so it is not a gold standard.
- *Frequency.* The only large frequency reference, at drug level, with placebo
  separated. It could anchor checks on frequency *category* agreement (the very common
  … very rare buckets map to ranges).
- *Mapping coverage.* Effect names and UMLS CUIs give a test set for our EFO mapping.

**Alignment**
- Join on the drug, not the label. STITCH CID maps to PubChem CID and then to the
  ChEMBL molecule (UniChem).
- `prescription/` labels carry SPL set ids, so they can be paired with the *current*
  DailyMed version of the same set id. Expect drift: those labels are 12–20 years old.
- EMA `WC500…` ids are dead document ids. Map those labels by drug only.

## 2. OnSIDES

**Sources**
- Paper: Tanaka et al., Med 2025, https://pmc.ncbi.nlm.nih.gov/articles/PMC12256195/
- Code: https://github.com/tatonetti-lab/onsides
- Release used: v3.1.1 (April 2026 labels), downloaded to `raw/onsides/x/`.
- Model card: https://huggingface.co/tatonettilab/onsides-bert , saved as
  `raw/onsides/hf_README.md`.

**Pipeline**
- *Candidate matching.* An Aho–Corasick automaton finds MedDRA LLT/PT strings in the
  lowercased text, and LLTs are mapped to PTs
  [V, `raw/onsides/code/src_onsides_construct_training_data.py:195`]. Matching has no word
  boundaries, so "tic" can match inside "urticaria" (the paper's Fig 1B [P]).
- *Classifier input.* The term is replaced by `EVENT`, and the term and section are
  prepended. The window is 125 words, 12.5% before the term and 87.5% after it
  (`--method 14 --nwords 125`) [V, same file lines 13 and 72].
- *Model.* PubMedBERT fine-tuned on the 200 Demner-Fushman (TAC) labels; max length 256
  tokens [P, model card].
- *Threshold.* The data release keeps rows with `pred1 > 3.258`, a ReLU-ed logit
  [V, `code/snakemake_onsides_export_threshold.sql`; min pred1 in the release is 3.258].
  The v3.2 unified model uses per-section thresholds instead (AR 0.69, BW 0.87, WP 0.59)
  [P, model card]. No data has been released with that model yet [P, v3.2.1 release
  notes].
- *Tables, US.* Tables go through the same text path [P].
- *EU.* The pipeline scrapes the EPAR page, downloads the product-information PDF,
  runs `pdftotext -raw`, and cuts the text between regex "4.8 Undesirable" and
  "4.9 Overdose". It strips punctuation, so "≥1/10" is lost
  [V, `code/snakemake_eu_parse_Snakefile`, `snakemake_eu_download_Snakefile`].
- *EU, UK and JP tables.* The paper says these use exact string matching [P]. In v3.1.1
  the EU and UK rows are `match_method=PMB` (BERT) and JP rows are `SM` [V].
- *JP.* Free text is machine-translated with GPT-4 [P].

**Evaluation**
- *Paper.* AR F1 0.90, AUROC 0.92, AUPR 0.95 on TAC, scored with the TAC evaluation
  scripts [P]. A subagent could read only part of the methods, so the exact
  micro/macro rule is not confirmed.
- *Model card.*
  - Held-out 10% of the TAC labels: AR F1 0.942.
  - **Independent 30 FDA labels: AR F1 0.847, BW 0.736, WP 0.756.**
  - TAC F1 89.87.
  - That 30-label set is not in the public repo tree [V, `raw/onsides/repo_tree.txt`].
- *Takeaway.* TAC-trained scores overstate quality on new labels by about 10 F1 points.

**Schema and counts in v3.1.1 [V, `x/schema/sqlite.sql`, `scripts/onsides_stats.py`]**
- `product_label(label_id, source, source_product_name, source_product_id,
  source_label_url)`.
  - US `source_product_id` is `<setid>.<version>`.
  - EU `source_product_id` is `EMEA/H/C/NNNNNN` with the EPAR URL. There is no
    document date.
  - UK uses the EMC product number, JP the JAPIC code.
- `product_adverse_effect(product_label_id, effect_id, label_section AR|BW|WP|NA,
  effect_meddra_id, match_method PMB|SM, pred0, pred1)`. It has 6,928,666 rows.
- *Rows are heavily duplicated.* There are only 1,235,321 distinct
  (label, term, section) rows:
  - US 955k, JP 173k, UK 69k, EU 37.6k.
  - Multiplicity runs 1–12 or more; one label has 208 rows for 12 effects.
  - Deduplicate before any comparison.
- *Term levels.* Effects mix levels: US is 61% PT and 39% LLT. Roll up to PT first.
- *Drugs.* Labels map to RxNorm through `product_to_rxnorm` →
  `vocab_rxnorm_ingredient_to_product` → `vocab_rxnorm_ingredient`. Every label maps.
  Distinct ingredient sets: US 1,435, EU 744, UK 748, JP 265.
- *Other files.* `high_confidence.csv` has 342 ingredient–PT pairs. The
  `vocab_meddra_adverse_effect` table has 6,423 terms.
- *No frequency, severity or offsets* anywhere in the release.

**EMA coverage**
- 1,021 EMA products made it into the database [V], out of 1,782 parsed [P, release
  notes].
- So about 43% of centrally authorised SmPCs parsed are missing, presumably those where
  the 4.8–4.9 regex failed or no term passed the threshold. This is an inference.

**Annotations shipped in the release [V, `x/annotations/`]**
- Demner-Fushman train and test (re-sectioned).
- *EU:* 200 SmPC §4.8, 25,462 mentions, 11,572 label–PT pairs.
  - Each mention is `[string, string, PT id, PT, PT id, offset, length]`.
  - Labels are keyed by lowercase product name only; 125 of 200 match a v3.1.1 EU
    product name.
  - Annotations include generic terms such as "adverse reaction" → PT Adverse reaction,
    which suggests review of string matches rather than free annotation.
  - Text is lowercased `pdftotext` output with broken words ("dysg eusia").
  - The README says it is "not validated by a medical professional".
- *UK and JP:* 200 each.
- *US pediatric:* 200.

**Licence [V, `raw/onsides/repo_LICENSE-DATA`, HF card, `gh repo view`]**
- Data, including annotations, is CC BY 4.0. Code is MIT. The model is MIT; it was
  published on Hugging Face on 2026-08-04.

**Can benchmark**
- *Effect presence per label.* Largest coverage, current labels, both FDA and EMA.
  Report agreement, not accuracy: precision against it is capped by its own about
  0.85 F1.
- *Mapping coverage.* Its MedDRA vocabulary limits recall, so effects we find that it
  lacks are expected.
- *Not* frequency, severity or context.

**Alignment**
- *FDA.* Join on SPL set id + version. If our label version differs, fall back to
  set id, then to RxNorm ingredient → ChEMBL.
- *EMA.* Join on the EMEA/H/C product number. This is the key the EMA EPAR JSON report
  carries. OnSIDES holds no SmPC revision date, so record our document date and accept
  drift (April 2026 snapshot).

## 3. TAC 2017 ADR track and SPL-ADR-200db

**Sources**
- Overview: https://tac.nist.gov/publications/2017/additional.papers/TAC2017.ADR_overview.proceedings.pdf ,
  text at `raw/tac2017/overview.txt`.
- Track page: https://bionlp.nlm.nih.gov/tac2017adversereactions/
- Guidelines: `raw/tac2017/guidelines.txt`.
- OSF projects: https://osf.io/6h9q4/ (train, brat), https://osf.io/n84w3/ (test, brat),
  https://osf.io/9hsxq/ (mappings). Downloaded to `raw/osf/`.
- Dataset paper: Demner-Fushman et al., Sci Data 2018,
  https://pmc.ncbi.nlm.nih.gov/articles/PMC5789866 [P].

**Scheme [P, overview "Data"]**
- *Mentions.*
  - AdverseReaction, the FDA definition.
  - Severity, qualitative or grades such as "Grade 3-4" or "3×ULN".
  - Factor: hedges, the **placebo arm**, sub-populations such as pregnancy.
  - DrugClass, Negation, Animal.
  - Modifiers are annotated only when they are in a relation.
- *Relations.*
  - Negated: Negation or Factor.
  - Hypothetical: Animal, DrugClass or Factor.
  - Effect: Severity.
- *Placebo.* ARs in placebo arms are annotated as Negated by a "placebo" Factor
  [V, guidelines.txt l.165].
- *Sections.* Adverse Reactions, Warnings and Precautions, Boxed Warning.
- *Normalisation.* Each unique positive AR string gets MedDRA 18.1 LLT and PT. Flags are
  underspecified, HLT, HLGT and unmapped. MedDRA MSSO reviewed the hard mappings.
- *Frequencies are not annotated.*

**Counts [V, `scripts/tac_stats.py` on `train_xml`, `gold_xml`; they match overview Table 1]**

| | train | test |
| --- | --- | --- |
| labels | 101 | 99 |
| sections (AR / WP / BW) | 101 / 100 / 38 | 99 / 97 / 41 |
| AdverseReaction mentions | 13,795 | 12,693 |
| Severity / Factor / Negation / DrugClass / Animal | 934 / 602 / 98 / 249 / 44 | 947 / 562 / 173 / 164 / 86 |
| Effect / Hypothetical / Negated | 1,454 / 1,611 / 163 | 1,181 / 1,486 / 288 |
| unique reactions / label–PT pairs | 7,038 / 5,882 | 6,343 / 5,185 |
| unmapped / underspecified | 47 / 48 | 18 / 50 |

**Format and tables [V]**
- The XML holds `<Label drug=…>` → `Section` text → `Mention` (section, type, char
  offset, len, str) → `Relation` → `Reaction` with `Normalization` (meddra_pt/id,
  meddra_llt/id, flag).
- Labels are keyed by **brand name only**.
- Tables are flattened to text and their numbers run together. For example, EGRIFTA
  reads "Carpal tunnel syndrome 4.84.21.5", where the original has 4.8 / 4.2 / 1.5.
  - Table terms *are* annotated as ADRs.
  - Table *frequencies* cannot be recovered from the text.
- OSF `FinalReferenceStandard200Labels.csv` has 14,487 rows:
  - Fields: **SPL set id**, drug name, section LOINC (34084-4, 43685-7, 34066-1), PT, PT
    id, LLT, LLT id, matching string, **UMLS CUI**, flags.
  - It covers 200 set ids.
  - Flags: DrugClass 523, Animal 103, duplicate 168, underspecified 71, unmapped 34.
  - [V, `raw/osf/README`]

**Best scores [P, overview Tables 5–10]**

| Task | Best | F1 |
| --- | --- | --- |
| 1. Mentions | UTH-CCB | 82.48 micro; AR type 85.2 |
| 2. Relations | UTH-CCB | 49.00 micro; Effect 55.0, Hypothetical 55.2, Negated 44.8 |
| 3. Unique positive ADR strings per label | UTH-CCB | 82.19 macro |
| 4. MedDRA PTs per label | UTH-CCB | 85.33 macro (P 83.0, R 89.1) |

- Task 4, the primary task, is macro-F1 over labels on unique PT sets.
- Later results on the same metric: OnSIDES 89.87 [P, model card]. GPT-4 zero-shot is
  reported as matching or beating the state of the art [S, Gisladottir et al., Drug
  Safety 2025, https://link.springer.com/article/10.1007/s40264-025-01594-x].

**Licence and terms**
- The OSF projects are **CC0 1.0** (2017/2018) [V, OSF API
  `licenses/563c1cf88c5e4a3877f9e96c`].
- The TAC page states no licence, and asks track participants not to use other labels [P].
- MedDRA names and ids appear in the files.

**Can benchmark**
- *Effect presence per label.* Gold, with exact sections. Use Task 3 (strings) to score
  extraction before mapping (D2). Use Task 4 only as a cross-check, through MedDRA→EFO,
  or score on UMLS CUIs.
- *Context.* Negation, hypothetical/class effects, animal findings, placebo, severity
  phrases. This is the only gold set for these.
- *Not* frequency.

**Alignment**
- Run our extractor on the TAC XML section text itself. That is the exact annotated
  text, so no version drift. Expect a format penalty from the flattened tables.
- To test the FDA SPL path, take the set id from OSF and fetch the 2017 SPL version
  from DailyMed history. The version is not in the files, so pick by date.

## 4. Other corpora and LLM-era work

All from a web survey subagent. Each is [P] for page or abstract checks or [S] for
snippets, as marked.

- **PVLens** (Painter, Powell, Bate, arXiv 2025, https://arxiv.org/abs/2503.20639) [P]
  - SPL → MedDRA extraction with expert review.
  - 97-label gold set: F1 0.882, P 0.799, R 0.983.
  - No public data.
- **SIDEKICK** (Hoehndorf lab, arXiv 2026, https://arxiv.org/abs/2602.19183 ; data
  https://sidekick.bio2vec.net/ ; code
  https://github.com/bio-ontology-research-group/sidekick) [P]
  - LLM + Graph-RAG over more than 50k SPLs.
  - Maps ADRs, indications and contraindications to **HPO, MONDO and RxNorm**, as RDF.
  - The closest analogue to our EFO design.
  - No frequency found in the abstract.
- **EU time-indexed SmPC set** (Kefala et al., arXiv 2026, https://arxiv.org/abs/2603.26544) [P]
  - DeepSeek V3 over §4.8 of 17,763 SmPC versions from 1,513 centrally authorised
    products, 1995–2025.
  - 125,026 drug–AE pairs.
  - Frequency, vocabulary and data release are unclear. A comparison point for EMA
    coverage, not a gold standard.
- **AskFDALabel** (FDA NCTR, Drug Safety 2025,
  https://link.springer.com/article/10.1007/s40264-025-01520-1) [S]
  - RAG over FDA labels with cited evidence. AE annotation F1 0.911.
  - Data availability unknown.
- **Shen & Spruit 2021** (https://mdpi.com/2076-3417/11/6/2663 ; code
  https://github.com/ianshan0915/ade-extraction) [P]
  - Rule-based extraction of **ADR + SmPC frequency category** from UK eMC §4.8,
    647 medicines.
  - Manual review of 37 medicines: R 0.99, P about 0.93.
  - The best pre-LLM SmPC frequency baseline. No public gold set.
- **Ancuceanu et al. 2026** (https://ami.info.umfcluj.ro/index.php/AMI/article/view/1283) [S]
  - Parses EMA SmPC tables with an ordinal 0–6 frequency scale.
  - Small scope.
- **Eiermann et al., MIE 2022** (https://ebooks.iospress.nl/pdf/doi/10.3233/SHTI220499) [P]
  - Swedish SmPC ADR tables, 5 table layouts.
  - No public data.
- **ADReCS v3.3** (https://bioinf.xmu.edu.cn/ADReCS) [P/S]
  - Severity and frequency come from FAERS, not labels.
  - No licence stated.
- **Not label corpora:** n2c2 2018 (EHR), the ADE corpus (case reports), CADEC and
  PsyTAR (social media).

No public gold standard exists for **SmPC §4.8 frequency categories** or for
**label ADR → EFO/HPO** mapping [S, survey finding].

## What each dataset can benchmark

| Measure | Best reference | Notes |
| --- | --- | --- |
| Effect presence, FDA | TAC test (99 labels), score on Task 3 strings | gold; old labels; flattened tables |
| Effect presence, EMA | OnSIDES-ANNOT EU (200) | semi-gold; weak keys; PDF text |
| Effect presence at scale | OnSIDES v3.1.1 (US + EU) | agreement only; dedupe; PT roll-up |
| Frequency | SIDER `meddra_freq` (drug level) | 2006–2014 labels, mostly US; no EMA gold |
| Severity / negation / placebo / class | TAC relations | only gold set |
| Mapping coverage | TAC/OSF CUIs + SIDER CUIs, OnSIDES MedDRA terms | test EFO mapping via UMLS xrefs |

## Implications for design

1. **Build a small EMA frequency gold set.** None exists. Sources: the 12 curated labels
   in `safety2.zip`, plus about 30–50 EMA SmPCs annotated for effect × frequency category
   from the 4.8 tables. Use HTML or structured text, not `pdftotext`. This is the gating
   benchmark for the frequency requirement.
2. **Score extraction on strings and CUIs, not MedDRA.** Use TAC Task 3 (macro-F1 over
   labels) as the primary FDA presence metric, with UTH-CCB 82.2 as the floor to beat.
   Compare mapping separately using OSF UMLS CUIs ↔ EFO xrefs. This keeps D2 and D3
   intact.
3. **Treat OnSIDES as a coverage comparator, not truth.**
   - Deduplicate to (label, PT, section) first: the release has 6.9M rows but 1.24M
     distinct.
   - Roll LLTs up to PTs.
   - Its independent F1 is about 0.85, so disagreements need an LLM judge or manual
     adjudication.
4. **Key everything to label identity and date.**
   - FDA: SPL set id + version + effective date.
   - EMA: EMEA/H/C number + SmPC revision date.
   - All the benchmarks key this way (OnSIDES, OSF) or can be mapped to it.
   - Benchmarks are snapshots, so agreement must be scored against the matching label
     version or with drift accepted explicitly.
5. **Model placebo, negation, class and animal effects in the output schema.** TAC can
   test these. SIDER shows placebo frequencies are common: 37,900 of 291,632 frequency
   rows. Dropping them silently would inflate false positives.
6. **Keep table cells as first-class evidence.** TAC's flattened tables and OnSIDES's
   punctuation stripping both destroy frequencies. Our provenance unit should include
   table row and column.
7. **Licences.**
   - OnSIDES data is CC BY and the OSF/TAC gold is CC0, so both are fine to benchmark
     against and to cite.
   - SIDER is CC BY-SA. Use it for evaluation only and do not ship derived data.
   - MedDRA names inside all of them stay internal to evaluation.

## Questions for David

1. Can we spend annotation time (yours or a curator's) on an EMA §4.8 frequency gold set
   of about 30–50 labels? Or should `safety2.zip`'s 12 labels plus an LLM judge be the
   frequency benchmark for the MVP?
2. For agreement with OnSIDES and TAC we need MedDRA PT → EFO (or UMLS CUI → EFO). Is
   using MedDRA ids *inside evaluation only* acceptable under D3?
3. Is SIDER's CC BY-SA acceptable for internal benchmarking? Brief says "licensed"; the
   download page says BY-SA 4.0, with commercial licensing via biobyte.
4. Should the FDA benchmark use the TAC XML text (exact, 2017) or current DailyMed SPLs
   for the same set ids (realistic, but drifted)? I suggest both: TAC text for the score,
   current SPLs for the pipeline smoke test.
5. Is SIDEKICK (HPO/MONDO-mapped, LLM-based) worth a closer look as the nearest
   competitor? It may also offer reusable mappings.
