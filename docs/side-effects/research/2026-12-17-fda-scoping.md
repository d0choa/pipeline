# FDA scoping: sources, selection, units, and Ines's notes

2026-12-17 · research for the FDA design draft (`../design/2026-12-17-fda-extraction-design.md`) · brief:
`2026-12-17-fda-scoping/BRIEF.md`

The data checks ran on 2026-12-16 and 17 on the devbox. Downloads stayed in the session scratchpad and are not kept; the
scripts are in `experiments/side_effects/fda_scoping/`. Claude spend: **$0.094**, one Haiku batch (section 6). Counts
marked *sample* come from three of the 14 openFDA label partitions (60,000 labels); the others are full counts.

## Summary

- **DailyMed SPL XML, not openFDA JSON, should carry the text.** Every current DailyMed Rx label sampled was in openFDA
  at the same version (600 of 600), but openFDA has no vaccine labels, flattens tables into the section text (the tables
  come again, separately, as HTML without their position), and leaves about 15k current Rx labels without the `openfda`
  block that a `product_type` filter needs. SPL XML keeps tables in place, with captions, spans and footnotes.
- **Filtering on `openfda.product_type` drops current prescription labels (Ines is right).** 67% of openFDA label
  records have no `openfda` block. Most are the last versions of products no longer listed (71 of 100 sampled), but 29
  of 100 are current DailyMed labels. That matches the gap between 52,565 current DailyMed Rx labels and 37,691
  harmonised Rx records in openFDA.
- **Drugs@FDA is not "only the initially approved version".** It lists 30,161 approved-label PDFs, 26,732 of them for
  supplements. 2,452 of the 3,107 NDA/BLA applications with a marketed Rx product have at least one supplement label.
  The PDFs are CDER-only and lag the SPL (median 230 days behind the current SPL version).
- **History exists.** DailyMed keeps every SPL version and serves old ones as zips (`getArchivalFile.cfm`). 173 of the
  200 TAC 2017 set ids have a version published in 2016–2017, and the archived text matches TAC's (word Jaccard
  0.956–0.995 for 5 of 6 checked).
- **Most labels are copies; generics are not exact copies.** On 32 complete ingredient groups (1,493 labels):
  repackagers and relabelers file 64% of the labels; one label per application number keeps 25%; SIDEKICK-style dedup
  keeps 22%. A generic's AR text against the closest brand label with the same route: word-shingle Jaccard median 0.84,
  and only 18% reach 0.9. Caching units by content (as the record store does) cuts "every label" to the distinct units,
  but that is still 9 times the units of one label per application in these groups.
- **NDA/BLA alone misses 16–19% of marketed Rx ingredients.** These are ingredient sets (with or without route) sold
  only under ANDAs, nearly all (90%) because the brand was discontinued: vincristine, pyrazinamide, streptomycin,
  ketoconazole, hydrocodone with acetaminophen. Drugs@FDA flags a reference-standard ANDA for 1,447 marketed products.
- **FDA AR sections are mostly percentages by arm.** In Rx NDA/BLA original-packager labels (*sample*, 605 with AR): 81%
  give a %, 7% use CIOMS-like words, 64% have tables (1.9 per label). A third of the tables have a placebo column, 38%
  another arm, 21% a combination-like column, 31% dose columns. 54% of labels open the section with a list of the
  reactions described in Warnings and Precautions.
- **The spike ($0.094) shows what changes for FDA.** Whole sections are too big for one request: 6 of 15 stopped at 32k
  output tokens, the JSON swollen by long evidence quotes. The "described elsewhere" lists were never extracted.
  Component columns of a fixed-dose combination were labelled two different ways on the same label. On two archived TAC
  labels, exact-string recall against TAC's AR mentions was 1.00 and 0.71. Of Xofigo's five misses, two are other
  wordings of events we extracted; the others are a cross-reference item, a risk statement and an umbrella term.
- **For methotrexate, EMA 4.8 already holds most of FDA's Warnings and Precautions classes.** Our EMA run has
  hepatotoxicity, liver and renal failure, renal toxicity, neurotoxicity, lymphoma and infertility for Jylamvo. The gap
  is embryo-fetal toxicity (EMA 4.6, FDA boxed warning, 5.1 and 8.1).
- **EMA and FDA overlap.** 84% (exact names) to 87% (looser) of the 1,543 EMA products have every active substance in an
  FDA product. Most misses are CBER products (vaccines, factor products, gene therapies) and name variants.

## 1. What we checked

| Check | Data | Section |
| --- | --- | --- |
| openFDA counts by product type, application kind, sections | openFDA API, 2026-12-16 and 17 | 2, 3 |
| Feature table per label (class, flags, sections, lengths, AR tables) | openFDA label partitions 1, 7, 13 of 14 (*sample*, 60,000 labels) | 3, 4, 5 |
| Is an unharmonised label current? | DailyMed web services, 130 labels (two random draws) | 2.5 |
| DailyMed Rx labels in openFDA, same version? | 600 DailyMed Rx labels (six date-ordered pages) | 2.5 |
| Label history | Drugs@FDA data files (2026-12-15); DailyMed `history.json` and archive | 2.4, 2.3 |
| Complete groups for dedup | all openFDA labels of 32 ingredient sets, stratified by group size (1,493 labels) | 4 |
| Units across labels | the same 32 groups, AR split into subsection-anchored chunks | 4.1 |
| Marketed brands without a harmonised label | openFDA counts by application number vs Drugs@FDA; 10 brands looked up on DailyMed | 2.5 |
| ANDA-only ingredients, reference standards | Drugs@FDA `Products`, `MarketingStatus`, `Applications` | 4.4 |
| OTC inclusion | *sample* OTC labels against openFDA `drugsfda` (29,518 applications) | 4.6 |
| AR tables, arms, frequencies | *sample* Rx labels with AR (20,207) | 5 |
| Extraction spike | v7 prompt, Haiku 5.5, 15 requests on 9 labels | 6 |
| Methotrexate | DailyMed SPL (Teva injection; Jylamvo US), EMA Jylamvo PDF, our EMA snapshot | 7 |
| TAC 2017 | guidelines, 200 gold/train XML, OSF reference standard, DailyMed archive | 8 |
| SIDEKICK | arXiv 2602.19183v1 (HTML), GitHub code (read, not run) | 4.5 |
| EMA–FDA overlap | EMA products snapshot `efc671f659fa-p922902c3` vs Drugs@FDA and openFDA names | 9 |

