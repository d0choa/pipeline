# Part C: keep table structure at extraction, sample first, then one full run with the withdrawn medicines

Status: draft for David's approval, 2026-12-17. Follows Part A (D40–D48) and the Part B cut, which David asked for
on 2026-12-17 ("cut plan B and write plan C with the sample first").

## Why

Five gaps have one cause: the extraction does not keep the table's structure.

| What the extraction loses | What it costs today |
|---|---|
| Table number and caption | About 1,700 product rows on drug-alone labels have no headline (D46 falls back to the page) |
| Row footnote marks | Kaftrio and Kalydeco are about 60% right on attribution (readers, Part A) |
| Footnotes on the next page | Tecentriq: 129 of 268 recall misses. Ultibro's post-marketing and combination-only marks are lost |
| Cells cut at a page break | Rybelsus "Gastro-oesophageal" / "reflux disease"; Kyinsu NAION |
| The term as written when it is split | D44's shared-rate flag would have to be guessed from the quote |

Rebuilding this structure from pdfplumber text after extraction is a heuristic. It is weakest where we need it: on
scrambled reading order, on continued tables and on footnote pages. The model already sees all of it on the page
image, so plan C asks the model for it.

## Goals

1. **Schema v8: table structure on every context.** New fields on `SideEffectContext`, each written as the page
   writes it:
   - `table_number` ("Table 2"). For a table continued from the context page, give that page's number.
   - `table_caption`, the table's title. For a continued table, take it from the context page.
   - `column_header`, the heading of the column the value sits in (the arm, dose, population or grade).
   - `row_marks`, the footnote markers attached to the row or term (`*`, `†`, `a`, `1`, superscripts), as a list.
   - `term_as_written`, the cell text before splitting ("nausea/vomiting"). Null when nothing was split.

   `adverse_event` stays without markers, as v7 has it. `table_location` stays, for comparison with v7.
2. **Footnotes as their own list.** On `SideEffectExtraction`, add `footnotes: list[{marker, text, table_number}]`,
   one entry per footnote on the page, whether or not any row on the page carries its marker. Code then joins the
   marks to the footnotes. The join is first within the page, then with the pages before and after it in the same
   section, by table number and marker. The reader does not need to see the next page.
