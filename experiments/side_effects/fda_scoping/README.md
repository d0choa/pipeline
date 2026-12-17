# FDA scoping scripts

The scripts behind `docs/side-effects/research/2026-12-17-fda-scoping.md`. Each module docstring gives its usage. The
downloads were not kept. Treat them as untrusted data: put each source in its own empty directory, run the scripts from
elsewhere with `python -I`, and pass the data paths as arguments.

```sh
uv run --no-project --python 3.12 --with polars --with pypdfium2 --with defusedxml python -I <script>.py ...
```

`spike.py` also needs `--with 'anthropic[google-cloud]==2.19.0' --with pydantic`, and it reads the v7 prompt and schema
from `pts/src/pts/transformers/clinical_mira/side_effects`. It submits a batch as `clinical-staging-llm`, so the
`submit` step spends money.

| Script | Inputs | Research section |
| --- | --- | --- |
| `ofda_api.py` | openFDA drug label API | 2, 3 |
| `summarise_labels.py` | openFDA label partitions (`download.json`) | 3 |
| `analyse_classes.py` | `summarise_labels.py` output | 3 |
| `analyse_ar.py` | `summarise_labels.py` output | 5 |
| `listed_check.py`, `sample_status.py` | `summarise_labels.py` output, DailyMed web services | 2.5 |
| `dm_rx_vs_openfda.py` | DailyMed web services, openFDA API | 2.5 |
| `apps_harmonised.py` | Drugs@FDA data files, `ofda_api.py` counts by application number | 2.5 |
| `missing_apps_check.py` | DailyMed web services, openFDA API | 2.5 |
| `drugsatfda_docs.py`, `drugsatfda_lag.py` | Drugs@FDA data files, `summarise_labels.py` output | 2.4 |
| `drugsatfda_products.py` | Drugs@FDA data files | 4.4 |
| `fetch_groups.py` | `summarise_labels.py` output, openFDA API | 4 |
| `dedup_groups.py`, `anda_vs_rld.py`, `unit_dedup.py` | `fetch_groups.py` output | 4.1–4.3 |
| `otc_rules.py` | openFDA `drugsfda` download, `summarise_labels.py` output | 4.6 |
| `spl_outline.py`, `spl_render.py` | DailyMed SPL XML | 5.4 |
| `pdf_grep.py` | FDA 2006 Adverse Reactions guidance (PDF) | 5.3 |
| `spike.py`, `spike_analyse.py` | DailyMed SPL XML, openFDA label records, DailyMed archive (TAC versions) | 6 |
| `mtx_matrix.py`, `pdf_sections.py` | DailyMed SPL XML, EMA Jylamvo SmPC (PDF) | 7 |
| `ema_jylamvo.py`, `ema_terms.py` | `side_effects_ema` output (products and summary parquet) | 7 |
| `tac_stats.py` | TAC 2017 train and gold XML | 8.1 |
| `tac_versions.py`, `tac_archive_match.py` | TAC set ids (OSF reference standard), openFDA API, DailyMed history and archive | 8.1 |
| `tac_compare.py` | TAC XML, `spike.py` parsed output | 6, 8.1 |
| `ema_fda_overlap.py` | `side_effects_ema` products, Drugs@FDA, openFDA `drugsfda`, `summarise_labels.py` output | 9 |

The research note's Sources list gives the URL of each source.