## 2. Sources

### 2.1 Comparison

| | openFDA drug label | DailyMed SPL | Drugs@FDA | DailyMed archive |
| --- | --- | --- | --- | --- |
| What | SPL sections as JSON fields, one record per set id [1] | the SPL XML as submitted, current version per set id [4][5] | application, product, submission, marketing status, reference flags; URLs to approved-label PDFs [8] | every earlier SPL version of a set id [4][7] |
| Rx / OTC | both [1] | both, plus vaccines (doctype 53404-0) and other types [4] | Rx, OTC, discontinued (CDER) [8][9] | all |
| Vaccines | **none found** (no `VACCINE` product type; no Shingrix) [checked] | 119 current vaccine labels [4] | no: CBER products are not on Drugs@FDA [9] | yes |
| Versions | one per set id; includes the last versions of discontinued products (no `openfda` block) [checked] | current only (older ones under Archives) | approved-label PDFs per original and supplement approval, from about 1998 [checked] | all versions, with dates |
| Tables | flattened into the section text; again as HTML in `*_table` fields, position lost [checked] | XHTML in place: caption, `thead`, spans, footnotes [checked] | PDF | XHTML |
| Identifiers | set id, version; `openfda`: application number, UNII, RxCUI, product type, original packager (harmonised records only) [2] | set id, version, document type; in the XML: application number, marketing category, NDC, UNII; RxCUI from the mapping file [5][6] | application number, product number, active ingredient names, RLD and reference-standard flags | set id, version |
| Size | 266,000 records; 14 zips of 46–144 MB, 1.8 GB in all [3] | Rx release 6 zips, 55,611 files, 17.0 GB; remainder (vaccines) 2,631 files, 0.67 GB; homeopathic 15,260 files [5] | a 6 MB zip of tables; PDFs one by one | one zip per version |
| Cadence | weekly [1] | daily, weekly and monthly update zips [5] | weekdays [8] | as published |
| Licence | CC0 [10] | no statement on the DailyMed pages; NLM works are public domain, but company-submitted content may not be [11][12] | US government | as DailyMed |
| API | yes; without a key 240 calls a minute and 1,000 a day [23] | web services: `spls.json` (filter by doctype), `history.json`, `.xml` [4] | no | HTML pages and zip downloads |

### 2.2 openFDA drug label

- 266,000 label records on 2026-12-16 [3]. Product type (harmonised only): OTC 49,791, Rx 37,691, plasma derivative 87,
  cellular therapy 15. 87,584 records have a product type; 178,416 (67%) have no `openfda` block.
- Rx records by application: NDA 4,441, BLA 546, ANDA 31,042. Rx with `adverse_reactions` 36,067. Records without an
  `openfda` block but with `adverse_reactions`: 55,674.
- Sections are text. A section's tables appear twice: flattened into the section string, and as HTML in a
  `<section>_table` field. The HTML keeps `caption`, `thead`, spans and `footnote` elements, but not where the table sat
  in the text.
- The harmonised block needs an exact match, so some records never get one [2]. Our checks say most records without it
  are no longer listed (2.5).

### 2.3 DailyMed SPL and its archive

- 159,044 SPLs on 2026-12-16; human Rx labels (doctype 34391-3) 52,565; OTC (34390-5) 100,243; vaccine labels (53404-0)
  119 [4].
- The full Rx release is six zips (55,611 files, 17.0 GB). Vaccines are in the "remainder" zip; homeopathic labels have
  their own zip [5]. The mapping files include `rxnorm_mappings.zip` (set id, SPL version, RxCUI) [6].
- DailyMed shows "the most recent submitted labeling"; it "may not have been verified by FDA" [7].
- History: `history.json` lists versions with dates. Jardiance has 31 versions (2014–2026). The archive page lists them
  with archive ids, and `getArchivalFile.cfm?archive_id=` returns a zip with the SPL XML. Version 27 (2024) came back
  complete: section 34084-4 with its 26 tables.
- Unlisted labels: a set id that is no longer listed returns 404 on `.xml` (28 of 28 in our status sample), but
  `history.json` and the archive still serve its versions, the last one included (checked on two).

### 2.4 Drugs@FDA

- The data files (2026-12-15) hold 81,806 application documents, 30,161 of them labels: 26,732 on supplements and 3,429
  on original approvals. Applications with at least one label PDF: NDA 4,017, ANDA 653, BLA 473 [8].
- 2,452 of the 3,107 NDA/BLA applications with a marketed Rx product have a supplement label (2,858 have any). Examples:
  Jardiance (NDA 204629) 22 label PDFs, the newest 2025-10-27; Keytruda (BLA 125514) 112, the newest 2026-10-27; Jylamvo
  (NDA 212479) 7, from 2022 to 2026. URL pattern `accessdata.fda.gov/drugsatfda_docs/label/<year>/<appl>s<supp>lbl.pdf`.
- The PDFs lag the SPL. For 573 original-packager NDA/BLA labels in the *sample*, the SPL is newer than the newest PDF
  by more than a month for 355 (62%) and within a month for 154; the PDF is newer for 64. Median: SPL 230 days later.
- CDER posts approved prescribing information to Drugs@FDA; vaccines, allergenics and blood products are posted by CBER
  elsewhere [9].
