# Drug label sources

2026-12-10 · research note for the side-effects brief (`../README.md`). Where the label text
comes from, its structure, size, licence and how it links to ChEMBL drugs.

**Evidence marks:** **[V]** = verified by opening the data myself (downloads under
`work/side-effects/raw/`, scripts under `work/side-effects/scripts/`). **[P]** = the page
cited says so; not checked against data. **[I]** = inferred.

## Summary table

| | EMA product information | openFDA drug label | DailyMed SPL | Drugs@FDA |
|---|---|---|---|---|
| Count | 1,958 human products with a PI PDF; 1,540 of them authorised (1,571 authorised human medicines, 1,021 distinct INNs) [V] | 265,535 labels; 37,162 Rx; 4,829 Rx with NDA/BLA (4,293 NDA, 536 BLA); 35,634 Rx with adverse_reactions [V, API 2026-12-09] | Same labels as openFDA; Rx bulk 6 zips, ~16.9 GB, 55,214 files [P] | ~all applications; no label text |
| Unit | one PDF per product, holding **several SmPCs** (one per strength/form) + Annex II + labelling + PIL | one record per SPL set_id (latest version) | one XML per set_id/version | application/product/submission |
| Structure | PDF only. Section 4.8 is free text + tables. ePI (FHIR) not live [P] | JSON; each section is a flattened string; tables as separate `*_table` HTML strings | XML; sections nested with LOINC codes; tables as XML `<table>` | relational tables; ApplicationDocs links to label PDFs [P] |
| Frequency info | Yes, as fixed categories (very common ≥1/10 … very rare <1/10,000, not known), mostly in SOC × frequency tables [V on 3 SmPCs] | Yes, mostly as **% per arm** (drug vs placebo, per dose) in tables; postmarketing = no frequency [V] | same as openFDA | — |
| Tables | in PDF; recoverable with pymupdf/pdfplumber (see below) [V] | 54% of Rx NDA/BLA labels have `adverse_reactions_table` [V, 1 part] | yes, with row/col structure and the section they sit in [V] | — |
| Licence | Reuse incl. commercial with "EMA acknowledged as the source"; third-party content excluded [P] | CC0 [P] | US gov public labeling, no explicit licence; NLM: some third-party content [P/I] | CC0 via openFDA (repo already uses it) |
| Link to ChEMBL | INN / active substance → name match: 1,488 of 1,571 authorised (95%) all ingredients match [V]; ChEMBL EMA cross-refs (`/EPAR/<slug>`) already in the LUT | `openfda.unii` (8,270/8,426 harmonised labels in the part) → ChEMBL UNII cross-ref; `substance_name` name match 458/479 Rx NDA/BLA (96%) [V]; application number → Drugs@FDA reports | set_id = openFDA `set_id`; UNII in XML | application number; ingredients by name (repo does it) |
| Update | documents/medicines reports rebuilt nightly [P]; ~430 PIs changed Sep–Dec 2026 [V] | weekly [P]; export 2026-12-09 [V] | daily/weekly/monthly update zips [P] | weekdays [P] |

## 1. EMA

### EPAR documents JSON report [V]

`https://www.ema.europa.eu/en/documents/report/documents-output-epar_documents_json-report_en.json`
(29 MB, `meta.total_records` 20,464, timestamp 2026-12-10T05:51Z). Saved in
`work/side-effects/raw/ema/epar_json/`.

- Fields per document: `id, name, type, medicine_name, ema_product_number, status,
  consultation_date, first_published_date, last_updated_date, reference_number,
  document_url`, and `translations` (lang → URL) on product information.
- 18 `type`s. `product-information`: 2,234 docs for 2,232 products; human (`EMEA/H/C/…`)
  1,960 docs / 1,958 products. Also `product-information-tracked-changes` (330), `rmp`,
  `assessment-report`, `variation-report`.
- One English PI per product, URL pattern
  `https://www.ema.europa.eu/en/documents/product-information/<slug>-epar-product-information_en.pdf`;
  translations swap `/en/` and `_en` for 23 other languages. Two odd URLs (`.pdf-0`) and
  one `.xls` (Member State URLs) need filtering.
