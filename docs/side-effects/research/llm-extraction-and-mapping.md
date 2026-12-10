# LLM extraction, confidence, evaluation and EFO mapping for label side effects

Research note, 2026-12-10. Scope: items 1–6 of the research brief (literature, confidence,
evaluation matching, reusable repo code, EFO mapping, cost), then a recommended design.

Tags: **[V]** verified by opening the data or code myself; **[R]** read on the cited page or
paper; **[I]** my inference; **[U]** claimed by a source, not verified.

Scripts: `work/side-effects/scripts/` (`llm_ar_section_sizes.py`, `llm_efo_dictionary_coverage.py`,
`ontoma_normalise_copy.py`, plus `count_obo_xrefs.py`, `ols_probe.py`, `count_oae.py`,
`inspect_ols_embeddings*.py`). Downloads: `work/side-effects/raw/{efo,hpo,oae,sider,openfda,ols4_probe,ols_embeddings,monarch_sssom,vertex_pricing}/`.

---

## 1. Literature: LLM extraction of ADRs from labels (2023–2026)

### TAC 2017 ADR track, the reference benchmark

- 200 annotated SPLs (101 train, 99 test) plus 2,109 unannotated labels. Sections: Adverse Reactions (AR),
  Warnings and Precautions (W&P), Boxed Warning (BW) [R] [slides](https://tac.nist.gov/publications/2017/presentations/TAC2017.ADR.overview.presentation.pdf),
  [data](https://bionlp.nlm.nih.gov/tac2017adversereactions/), [Sci Data 2018](https://doi.org/10.1038/sdata.2018.1).
- Mention types: AdverseReaction, Severity, Factor, DrugClass, Negation, Animal. Factor covers hedging
  and **references to the placebo arm**; DrugClass covers class effects. Relations: Negated, Hypothetical
  and Effect [R, slides].
- **No frequency annotation.** TAC cannot score frequencies [R].
- Best 2017 run (UTH_CCB run 3, a cascaded BiLSTM) [R, slides]:

| Task | Metric | Best |
| --- | --- | --- |
| T1 mention spans (exact) | micro-F1 | 82.48 |
| T2 relations | micro-F1 | 49.00 |
| T3 unique positive ADR strings per label | macro / micro F1 | 82.19 / 82.87 |
| T4 MedDRA PT per label | macro / micro F1 | 85.33 / 86.91 |

- In T3, "positive" means not Negated and not Hypothetical via Animal or DrugClass. Hypothetical via
  Factor ("may", "risk") still counts as positive [R].

### LLMs and BERT on TAC labels since 2023

| System | Model, setting | Evaluation | F1 | Source |
| --- | --- | --- | --- | --- |
| Gisladottir et al. 2025 | GPT-4-1106, zero-shot, T=0 | AR terms, strict / lenient / semantic (micro) | 0.816 / 0.898 / 0.966 | [PMC12860809](https://pmc.ncbi.nlm.nih.gov/articles/PMC12860809/) [R] |
| same | GPT-3.5 | AR, strict / semantic | 0.733 / 0.915 | same |
| same | Mixtral 8x7B; Llama (CodeLlama-34B) | AR, strict | 0.616; 0.500–0.639 | same |
| same | DeepCADRME (fine-tuned BERT) | AR, strict / semantic | 0.853 / 0.984 | same |
| same | exact MedDRA string match | AR, strict | 0.646 | same |
| AskFDALabel (FDA NCTR) 2025 | Llama 3.1-70B + RAG, whole label in 128k context | 476 TAC sections, exact / semantic | 0.827 / 0.911 | [PMC12098182](https://pmc.ncbi.nlm.nih.gov/articles/PMC12098182/) [R] |
| OnSIDES v3.2.0 (2026) | PubMedBERT over MedDRA string-match candidates | TAC gold, label level (T3-style) | 89.87 (P 85.5, R 94.7) | [repo README](https://github.com/tatonetti-lab/onsides) [R] |
| OnSIDES v3.2.0 | same | new 30-label hold-out, AR / W&P / BW | 0.847 / 0.756 / 0.736 | [HF model card](https://huggingface.co/tatonettilab/onsides-bert) [R] |
| SIDER 4.1 | rules | TAC gold | 74.36 | OnSIDES README [R] |

Notes on these scores:

- **No published Claude, GPT-4o or GPT-5 results on TAC**, and no fine-tuned-LLM results. No LLM
  results on T2 or T4 either [R, literature search].
- **The numbers are not comparable across rows.** Gisladottir scores comma-separated term sets per label
  with three matching modes. Their gold appears to include negated and hypothetical terms (116 negated and
  744 hypothetical of 3,623 distinct terms), so it is not the T3 positive-only set [R + I].
- OnSIDES's "TAC best 82.19" is the T3 macro number, so its 89.87 is T3-style [I, numbers match].
- AskFDALabel cites a "TAC SOTA 0.852" that matches no row of the TAC slides [U].
- On current labels for 188 drugs, AskFDALabel's semantic F1 fell from 0.911 to 0.859; raising the output
  budget from 1,024 to 4,096 tokens brought it back to 0.870. Part of the fall is genuine label changes
  since annotation [R].

### Other work

- **SIDEKICK** ([arXiv 2602.19183](https://arxiv.org/html/2602.19183)) [R]:
  - Gemini 2.5 Flash over more than 50k SPLs; tables flattened to pipe-delimited text.
  - Reports no extraction P/R/F1 and no frequencies. Only its HPO mapping was checked: 96.7% of 980 correct.
  - Released under CC BY 4.0.
  - Closest to our plan, and it maps to HPO.
- **PVLens** ([arXiv 2503.20639](https://arxiv.org/abs/2503.20639)): dictionary/UMLS-based, F1 0.882 on 97 SPLs [R].
- **EU time-indexed SmPC set** (DeepSeek V3; [arXiv 2603.26544](https://arxiv.org/abs/2603.26544)):
  125k drug–AE pairs from 17,763 SmPC versions, 25.5% post-marketing. The abstract gives no validation metrics [R abstract].
- **FDA.**
  - AskFDALabel (above).
  - LabelComp ([doi](https://doi.org/10.1007/s40264-024-01468-8)): RxBERT-based detection of label-version changes.
  - Elsa ([FDA press release](https://www.fda.gov/news-events/press-announcements/fda-launches-agency-wide-ai-tool-optimize-performance-american-people)):
    agency-wide, no published accuracy.
  - FDA staff may not use external LLMs for regulatory research [R, PMC12098182].
- **Frequency and tables.** I found no LLM paper that scores frequency or table extraction from labels.
  - Gisladottir lists frequency and severity as future work [R].
  - Rule-based: Lamy 2016 found tables easier than text ([doi](https://doi.org/10.3233/978-1-61499-678-1-339)) [R abstract].
  - Shen & Spruit 2021 ([Appl Sci](https://www.mdpi.com/2076-3417/11/6/2663)) [R]:
    - 647 SmPCs: 65% tabular, 22% structured text, 13% free text.
    - SOC/ADR/frequency triplets, P 0.93, R 0.99 on 37 medicines; frequency itself was not scored.
    - Main FP cause: ADRs joined by "and"/"or" and not split.
- **SIDER 4** ([NAR 2016](https://doi.org/10.1093/nar/gkv1075)): frequency for 39% of pairs, placebo
  frequency for 19% of those [R abstract].
  - Local SIDER `meddra_freq` [V]: 154,507 PT rows. 103k exact %, 51k words ("common", "rare",
    "postmarketing", ...), 628 ranges. 20,157 rows are flagged `placebo`.

### Findings by issue

| Issue | Evidence |
| --- | --- |
| Tables | Our team: AR "performed poorly due to information loss from tables" until the XML was chunked by subsection ([vault 2026-06-30](~/vault/Meetings/2026-06-30/Safety%202.0%20weekly.md)) [R]. Rule-based work finds tables easier than text. No LLM table-vs-text study. |
| Chunking and context | Precision falls as section length grows (Gisladottir) [R]. AskFDALabel moved from 4k chunks to a full 128k context [R]. The team found structured, chunked input beat one long string even with 128k context [R, vault]. |
| Negation and hypotheticals | LLM recall on negated and discontinuous terms is poor (Gisladottir) [R]. TAC encodes both; T3 drops them. |
| Class effects | TAC marks DrugClass as Hypothetical and excludes it from T3. No LLM measurement. |
| Placebo | TAC treats placebo-arm mentions as Factor. SmPC frequencies are crude incidence in the drug arm, not differences from placebo ([EU SmPC guideline](https://health.ec.europa.eu/document/download/6a043dea-7d0f-4252-947b-cef58f53d37e_en)) [R]. No LLM study. |
| Post-marketing | No LLM label study separates it. W&P and BW are the hardest sections for every system. |
| Hallucination | No measured rate on labels. GPT-4's precision is high (0.91 strict) and its recall is the weakness (0.74) [R, Gisladottir]. |
| Excipients | Team's GPT-4-mini run had false positives from excipient mentions [R, vault 2026-06-30]. |

---

## 2. Confidence without logprobs

| Signal | Literature finding | Cost |
| --- | --- | --- |
| Verbalised confidence | Better calibrated than token probabilities for RLHF models ([Tian 2023](https://arxiv.org/abs/2305.14975)) but overconfident, mostly 80–100% ([Xiong ICLR 2024](https://arxiv.org/abs/2306.13063)); weak at ranking right vs wrong (AUROC ~0.6–0.66) [R]. In clinical tasks it consistently over-estimates ([Savage 2024](https://www.medrxiv.org/content/10.1101/2024.06.06.24308399)) [R abstract]. | free |
| Self-consistency over K samples | Best black-box discriminator. Xiong: K=5 gives AUROC 73.0 vs 65.9 for verbalised; a hybrid (agreement weighted by verbalised confidence) gives 74.5 [R]. Discrete semantic entropy reaches AUROC ~0.79 ([Farquhar, Nature 2024](https://www.nature.com/articles/s41586-024-07421-0)) [R]. BLURB BioNLP: self-consistency is better calibrated than verbalised, and isotonic regression brings ECE to 0.1–4% ([de Oliveira 2025](https://www.biorxiv.org/content/10.1101/2025.02.11.637373)) [R abstract]. | ~K× output; input cached |
| LLM-as-judge / verifier | The SelfCheckGPT prompt variant is the best hallucination detector (AUC-PR 93.4) ([Manakul](https://arxiv.org/abs/2303.08896)) [R]. Judges show position and self-preference bias, Claude-v1 strongly ([Zheng 2023](https://arxiv.org/abs/2306.05685)) [R]. | one call per item judged |
| Evidence-quote grounding | Exact or normalised substring check plus term-in-quote check; free, and catches invented items. A present quote does not prove support: negation and hypotheticals pass it [I]. | free |
| Cross-model ensembling | Better calibration than single models on clinical prediction ([MUSE, EMNLP 2025](https://aclanthology.org/2025.emnlp-main.1551/)) [R abstract]; not tested on extraction. | 2–3× |
| Post-hoc calibration | Isotonic regression or histogram binning on a gold set; Platt scaling under-reports its own error ([Kumar 2019](https://arxiv.org/abs/1909.10155)) [R summary]. FDA-label span confidence varied strongly by section (ECE 0.012 in AR, 0.214 in Pediatric Use) ([arXiv 2603.00924](https://arxiv.org/html/2603.00924v2)), so calibrate **per section** [R]. | gold set needed |

- No paper benchmarks these signals for ADR extraction from labels [R, search].
- Whether Claude 5.5 batch requests accept a non-default `temperature` alongside `effort` was not checked.
  The repo's runner sets only `effort` (`pts/src/pts/transformers/clinical_mira/moa/claude.py`, `_params`) [V].
  If sampling gives little diversity, run different tiers or reorder the chunks instead [I].

---

## 3. Evaluation matching

| Scheme | Definition | Used by |
| --- | --- | --- |
| Strict | Case-insensitive exact string set per label, macro-F1 over labels | TAC T3 (official script); Gisladottir |
| Lenient | Longest-common-substring ratio > 0.8 (generated output has no offsets) | Gisladottir [R] |
| Semantic (embedding) | Cosine ≥ 0.71 with ember-v1; threshold set at max F1 on 500 human-labelled pairs (κ = 0.871) | Gisladottir [R] |
| Concept | Map both sides to MedDRA PT, set F1 per label | TAC T4; OnSIDES uses the TAC script [R] |
| Team's "semantic" | One prediction may match several gold terms; each gold term is used once | Claire's code ([vault 2026-06-30](~/vault/Meetings/2026-06-30/Safety%202.0%20weekly.md)) |
| Team's "OnSIDES method" | Several predictions may match one gold term; some labels excluded from FP/FN | same; more lenient |

- **Semantic matching compresses differences** [R + I]:
  - It lifts every system. Exact-MedDRA goes from 0.65 to 0.86; DeepCADRME reaches 0.98.
  - It can lower precision (Llama 3).
  - Embedding cosine treats antonyms and co-hyponyms as close ("hypokalaemia" vs "hyperkalaemia").
  - Use it only as a calibrated sensitivity analysis, never as the headline.
- **Concept matching in our setting is EFO matching.** Gold strings map to EFO only partly (section 5), so
  EFO-level F1 can only be scored on the mappable subset. Report it with its coverage.
- **SIDER and OnSIDES are NLP output.** Report agreement with them, not accuracy [I].

### Scoring frequency

- Represent each frequency as:
  - `category` (SmPC bins: very common ≥1/10, common ≥1/100, uncommon ≥1/1,000, rare ≥1/10,000,
    very rare <1/10,000, not known);
  - `percent` and `low` / `high` when numeric;
  - `arm` (drug, placebo, comparator);
  - `source` (trial, post-marketing);
  - context (population, dose).
- Bin numeric values deterministically, not with the LLM.
- Score **only on correctly matched terms**, so term errors and frequency errors are not counted twice [I]. Metrics:
  - exact-bin accuracy with a confusion matrix;
  - mean absolute bin error and ±1-bin accuracy;
  - RMSE on 1–5 class codes, comparable to Galeano ([Nat Commun 2020](https://doi.org/10.1038/s41467-020-18305-y));
  - log10(%) MAE for numeric gold;
  - arm-attribution error, i.e. placebo rate reported as the drug's, as its own count.
- Treat "not known" and "post-marketing" as a nominal class outside the ordinal scale.
- A range counts as correct if it contains the gold value.
- With several gold values (SIDER rows per trial or dose), score a match against any of them, plus a
  max-frequency view (the SmPC "highest category" rule) [R guideline].
- The frequency gold is the **12 curated EMA labels** plus SIDER `meddra_freq` as silver. TAC has none.

---

## 4. Reusable pieces in this repo

All in `pts/src/pts/transformers/clinical_mira/` unless noted [V, read].

| File | What it does | Reuse for side effects |
| --- | --- | --- |
| `moa/claude.py` | `run_batch_cached`: Message Batches via `anthropic.AnthropicGoogleCloud()`. JSON-schema structured output (`patch_schema` adds `additionalProperties: false` and `required`); system prompt cached. Append-only local JSONL cache keyed on sha256 of input, prompt, schema and model, with token usage per row. Batch ids are written to `state_uri` before polling, so a rerun resumes paid batches. Errors are split into content errors (`refusal`, `max_tokens`, `invalid_json`, `invalid_request_error`) and systemic ones; it fails fast when every request is invalid. 5,000 requests or 200 MB per batch. | **As is.** One request per label chunk; `request_id` = `setId:version:section:chunk`. The usage rows give the real $ per label. |
| `record_store.py` | Append-only store under `runs/<run_id>/{records.parquet,manifest.json}`, keyed on (text sha256, model, model_revision). `map_texts` computes only texts the store lacks, retries failures up to `max_attempts` and shards. `publish_snapshot` is write-once (`data.parquet` + `metadata.json`). | **As is.** The text is the rendered chunk, so a label version with an unchanged AR section costs nothing on rerun. That handles FDA near-duplicates for free when chunk text is identical. |
| `staged_outputs.py` | Tags each staged kind by revision: `ExtractionV2Output` hashes model, prompt, schema digest, renderer version, effort and max_tokens (`extraction_v2_revision`). The release refuses a snapshot whose tag differs from the code's `release_tag()`. `confidences_as_fractions` rescales 0–100 to 0–1 and drops out-of-range values. | **Copy the pattern** as a `SideEffectExtractionOutput`, with a `RENDER_VERSION` for the label-chunk renderer. |
| `aact_trial_extraction_v2.py` + `prompts/aact_trial_v2.txt` | Glues renderer, store, batch runner and snapshot together: `extraction_v2_compute` and `stage_extraction_v2` (pydantic settings, `shard_size`, `sample_size` for dry runs). The prompt is numbered steps with "done when" checks and a stated cost asymmetry ("a missing link costs less than a wrong one"). Confidence is anchored: ≥0.9 stated outright, 0.7–0.9 one inference, <0.7 sparse. `TrialLink` carries `evidence_quote` and a `broader` standard name. | Template for the transformer. Prompt style: steps, cost asymmetry, anchored confidence. A `broader`-style field (canonical clinical term) helps EFO mapping (section 5). |
| `moa/quotes.py` | Mechanical grounding: a quote must come from a cited document, occur in its text up to whitespace (`_ws`), and name the target as a whole word (`names_target`). `clean_quote` strips appended ids. Ungrounded items are dropped with a `drop_reason`. `effect_wording` flags quotes that describe the wrong relation by regex. | **Adapt directly**: quote in chunk, effect term in quote (stemmed or lowercased), chunk id valid. Analogue of `effect_wording`: negation, placebo, class and "patients with" cues in the quote as features. |
| `moa/judge.py` + `moa/prompts/judge.txt` | Picks what to judge: everything the benchmark cannot score, every benchmark miss, and a stratified sample of hits so judge–benchmark agreement can be measured (`calibration`). `adjust` keeps benchmark hits and lets the judge decide the rest. `handcheck` draws a seeded, stratified sample for human reading. The judge answers yes/no/unclear per question, with a short rationale, optionally blind to the benchmark. | **Reuse the design whole**: judge unbenchmarked extractions + misses + a sample of hits; report judge–gold agreement; hand-check a stratified sample. |
| `moa/grounding.py` | Grounds target names to Ensembl ids through ordered label fields; the first field that knows a label decides, and ambiguous labels stay unresolved. Flags class-level predictions (>20 genes). | Pattern for a deterministic EFO lookup tier; not the code itself. |
| `moa/benchmark.py`, `moa/qc.py` | Scores against a benchmark (gene overlap), precision tables by stratum, release-level verdicts, snapshot diffs. | Pattern for per-section and per-source precision tables, and for diffs between extraction revisions. |
| `mapping.py` | Ports mira's `map_entities`: ChEMBL curation joins, then OnToma lookup tables (`pts.transformers.ontoma_lut` + `utils/disease_mapping`), then staged drug NER. Acronyms are dropped without context. | Drug side: map the label's product to ChEMBL. Disease side: section 5. |
| `orchestration/docs/datasources/clinical_staging/README.md` | Staging DAG: each step on its own VM; Claude steps run as `clinical-staging-llm@`; stores shared across versions under `gs://clinical_staging/store/`; batch state under `store/batches/`; write-once snapshots tagged by revision. The release pins `*_tag` in `pis/config.yaml`, and a pts test checks pins against the code. A systemic batch failure uses no attempt and blocks publishing; a content failure uses one (3 max). | Copy the layout for a `side_effects_staging` DAG (D5): `pis_labels` → `pts_side_effect_extraction` → snapshot; pin the tag in `pis/config.yaml`. |

---

## 5. Mapping ADR strings to EFO

### How pts maps disease strings today [V, code]

- `utils/disease_mapping/mapping.py::map_entities` resolves labels against OnToma lookup tables built by
  `ontoma_lut/build.py` from the disease index. It reads `name`, then exact, narrow, broad and related
  synonyms, scored 1.0 down to 0.996, plus ids and xrefs. The lookup is **exact after normalisation**:
  - `normalise.py` reproduces spark-nlp 7.0.0.
  - Term track: tokens, stop words removed, stemmed, **distinct stems sorted and concatenated**.
  - Symbol track (labels with no space and ≤4 characters, or ≤11 characters and mostly uppercase): ASCII
    word characters only.
- So word order does not matter: "Dreams abnormal" and "abnormal dreams" both give `abnormdream`, and
  "ALT increased" equals "Increased ALT" [V, ran the code].
- Any token difference fails: "ALT" ≠ "alanine aminotransferase", "elevated" ≠ "increased",
  "prolongation" ≠ "prolonged".
- Retries: accent-free and American spellings, and the label without bracketed tokens.
- **No fuzzy or embedding tier.**
- OnToma 2.7.1 (PyPI, 2026-10-09) is the same lookup-table design and has no OLS, Zooma or embeddings
  ([repo](https://github.com/opentargets/OnToma), [PyPI](https://pypi.org/project/ontoma/)) [V].

### Coverage measured locally [V]

- Method: OnToma's normaliser (repo copy) against the names and all synonyms of EFO v3.96.0 and HP
  2026-09-01, probed with SIDER 4.1 MedDRA PT names.
- Script: `work/side-effects/scripts/llm_efo_dictionary_coverage.py`.
- "EFO disease+phenotype" approximates the disease index as descendants of `MONDO:0000001`,
  `EFO_0000408` and `EFO_0000651`. Index membership was not checked against an actual release.

| Lookup | Distinct SIDER PTs matched (n = 4,251) | Weighted by drug–PT pairs (n = 163,206) |
| --- | --- | --- |
| EFO, all non-obsolete terms | 39.5% | 70.7% |
| EFO disease + phenotype | 38.0% | 69.7% |
| HP, all terms | 32.0% | 62.0% |
| EFO d+p or HP | **46.9%** | **75.0%** |

- Common ADRs mostly map: only 9 of the 60 most frequent PTs miss EFO d+p ("Decreased appetite",
  "Paraesthesia", "Confusional state", "Chills", "Dysgeusia", "Feeling abnormal", ...).
- The long tail does not. That matches the team's finding that OnToma suggests mappings for ~30% of TAC
  strings and that coverage keeps rising at 200 labels ([vault 2026-06-02](~/vault/Meetings/2026-06-02/Safety%202.0%20catchup%20—%20Ines%20notes.md),
  [2026-06-09](~/vault/Meetings/2026-06-09/Safety%202.0%20weekly.md)).
- Raw label strings will score lower than MedDRA PT names, which are already canonical [I].
- EFO imports only 2,540 of HP's 19,894 terms [V]. Importing the HP terms that ADRs hit is the cheapest
  coverage gain: 38% → 47% of distinct terms on this probe.

### The example strings [V, local lookup + OLS4 search]

| String | EFO lookup (OnToma normaliser) | OLS4 top hit, EFO / HP |
| --- | --- | --- |
| abnormal dreams | none | none / none (only `OAE:0000247` "abnormal dreams AE") |
| injection site erythema | none | none / none (OAE only) |
| ALT increased | none | junk / junk |
| alanine aminotransferase increased | `HP:0031964` (via EFO import) | same, exact synonym |
| QT prolongation | none | `HP:0001657` Prolonged QT interval, not exact |
| weight increased | none | wrong (`EFO:0009871` increased heart weight) / `HP:0004324`, not exact |
| nausea, headache, fatigue, pruritus, somnolence | HP terms imported into EFO | exact |
| hepatotoxicity, Stevens-Johnson syndrome, insomnia | EFO / MONDO | exact |

OLS4 results: `work/side-effects/raw/ols4_probe/ols4_probe_results.tsv`.

- **MedDRA-style "X increased" phrasing and local-reaction terms are the main gap.**
- Two cheap fixes [I]:
  - Have the LLM emit a canonical clinical phrasing beside the verbatim string, like `broader` in `TrialLink`
    ("ALT increased" → "increased alanine aminotransferase").
  - Add EFO synonyms for the frequent MedDRA phrasings, which is the team's tier 1.

### Cross-references [V, counted in the obo/owl files]

- **EFO v3.96.0:** 1,884 terms carry a MedDRA xref (1,915 distinct live codes; 1,238 on MONDO terms).
  MedDRA has 25,916 PTs ([UMLS MDR stats](https://www.nlm.nih.gov/research/umls/sourcereleasedocs/current/MDR/stats.html)) [R].
- **HP 2026-09-01:** only 92 MedDRA xrefs and **no UMLS xrefs**. They were removed in
  [PR #11730](https://github.com/obophenotype/human-phenotype-ontology/pull/11730) and moved to SSSOM
  ([umls_hp.sssom.tsv](https://data.monarchinitiative.org/mappings/latest/umls_hp.sssom.tsv): 17,491 HP terms) [V].
- **OAE 1.2.54:** 7,329 classes with `has_MedDRA_id` [V]. Its terms are "X AE" classes, a separate branch
  the team rejected (D3); it is useful as a synonym and xref source for tier 2.
- No published MedDRA→HP coverage figure was found.

### Embeddings

- Open Targets publishes no EFO embedding set. Its only embedding is the literature Word2Vec
  (`literature_vector`) [V, `gh search code` + FTP listing].
- **EBI SPOT publishes OLS4 embeddings** for EFO, HP, MONDO, OAE and other ontologies at
  `https://ftp.ebi.ac.uk/pub/databases/spot/ols/latest/embeddings/` [V].
  - Models: `text-embedding-3-small` and `-large` (OpenAI), `llama-embed-nemotron-8b` and
    `harrier-oss-v1-27b`, each in full, PCA-512 and PCA-16 variants.
  - EFO PCA-512 file: 245 MB.
  - Rows: `iri, label, text_to_embed, string_type (LABEL|CURATION), curated_from_source, embedding`.
    Curation rows include Open Targets (`cttv`) Zooma mappings [V, OAE file].
  - The OLS4 API embeds live queries only for nemotron and harrier (`/api/v2/llm_models`, `can_embed: true`);
    vector search is `POST /api/v2/classes/llm_embedding` [V].
- For our own strings to match the precomputed space we need the same model: OpenAI's API, nemotron-8b
  run locally (GPU), or the OLS endpoint. This answers the 2026-06-09 action "ask James which model" [V].

---

## 6. Cost

### Prices (USD per million tokens, batch)

| Model | Batch input | Batch output | Source |
| --- | --- | --- | --- |
| Haiku 5.5 (prompt ≤100k) | 0.05 | 0.25 | [Claude pricing](https://platform.claude.com/docs/en/about-claude/pricing) [R]; Vertex global identical [V] |
| Sonnet 5.5 | 1.00 | 5.00 | same |
| Opus 5.5 | 2.00 | 10.00 | Anthropic. Vertex global page shows 2.50 / 12.50, probably a copy error [V] |
| Fable 5.2 | 4.00 | 20.00 | same |

- Standard prices are double these. Cache hits cost 0.05× on Sonnet and Opus 5.5 and stack with batch [R].
- The US/EU multi-region costs +10% on both [V, [Vertex partner pricing](https://cloud.google.com/model-garden/partner-models/pricing)].
- **Two different products on Google Cloud** [R, [docs](https://platform.claude.com/docs/en/build-with-claude/claude-models-on-google-cloud/google-managed)]:
  - The repo uses `AnthropicGoogleCloud` (Anthropic-managed), with Message Batches.
  - Vertex AI's own partner-model batch prediction does not take the Message Batches API and has no global endpoint.
  - I assume Anthropic list prices for our path. To confirm with David.

### Section sizes [V]

- Source: openFDA, one of 14 label partitions (20,000 labels, 6,898 with `adverse_reactions`).
- Token counts are characters/4; the HTML tables count separately.

| | p25 | p50 | p75 | p90 | p99 |
| --- | --- | --- | --- | --- | --- |
| AR text | 462 | 1,072 | 2,012 | 3,458 | 7,710 |
| AR text + `adverse_reactions_table` HTML | 479 | 1,410 | 3,794 | 8,949 | 24,769 |

- TAC AR sections have a median of 7,701 characters, about 1.9k tokens [R, Gisladottir].
- The brief's 2–15k-token range is the upper half.

### Per-label estimates (batch, list prices)

Two cases [I]:
- **Typical:** 8k input (3k cached system prompt + 5k section) and 3k output (items with quotes, plus thinking).
- **Large:** 20k input and 8k output.

| Model | Typical | Large | 200 TAC labels, typical, ×3 samples |
| --- | --- | --- | --- |
| Haiku 5.5 | $0.0012 | $0.003 | $0.7 |
| Sonnet 5.5 | $0.023 | $0.06 | $14 |
| Opus 5.5 | $0.046 | $0.12 | $28 (needs approval) |
| Fable 5.2 | $0.092 | $0.24 | $55 (needs approval) |

- Output dominates cost: it is about 2/3 of the bill.
- Quotes per item and thinking effort are the levers.
- Scale [I]:
  - 34% of openFDA labels have an AR section, so all FDA is roughly 55k labels.
  - Sonnet across all FDA ≈ $1.3k; Haiku ≈ $70.
  - EMA (~2.5k labels) with Sonnet ≈ $60.
  - The record store skips unchanged chunks, so reruns and duplicate labels cost less.

---

## Recommended design

### Extraction

1. **Unit = one chunk of one section of one label version.**
   - FDA: AR subsections from the SPL XML (`<section>` with LOINC code 34084-4 and its children), each table
     its own chunk.
   - EMA: the 4.8 section; split only when it exceeds ~15k tokens.
   - Render tables as Markdown with caption, column headers (arm names and n) and stable row and column ids.
   - Repeat the section path and drug name in every chunk.
   - Grounds: the team's subsection-chunking result, the precision–length decline in the literature, and the
     record store's per-text cache.
2. **Single pass for terms plus as-written frequency, with deterministic binning; two-pass as fallback.**
   - In tables the frequency is in the same row, and in SmPC text it is the heading of the list
     ("Common: ..."), so the model only copies it.
   - Do not have the LLM bin or compute.
   - Test cheaply: run a terms-only prompt and a terms+frequency prompt on TAC train AR with Haiku and
     Sonnet (about $5). Keep single-pass if term macro-F1 drops by less than 1 point.
3. **Output schema.** Each item (pydantic, camelCase, as in `moa/schemas.py`):

| Field | Holds |
| --- | --- |
| `termVerbatim` | the term as written |
| `termCanonical` | standard clinical phrasing, for mapping |
| `chunkId`, `tableCell` (`row`, `col` or null) | where it was found |
| `evidenceQuote` | verbatim; for tables, the row text |
| `assertion` | `observed` / `negated` / `hypothetical` / `class_effect` / `animal` / `placebo_only` |
| `context` | `source` (`clinical_trial` / `postmarketing` / `unspecified`), `population`, `dose`, `dosageForm`, `indication` |
| `frequency` | `asWritten`, `percent`, `low`, `high`, `category` (only when the label states a bin), `arm` (`drug` / `placebo` / `comparator`), `n` |
| `severity` | `asWritten`, `grade` |
| `confidence` | anchored scale as in `aact_trial_v2.txt` |

   - Keep the non-`observed` items rather than dropping them: TAC scores them, and the release filters them.
   - Prompt rules: excipients, the treated indication, and placebo-only rates are not ADRs; one item per
     comma or "and" list element.
4. **Model.** Benchmark Haiku 5.5 and Sonnet 5.5 at `effort` medium on TAC train. Use Opus or Fable only as
   the judge on a sample. Haiku costs about 1/20 of Sonnet, so it wins if it is within ~2 F1 points.

### Confidence

1. **Grounding gate (free).** The quote must occur in the chunk and contain the verbatim term; a table cell
   must exist. Adapt `moa/quotes.py`. A failure is dropped with `drop_reason` and counted.
2. **Agreement (main signal).** K=3 runs: Haiku ×2 plus Sonnet, or Sonnet ×3 if temperature works with
   effort. Agreement is the share of runs extracting the same normalised term (OnToma term key, then EFO id)
   in the same chunk. Frequency-bin agreement is scored separately.
3. **Verbalised confidence and assertion.** Features, not the score.
4. **Judge** for items with agreement below 1 and for unbenchmarked labels.
   - A different tier from the extractor, pointwise yes/no ("does the quote state X as an observed adverse
     reaction of this drug, not negated, placebo or class?").
   - Follow `moa/judge.py`: misses, unbenchmarked items, and a sample of hits for judge–gold agreement.
5. **Calibration.** Logistic regression over the features above plus section, table vs prose, and term
   length. Then isotonic calibration per section, cross-validated by label, on the TAC test labels and the
   12 EMA labels. Report AUROC and AUPRC (correct vs not), Brier score, adaptive ECE with bootstrap CIs, and
   risk–coverage curves. The published `confidence` is that calibrated probability.

### Evaluation

- **Headline.** TAC T3 strict: unique positive strings per label, macro-F1 with the official script, so the
  result compares with TAC 82.19 and OnSIDES 89.87.
  - Report AR, W&P and BW separately.
  - Run the 99 test labels only once per frozen design; iterate on train.
- **Secondary.**
  - Lenient (LCS ≥ 0.8).
  - EFO-concept F1 on the mappable subset, with its coverage.
  - Embedding-semantic F1, with the threshold fit on human-labelled pairs and reported as sensitivity only.
- **Frequency.** On the 12 EMA labels and SIDER silver: exact-bin accuracy, mean absolute bin error, log-%
  MAE, and arm-attribution errors. Score only matched terms.
- **Mapping.** Share of extracted terms (distinct and occurrence-weighted) that map to EFO, by tier:
  - exact lookup;
  - after `termCanonical`;
  - after HP import;
  - embedding suggestion with manual acceptance.
  - Target is 70%.

---

## Implications for design (ranked)

1. **Chunk by subsection and table, and keep table structure.** It is the one finding repeated by our team,
   the literature and the cost model. Without it, AR recall collapses on tables.
2. **Reuse `moa/claude.py`, `record_store.py` and the `staged_outputs` tag pattern unchanged.** The
   extraction step is a new renderer, schema and prompt; the batch, cache, resume and write-once mechanics
   already exist and are tested.
3. **Make the evidence quote and chunk/cell id mandatory, and grounding a hard gate.** This gives
   provenance and a free error filter (`moa/quotes.py` pattern).
4. **Extract the assertion status (negated, hypothetical, class, placebo) rather than dropping those items.**
   TAC scores them, and they are the documented LLM weak spot.
5. **Copy the frequency as written; bin in code; record the arm.** No LLM frequency benchmark exists, so ours
   is new. Score it on the EMA 12 and SIDER silver.
6. **Base confidence on agreement plus grounding plus a judge on disagreements, calibrated per section.**
   Verbalised confidence alone is overconfident and ranks poorly.
7. **Add a `termCanonical` field and import HP phenotypes into the disease index.** Measured exact coverage:
   38% → 47% of distinct terms, 70% → 75% pair-weighted. The 70% target needs EFO synonym work on top, or an
   OLS-embedding suggestion tier.
8. **Start with Haiku 5.5, compare with Sonnet 5.5 on TAC train.** Full-corpus cost is about $70 (Haiku)
   or $1.3k (Sonnet) for all FDA; benchmark runs stay under the $20 threshold.

## Questions for David

1. **MedDRA for evaluation only.** May we score against the MedDRA PTs already in TAC and SIDER gold (TAC T4
   style), or must every metric avoid MedDRA under D3? It is the only concept-level comparison available.
2. **Which Google Cloud product.** Is `AnthropicGoogleCloud` (Anthropic-managed, Message Batches, list prices)
   the billing path, rather than Vertex partner batch prediction (+10% multi-region, Opus batch price
   anomaly)?
3. **Temperature.** Can we test (under $1) whether Claude 5.5 batch requests accept a temperature with
   `effort`? Self-consistency needs sampling diversity.
4. **HP terms in the disease index.** Would the EFO team import the HP phenotypes that ADRs hit (lab
   abnormalities, "decreased appetite"), or should we map to HP ids directly where EFO lacks the term?
5. **Embedding model.** For the OLS4 embedding tier: OpenAI `text-embedding-3` (precomputed, external API)
   or `llama-embed-nemotron-8b` (GPU, or the OLS live endpoint)?
6. **The 12 curated EMA labels** (`safety2.zip`): do they hold frequencies and arms? They are the only
   frequency gold.
7. **Duplicate labels.** Is cache dedup by identical chunk text enough for FDA, or do we keep one label per
   ChEMBL id per source?