- `label-sources.md` called Drugs@FDA "no label text". The data files carry no text, but they index the approved-label
  PDFs, which are the only approved history.

### 2.5 How openFDA and DailyMed line up

- Same versions: 600 current DailyMed Rx labels (six pages of `spls.json`) were all in openFDA at the same version; 68
  of them had no `openfda` block: 61 from 2021 (mostly repackagers), 3 from 2024 and 4 from 2026, among them Rybelsus
  (August 2026) and Rapiblyk.
- Unharmonised Rx-format labels (no Drug Facts sections, with AR or indications plus other Rx sections): 29 of a random
  100 are listed on DailyMed today. Earlier stratified draws gave 2 of 30. Pooled, 31 of 130 (24%). The current ones are
  repackagers and relabelers (NuCare, RedPharm, A-S Medication, Direct Rx, Aphena), unapproved drugs (NP Thyroid,
  Phenohytro), kits, some brands (Harvoni 2026, Xyzal, Cosopt PF), and even propoxyphene labels from 2009–2010
  (withdrawn from the US market in 2010). The other 71 are no longer listed.
- So openFDA holds every current label plus the last version of most discontinued ones, but it marks neither. DailyMed's
  document type and listing status do.
- Brands too. Of the 3,107 NDA/BLA applications with a marketed Rx product in Drugs@FDA, 360 (12%; 293 NDA, 67 BLA) have
  no harmonised Rx label carrying their number (openFDA counts by application number, 2026-12-17). Ten checked by brand
  name on DailyMed: 2 have a harmonised label under a sibling application number (Mestinon, Edecrin), 1 a current brand
  label without the block (Rocaltrol, 2023), 1 only a 2010 relabeler label (Feldene), and 6 no DailyMed label found by
  name (Desoxyn, Naprosyn, Lopid, Maxzide, Tessalon, Locoid).

## 3. The corpus in numbers (*sample*: openFDA partitions 1, 7, 13)

| Class | Labels | Rule |
| --- | --- | --- |
| Rx, harmonised | 7,214 | `openfda.product_type` = HUMAN PRESCRIPTION DRUG |
| Rx-like, no `openfda` block | 13,390 | AR, or indications plus another Rx section, and no Drug Facts section |
| OTC, harmonised | 9,236 | HUMAN OTC DRUG |
| OTC-like, no `openfda` block | 28,993 | has Drug Facts sections |
| other | 1,167 | |

- Effective date 2025 or later: Rx harmonised 53%, Rx-like unharmonised 9%. The unharmonised set is mostly old.
- Harmonised Rx by application: ANDA 6,035, NDA 763, none 307, BLA 92. NDA/BLA 855, of which original packager 674 (781
  with AR).
- Flags in Rx labels (regex on product text): device 347, cosmetic 119, sunscreen 118, hand antiseptic 60, homeopathic
  34. In OTC labels: cosmetic 1,390, sunscreen 1,336, homeopathic 1,282, hand antiseptic 1,015.

## 4. Selection and deduplication

### 4.1 Who files the labels (32 complete groups)

We took 32 ingredient sets (UNII sets) from the *sample*, eight from each group-size stratum (1, 2–4, 5–14, 15+ labels
in the sample), and fetched every openFDA label with exactly that UNII set: 1,493 Rx labels, 1,466 with AR.

| Measure | Labels kept | Reduction |
| --- | --- | --- |
| All labels | 1,493 | |
| Original packagers only | 542 | 64% |
| One per application number | 374 | 75% |
| SIDEKICK-like: per product RxCUI, exact then ≥ 0.95 `difflib` on AR, first kept | 332 | 78% |
| Distinct AR texts: exact / normalised / near (≥ 0.95) per ingredient set | 716 / 641 / 214 | 85% (near) |

- The labels not flagged as original packager (openFDA sets the flag only on original packagers) are mostly repackagers:
  Bryant Ranch Prepack 202, A-S Medication Solutions 133, RemedyRepack 80, Proficient Rx 69.
- Example: quetiapine has 159 labels, 24 application numbers, 33 original packagers, 22 near-distinct AR texts.
- The sample is stratified by group size, so these rates describe these groups, not the corpus. SIDEKICK's corpus figure
  is 63% (4.5).
- **Units repeat more than labels.** Splitting each AR text at its subsections (6.1, 6.2, …) and then into chunks of up
  to 3,500 characters gives 5,798 units, of which 1,495 (26%) are distinct; 44% of whole texts are distinct. The record
  store keys units by content, so extracting every label would cost the distinct units only.
- **The selection in the design keeps 59 labels with 161 distinct units** (newest original packager per NDA/BLA
  application, plus the newest original-packager ANDA for a route with no NDA/BLA label). Every label, cached by unit,
  is 1,495 units: 9.3 times as many.

### 4.2 Do generics copy the brand?

- The law says the ANDA label must be the same as the reference listed drug's, except for differences such as
  manufacturer, formulation, and indications carved out under patent or exclusivity (21 CFR 314.94(a)(8)(iv)) [13].
- In the data: for 274 ANDA original-packager labels whose ingredient set and route also have an NDA/BLA
  original-packager label, the best word-3-shingle Jaccard against those labels has median 0.84 (quartiles 0.28, 0.89).
  49 (18%) reach 0.9, 151 reach 0.8. Of the 123 below 0.8, 60 are older than their closest brand label (lag) and 63 are
  not (other formulation or brand: Zithromax vs Sandoz azithromycin; atomoxetine vs the Atoncy label).
- So a brand label stands in for its generics only roughly. Where no brand is marketed, there is nothing to copy.

### 4.3 Dedup keys compared