- **No authorisation status in this report.** Join on `ema_product_number` with the
  medicines JSON report
  (`https://www.ema.europa.eu/en/documents/report/medicines-output-medicines_json-report_en.json`,
  saved in `raw/ema/medicines_json/`): 2,365 human medicines, 1,571 authorised; 1,540
  authorised have a PI document; 330 withdrawn ones still have one.
- The medicines report gives INN, active substance, ATC, MeSH therapeutic area,
  indication text, and flags `generic` (249 authorised), `biosimilar` (154), `orphan`,
  `advanced_therapy`, `conditional_approval`, plus `revision_number` and
  `latest_procedure_affecting_product_information`. These help dedup and change detection.
- Cadence: EMA rebuilds the data tables overnight [P,
  https://www.ema.europa.eu/en/medicines/download-medicine-data]. PI `last_updated_date`
  in Sep–Dec 2026: 91, 161, 137, 41 (to Dec 9) per month [V]; about 1,037 of 2,234 PIs
  were updated during 2026.
- The repo uses the medicines **xlsx**, not the documents JSON, for EMA indications
  (`pis/config.yaml` `clinical_mining` → `input/ema_medicines.xlsx`;
  `pts/src/pts/transformers/clinical_mira/providers/ema.py`).

### Structured product information

- **EMA ePI (FHIR) is not live.** The ePI page says the submission guidance is published
  "in advance of ePI go-live"; the roadmap is a draft (20/03/2026). It talks of phased
  go-live for centrally authorised products "from Q4 2026", but that comes from a search
  summary and is unconfirmed [P,
  https://www.ema.europa.eu/en/human-regulatory-overview/marketing-authorisation/product-information-requirements/electronic-product-information-epi].
  The standard is FHIR. The PLM portal (https://plm-portal.ema.europa.eu/) shows pilot
  ePIs, with no count and no bulk download [P]. The FHIR IG link
  (https://epi.ema.europa.eu/fhirig/toc.html) returns 404.
- **No SmPC HTML on the EMA site.** EPAR pages offer PI as PDF only [P,
  https://www.ema.europa.eu/en/medicines/human/EPAR/keytruda].
- Conclusion: for now EMA means PDFs. Watch ePI: once it has bulk access, it would
  replace PDF parsing for products that have one.

### Section 4.8 "Undesirable effects"

Convention (EC SmPC guideline rev. 2, Sept 2009,
https://health.ec.europa.eu/system/files/2016-11/smpc_guideline_rev2_en_0.pdf; wording
checked on EMA 4.8 training slides, not on the guideline PDF itself) [P]:

- Order: (a) summary of the safety profile; (b) a tabulated list by MedDRA SOC; (c)
  descriptions of selected reactions; (d) paediatric population; (e) other special
  populations; reporting of suspected reactions.
- Frequencies: very common ≥1/10; common ≥1/100 to <1/10; uncommon ≥1/1,000 to <1/100;
  rare ≥1/10,000 to <1/1,000; very rare <1/10,000; not known (cannot be estimated).
- Within each SOC, reactions are listed by frequency (most frequent first), then by
  decreasing seriousness.

Three SmPC PDFs in `work/side-effects/raw/ema/smpc_pdf/`; script
`scripts/smpc_48.py`; outputs in `raw/ema/derived/` [V]:

| | Xarelto (small molecule) | Keytruda (biologic) | Shingrix (vaccine) |
|---|---|---|---|
| PDF | 312 pages, 2.9 MB | 372 pages, 6.6 MB | 67 pages, 0.8 MB |
| SmPCs in Annex I | **6** (4.8 at pp 10, 37, 64, 96, 125, 150) | 2 | 2 |
| 4.8 length (first SmPC) | 5 pages, 9.7k chars | 10 pages, 33.6k chars | 2 pages, 4.4k chars |
| Table layout | SOC rows spanning all columns; **frequency = column headers** (Common … Not known); plus exposure and bleeding-by-indication tables | SOC rows; **frequency = row labels**; **columns = context** (monotherapy / + chemo / + axitinib or lenvatinib) | flat 3 columns: SOC, frequency, reactions |

PDF-to-table results on 4.8 [V]:

- **pymupdf `find_tables`** (PyMuPDF 2.2, 2–4 s per section) and **pdfplumber
  `extract_tables`** (0.11.11, 0.2–1.4 s) both recover the grids: rows, columns, header
  row, cell text (line breaks become `<br>` in pymupdf, spaces in pdfplumber). Spanning SOC
  rows come out repeated in every cell (pymupdf) or once (pdfplumber). Either is usable.
- **Page breaks split tables.** Each page gives a separate table. The PDF repeats the
  header, so frequency columns survive, but a SOC that starts on one page loses its
  heading on the next (Keytruda p.18 begins with a "Rare" row from the previous page's
  SOC). We need a stitching step: carry the last SOC forward across fragments.
- Small defects: pdfplumber left a merged-cell label empty in Xarelto Table 1; pymupdf
  merged words ("Skinand subcutaneous"); pymupdf gave a 1-row header-only fragment.
- **Plain text** (`page.get_text()`) loses all table structure (one cell per line), so
  text alone is not enough for frequencies.
- pymupdf's `to_markdown()` crashes if the page object has been garbage-collected; keep a
  reference to the page (fixed in the script).
- docling not tried: it pulls in torch and layout models, too heavy for this box [I].
- The section is easy to locate by regex `^4.8 Undesirable effects` … `^4.9 Overdose`, per
  SmPC. Annex II and the PIL follow, and the PIL's "Possible side effects" repeats the
  content in lay terms.

### Reuse terms

EMA legal notice: material may be reproduced "for non-commercial and commercial purposes"
if EMA is acknowledged in each copy. This does not apply to content supplied by third
parties [P, https://www.ema.europa.eu/en/about-us/legal-notice]. Whether MAH-authored
product information counts as third-party content is not stated [I]. We should ask EMA,
or attribute and link to the PDF.

## 2. FDA

### openFDA drug label bulk [V unless marked]

Index `https://api.fda.gov/download.json`: export 2026-12-09, 265,535 records in 14 zips
(13 × ~130 MB + 43 MB). Downloaded part 3 (20,000 labels) to
`raw/openfda/label_part/`; script `scripts/openfda_part_stats.py`. Whole-corpus counts
come from the openFDA API (`search=…&limit=1`, `meta.results.total`).

Part 3 (20,000 labels):

- 8,426 (42%) have an `openfda` block. Without it, a label has no product_type,
  application number or UNII; most are OTC, unapproved or homeopathic [I].
- Product type: 4,777 OTC, 3,643 Rx. Application kinds: 3,447 ANDA, 2,957 OTC monograph
  (`M…`), 477 NDA, 63 BLA.
- Rx NDA/BLA labels: 479. Of these, 90% have `adverse_reactions`, 54%
  `adverse_reactions_table`, 27% `boxed_warning`, 70% `warnings_and_cautions`, 17% old
  `warnings`.
- Rx ANDA labels: 2,997; 99% have `adverse_reactions` and 52% have tables.
- Length of `adverse_reactions` in Rx NDA/BLA: median 4.8k chars, p90 14.7k, max 43.8k.
  Total 2.9M chars across the 429 labels with the section.
- Tables are HTML strings (`<table><caption>…<thead>…<tfoot>` footnotes), median 2 per
  label. **The cells' text is also flattened into the `adverse_reactions` string** (in
  231 of 261 labels more than half the cells appear there). We should send the table HTML
  instead of the flattened text, not both.
- Frequencies: 323 of 429 Rx NDA/BLA AR sections contain `%`. Typical tables give % per
  arm ("Placebo (%) N=995 | JARDIANCE 10 mg (%) N=999 | 25 mg"), so dose and comparator
  are columns. The text leads with the Highlights summary ("Most common adverse reactions
  (5% or greater incidence) …").
- `openfda` keys include `unii` (8,270 of 8,426), `substance_name`, `application_number`,
  `rxcui`, `spl_set_id`, `route`, `pharm_class_*`, `is_original_packager`. 3,575 of 3,643
  Rx labels have a UNII.
- Every record is a distinct set_id, the current version only (`version` 1–5 is most
  common). `effective_time` ranges to 2026; 3,856 labels are dated 2026.
- Licence: CC0 [P, https://open.fda.gov/license/]. Terms: some submitted content is
  copyrighted and flagged; attribution requested [P, https://open.fda.gov/terms/].
  Updated weekly [P, https://open.fda.gov/apis/drug/label/]. openFDA harmonisation needs
  an exact match, so some labels never get an `openfda` block [P,
  https://open.fda.gov/apis/openfda-fields/].

### Duplication [V]

- Labels per substance (openFDA `count=openfda.substance_name.exact`, top 1,000 buckets
  only):
  - All Rx: median 18; hydrochlorothiazide 557, oxygen 519, acetaminophen 418,
    gabapentin 406.
  - Rx NDA/BLA: median 2; 228 substances with one label; oxygen 269, sodium chloride 114,
    nitrogen 111.
  - Both lists are truncated at 1,000 buckets.
- Part 3 Rx: 3,643 labels, 1,049 ingredient sets, 1,205 ingredient+route pairs.
  - Exact AR-text hashes: 2,995 distinct. Normalised hashes (lowercase, letters only):
    2,847. So text hashing removes only ~20%; generics paraphrase or lag behind the
    reference label.
- Part 3 Rx NDA/BLA: 479 labels, 411 distinct application-number sets. Up to 8 labels
  per NDA (repackagers). `is_original_packager` is true on 386 and absent on 93.
  - Example: the Jardiance set_id `1782b947…` is an A-S Medication Solutions repackager
    label from 2023 that carries the NDA. Repackager labels lag the innovator label.
- Medical gases (oxygen, nitrogen, nitrous oxide, CO₂) are a large share of NDA labels
  and have no useful AR content. Drop them.
- Dedup options, in increasing aggressiveness:
  1. Keep one label per set_id. Bulk already does this.
  2. Keep NDA/BLA only (4,829 Rx). Note: ANDA ADR sections copy the reference listed drug
     by law [I].
  3. Keep `is_original_packager` only, which drops repackagers.
  4. Keep one label per application number, the latest `effective_time`.
  5. Keep one label per ingredient set + route (+ dosage form).
  6. Hash the AR section text, so unchanged labels are not re-extracted (as the
     FDA-indications design does).

### DailyMed SPL [V]

I fetched 2 SPLs via `https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/<set_id>.xml`
into `raw/dailymed/spl/` and compared them with the openFDA records for the same set_id
(`scripts/spl_vs_openfda.py`):

| set_id | SPL v / date | openFDA v / date | AR chars SPL / openFDA | tables SPL / openFDA | word Jaccard |
|---|---|---|---|---|---|
| 1782b947… empagliflozin | 1 / 2023-05-03 | 1 / 2023-05-03 | 11,918 / 11,964 | 2 / 2 | 0.90 |
| 7e9ab975… rivaroxaban | 16 / 2024-05-20 | 16 / 2024-05-20 | 23,962 / 23,973 | 14 / 14 | 0.98 |

- Same content and version. What SPL adds:
  - **Hierarchy:** 6 → 6.1 → unnamed subsections → tables, so a table can be tied to its
    trial or subsection.
  - **LOINC codes:** 34084-4 AR, 34066-1 boxed warning, 43685-7 W&P, 34071-1 warnings
    [P, https://www.fda.gov/industry/structured-product-labeling-resources/section-headings-loinc].
    Some labels code subsections 90374-0 "Clinical Trials Experience" and 90375-7
    "Postmarketing Experience" (rivaroxaban). Others use 42229-5 "SPL unclassified" with
    only a title (empagliflozin). So detecting clinical-trial vs postmarketing text needs
    titles as well as codes.
  - **Table cells as XML:** a stable cell address, useful for provenance.
- openFDA keeps the "6.1/6.2" numbering inside the flat text, so subsections can be split
  by regex.
- Bulk: the human Rx full release is 6 zips, about 16.9 GB [P,
  https://dailymed.nlm.nih.gov/dailymed/spl-resources-all-drug-labels.cfm]. There are
  daily (~276 labels), weekly (~1,158) and monthly (~6k) update zips. Too big for this
  box. The web service fetches one set_id at a time, which is fine for the ~5k NDA/BLA
  subset.
- Licence: no explicit DailyMed licence. NLM says US government works are free to use and
  other content may need permission [P, https://www.nlm.nih.gov/web_policies.html]. FDA
  labeling is public [I]. openFDA republishes the same text as CC0.

### Drugs@FDA

- Drugs@FDA gives application, product, submission and marketing-status tables. The
  `ApplicationDocs` table has URLs to label and review PDFs, with **no text** [P,
  https://www.fda.gov/drugs/drug-approvals-and-databases/drugsfda-data-files]. Updated
  weekdays [P].
- Use it for drug identity and approval context, not text. The repo already reads the
  openFDA Drugs@FDA JSON (`pis/config.yaml` `clinical_report` → `drugs_at_fda.json.zip`).

## 3. Linking to ChEMBL drugs: what the repo does

- **EMA indications**
  (`pts/src/pts/transformers/clinical_mira/providers/ema.py`):
  - Takes `drugFromSource` from the INN / active substance / medicine name, lowercased and
    split on `;`.
  - `drugId` is left null; drug NER/mapping fills it downstream.
  - The report id is the lowercased EMA product number. The URL is the EPAR page.
- **Drugs@FDA**
  (`pts/src/pts/transformers/clinical_mira/providers/drugs_at_fda.py`):
  - Takes NDA/BLA applications with an approved original submission and drops tentative
    approvals.
  - Maps each active ingredient by name with `drug_label_lut` (ChEMBL names, trade names,
    ChEMBL/UNII synonyms, combination products, DailyMed/USAN/EMA cross-refs).
  - Strips the biologic 4-letter suffix (`-xxxx`). If the whole name fails, it splits
    combinations on `, / ; AND`.
- **UNII** (`pts/src/pts/transformers/utils/unii.py`): FDA UNII lists (`pis/config.yaml`
  `unii_date: 2026-08-04`) are joined to ChEMBL molecules by standard InChIKey. This adds
  UNII cross-references, so openFDA `openfda.unii` can join directly for small molecules.
  Biologics without InChIKeys get no UNII this way [I from code]. The public 26.12
  `drug_molecule` output keeps only DrugBank cross-refs [V], so I could not measure the
  UNII join here. Measure it on `intermediate/chembl_molecule`.
- **EMA cross-refs:** `DRUG_LABEL_CROSSREF_SOURCES = ('DailyMed', 'USAN', 'EMA')`, and EMA
  ids are parsed after `/EPAR/`
  (`pts/src/pts/transformers/ontoma_lut/build.py:68`, `:208`). ChEMBL's EPAR slugs could
  link a product to a molecule directly, before any name matching.
- **FDA-label indications design**
  (`~/vault/Projects/Project-Platform/FDA-Label-Indications-Design.md`):
  - Chose the openFDA bulk (CC0, weekly) and filtered to Rx, NDA/BLA, with an
    `indications_and_usage` section: 4,378 labels on 2026-11-13.
  - Drugs come from the label's application numbers via the Drugs@FDA reports (no drug
    NER).
  - Single-ingredient labels only, at first.
  - Staged output is keyed by set_id + text hash.
  - That design carries over directly; swap `indications_and_usage` for
    `adverse_reactions`.
- **Measured exact-name linking** against Platform 26.12 `drug_molecule` (19,411
  molecules; names, synonyms, trade names, lowercased; suffix and common-salt stripping),
  script `scripts/link_names.py` [V]:
  - EMA authorised medicines: 1,488 of 1,571 (95%) have every ingredient matched; 9
    partly matched; 74 not matched. The misses are mostly vaccines ("COVID-19 mRNA
    vaccine", "rabies vaccine (inactivated)", pneumococcal conjugate) and new INNs
    (daraxonrasib, garadacimab).
  - openFDA Rx NDA/BLA (part 3): 458 of 479 (96%) matched; 19 not matched. The misses are
    mostly labels without `substance_name` (BLAs, immune globulins, tissue products).

## 4. Other sources (availability and licence only)

| Source | Availability | Licence | Use? |
|---|---|---|---|
| UK eMC (medicines.org.uk) | SmPC HTML/PDF per product | Terms forbid use "to create or populate a database" and commercial reuse; scraping detected; licensed through Datapharm [P, https://medicines.org.uk/emc/privacy-notice-and-legal] | No |
| MHRA products (products.mhra.gov.uk) | SPC/PIL/PAR PDFs for UK national licences; points to EMA for central ones [P, https://products.mhra.gov.uk/about] | OGL v3 unless stated, but commercial reuse may be charged (£500 minimum) [P, https://www.gov.uk/government/publications/reproduce-or-re-use-mhra-information/reproduce-or-re-use-mhra-information] | Later, if national-only drugs matter |
| Health Canada DPD | Extracts (~116 MB text, updated 2026-12-01); product monographs per product, PDF [P/I, https://www.canada.ca/en/health-canada/services/drugs-health-products/drug-products/drug-product-database/what-data-extract-drug-product-database.html] | DPD terms page 404; OGL-Canada not confirmed | Not for MVP |
| PMDA (Japan) | English package inserts for only 3 drugs; Japanese is official [P, https://www.pmda.go.jp/english/safety/info-services/drugs/package-inserts/0001.html] | No reproduction or use for profit | No |

## Implications for design

1. **FDA first: openFDA bulk, Rx, NDA/BLA, original packager.** About 4.3k labels with an
   AR section (3,802 NDA + 536 BLA, before dropping repackagers and medical gases).
   - The licence is CC0 and the clinical-staging path and set_id+hash keying exist.
   - Send `adverse_reactions_table` HTML plus the AR text, with the flattened table text
     removed.
   - Rough size: ~7k chars per label → ~30M chars (~8M input tokens) [I from the part-3
     mean].
2. **Keep ANDA labels out of the MVP.** Their AR sections copy the reference drug [I].
   They would multiply cost ~8× (35.6k Rx labels with AR) for little new information. Use
   one label per application number, then per ingredient set + route; a text hash avoids
   re-extraction.
3. **EMA second, from PDFs: 1,540 authorised products.**
   - Split each PDF into its SmPCs (up to 6 per PDF) and extract 4.8 from the first SmPC
     per form. Compare the others by text hash.
   - Use pymupdf `find_tables` (or pdfplumber) with a stitching step that carries SOC
     headings across page breaks.
   - EMA tables give frequency **categories** directly. They are the best source for the
     frequency field.
4. **Model frequency two ways.** EMA uses categories (very common … not known). FDA uses
   % per arm with placebo and dose columns. The schema needs both a category and numeric
   incidence (drug arm, comparator arm, N, dose). For FDA, map % to an EU-style category
   only as a derived field.
5. **Table context is metadata.** Columns carry dose (Jardiance 10 vs 25 mg), combination
   (Keytruda mono vs + chemo) and population. Provenance should record table id/caption +
   row + column. The SPL XML or the openFDA HTML gives cell addresses; PDF tables give
   page + row/col.
6. **Drug linking:**
   - FDA: application number → Drugs@FDA report drugs (as the indications design does),
     then UNII, then name.
   - EMA: the ChEMBL EPAR cross-ref, then INN name.
   - Exact names already link ~95%; the gap is vaccines and very new INNs.
   - Combination products need the same rule the indications design left open.
7. **Separate postmarketing text from clinical-trial text** (FDA 6.2, often
   SPL-unclassified with a title). Postmarketing reactions have no frequency by
   definition: frequency "not known".
8. **Watch EMA ePI (FHIR).** Once it is live with bulk access, it would replace PDF
   parsing. Do not build on it now.
9. **Attribution:** EMA requires "EMA acknowledged as the source" in each copy. The
   dataset and the web page must carry it. openFDA is CC0, so attribution is courtesy only.

## Questions for David

1. FDA scope: NDA/BLA original-packager labels only, or also one ANDA label per
   ingredient where no NDA/BLA label exists (discontinued brands)?
2. Is "EMA acknowledged as the source" enough for our licence needs? Or should we ask EMA
   whether MAH-authored PI counts as third-party content?
3. Frequency schema: store FDA per-arm incidences (drug %, placebo %, N, dose) as numbers,
   or reduce them to EU categories?
4. For multi-SmPC EMA PDFs (strengths and forms), one extraction per product or per
   SmPC?
5. Boxed warnings and W&P are later. Should the staging DAG fetch them now (they are in
   the same openFDA record) so they do not need a second pass?
6. Can I get read access to a pipeline `intermediate/chembl_molecule`? With it I can
   measure the UNII and EPAR cross-ref joins; the public output drops them.
