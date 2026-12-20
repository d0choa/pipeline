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

Done in Part C's sample (2026-12-18 to 2026-12-20) and taken out (D59–D74, `research/2026-12-18-part-c-sample.md`):
- Schema and prompt v8: table number, caption, column, row marks, `term_as_written`, footnotes and scope statements.
  It keeps fixed-combination row marks, conditions written into terms, and the drug-alone treatment.
- Scope statements carried in page order, label defaults, precedence and provenance.
- The footnote join across pages, including Kalydeco's cross-page †.
- The headline rule that replaces D46, with the per-table safety net. This brings back Rybelsus' p9 bands and Kalydeco
  dizziness.
- Cut cells joined across pages.
- Shadowing within one table (Ibrance creatinine).
- The intake:
  - formerly authorised medicines;
  - the 31 dropped products;
  - one document per medicine;
  - `_en.pdf-<n>`;
  - retries in a second pass;
  - the incremental download.
- Quarter pages and the first-page SmPC count.
- The `_retry_flagged` capped-record fix.
- `INDICATION_MAX_TOKENS` 1000.
- From the Part B leftovers:
  - Kalydeco CPK and `maximum transaminase`;
  - Ibrance's phantom `alone` entries, "(laboratory)" duplicates and 97.4% creatinine;
  - Rybelsus' subcutaneous-semaglutide 3% as `other_product`;
  - comparator arms no longer vote (R3 Q4).

## Before the Part C full run (prerequisites)

- **Docetaxel Mylan 002317: intake rule. Done (Task 12j, `f8c9e49d`); needs a pis image and a new intake (Task 13).**
  - 002317 (Lapsed, EPAR slug `docetaxel-mylan-0`) has no document under its number. Its only label,
    `docetaxel-mylan-epar-product-information_en.pdf`, is filed under 001193, a never-authorised "Application
    withdrawn" row with slug `docetaxel-mylan`.
  - **Rule:** an eligible row with no document, whose slug is a base slug plus `-N`, takes the label of the one
    ineligible row with that base slug. It applies only when exactly one target and one donor share the base and no
    other row holds the document. Each move is logged.
  - **Recovers 2 rows on the 2026-12-18 intake:** Docetaxel Mylan 002317 (from 001193) and Vibativ 001240 (from the
    application-withdrawn 000864). No row moves wrongly. The other eligible `-N` rows without a label (Fluenz,
    Clopidogrel ratiopharm, Ionsys, Valdyn, Liprolog) keep none, because their base-slug row is itself eligible.
- **`scopes.names_another_trial` false triggers. Done (Task 12j, `be07946e`, logic_version 15; widened in the
  final-review fix wave, logic_version 16).**
  - A capitalised token is a trial name only in these cases:
    - a trial-number form (KEYNOTE-087, MM-009, IMpower010);
    - a word of five or more capitals, or the stem of a hyphenated number (KEYNOTE-10, SUSTAIN-6);
    - four or more capitals then a 1–2 digit number ending a phrase ("In STEP 2,", "In ZUMA-5,"; final review M1);
    - capitals next to "trial", "study", "phase N" or an NCT number.
  - Disease and term abbreviations, and the product's brand and INN, never count.
  - On the sample rebuild, 14 contexts regain their section scope (Ibrance 6, Tecentriq 6, Rybelsus 2 NAION). Only 2
    Tecentriq rows change, and only in their adjuvant-NSCLC entry's `treatmentFrom` (row → section).

## Part C sample leaves to the full run (2026-12-20)

**Each item below is rules only, rescorable on stored records** (`max_compute` 0, cents of typing), unless marked
otherwise. A rescore after the full run applies them. Sources:
- the ledger entry "Readers on R4";
- the readers' "Patterns" sections in `research/2026-12-18-part-c-sample/readers-r4/`.