| Key | What it keeps | Fits our product identity? |
| --- | --- | --- |
| Set id | every listed label | no: repackagers |
| Original packager | one per labeler and product | no: many ANDAs per ingredient |
| Application number (NDA/BLA) | the brand, all strengths and forms the application covers | yes, closest to an EMA product (one SmPC per product). Capsules and tablets can be separate NDAs (Ibrance 207103 and 212436) |
| Ingredient set + route | one per drug and route | yes, for ANDA-only drugs |
| Product RxCUI (SIDEKICK) | one per strength and form | finer than we need; drops labels without an RxNorm mapping |
| AR text hash or similarity | distinct texts | yes, as a cache key (the record store already keys units by content) |

### 4.4 ANDA-only ingredients

Drugs@FDA, marketed Rx products (marketing status 1), grouped by active ingredient set:

| Key | Marketed Rx keys | With a marketed NDA/BLA | ANDA-only | ANDA-only with a discontinued NDA/BLA |
| --- | --- | --- | --- | --- |
| Ingredient names | 2,312 | 1,933 | 379 (16%) | 342 |
| + route | 2,737 | 2,202 | 535 (20%) | 477 |
| Salt-stripped names | 2,172 | 1,833 | 339 (16%) | 307 |
| Salt-stripped + route | 2,636 | 2,130 | 506 (19%) | 455 |

- Examples: nalbuphine, cefpodoxime, codeine with acetaminophen, streptomycin, acamprosate, pyrazinamide, acetazolamide,
  methylergonovine, ketoconazole, megestrol, hydrocodone with acetaminophen, testosterone cypionate, vincristine,
  cimetidine.
- Drugs@FDA flags 1,447 marketed ANDA products as the reference standard (and 2,930 NDA products). That flag picks one
  ANDA per drug when the brand is gone.
- In the 32 complete groups, 14 of 43 ingredient-plus-route keys had only ANDA original packagers (the stratified sample
  over-weights small groups).
- Rx records with no application number (*sample*, 307 labels, 117 ingredient sets): sodium fluoride 39, oxygen 30,
  phenobarbital 14, sulfacetamide with sulfur 13, hyoscyamine 9, lidocaine 8, urea 8; 36 without an ingredient.

### 4.5 SIDEKICK, checked

From the paper (arXiv 2602.19183v1, 6 Dec 2025, CC BY 4.0) [14] and the code [15]:

- Input: DailyMed human Rx full release plus `rxnorm_mappings.txt`. 50,559 set ids.
- Dedup within each product RxCUI (SCD/SBD level): MD5 of the AR section (34084-4), then `difflib` `SequenceMatcher`
  ratio ≥ 0.95, greedy; the first set id met is kept (dictionary order, not the brand or the newest). Set ids without AR
  are kept; singletons are kept. SPLs without an RxNorm mapping are excluded. 50,559 → 18,500 (63.4%).
- Extraction: Gemini 2.5 Flash (through OpenRouter) over all sections except a LOINC blacklist, tables as pipe text. The
  code's README gives about $300–400 and 24–36 h for 18,500 files, and about $20–30 for the HPO mapping.
