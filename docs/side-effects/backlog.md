# Backlog

Work agreed for later plans. Plan 2 covers evaluation and gold; plan 3 the release integration.

Done in Part A (2026-12-16) and taken out: OnSIDES scoring fixes, a first `confidence`, attribution
(provenance as a field), regimens and scoped headlines, source, dose and severity in the rate entries, punctuation
variants, and from the reading items the pdfium locate and the faster PDF reading. See
`research/2026-12-16-part-a-rebuild.md`.

Done in Part B (2026-12-17) and taken out:
- widened quotes;
- the readers' shadowing, own-substance and scoped-band rules;
- the 4.1 indication read;
- PDF version fields;
- entry keys with rate, study and `outvoted`;
- term variants folded within a label.

From the reading items, "Normalise population and treatment before merging" and "Collapse term variants within a
label" are done, except for what the Part B readers found (below). See `research/2026-12-17-part-b-rebuild.md`.

## Part B leaves to plan C (2026-12-17)

From the readers (`research/2026-12-17-part-b-rebuild/reading-batch-{a,b}.md`) and the widened read. Not fixed by Part
B:

- **Headline rules on structured tables (D50).** Rebuild the block split and the stated-table-band rule on captions and
  column headers, then rerun the leak sample (`leak-reading.md`). They bring back Rybelsus' six p9 headlines, Kalydeco
  dizziness (very common in the table, `common` derived from prose) and about 790 others. Also fix the Libtayo arthritis
  tie: a column-group header should type the combination group `combination`.