3. **Prompt v8** with rules for these fields, and with the v7 rules kept. Two v7 rules change:
   - "A table continued from the previous page" now also takes the caption and the table number.
   - The joined-term rule keeps the split and records `term_as_written` (D44).

   From Ines's review (2026-12-17), checked on the Part A snapshot:
   - **`treatment_description` records the drug alone too.** Of the table contexts, 83% (161,072) carry no
     treatment, and only 5,473 say "alone". Capecitabine Accord has 331 unstated contexts and 7 "capecitabine
     monotherapy", although its Table 5 caption says monotherapy.
     - The cause: the v7 field description and examples name only placebo or comparator, combination and pooled.
     - The fix: v8 says the field also records the drug given alone. It is taken from the table caption, the column
       header, the section heading or the sentence that introduces the table or list. It applies to every row of
       that table on every page, including continued pages.
     - Examples, from the labels: "capecitabine monotherapy" (Capecitabine Accord Table 5), "SPRYCEL used as
       single-agent therapy" (Sprycel, the sentence introducing Table 5), "lenalidomide maintenance therapy"
       (Revlimid Table 1), "Atezolizumab monotherapy" (Tecentriq Table 3 column header), "Nivolumab monotherapy"
       (Opdivo Table 18).
     - Akynzeo's "palonosetron alone" is one component of a fixed combination, not the product alone. It stays a
       `component` example (typed so correctly today), never a drug-alone one.
   - **`source` is carried over the same way.** 53% of table contexts (103,590) have `unspecified`. A caption, heading
     or introducing sentence that says post-marketing or clinical trial applies to every row of that table on every
     page.
   - `table_caption` covers the caption, or else the sentence or heading that introduces the table.
   - **The regimen comes from anywhere the label states it (David, 2026-12-17), not only the caption.** A sentence often
     scopes what follows far from the table:
     - the 4.8 opening ("The safety profile is based on pooled data from 2,500 patients receiving monotherapy");
     - a subsection heading ("Monotherapy", "Combination with ipilimumab");
     - a paragraph before or after a table;
     - a footnote;
     - a sentence in the row's own prose.

     The page being read may not show it, so:
     - **Scope statements as their own list.** `SideEffectExtraction` gets `scope_statements: list[{text, treatment,
       source, applies_to}]`. There is one entry for each sentence, heading or caption on the page that says which
       treatment or which source the content after it, or a named table, comes from. `applies_to` is a table number,
       `following text` (until the next heading of the same level) or `section`.
     - **Code carries them in page order.** A scope applies to the contexts it covers on this page and on the next
       pages, until a statement at the same level replaces it. Each scope is typed with the regimen typing once.
     - **Label-level defaults** fill what is still unstated:
       - the main-regimen read from the 4.8 opening and the tables (`studiedWith`, Part A);
       - section 4.1's indication (Part B): "as monotherapy" or "in combination with".

       They fill but never override a stated regimen.
     - **Precedence**, nearest first:
       1. the context's own text;
       2. its row's footnote;
       3. its column header;
       4. its table's caption or introducing sentence;
       5. a subsection heading or a following-text scope;
       6. a section scope (the 4.8 opening);
       7. the main-regimen read;
       8. section 4.1.

       The same order applies to `source`.
     - **Provenance.** Every context records where its treatment and source came from (`treatmentFrom`, `sourceFrom`:
       row, footnote, column, caption, heading, section, main regimen, 4.1). Each headline is then traceable to the
       sentence that scoped it, and the readers can check the chain.
   - **Conditions written into the term** move to the fields that exist for them; there is no new field.
     - A patient group goes in `patient_population`: Wegovy "Hypoglycaemia in patients with type 2 diabetes".
     - A co-medication goes in `treatment_description`: Rybelsus "Hypoglycaemia when used with insulin or
       sulfonylurea".
     - A dose goes in `dose`.
     - `adverse_event` holds the bare term, and `term_as_written` keeps the original. Each condition then becomes its
       own rate entry, and the Rybelsus band that is lost today survives.
     - Timing and setting qualifiers ("during infusion") stay in the term until they show up in volume.
   - **Smaller rules from the readings:**
     - Procedures are not symptoms (retinal photocoagulation, intravitreal treatment).
     - Prose phrases that are not side-effect terms are left out ("decline in ppFEV1", "worsening liver function").
     - Sentences about adverse events that are not adverse reactions give no row (Rybelsus retinopathy AEs 4.2%).
     - Members of a "Grade ≥ 3 of" list keep the grade as their severity (Keytruda severe skin reactions).
4. **Summary, using the new fields.**
   - **The headline counts every context that is not combination (Ines, 2026-12-17).**
     - Unstated, alone and main-regimen contexts vote; combination, sequence, comparator and component contexts do
       not.
     - This replaces D46's block rule, and is safe only once treatment and source are carried to every row: today a
       combination table's rows are mostly `unstated` at row level, which is why looser rules leaked 4 in 40 in Part A.
     - As a safety net, an unstated context in a table whose typed rows are all combination follows the table, and
       the block is `(smpcId, table_number)`.
     - It is gated by the leak sample.
   - The caption, the column header and each resolved footnote text are typed with the existing regimen typing
     (`regimens.type_regimen`, with Haiku where the rules are undecided). Precedence: footnote, then column, then
     caption, then the context's own `treatment_description`.
   - A footnote that says where a row was seen sets the context's attribution or source:
     - combination only;
     - a component alone;
     - post-marketing;
     - "observed with X but not with the individual components".
   - `sharedRate` comes from `term_as_written` (D44).
   - Cells cut at a page break: a context whose term ends the page in a table and does not ground on its own is
     joined to the first row of the same table on the next page. The join happens when both have the same table
     number and the join grounds.