- Output: 184,512 drug–phenotype pairs, 2,370 ingredients, 14,689 products, 48,458 source SPLs. **No frequencies** ("the
  current release lacks the quantitative frequency data").
- Evaluation: mapping accuracy only (96.7%, 948 of 980 on 50 set ids). No extraction precision or recall.
- The paper does not contain the "0.97 median Jaccard" or "25% of same-drug pairs have the same PT list" figures in
  Ines's note (searched the full text). The Zenodo record could not be read from this box (HTTP 403).

### 4.6 OTC and other exclusions (*sample*, 9,236 harmonised OTC labels)

- 5,147 (56%) have every ingredient also in an Rx or discontinued application (openFDA `drugsfda`) or a harmonised Rx
  label; 3,916 have at least one OTC-only ingredient; 173 have no UNII.
- The flagged categories (labels with a UNII) are large and mixed: sunscreen 1,299, cosmetic 1,331, homeopathic 1,275,
  hand antiseptic 987, lozenge 128. "Ingredient also sold Rx" does not separate them (zinc oxide, alcohol and menthol
  are in Rx applications too).
- Top OTC-only ingredients in unflagged labels: methyl salicylate, camphor, docusate, sennosides, bismuth subsalicylate,
  glycerin, benzalkonium chloride, magnesium hydroxide, oatmeal, bisacodyl, docosanol, homeopathic dilutions.
- OTC labels with an `adverse_reactions` field (178): mouthwash, pyrithione zinc shampoo, isopropyl alcohol,
  benzalkonium chloride, sodium fluoride, sunscreens. None are drugs we would want.
- OTC ingredients whose every Rx application is discontinued: fexofenadine, guaifenesin, dimethicone, cortisone acetate.
  Their clinical-trial reactions live only in archived Rx labels.
- DailyMed already separates homeopathic labels into their own release [5].

## 5. Sections, tables and frequencies (*sample*, Rx labels with AR)

### 5.1 Layout and size

| | Rx NDA/BLA, original packager | Rx ANDA, original packager | Rx other (repackager, none) | Rx-like, no `openfda` |
| --- | --- | --- | --- | --- |
| Labels with AR | 605 | 2,250 | 4,074 | 13,278 |
| PLR format (`warnings_and_cautions`) | 80% | 59% | 55% | 41% |
| Old format (`warnings` + `precautions`, no W&C) | 16% | 37% | 41% | 53% |
| "6.1" heading / "6.2" heading | 71% / 54% | 52% / 51% | 48% / 47% | 38% / 36% |
| Opens with the "described elsewhere" list | 54% | 38% | 36% | 23% |
| Boxed warning | 31% | 36% | 36% | 37% |
| AR characters: median / p90 | 4,622 / 16,171 | 4,441 / 13,962 | 4,546 / 12,653 | 3,954 / 12,659 |

- Other sections, original packagers (median / p90 characters): NDA/BLA W&P 6,325 / 15,262, boxed warning 1,603 / 3,499;
  ANDA W&P 6,902 / 19,132.
- The PLR rule (21 CFR 201.57(c)(7)) asks for clinical-trial rates of the drug and comparators, including placebo, and a
  separate postmarketing listing [16]. FDA's 2006 guidance asks the section to "identify and cross-reference all serious
  and otherwise important adverse reactions described in greater detail in other labeling sections", and calls "rare,
  infrequent, and frequent" unhelpful [17].

### 5.2 Tables and arms

| Tables | NDA/BLA | ANDA | Rx other | Rx-like |
| --- | --- | --- | --- | --- |
| Labels with AR tables | 64% | 54% | 51% | 47% |
| Tables per label with AR | 1.9 | 1.5 | 1.3 | 1.2 |
| Caption | 84% | 46% | 52% | 66% |
| `thead` | 54% | 18% | 20% | 29% |
| Footnotes | 65% | 27% | 28% | 33% |
| Spans (`colspan`/`rowspan` ≥ 2) | 74% | 64% | 55% | 56% |
| Placebo column | 33% | 38% | 55% | 49% |
| Other-arm-like column | 38% | 27% | 19% | 56% |
| Combination-like column (`+`, "plus", "with", `/`) | 21% | 11% | 6% | 9% |
| Dose columns | 31% | 19% | 23% | 20% |
| Severity column (grade ≥ 3, severe) | 12% | 4% | 1% | 1% |
| All-grades column | 24% | 2% | 0% | 1% |
| Caption names a combination | 7% | 2% | 0% | 1% |

Per label (NDA/BLA): any table with a placebo column 32%, another arm 26%, a combination-like column 14%, dose columns
18%, a severity column 7%. Column classes come from header regexes; "other arm" is any header that is not the product,
placebo, a grade, N or %, so it also catches populations and studies.

### 5.3 Frequencies

- A % appears in 81% of NDA/BLA AR sections, 70% of ANDA. CIOMS-like band words ("very common", "uncommon", "1/100")
  appear in 7% and 11%.
- "Placebo" appears in 47% of NDA/BLA AR sections; "in combination with" in 12%; "fatal" or "death" in 36%.
- Typical FDA thresholds: "≥ 2% and more often than placebo" in captions; postmarketing lists carry no rate.

### 5.4 Input form

- openFDA's `adverse_reactions` text is the section with tables flattened into rows of numbers. The spike (section 6)
  read simple flattened tables correctly (8 of 8 Xarelto rates checked matched the SPL table, arm included), but the
  flattened text has no caption-to-table link, no spans and no footnote marks.
- The SPL XML renders cleanly in about 70 lines of code (`spl_render.py`): headings, paragraphs, lists, and each table
  as simplified HTML (caption, header rows, spans) with its footnotes numbered after it. 6.1 and 6.2 are separate
  subsections, so `source` comes from the structure rather than the model.
- The EMA bake-off chose PDF pages because the PDF parsers broke EMA tables (`2026-12-10-input-bakeoff.md`). That reason
  does not carry over: SPL tables are structured data, not layout.

## 6. The extraction spike

One batch (`msgbatch_01Gufu76A4JSNArCWGm7vonr`, Haiku 5.5, effort medium, 32k max tokens) through `AnthropicGoogleCloud`
as `clinical-staging-llm`. System prompt: `extract_v7.txt` unchanged; schema v7. The task text was the only FDA-specific
part: whole section 6, either rendered from SPL XML or openFDA's flattened text. K=1.

| Unit | Input chars* | Stop | Output tokens | Events | Cost |
| --- | --- | --- | --- | --- | --- |
| Acetazolamide (old format, ANDA), SPL / openFDA | 2,288 / 2,130 | end / end | 12,578 / 13,800 | 58 / 59 | $0.0032 / $0.0035 |
| Benicar HCT (fixed combination), SPL / openFDA | 8,109 / 7,834 | end / end | 19,248 / 24,431 | 68 / 71 | $0.0050 / $0.0063 |
| Jardiance, SPL / openFDA | 15,388 / 14,101 | end / **max** | 30,142 / 32,000 | 56 / – | $0.0079 / $0.0083 |
| Jylamvo, SPL / openFDA | 5,850 / 5,879 | **max** / **max** | 32,000 / 32,000 | – | $0.0082 / $0.0085 |
| Ibrance, SPL / openFDA | 33,431 / 25,007 | **max** / **max** | 32,000 / 32,000 | – | $0.0088 / $0.0086 |
| Xarelto, SPL / openFDA | 30,314 / 24,259 | **max** / end | 32,000 / 26,356 | – / 54 | $0.0088 / $0.0072 |
| Shingrix (vaccine, DailyMed only), SPL | 27,285 | end | 14,506 | 34 | $0.0042 |
| Striverdi, 2016 archived version (TAC), SPL | 4,784 | end | 6,434 | 18 | $0.0017 |
| Xofigo, 2016 archived version (TAC), SPL | 6,367 | end | 12,879 | 18 | $0.0034 |
| **Total** | | | | | **$0.0937** |

\* With the task text (357 characters for SPL, 203 for openFDA). Prices: Haiku 5.5 batch, $0.05 input and $0.25
output per MTok, cache reads $0.005 [18]. The 6,675-token system prompt was read from cache on 14 of 15 requests.

What it shows:

- **Units must be small.** 6 of 15 whole-section requests stopped at max_tokens, including Jylamvo's section of 5,493
  characters. About half of the 32k tokens is JSON (52–68k characters in the cut-off outputs), the rest thinking. The
  JSON repeats long quotes: in Jylamvo's SPL output, 125 contexts carry 34 distinct quotes, and one 226-character
  sentence listing less common reactions is quoted 15 times. FDA units need the EMA page size (about 3–4k characters)
  and a rule for short quotes in lists.
- **The "described elsewhere" list is skipped.** Benicar HCT, Xarelto, Ibrance and Jylamvo open section 6 with one
  (Benicar HCT's has 7 items). No event in the parsed outputs came from them. TAC annotates them as reactions.
- **Arms come through.** Jardiance, Shingrix and Xofigo gave placebo rates as `comparator: placebo`; Xarelto gave
  enoxaparin, warfarin and aspirin arms as comparators. Striverdi wrote `placebo` without the prefix (11 contexts).
  Add-on arms ("JARDIANCE 10 mg + Basal Insulin +/- Metformin") come as free text and need the Part A regimen typing.
- **Fixed combinations are unstable.** On Benicar HCT the openFDA run labelled the olmesartan-alone and HCTZ-alone
  columns as comparators, and marked the 37 events of the label's list of reactions reported with hydrochlorothiazide
  ("Digestive: pancreatitis, jaundice, …") `other_product`; the SPL run kept all 68 as `observed`. FDA combination
  labels need the Part A `component` attribution, stated in the prompt.
- **Old format works.** Acetazolamide gave the same events from both inputs, with `source` unspecified.
- **openFDA text is not worse on simple tables**, and was shorter. The case for SPL XML is structure (captions,
  footnotes, spans for Part C, 6.1/6.2), vaccines and coverage, not raw extraction of simple rows.
- **TAC through the archive is feasible.** Against TAC's asserted AR-section mentions: Striverdi 17 of 17 (precision
  0.94 on exact strings); Xofigo 15 of 21 exact, 16 with containment (precision 0.94). Of the five misses, bone marrow
  suppression is the cross-reference item and long-term cumulative radiation exposure a risk statement. "Hematologic
  laboratory abnormalities" is the umbrella term over anemia, lymphocytopenia and the others, which we extracted. "Renal
  impairment" and "secondary malignancies" came out as "renal failure and impairment" (TAC splits the row into two
  reactions) and "secondary malignant neoplasms". String matching undercounts; the scorer needs the PT level (design
  section 8).