From the ledger entry "Readers on R4" (rules only, rescorable on stored records):
- **Oyavas: a generic "chemotherapy" scope does not match a main regimen listed by name.** 30 rows are `combination`
  instead of `product`, and about 100 Table 1 rows carry a spurious combination entry. A scope matches the main regimen
  when its partners are a subset of `studiedWithPartners`, or are the class word `studiedWith` uses (examples pattern
  1).
- **Footnote marks join across tables** (Revlimid p32). Table 3's ◊ joined Table 2's ◊ footnote, so 20 contexts of 6
  MDS rows are typed `combination`. Join a mark first to a footnote with the same `table_number`. A footnote printed
  above a later table's caption belongs to the earlier table (examples pattern 2).
- **Cells with no `tableNumber` escape the table carry.** Revlimid p32's influenza-like-illness members and p37
  "Peripheral oedema" give 1 wrong row and 2 combination bands that vote. A context with no number takes the
  numbered table whose `columnText` or caption it shares on the page (examples pattern 3).
- **Two grade 3–4 headlines** (Revlimid Herpes zoster `common`, GI perforation `not known`). **Herpes zoster done
  (final-review fix wave, D75, logic_version 16):** the R3 Q8 4c floor is withdrawn, so a severity-restricted band
  never heads a row. **GI perforation stays open:** the rebuild leaves it `not known`, which comes from the
  all-grade post-marketing sentence on p41 ("Gastrointestinal perforations have been reported during treatment with
  lenalidomide"), not from the floor (its grade 3–4 contexts are themselves "not known"). The same rebuild moved 9
  other floor rows to "not known" (Irbesartan Teva hyperkalaemia, Trecondi fatigue, Febuxostat Krka 2, Degevma 5);
  a reader should check them in the Task 14 spot reads (examples pattern 4).
- **The Sprycel p19 caption carry.** Table 7's "in combination with chemotherapy" reaches newly diagnosed CML
  monotherapy rates (3 entries). Carry a caption to the next page only for contexts with the same `table_number` or
  matching column headers, never to prose after the table (examples pattern 5).
- **Ganfort SmPC 2: 2 rows lose their substance mark** and are `product` instead of `component`. A caption "seen
  with either of the active substances" types the table `component` (examples pattern 6).
- **CART class statements.** Kivexa has 8 `product` rows from "during antiretroviral therapy", "combination
  antiretroviral therapy (CART)" and "long-term exposure to CART". They should be `class` (examples pattern 7).
- **Kaftrio † post-marketing regimen footnote.** Liver injury† and Total bilirubin increase† are `component` with no
  headline. A resolved footnote naming a regimen is typed like `combination_only`, and the source stays
  `postmarketing` (batch B pattern 1).
- **Rybelsus footnote b, an other-product band.** "Frequency is based on … with <other product>" should scope the
  cell's band `other_product`. `parentBand` must not copy a band that is not the product's own: Diabetic retinopathy
  complications, Diabetes-related blindness, Vitreous haemorrhage (batch B pattern 3). If Table 1's band is read as the
  label's own, this costs nothing; that needs a decision.
- **`placebo_only` retype** (Ines question 2: 0 of 11 right, 32 contexts):
  - a comparator treatment becomes a comparator context;
  - a drug-named or null treatment with "similar", "the same" or "not significantly different from placebo" becomes
    an observation of the drug;
  - Mepact's "MEPACT plus chemotherapy" 2.1% is a combination context.
- **Source from row markers first** (Ines question 4: 8 right of 20; 589 mixed-source rows). Take the source from the
  row's marker, then the legend, the caption and the section:
  - a caption naming both sources leaves unmarked rows to the legend (Thalidomide †);
  - a "post-marketing event" footnote sets `postmarketing` alone (Opdivo f, g);
  - a descriptive sentence naming no study or setting is `unspecified`.

From the readers' "Patterns" sections (rules only, rescorable on stored records):
- **A post-marketing source statement that lists its events applies to those events only** (Thalidomide p14: 10 wrong
  "not known" headlines, about 25 wrong sources). A following-text scope stops at the next subheading of any level.
  The "not known" rule counts only post-marketing stated by the row, its footnote or its table (batch A pattern 1).
- **Kalydeco and Kaftrio "IVA/TEZ/ELX" typed `alone`.** On a label without drug-alone data, a treatment that names the
  product's own substances is the main regimen. On Kalydeco a text naming tezacaftor or elexacaftor is never `alone`
  (batch B pattern 5).
- **A row's own rateless product statement loses to a listed table cell** (Kaftrio Behavioural changes). In
  `_rated_attribution`, a product, main-regimen, row-scoped context keeps the row `product` (batch B pattern 2).
- **Term-variant duplicates** (9 rows on four labels, batch A pattern 3):
  - after splitting an "A and B" term, drop the whole (D44; Onbrez, Thalidomide, Afstyla);
  - fold "severe skin/cutaneous reactions";
  - fold "sporadic/post-inhalation X" into X.

  Also fold entries that share rate, dose, population and regimen type when one treatment contains the other's trial
  or dose tokens (Rybelsus PIONEER PLUS ×3; batch B pattern 4).
- **A footnote mark binds to every term of a multi-term cell** (Kyinsu ⁹ on nausea and diarrhoea). Set `rowMarks` per
  term (batch A pattern 5).
- **A comparator column typed as this medicine's regimen** (Thalidomide Table 4 MP; 5 rows, no headline cost). A
  column whose header lacks the product's substance is `comparator` (batch A pattern 6).
- **The trial stop cuts a section scope that covers the trial** (Keytruda cHL hypothyroidism, KEYNOTE-087/204
  pneumonitis). Stop a pool's scope at a named trial only when the trial is outside the pool (batch A pattern 7).
- **Severity scopes:**
  - "all or most of which were Grade 1 or 2" and "mild or moderate" are scope `all`, and "Grades 3-5" is severe
    (batch A pattern 8);
  - a bare "incidence of rash events by patient sex" is `all` (Kalydeco; Rybelsus dysaesthesia 2.1 / 5.2%; batch B
    pattern 6).
- **The grade 3–4 band is dropped from grade-3-4-only rows' entries** (Revlimid, 13 rows). Keep a scoped band-only
  entry; it never votes (examples pattern 8).
- **`headingText` holds sentence phrases.** Accept a `headingText` only when it matches a heading line of the page,
  else treat it as `row`. Never carry a `headingText` with a dose onto a sentence that states its own treatment
  (Rybelsus pancreatitis "semaglutide 25 mg and 50 mg"; batch B pattern 7). This is provenance only, except for that
  one dose.
- **Footnote and SOC fragments as rows.**
  - Drop a member whose name is a substring of the parent's SOC header (Ibrance `infestations`).
  - Keep a written "X/Y" compound as the row, with its parts as rate-less manifestations (Ibrance ILD/pneumonitis
    split three ways, Ultibro compound as a reaction; batch B pattern 8).
- **A grouping keeps a headline only when the grouping's own context carries the band** (Ines question 3: 16 of 17
  right). A band never flows up from members.
