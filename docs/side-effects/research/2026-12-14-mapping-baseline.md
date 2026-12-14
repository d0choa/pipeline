# EFO mapping baseline on the full EMA run

2026-12-14. The full run's summary terms (`efc671f659fa-p2087b9a0`, 112,451 rows, 14,738 distinct `adverseEvent`
strings) were mapped with pts's own mapper, `pts.transformers.utils.disease_mapping.map_entities` (a polars port of
OnToma's), against the disease label lookup table of the reference release, platform run 26.12-3
(`gs://open-targets-pipeline-runs/do/platform-2612-3/intermediate/ontoma/disease_label_lookup_table.parquet`).
Entity type `DS`, kind `label`, as `clinical_mira/mapping.py` maps diseases. No LLM calls.

The 0.54 row rate in the full-run evaluation is `evaluate.py`'s `efo_exact` (EFO OBO names and exact synonyms), not
this mapper.

## Result

| Lookup | Rows mapped | Distinct terms mapped |
| --- | --- | --- |
| `adverseEvent`, exact lookup (`spelling_variants=False`) | 0.658 | 0.297 |
| + American spelling and bracket retry (`spelling_variants=True`) | 0.672 | 0.316 |
| + `termCanonical` when `adverseEvent` finds nothing | **0.680** | **0.346** |

- By role: reaction 0.707, manifestation 0.577, grouping 0.358.
- Ids found (first id per mapped row): HP 35,570, MONDO 29,897, EFO 10,133, GO 673, MP 169, a few OBA, NCIT, OTAR.
  The HP ids are disease-index entities, so D27 holds.
- 10.7% of rows get more than one id: Vomiting (two HP ids), Anaemia (EFO and MONDO), Insomnia, Depression (three),
  Flushing, Pneumonia, Flatulence, Renal failure, Dermatitis.
- Against the 26.10 lookup table (patched to the current schema): 83 more distinct terms map, none lost, 217 change id.

## Variants

- All four full spellings of GERD ("Gastro-oesophageal…", "Gastrooesophageal…", "Gastroesophageal…", "…(GERD)" via
  `termCanonical`) map to the same MONDO term; the normalisation absorbs hyphens and British spelling here.
- Hypoglycaemia with a condition in the term ("…in patients with type 2 diabetes", "…when used with insulin or
  sulfonylurea") maps through `termCanonical`.
- No form of NAION maps; nor do the truncated "Gastro-oesophageal", Dysaesthesia, Increased lipase, Injection site
  reactions.

## Gaps

7,874 distinct (case-folded) terms do not map; 669 of them appear in 10 or more products. The most frequent, by number
of products: paraesthesia 402, chills 356, dysgeusia 355, anaphylactic reaction 286, musculoskeletal pain 259,
injection site pain 243, blood creatinine increased 228, dehydration 207, abdominal pain upper 198, febrile
neutropenia 183, weight increased 173, injection site reactions 169, confusional state 164, swelling 164,
oropharyngeal pain 160.

Two causes: spelling and phrasing the retry does not cover ("paraesthesia" for paresthesia, "anaphylactic reaction"
for anaphylaxis, "-aesthesia"), and vocabulary the disease index lacks (lab findings phrased "blood X increased",
injection site terms).