## 7. Warnings and Precautions vs EMA 4.4 and 4.6: methotrexate

Labels: Teva methotrexate injection (ANDA 040843, set id 346ec9ce…, Ines's example), Jylamvo US (NDA 212479, Shorla, set
id 96e931f5…, version 15) and Jylamvo EU (EMEA/H/C/003756, SmPC PDF 2026). Toxicity classes found by regex in each
section:

| Class | FDA boxed warning | FDA 5 W&P | FDA 6 lead-in list | FDA 6.1 | FDA 6.2 | FDA 8.1/8.3 | EMA 4.4 | EMA 4.6 | EMA 4.8 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Embryo-fetal toxicity | x | x | | | | x | x | x | |
| Hepatotoxicity | | x | x | | x | | x | | x |
| Renal toxicity | | x | x | | (Teva) | | x | | x |
| Myelosuppression | | x | x | x | x | | x | | x |
| Pulmonary toxicity | | x | x | x | x | | x | | x |
| Dermatologic reactions | | x | x | | x | | x | | x |
| Serious infections | | x | x | | | | x | | x |
| Neurotoxicity | | x | x | | x | | x | | x |
| Secondary malignancy | | x | x | | | (Jylamvo) | x | | x |
| Tumour lysis | | x | x | | | | | | |
| GI toxicity | | x | x | x | x | | x | | x |
| Hypersensitivity | x | x | x | | x | | | | x |
| Infertility | | x | | | | x | x | x | x |
| Medication error (daily for weekly) | | x | | x | | | x | | |

- Sizes (characters): Jylamvo US boxed warning 1,924, W&P 11,038, section 6 5,406 (lead-in 831, 6.1 2,575, 6.2 2,000);
  Teva W&P 12,584. EMA Jylamvo 4.4 14,980, 4.6 4,739, 4.8 7,591.
- Our EMA snapshot already has, for Jylamvo 4.8 (197 rows): hepatotoxicity, liver failure, acute hepatitis, cirrhosis,
  renal failure, renal toxicity, neurotoxicity, leukoencephalopathy, pulmonary toxicity, bone marrow suppression,
  lymphoma, infections, opportunistic infections, Pneumocystis pneumonia, infertility, oligospermia. It has no
  embryo-fetal row.
- The FDA AR section names every W&P class in its lead-in list ("Hepatotoxicity [see Warnings and Precautions (5.5)]").
  Extracting that list gives the FDA classes without reading section 5.
- So: AR and 4.8 are the comparable pair, as Ines says. W&P adds detail (monitoring, risk factors, some rates), and the
  pregnancy toxicity sits in EMA 4.6 and FDA 8.1 on both sides.

## 8. Evaluation resources

### 8.1 TAC 2017 ADR

- 200 labels (101 train, 99 test), sections AR (200), W&P (197), boxed warning (79); mean characters 10,068, 6,915 and
  2,066 [19]. Tables are flattened text: 85 of 476 sections contain runs of numbers.
- Mentions: AdverseReaction 26,488, Severity 1,881, Factor 1,164, DrugClass 413, Negation 271, Animal 130. Relations:
  Hypothetical 3,097, Effect 2,635, Negated 451. 13,381 unique positive reactions across the labels.
- Guidelines [20]: annotate "fatal" as an adverse reaction, not severity; annotate placebo-arm reactions as negated;
  annotate hedged statements ("may cause") as hypothetical with a factor; annotate bulleted lists introduced as adverse
  reactions, including "described in greater detail in other sections", without their headings; do not annotate section
  headings or SOC names. The reference standard keeps reactions that are not negated and not hypothetical through an
  animal or a drug class, so hedged reactions stay in it.
- Death and fatal: 241 reaction strings in 114 of 200 labels (fatal 86, death 57, deaths 21, died 19, sudden death 9,
  mortality 8). Our v7 puts "fatal" in `severity` (Xarelto "Fatal bleeding", severity fatal), so the TAC scorer must map
  it.