- **A syndrome description is not a member list** (Ines question 1: 1 of 20). For "may present as", "signs and
  symptoms of", the item is a manifestation without a headline.
- **Smaller:**
  - Biopoin's population column typed `combination` (2 rows);
  - `frequencyCategoryRegimen` `pooled` on Ganfort formulation rows and Opdivo's overlap syndrome;
  - Qarziba "Qarziba without IL-2" typed `alone`;
  - Revlimid Vomiting and Myalgia headline `common` against the highest-frequency rule (examples pattern 9);
  - Thalidomide p14 "thalidomide" is `treatmentFrom` `row` where it should be `main_regimen` (batch A pattern 10);
  - Revlimid Muscle cramp is still `product` from a stored pooled typing. Trace the 86 `nullTreatment` contexts (12g).

**Design questions for David** (no rule until decided):
- **Parent bands on members (D67).** 117 product rows on batch A (Keytruda 115, Kyinsu 2), Ibrance's 24 members and
  Ines question 1 show a group's band as the member's.
  - Readers' proposal: keep the band but mark the headline as the parent's (`frequencyCategorySource = parent`).
  - The parent match should use the row key normalisation ("meningitis (aseptic)").
- **Severity-qualified band columns** (Capecitabine Table 5, Revlimid Table 6 angioedema and SJS; R3 ruling I3).
- **Component rows carrying their own band**, so a fixed combination laid out per substance keeps its frequencies.
- **The band legend and a "both" source** (Ines 4a, R3 ruling I4). No context carries a legend, and "both" is not in the
  closed source vocabulary.