5. **Intake for the full run.** These come from the backlog and cost little, so they ride along:
   - Formerly authorised medicines (D45). The status set is Authorised, Withdrawn, Lapsed, Expired, Revoked and
     Suspended. `medicineStatus`, `authorisationDate` and `endDate` go to `products` and the summary.
   - The 31 products the input join drops: strip the number, and fall back to the EPAR slug.
   - Download retries with a longer wait.
   - Accept a `_en.pdf-<n>` URL.
   - Tecvayli: split a capped half-page again, into quarters.
   - The 006302 SmPC count.
   - **Incremental EMA download.** Copy forward the PDFs whose `last_updated_date` (EPAR documents JSON) is unchanged
     since the previous staging version, and fetch only the changed and new ones. The withdrawn medicines are new.
     This avoids about 3 hours of throttled downloading per run.

## Sample first

Run on a sample of about 130 products, with the same pipeline, seeds and checks as the earlier reruns:

- the 100-product sample of plans 2a–2e, so the results compare with every earlier rerun;
- the 10 Part A reader labels;
- the 8 gold medicines that are still authorised, plus the 3 withdrawn gold medicines, which test the D45 intake
  (Olanzapine Apotex, Sustiva, Docetaxel Mylan 002317);
- the other CFTR and footnote-heavy labels: Orkambi, Symkevi, Alyftrek, Tecentriq and Yescarta;
- the condition-in-term labels: Wegovy and Kayshild (Rybelsus is in the reader set).

**Cost:** about $8–10, with judging. A plan C budget of $15 covers the sample, a possible second sample, and the
reading.

**Sample gates** (against the Part A snapshot on the same products):
- The fill rates:
  - `table_number` on at least 95% of table contexts, and a caption or introducing sentence on at least 90% of
    numbered tables;
  - table contexts with an unstated treatment fall from 83%, and with an unspecified source from 53%;
  - the six example labels read right by a reader;
  - on the reader labels, at least 95% of contexts whose regimen the label states anywhere in 4.8 (or in 4.1) carry
    it, with the right `treatmentFrom`.
- At least 90% of footnote marks resolve.
- On the 1,700-row set, restricted to sample products, the headline is recovered on at least 80%, with a leak
  sample of at most 2 in 40.
- Kaftrio and Kalydeco attribution, by a reader: at least 90% right.
- Tecentriq recall per page at least 0.95.
- OnSIDES and gold precision no worse than Part A (−0.005), and recall no lower.
- Judge precision no worse than Part A.
- No product fails at the output cap. The longer output is the main risk: the half and quarter split catches it,
  and the share of capped pages is reported.
- The Rybelsus hypoglycaemia conditions become separate entries, and the `common` band is kept.
- A reader pass on the 10 labels, as in Part A. The readers also rule on Ines's open questions on the sample:
  pure symptom descriptions as manifestations (#4), `placebo_only` without placebo named, `grouping` rows with a
  headline, and mixed-source rows.

## Full run

After the sample passes, the full run takes about 1,960 labels: 1,543, plus the 31 recovered, plus about 384
withdrawn medicines.
- **Cost:** about $70–80. The last full run cost $55 for 1,543 labels, judging included; v8's output is longer.
- **Approval:** this needs David's approval under D21. I will ask with the sample's figures.
- **Gates:** the full-table gates of Part A, against `efc671f659fa-p922902c3`, on the products both runs share.
  Withdrawn medicines are scored on their own.

## Non-goals

- No change of model or reading approach (Haiku 5.5 on PDF pages, three runs, D15).
- No FDA work.
- No mapping changes (plan 3).
- Nationally authorised EU products stay out.

## Approaches considered

| Approach | Verdict |
|---|---|
| Patch from page text after extraction (captions by regex, footnote marks matched by text) | Rejected (David, 2026-12-17). It is fragile on reading order and on continued tables. It needs a leak-sampled rule for each gap. |
| **Ask the model for the structure; code joins across pages** | **Chosen.** One prompt change fixes five gaps at the source, and code keeps the deterministic parts (joins, typing precedence). |
| Give the reader the next page too (three-page units) | Rejected for now. It adds about 50% input per unit, and the footnote list plus a code join covers the same case. |

## Left to the builder

- The exact field descriptions and the prompt wording. The quote rules of v7 stay.
- How the summary records the footnote text (an entry field or a context column).
- The quarter split depth.
- The sample manifest, built from the products listed above.