- All 200 TAC set ids are in openFDA today (131 harmonised); the current text has moved on (latest effective year 2026
  for 68). DailyMed lists a 2016–2017 version for 173. For 6 sampled labels, the archived version before February 2017
  matched TAC's AR text with word Jaccard 0.99, 0.984, 0.978, 0.956, 0.995, and 0.782 (Kyprolis, 26 tables).
- The OSF reference standard (`FinalReferenceStandard200Labels.csv`, 2.6 MB) lists set id, section LOINC, MedDRA PT and
  LLT, and the matching string [21]. MedDRA stays inside the scorer (D11).

### 8.2 Others

- **OnSIDES** (US labels from SPL; AR, W&P and BW): agreement benchmark as for EMA (D13); its US part is the closest
  like-for-like comparison. Not re-checked here.
- **SIDEKICK**: agreement only, effects without frequencies (4.5). D29.
- **SIDER 4**: 1,430 drugs, 140,064 drug–ADR pairs, frequencies for 39% [22]. The paper does not mention EMA labels.
- **EMA gold** (12 labels, D13) does not apply to FDA text. An FDA gold does not exist.

## 9. Overlap with EMA

- Of the 1,543 EMA products in the snapshot, 1,289 (84%) have every active substance, by exact normalised name, in an
  FDA product (Drugs@FDA, any status, plus openFDA `drugsfda` and *sample* label names); 1,338 (87%) with a looser word
  match.
- Of the 205 products not matched even loosely, 110 (54%) are CBER-type products by name: vaccines (Cervarix, Rotarix,
  ProQuad, mRNA vaccines), clotting factors (Advate, BeneFIX, NovoSeven), plasma products, cell and gene therapies. CBER
  products are outside Drugs@FDA. The rest are name variants (ibandronic acid, fampridine, isavuconazole, mercaptamine,
  alendronic acid with colecalciferol) and EU-only products (vildagliptin, agomelatine, mifamurtide, tegafur). A
  ChEMBL-id join would close the name gaps.

## 10. Ines's notes, point by point

| Point | Verdict | Evidence |
| --- | --- | --- |
| Duplication comes from every marketer and repackager filing its own label | **Holds**, and it is not the only cause | 64% of labels in 32 complete groups are not original packagers. Generics add near-copies; one application can also have several set ids (forms, kits) |
| SIDEKICK groups by product RxCUI, exact then ≥ 95% similar AR, keeps the first; 50,559 → 18,500 (63%) | **Holds** | Paper and code (4.5). Not said in the note: SPLs without RxNorm mapping are dropped; the kept label is arbitrary, not the brand or newest; RxCUI is per strength and form |
| "Very similar (same drug, same source, 0.97 median Jaccard)"; "25% of same-drug pairs have exactly the same PT list" | **Unverified** | Not in the SIDEKICK or SIDER 4 papers; source unknown. Our text measure: generic vs closest brand median 0.84; 214 near-distinct texts in 1,466 labels |
| US generics must copy the brand label's text | **Partly** | The rule allows carve-outs and differences (21 CFR 314.94(a)(8)(iv)) [13]. In data, 18% of generics reach 0.9 Jaccard to the brand; half of the low ones lag. 16–19% of marketed Rx ingredients have no marketed brand to copy |
| Filtering on `openfda.product_type` silently drops relevant Rx labels | **Holds** | 67% of records lack the block; 24–29% of unharmonised Rx-format labels are current; about 14.9k current Rx labels (52,565 vs 37,691). Brands too: 360 of 3,107 marketed NDA/BLA applications have no harmonised label with their number (Rybelsus, Harvoni, Rocaltrol current without the block) |
| Keep relevant OTC; drop sunscreens, SPF cosmetics, antimicrobial soaps, cough drops, homeopathics | **Partly** | The exclusions are right, but no OTC Drug Facts label adds trial reactions: OTC AR fields are mouthwash, shampoo, antiseptics. Better: leave OTC out, cover OTC ingredients through Rx labels. "202 of the 1,509" could not be reproduced (base unknown); our *sample* has 1,282 harmonised and 2,432 unharmonised homeopathic OTC labels |
| W&P differs from AR; AR refers to section 5; high-level toxicities sit in EMA 4.4 and 4.6; needs another workstream; our pipeline does not fit those sections | **Partly** | AR ↔ 4.8 holds; the lead-in list holds (54% of NDA/BLA). But for methotrexate, EMA 4.8 also has the hepatic, renal, pulmonary, neuro and malignancy classes; only embryo-fetal toxicity is 4.6/8.1-only. W&P is not much longer than AR (median 6.3k vs 4.6k) and has some rates. A later warnings workstream for both sources is reasonable, but not needed to start |
| openFDA field names: old style combined `warnings_cautions`, new style separate `warnings` and `precautions` | **No** (reversed) | PLR (new) has one section 5, field `warnings_and_cautions`; old format has `warnings` and `precautions`. NDA/BLA: 80% PLR, 16% old |
| openFDA provides generics and repackagers | **Holds** | 31,042 Rx ANDA records; `is_original_packager` marks repackagers |
| openFDA provides JSON by section | **Holds**, with a caveat | Section text with tables flattened; table HTML separate, position lost |
| openFDA has only the current SPL, no archives | **Partly** | One version per set id, so no history. But not only current: most records without `openfda` are last versions of discontinued products |
| Drugs@FDA provides only the initially approved version | **No** | 26,732 supplement label PDFs; 79% of marketed NDA/BLA applications have one. PDFs, CDER only, lagging the SPL (median 230 days) |
| SIDER: 85% of EMA drugs also had an FDA label | **Figure unverified; conclusion holds** | Not in the SIDER 4 paper, which names no EMA source (its labels came "from national registries and charity organizations") [22]. Our check: 84–87% of EMA products have all substances in FDA products |
| TAC needs a different format (older labels, not in openFDA, XML) | **Partly** | TAC text is flattened XML. But all 200 set ids are in openFDA, and DailyMed archives hold the 2016–2017 SPL versions for 173, matching TAC's text. Run our SPL path on the archived versions |
| Compare with the current label to see how much changed | **Superseded** | The archive gives the same version; no need to estimate drift |
| An adapted prompt on old XMLs would not measure our prompt | **Holds** | Agreed; the archive route measures the production path |
| Split document handling from extraction rules, so one prompt takes XML, PDF or JSON | **Holds, and already done; not sufficient** | The code already splits them: rules in `extract_v7.txt` (system), document handling in `PDF_TASK` (user message). The spike ran v7 unchanged with an FDA task text. FDA still needs its own units (size), and a few FDA rules (cross-reference list, components, quote length) |
| Take care with "fatal"/"death" (separate rows in TAC) | **Holds** | Guideline: "fatal" is a reaction, not severity; 241 such strings in 114 labels. Our schema keeps "fatal" in severity; the scorer maps it |
| Take care of negated terms | **Holds** | TAC also marks placebo-arm reactions as negated, and keeps hedged ones as asserted; our `assertion` (negated, placebo_only, hypothetical) maps to it with those two adjustments |