- **Type a prose rate from its whole sentence.** A sentence that names another regimen or product must not give an
  `unstated; product` or `alone` entry. Cases:
  - Keytruda injection-site reactions (#135): `product`, no headline. Its 2.4% "subcutaneous pembrolizumab arm" entry is
    `alone`, but the sentence says "in combination with platinum doublet chemotherapy". It should be `combination`,
    "common, with chemotherapy";
  - Kalydeco increased CPK: the 10.4% IVA/TEZ/ELX entry is typed `unstated; product` at 0.67 and outvotes the table's
    combination;
  - Kalydeco rash: 13 IVA/TEZ/ELX rates typed `product`, 30 entries for about 12 facts;
  - Kalydeco "maximum transaminase (ALT or AST)": TEZ/IVA study 661-113 typed `product`;
  - Rybelsus diabetic retinopathy complications: the subcutaneous-semaglutide 3% is typed `alone` (it should be
    `other_product`), and its headline is common;
  - Ibrance: a phantom "patients receiving palbociclib ≥20% (alone)" entry on 10 rows.
- **Footnote marks across pages.**
  - Kalydeco Influenza† and Hypoglycaemia†: the mark is on p13 and the footnote on p14. They stay `product` with no
    headline.
  - The 15 bandless monotherapy rows and their 26 caption-typed `unstated` entries (see "Resolve footnote markers
    across pages" below).
- **Fold guards (D55).**
  - Do not fold a qualified grouping into a generic one: Keytruda "immune-mediated adverse reactions" into "adverse
    reactions" revived a judge-rejected row, now "adverse reactions: very common" in the default view.
  - Folds to add: the "(laboratory)" suffix (Ibrance Anaemia and Blood creatinine increased) and "maximum transaminase
    (ALT or AST)" against "Transaminase elevations" (Kalydeco).
  - Groupings that stay split: "ILD/pneumonitis" (Ibrance, three rows).
  - Entry wordings that stay apart: PIONEER PLUS with and without its dose (Rybelsus).
- **Shadow only within one table.** Ibrance's Table 4 creatinine grade 3 and grade 4 cells (0.3%, 0.2%) are shadowed
  by Table 5's column-typed contexts on the same page.
- **Carry the study to follow-on sentences.** Kalydeco 445-102's sex and contraceptive rates have no `study`, so a bare
  "males" holds 5.8% (445-102) and 32.4% (445-111).
- **Entries:**
  - Keytruda ALT increased still has `9.9% (alone; scope grade 3-4)`, which is lymphocytes decreased's rate;
  - Keytruda severe skin reactions: `<0.1%` is `uncommon` (it should be rare), and Grade 2 0.1% is missing;
  - Keytruda hypothyroidism and hyperthyroidism: 0.1% discontinuation rates are read as incidences. Drop a rate whose
    sentence is "led to discontinuation … in N (x%)";
  - Keytruda "all of which were Grade 1 or 2" is read as scope `other`;
  - Rybelsus dysaesthesia 2.1% and 5.2% are scoped `other`;
  - Afstyla hypersensitivity gained a `rare (unstated; product)` copy of the class sentence;
  - Ibrance creatinine shows 97.4% (the WBC row) from one run;
  - unmerged duplicate entries remain on about 40 Keytruda rows.
- **Scorers count comparator contexts.** The gold and OnSIDES context scorers count `isComparator` contexts: decide
  whether to drop them. Both of Part B's new gold false positives are widened comparator contexts (WC500034925
  diabetes mellitus "0" from the placebo arm; WC500107728 bleeding 13.3%). Dropping them from both runs puts gold
  percent-union precision at Part A's (+0.0002), but costs about 0.19 recall, because the gold annotates
  comparator-arm rates (D58).
- **Widening recovers comparator-arm readings.** 2,871 of the 7,225 widened contexts (40%) are comparator arms, 139 of
  them 0% placebo-type readings. Entries and headlines filter them out, but `contexts` keeps them: decide whether it
  should.
- **All-scope entries with a stated band and a 0% percent** (24 on v10, 110 in Part A; for example Libtayo 004844
  "Insomnia: very common, 0.0%"): usually a mis-read column. Drop the percent (or the entry), or carry the column
  header.
- **Class statements with no context:** Rybelsus "Increased heart rate has been observed with GLP-1 receptor agonists"
  (p10) is not extracted.
- **Smaller:**
  - Keytruda elevated liver enzymes is `other_product` (it should be `combination` [axitinib], or no row);
  - Keytruda's immune-mediated section rates are `unstated`, not `alone`;
  - hypothyroidism 24.7% is `pooled [cisplatin]`;
  - Kalydeco lenticular opacity is a single event;
  - the Rybelsus non-ADR rows (anti-semaglutide antibodies, diabetic retinopathy 4.2%);
  - Rixathon late-onset neutropenia takes the 25% that the label gives for prolonged or late-onset neutropenia
    (widened read, unclear);
  - Saxenda's "gastrointestinal adverse reactions" heading is a row;
  - Afstyla's FVIII inhibition band, which is "based on studies with all FVIII products", needs a decision.
- **Indication read:** 3 reads end at `max_tokens` (000606, 005368, 005738).
- **Retries:** `_retry_flagged`'s `_missing` still counts an attempt-2 record that stopped at `max_tokens` as missing,
  the same abort class as Tecvayli (D56).
- **logic_version:** plan C's bump is 10 → 11 (D57).

Deferred minors from plan B's task reviews (code quality, no output change seen):
- **Task 2:** the `quoteWidened` expression is duplicated in `judge.py` and `evaluate.py`; the determinism assert in
  `test_cap_judges_widened_first` is weak.
- **Task 3:**
  - shadowed contexts feed `quoteFromPage` through `apply_confidence(contexts)`;
  - the loose abbreviation match ("dex" ~ docetaxel; 0 stored hits);
  - stale experiments callers (`regimen_rules.py`).
- **Task 4:**
  - a class row can show a product quote on `otherRates`;
  - `_rated_attribution` has no tie-order test;
  - a docstring should name "not known".
- **Task 5:** an untested page-15 boundary; a quadratic re-join (at most 15 pages); an unrelated ruff reflow in
  `units._find_sections`.
- **Task 6:** a short leading English word read as an abbreviation; a weak `< 8` entry-count test; Part A's fold
  ignores the study; a composite fixture quote.
- **Task 7:** the rule-2 prefix reading is ambiguous; untested `variants.py` branches; the `summary_frame` display
  falls back to the variant when no base-key context is in the row.
- **Task 8:** `stat()` shares its try with the read and the cut; an extra test instead of extending
  `test_rerun_pays_nothing`; the fake for `_is_indication` keys on a prompt substring.
- **Task 9:**
  - the first-match rule attribution misfiled the Libtayo leak;
  - C2 matches any partnerless combination on a `mainIsOwn` label;
  - `checks.py`'s "0% has no band" status over-excuses;
  - a guard test passes before and after C1.
- **Task 11:** duplicated test setup.
- **Task 12a:**
  - `ownWord` re-derives the fold flag indirectly;
  - a null agreement on an unstated context is not shadowed (via `fill_null`), and this is undocumented;
  - `checks.py`'s split-key rescue matches loosely;
  - the Capecitabine fixture was edited to keep its assertion;
  - commit b26d367b's message misnames products;
  - paraphrased `tableLocation` strings in tests.

## Plan 2

- **Incremental EMA download** (David, 2026-12-10). The pis step re-downloads every product
  information PDF on each run: about 3 hours for ~1,540 PDFs, since EMA throttles with 429.
  Copy forward the PDFs whose `last_updated_date` (EPAR documents JSON) is unchanged since the
  previous staging version, and fetch only the changed ones. `latest_procedure_affecting_product_information`
  in the medicines JSON is a second change signal. Claude is already not re-paid: units are keyed
  by page content.
- **ePI coverage spike** (David, 2026-12-10). EMA's electronic product information (FHIR) would
  give section 4.8 as structured text instead of a PDF to cut. Check which products it covers,
  how it is accessed, its licence and whether 4.8 tables survive; if coverage is large, plan its
  use as an input alongside the PDFs. The JSON data files
  (https://www.ema.europa.eu/en/about-us/about-website/download-website-data-json-data-format)
  hold metadata and links only, no SmPC text.
- **Grounding as a confidence feature** (ruling R12, parity note). Grounding costs about 9 points
  of per-run recall and buys no precision; calibrate it into the confidence score instead of
  dropping rows, and consider observed-only agreement.
- **Judge cap** (ruling R14). `max_judge: 2000` in `pts/config.yaml` stands for `side_effects_ema` (the v8 rerun
  and the Part B v10 run used 0, D47 and D57; 14,046 selected rows of the v10 run are unjudged); set it from the calibration's needs. `max_judge` is not in the snapshot tag, so a judging-only change
  needs a `logic_version` bump to get a new tag.
- **Gold on current labels** (D13; David, 2026-12-15). The 12 gold labels came from the SIDER extraction, so five are
  2009–2012 label versions (Exelon, Invega, Thalidomide, Eliquis, Rivastigmine Actavis) and four of the twelve
  medicines are not in the full run (Sustiva, Docetaxel Mylan and Olanzapine Apotex withdrawn; Agamree, see the input
  join below). On the 8 still in the run the full run scores 0.79 / 0.85 against 0.81 / 0.89 for the gold run, and the
  gap is text added since curation (Thalidomide category precision 1.00 to 0.53). Build the ~30 new gold labels from
  the run's own current PDFs, and include labels that test the regimen rules (Keytruda, Ibrance, Thalidomide) and
  fixed-dose combinations.
- **Refit `confidence`.** Part A fitted a first logistic model (`experiments/side_effects/confidence/`); its bins
  order OnSIDES and gold precision (`research/2026-12-16-part-a-rebuild.md`). Refit when the current-label gold
  lands, with `attribution` as a feature, and choose the release threshold so the bar (D10) holds.

## Next extraction plan

Input and reading (from the full run's follow-ups, checked 2026-12-15):

- **Formerly authorised medicines (D45).** `select_products` in `pis/src/pis/tasks/ema_product_information.py`
  keeps `medicine_status` in {Authorised, Withdrawn, Lapsed, Expired, Revoked, Suspended}; adds `medicineStatus`,
  `authorisationDate` and `endDate` to the manifest, `products` and the summary; tests for each status and for the
  two left out. About 384 more products (~1,850 units); the run needs approval (D21).
- **The input join drops 31 authorised products, Agamree among them.** pis joins EMA's documents report to the
  medicines report on `ema_product_number` as written (`pis/src/pis/tasks/ema_product_information.py`, line 72).
  - 4 products carry a trailing space in the documents report (Agamree `"EMEA/H/C/005679 "`, Elucirem, Vueway,
    Hympavzi).
  - 27 have their product-information PDF filed under the number of an earlier refused or withdrawn application of
    the same medicine (Cimzia 000740 refused, authorised as 001037; Mylotarg, Multaq, Liprolog, Vanflyta, Zynyz,
    Roctavian, Eladynos, Eurneffy as "Neffy"…).
  - Strip the number, and when an authorised product has no document under it, join on the EPAR page slug
    (`medicine_url` `…/EPAR/cimzia` to `cimzia-epar-product-information_en.pdf`). That resolves all 31 and changes
    none of the 1,543 already matched. Extracting them costs about $1.
- **Retry failed downloads.** Volibris, Puregon, Qinlock, Zoledronic acid Teva and NovoEight failed on EMA's 429
  throttling after 8 attempts; a retry the next day still got 429 for four (Puregon came through). Retry failures in
  a later pass with a longer wait, or with the incremental download above. Clopidogrel ratiopharm's URL ends in
  `_en.pdf-0`, which `ENGLISH_PDF` rejects: accept a `-<n>` suffix.
- **Split capped pages further.** Tecvayli failed: its half pages still stopped at `max_tokens`. Halve again
  (quarters) when a half caps, to a small depth, before failing the product.
- **Table captions from page text** (D46). About 1,700 product rows on drug-alone labels keep no headline because
  their unstated contexts sit in a combination table that `tableLocation` does not name ("All ADRs/Frequency, Cardiac
  Disorders, Common"), so the block falls back to the page. The PDF names the table every time ("Table 2. ADRs …
  lenalidomide in combination with …", "Table 3: Adverse reactions with cabozantinib in combination with
  nivolumab"). Read the caption above each table from the unit's `page_text`, set the block from it, and type the
  caption like a treatment; that separates combination tables from drug-alone tables with a few combination
  mentions without a count threshold (both count rules leaked 4 in 40 in the post-run sample).
- **Count SmPC starts when pdfium finds none before the first 4.8.** Pomalidomide Teva (EMEA/H/C/006302) reads
  `smpcId` #0 since the faster reading: pdfium missed its "1. NAME OF THE MEDICINAL PRODUCT" on page 1, so its one
  SmPC is numbered from 0 (pages, unit keys and 512 contexts unchanged). Count SmPC starts with pdfplumber on page 1,
  or fall back to it when pdfium finds no start before the first 4.8.

From reading labels:

From reading the full run's semaglutide (Ozempic, Rybelsus, Wegovy, Kayshild, Kyinsu), ivacaftor (Kalydeco,
Orkambi, Symkevi, Kaftrio, Alyftrek), pembrolizumab (Keytruda), tezepelumab (Tezspire) and indacaterol / glycopyrronium
(Onbrez, Ultibro, Seebri) labels against their PDFs (David, 2026-12-14).
Keytruda's three-column Table 2 (monotherapy / with chemotherapy, RT or CRT / with axitinib or lenvatinib) came out
right in about 40 cells checked against the rendered pages, and its footnote of grouped terms (about 135 members) is
complete with the right parents.

- **Keep which rows a fixed combination's table marks as its own.** The CFTR combinations' tables mix rows seen
  with the product (asterisked) with rows from ivacaftor monotherapy and related regimens; the asterisk is lost at
  extraction, so the ear, breast and gynaecomastia rows of ivacaftor alone read as Kaftrio's own. Part A tags
  attribution from the stored text, which no longer holds the marker; the next extraction must keep it.
- **Resolve footnote markers across pages.** Table footnotes are often on the next page, so the reader of the
  cell's page never sees them: Ultibro's footnote 2 (post-marketing) reached dysphonia, on the footnote's page, but
  not angioedema, a page earlier (`unspecified`); footnote 1 ("observed with Ultibro Breezhaler, but not with the
  individual components", glaucoma and pyrexia) has no `source` value at all. Give the reader the section's
  footnotes with every page, and add a provenance value for a combination-only event. The reverse case is the
  largest recall gap of the run: Tecentriq's footnote pages 23 and 89 start mid-list with markers whose rows are on
  the page before ("ac Includes reports of proteinuria, protein urine present…"), so they yield 4 and 16 member rows
  against 223 on page 22, and account for 129 of the 268 events the recall check found missing. Give the reader the
  previous page's marked rows (marker to term) with every footnote page.
- **Conditions and populations written into the term move to their own fields.** Rybelsus "Hypoglycaemia when used
  with insulin or sulfonylurea" and "…with other oral antidiabetic products" collapsed into one row and the `common`
  one was lost; Wegovy and Kayshild have "Hypoglycaemia / Diabetic retinopathy in patients with type 2 diabetes".
- **Join table cells cut at a page break.** Rybelsus "Gastro-oesophageal" (+ "reflux disease" on the next page),
  Kyinsu "Non-arteritic anterior ischaemic" (+ "optic neuropathy").
- **One rule for compound table terms (D44).** Onbrez and Ultibro split them three ways: "Hyperglycaemia and diabetes
  mellitus" and "Bladder obstruction and urinary retention" give the whole term plus both parts (three rows);
  "Pruritus/rash" gives only the two parts; "Oropharyngeal pain including throat irritation" gives the whole, the
  first part, and "throat irritation" as a manifestation. Thalidomide: "Hearing impaired or deafness" and "Menstrual
  disorders including amenorrhea" give three rows each. Per D44: emit only the parts, each context with the term as
  written and a shared-rate flag that reaches the summary entry; no row for the whole term.
- **Smaller:** composite-endpoint parts that are procedures kept as symptoms (retinal photocoagulation, intravitreal
  treatment); prose phrases that are not side-effect terms (Orkambi "decline in ppFEV1", "worsening liver function");
  Rybelsus "anti-semaglutide antibodies" kept because the judge cap left it unjudged (Wegovy's was rejected); Keytruda: members of "severe skin
  reactions" listed as "Grade ≥ 3 of" lose the grade, counts in small cohorts are not turned into percentages (acute
  GVHD in 6 of 14 patients after HSCT), 23 of 286 rows judged under the cap, population variants up to 14 entries
  per reaction (one 51% anaemia under three wordings); 1 of 68 Onbrez and Ultibro rows judged.

## Plan 3 (mapping)

Baseline on the full EMA run: `research/2026-12-14-mapping-baseline.md`. pts's `disease_mapping` against the 26.12-3
lookup table maps 0.680 of summary rows and 0.346 of distinct terms (0.658 / 0.297 with the plain exact lookup).

- **Reference data** (David, 2026-12-14): map against platform run 26.12-3 (`gs://open-targets-pipeline-runs/do/platform-2612-3/`).
- **Fall back to `termCanonical`** when `adverseEvent` finds nothing (+0.8 points of rows, +3 of distinct terms), with
  the spelling retry on (+1.4 points of rows).
- **One id per term**: 10.7% of rows get several (Vomiting two HP ids; Anaemia EFO and MONDO; Depression three).
  Decide a rule (prefer EFO, then MONDO, then HP? or keep all).
- **Synonym layer** for pharmacovigilance and British forms the retry misses: paraesthesia, hypoaesthesia,
  dysaesthesia, anaphylactic reaction(s), "blood X increased" / "X count decreased", injection site terms, NAION.
  The 669 unmapped terms seen in 10 or more products are the place to start.
- **Combination products: report at product level, link every ingredient, never guess attribution** (David,
  2026-12-15). Section 4.8 of a fixed-dose combination (Ultibro, Trimbow, Biktarvy, Janumet) describes the product:
  its tables come from trials of the combination, so splitting them by ingredient would be our inference, not the
  label's. Keep each side effect on the product, link the product to all of its ChEMBL molecules, and flag the row
  as a combination naming the partner ingredients. 158 of the 1,530 extracted products list several active
  substances (`inn` split on `;`; Roclanda, Alyftrek and Voncento use ` / `), mostly antivirals (32), diabetes (28),
  inhaled asthma/COPD (24) and blood pressure (18).
  - Attribute to one ingredient only when the label itself says so (a footnote "observed with component X alone",
    Kaftrio's ivacaftor-monotherapy rows), through the provenance field of the next extraction plan, quoted from the
    label. Do not infer attribution from other labels: Ultibro against Onbrez (indacaterol) and Seebri
    (glycopyrronium) splits cleanly (ischaemic heart disease, tachycardia, muscle spasm only in Onbrez; dry mouth,
    urinary retention, dental caries only in Seebri; glaucoma and pyrexia in neither), but the single-ingredient
    labels already carry that evidence as their own rows.
  - Molecule-level views (an ingredient's drug page) show combination rows flagged, e.g. "as Ultibro, with
    glycopyrronium", so they do not read as single-ingredient evidence (elexacaftor must not appear to cause
    ivacaftor's gynaecomastia). Display is the platform's call.
  - Frequencies are per product (ischaemic heart disease common with Onbrez, uncommon with Ultibro): do not pool them
    by molecule.
  - Not the same case as co-administered regimens in a single-ingredient label (Keytruda with chemotherapy): those
    stay populations naming the partners, with the headline from the drug-alone column (see "Regimens" under Next extraction plan).
- **Restrict mapping to effect ontologies.** Tezspire "Hypersensitivity" maps to `GO_0002524` (a Gene Ontology
  process): the lookup table carries GO labels. Keep EFO, MONDO and HP for side effects, or flag other prefixes.
- **Ranked list of missing terms for EFO** (D12, D27), by number of products, from the same unmapped set.

## Coverage: nationally authorised products

Out of scope for now (David, 2026-12-14); kept here for when it comes back.

Codeine, paracetamol, metamizole (Nolotil) and salbutamol (albuterol) are not in the EMA run: they are authorised
nationally (and mutual-recognition / decentralised procedures), not centrally, so EMA publishes no label. Many old,
widely used drugs are in that set. Sources if coverage becomes a priority: national agencies' product databases
(AEMPS CIMA has an open API; BfArM, MHRA/eMC and others), in national languages. Metamizole is not FDA-approved
either, so the FDA plan does not cover it (David, 2026-12-14).

## FDA plan

- Fetch `boxed_warning`, `warnings_and_cautions`, `warnings` with `adverse_reactions` (D28).
- SIDEKICK comparison on shared drugs (D29).
- Decide the ANDA scope (open question): measure how many Rx ingredients (+ route) have ANDA labels but no NDA/BLA label.