- **A post-marketing-only band as the headline** (Ines question 4). Revlimid SJS, TEN, angioedema and TLS have no
  headline, because their only drug-alone band is post-marketing.
- **A subgroup band over an adult band** (leak #23, Olanzapine GGT adolescent "very common").
- Afstyla's FVIII inhibition band, "based on studies with all FVIII products" (carried from Part B).

**Gates left open by the sample:**
- **Judge.** It was not measured after the first run; measuring it costs about $4.2 for 600 rows. It is measured in
  the full run.
- **Tecentriq recall.** It was 0.778 on the first run and has not been remeasured. The diagnosis estimated 0.991 with
  footnote members.
- **OnSIDES concept arms without Revlimid**, −0.016 and −0.012 (Akynzeo components). This goes to David.

**Deferred minors from plan C's task reviews** (code quality, no output change seen):
- **Task 3:** `merge_parts` builds the schema per unit; a paraphrased 4.8 opening example in the prompt.
- **Task 4:**
  - the done rule is written twice (`_split_done` and `_retry_capped`);
  - `quartered` counts runs whose quarters all failed;
  - the `SPLIT_NAMES` docstring.
- **Task 5:** `grounded_frames` decodes JSON twice; the structure-column mode counts rows, not runs.
- **Task 6:**
  - a heading/section tie at position 0;
  - "Tabelle" is moot;
  - a mismatched quote in a test fixture;
  - the Myocet fixture wording;
  - the schema location.
- **Task 7:**
  - a footnote cannot shadow (F4);
  - off-list fixture labels (Orkambi, Inaqovi);
  - the dtype is set in three places;
  - per-context work in the walk;
  - the cut-cell join is limited to single-context events.
- **Task 8:** a redundant `isMainRegimen` disjunct; stale GREEN evidence.
- **Task 10:**
  - `READERS` numbers are not tied to `sample_manifest.py`;
  - the report's A/B fill-rate note;
  - untested `checks.py` sections.
- **`experiments/side_effects/partB/checks.py`** is broken by Task 8's removal of `layers._TABLE`. It is historical
  (T10 ruling).
- **Task 12c:**
  - the salt half of `_main_is_own` is dead code (Minor 1);
  - a text manifestation no longer takes its parent's vote from a same-page table (Minor 4);
  - `manifestationOf` dedupes by exact string (Minor 7);
  - the pdfium fallback places a short quote at its first match (Minor 9).
- **Task 12f:**
  - the `_parent_columns` nearest-page fallback is not limited to footnote text: count it and spot-check it;
  - the product-naming logic is repeated 3 times in `labels.py`;
  - the Twinrix test passes `inn='x'`;
  - the v2 typing prompt reworks the statin example away from the label wording;
  - the second commit's prefix is `chore:`;
  - `_subheadings` never closes after 4.8.
- **Task 12h:**
  - `summary_frame` runs twice when parent bands exist (see the final review's M3 below);
  - the docstring of `_with_sentences` should say "the longest quote containing it" (Minor 4);
  - `caption_orders` opens a table at the first place the page prints its number, even at a "see Table 5" reference
    (Minor 5).
- **Task 12j:**
  - the next-to-trial path accepts any capital word ("AML studies"); it errs toward dropping a pool scope;
  - the stop list misses ICANS and ASCVD, and drug codes (MK-3475) count as trials; same direction;
  - the pis guards (two donors, a donor without a document) are untested; both are explicit `continue`s, and the Task
    13 move log checks them;
  - recovered rows are appended out of order (`read_manifest` sorts them);
  - `SLUG_PLUS_N` matches names ending in digits (indimacis-125); inert today, logged.

**From the final whole-branch review** (2026-12-20, `final-review.md` in the plan C ledger folder):
- **M2: the `_parent_columns` fallback reaches unscoped prose manifestations, not only footnote members**
  (`labels.py`, 12f deferred). A prose manifestation within 2 pages after its parent's table cell takes that cell's
  regimen copy and `parentBand`; D67 describes this only for table members. Unmeasured: no local snapshot copy survived
  the reboot. **Task 14 check:** count the copied members whose `_table` is null and whose quote is not a footnote
  text, with a 10-row spot read.
- **M3: summary compute time.** The precedence walk (`labels.py`, `map_elements(walk)`) re-types each level's text
  several times per context with no memo, and `summary_frame` runs twice when any `parentBand` exists. The 12h rebuild
  took 4m17s for 123 labels, so the full run's summary should take about 70 minutes, up to 2 hours: inside the 30 h
  timeout, noted in the Task 13 expectations. Cheap later fix: `functools.cache` on `(product, text, level)` inside
  `_precedence`.
- **M4: a null-key footnote resolves off the page** (D61, R1/R2, a deliberate relaxation of Review Focus 3). It errs
  toward a lost headline, not a leak (Revlimid p32 above). **Task 14 check:** the share of marks resolved off-page with
  a null key on either side.
- **M5: `_main_is_own` and `mainIsOwn` are dead code** (`labels.py`): computed, then dropped. `_main_regimen`'s
  docstring still describes the rule (12c Minor 1).

**Task 14 checks from the final review** (reported, not gated): the M2 copied-member count with its spot read, and the
M4 off-page null-key share.

## v9 extraction (deferred by David, 2026-12-18)

These are extraction losses: no summary rule can recover them. A prompt change needs the sample re-extracted to
validate it, about $7.5 (`research/2026-12-18-part-c-sample/diagnosis.md`). From the diagnosis:
- Rivastigmine Actavis placebo "0" cells and a count read as a percentage (p9);
- Exelon's prose percentages (p7);
- Invega's one-run prolactin reads;
- Palbociclib's "(≥ 2%)" threshold read as each event's rate. A rule (P9) would also remove Olanzapine Apotex's real
  "(≥10%)" rates;
- the "Table N" miss on Capecitabine Accord 002386;
- 68 printed footnote definitions no run extracted;
- 5 Tecentriq events in no stored footnote;
- Invega's extrapyramidal member terms, which the gold does not list (a scorer convention, or extraction).

From the R4 readers:
- **Class statements with no context.** Rybelsus "Increased heart rate has been observed with GLP-1 receptor agonists"
  (p10) is not extracted (batch B pattern 10; unchanged since Part A).
- **Kalydeco transaminase threshold triples are missing** in five studies ("> 8, > 5, > 3 × ULN were a, b and c": TEZ/IVA,
  445-102, 445-106, 445-111, 661-113). Part B had the 445-106/111 rates, so check the stored contexts first (batch B
  pattern 4).
- **Severity and rate entries lost or misread in prose** (batch A pattern 4):
  - Kyinsu hypoglycaemia's severe rates and retinopathy 9.3%;
  - Keytruda ALT 9.9% (lymphocytes' rate);
  - Keytruda severe skin `<0.1%` as `uncommon`, with Grade 2 missing;
  - Keytruda hypothyroidism unscoped 0.1%;
  - Onbrez 17–20%.

  A percent-adjacency check on the quote is a rule. The missing rates need the extraction.
- **Missed terms:**
  - Keytruda "myocarditis-myositis-myasthenia gravis overlap syndrome" (footnote ¶, missed in Parts A, B and C);
  - Onbrez's manifestation "throat irritation".
- **Judge and non-ADR rows** (batch A pattern 9):
  - the judge rejects Keytruda "rash pustular". Give the judge the grouped-term footnote list;
  - Onbrez hypokalaemia "similar to placebo" is a row.

## Left from Part B, still open after Part C

From the Part B readers (`research/2026-12-17-part-b-rebuild/reading-batch-{a,b}.md`), not yet confirmed fixed:
- **Libtayo arthritis tie:** a column-group header should type the combination group `combination`.
- **Type a prose rate from its whole sentence:** Keytruda injection-site reactions (#135). Its 2.4% "subcutaneous
  pembrolizumab arm" entry is `alone`, but the sentence says "in combination with platinum doublet chemotherapy".
- **Fold guards (D55):**
  - Do not fold a qualified grouping into a generic one (Keytruda "immune-mediated adverse reactions" into "adverse
    reactions").
  - Entry wordings that stay apart: PIONEER PLUS (above).
- **Carry the study to follow-on sentences.** Kalydeco 445-102's sex and contraceptive rates have no `study`.
- **Entries:**
  - Keytruda's hypothyroidism and hyperthyroidism 0.1% discontinuation rates are read as incidences. Drop a rate whose
    sentence is "led to discontinuation … in N (x%)".
  - Afstyla hypersensitivity gained a `rare (unstated; product)` copy of the class sentence.
  - About 40 Keytruda rows have unmerged duplicate entries.
- **Scorers count comparator contexts.** Decide whether the gold and OnSIDES context scorers drop `isComparator`
  contexts (D58, not yet confirmed by David).
- **Widening recovers comparator-arm readings.** 40% of widened contexts are comparator arms. Decide whether
  `contexts` keeps them.
- **All-scope entries with a stated band and a 0% percent** (24 on v10; Libtayo "Insomnia: very common, 0.0%").
- **Smaller:**
  - Keytruda elevated liver enzymes is `other_product`;
  - Keytruda hypothyroidism 24.7% is `pooled [cisplatin]`;
  - Kalydeco lenticular opacity is a single event;
  - the Rybelsus non-ADR rows (anti-semaglutide antibodies, still wrong at R4);
  - Rixathon late-onset neutropenia's 25%;
  - Saxenda's "gastrointestinal adverse reactions" heading is a row.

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
  medicines are not in the full run (Sustiva, Docetaxel Mylan and Olanzapine Apotex withdrawn; Agamree dropped by the
  input join). Part C's intake brings back Sustiva, Olanzapine Apotex and Agamree; Docetaxel Mylan waits for its
  intake rule (above). On the 8 still in the run the full run scores 0.79 / 0.85 against 0.81 / 0.89 for the gold run, and the
  gap is text added since curation (Thalidomide category precision 1.00 to 0.53). Build the ~30 new gold labels from
  the run's own current PDFs, and include labels that test the regimen rules (Keytruda, Ibrance, Thalidomide) and
  fixed-dose combinations.
- **Refit `confidence`.** Part A fitted a first logistic model (`experiments/side_effects/confidence/`); its bins
  order OnSIDES and gold precision (`research/2026-12-16-part-a-rebuild.md`). Refit when the current-label gold
  lands, with `attribution` as a feature, and choose the release threshold so the bar (D10) holds.

## Next extraction plan

Part C built the input items (D64, D65) and the reading items of 2026-12-14: fixed-combination row marks, footnotes
across pages, conditions written into terms, and cut cells joined. Compound terms (D44) are under "Part C sample leaves
to the full run". The v9 items are above.

Smaller items from reading the full run's labels (David, 2026-12-14), not yet checked on Part C:
- prose phrases that are not side-effect terms (Orkambi "decline in ppFEV1", "worsening liver function");
- Keytruda:
  - members of "severe skin reactions" listed as "Grade ≥ 3 of" lose the grade;
  - counts in small cohorts are not turned into percentages (acute GVHD in 6 of 14 patients after HSCT);
  - population variants reach 14 entries per reaction (one 51% anaemia under three wordings);
- judge coverage under the cap: 23 of 286 Keytruda rows, and 1 of 68 Onbrez and Ultibro rows.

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