## 11. Prices and cost yardsticks

- Batch prices [18]: Haiku 5.5 $0.05 / $0.25 per MTok (prompts up to 100k tokens); Sonnet 5.5 $1 / $5. Batch cache
  reads: Haiku $0.005, Sonnet $0.05. Billing goes through `AnthropicGoogleCloud`; whether its rates equal these list
  prices is still an open question in `open-questions.md`.
- EMA full run: Haiku $42.46 for 18,462 requests ($0.0023 each, page units, K=3), Sonnet judge $12.73 for 1,998; 1,530
  products. Part A rebuild $20.8 in all.
- The spike's whole-section requests cost $0.0017–0.0088, almost all output. Bounded units should cost about the EMA
  rate per request.

## 12. Not checked, or only estimated

- Corpus-wide dedup: estimated on 32 groups, not run on the full DailyMed release (17 GB; a pipeline job).
- The 0.97 Jaccard, 25% identical-PT and SIDER "85% of EMA drugs" figures: source not found.
- "202 of the 1,509" homeopathic: base not identified.
- Zenodo record of SIDEKICK: HTTP 403 from this box; sizes and file list unread.
- DailyMed content licence: no statement found on DailyMed pages; openFDA's CC0 covers the same SPL text.
- OnSIDES US numbers were not re-derived; `prior-art-and-benchmarks.md` has them.
- The archive's coverage for the 27 TAC set ids without a 2016–2017 version, and drift for the other 167.
- The spike is K=1 on 9 labels: it shows failure modes, not rates.
- Unapproved drugs, medical gases and kits: counted in the *sample*, not reviewed label by label.

## Sources

1. openFDA drug label API: https://open.fda.gov/apis/drug/label/
2. openFDA harmonised fields: https://open.fda.gov/apis/openfda-fields/
3. openFDA download index: https://api.fda.gov/download.json (export of 2026-12-16)
4. DailyMed web services (`spls.json`, `history.json`, `.xml`): https://dailymed.nlm.nih.gov/dailymed/app-support-web-services.cfm, https://dailymed.nlm.nih.gov/dailymed/webservices-help/v2/spls_api.cfm, https://dailymed.nlm.nih.gov/dailymed/webservices-help/v2/spls_setid_history_api.cfm
5. DailyMed full releases and updates: https://dailymed.nlm.nih.gov/dailymed/spl-resources-all-drug-labels.cfm
6. DailyMed mapping files: https://dailymed.nlm.nih.gov/dailymed/spl-resources-all-mapping-files.cfm
7. About DailyMed: https://dailymed.nlm.nih.gov/dailymed/about-dailymed.cfm; archive: https://dailymed.nlm.nih.gov/dailymed/archives/index.cfm
8. Drugs@FDA data files: https://www.fda.gov/drugs/drug-approvals-and-databases/drugsfda-data-files
9. FDA, FAQ on labeling of prescription medicines: https://www.fda.gov/drugs/fdas-labeling-resources-human-prescription-drugs/frequently-asked-questions-about-labeling-prescription-medicines
10. openFDA licence (CC0): https://open.fda.gov/license/
11. NLM web policies (copyright): https://www.nlm.nih.gov/web_policies.html
12. DailyMed "in use" labeling not verified by FDA: [7]
13. 21 CFR 314.94(a)(8)(iv): https://www.law.cornell.edu/cfr/text/21/314.94
14. Ashhad, Mashkova, Henao, Hoehndorf. SIDEKICK. arXiv 2602.19183v1 (2025): https://arxiv.org/abs/2602.19183; resource https://sidekick.bio2vec.net/
15. SIDEKICK code: https://github.com/bio-ontology-research-group/sidekick
16. 21 CFR 201.57(c)(1), (c)(6), (c)(7): https://www.law.cornell.edu/cfr/text/21/201.57
17. FDA guidance, Adverse Reactions Section of Labeling — Content and Format (2006): https://www.fda.gov/media/72139/download
18. Claude pricing: https://platform.claude.com/docs/en/about-claude/pricing
19. TAC 2017 ADR track and data: https://bionlp.nlm.nih.gov/tac2017adversereactions/
20. TAC 2017 annotation guidelines: https://bionlp.nlm.nih.gov/tac2017adversereactions/AnnotationGuidelines_TAC2017ADR.pdf
21. TAC reference standard on OSF: https://osf.io/9hsxq/
22. Kuhn et al. The SIDER database of drugs and side effects. NAR 44(D1):D1075 (2016): https://academic.oup.com/nar/article/44/D1/D1075/2502602
23. openFDA authentication and rate limits: https://open.fda.gov/apis/authentication/
