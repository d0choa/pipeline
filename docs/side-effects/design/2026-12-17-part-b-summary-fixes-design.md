# Part B: summary fixes on the stored extractions (short design)

Status: approved by David on 2026-12-17, as cut ("cut plan B and write plan C with the sample first"). Follows Part A
(D40–D48). Table captions, footnote marks and the term as written moved to Part C
(`2026-12-17-part-c-table-structure-extraction-design.md`), because the extraction loses them and only a new
extraction can keep them.

## Why

Part A's readers and Ines's review found summary rules that misread what the stored extractions already hold. They
also found a quote check that drops rows the label states. None of this needs a new extraction. Part C will reuse
the same summary code, so these fixes carry over.

## Goals

1. **Look for the event in the whole sentence (Ines #5).** `grounding.ground` drops 26,147 extractions as
   `event_not_in_quote`, and 1,116 product–event pairs are lost outright.
   - When the quote is on the page but does not name the event, widen it to the sentence or table row around it,
     on the same page, and test again.
   - Rows recovered this way carry `quoteWidened = true`. The judge samples them as a stratum of their own.
2. **Voting rules from the Part A readers** (research note, "Readers"):
   - A stated table band outranks a band derived from a prose percentage (Kalydeco, Rybelsus p9).
   - A scoped entry's band comes from its own percentage, or is null (Ibrance "very common 0.1% (grade 4)").
   - An `unstated` context does not vote `product` when it is on a page where the same event has a column-typed
     regimen context (Keytruda's repeated SmPC).
   - A row whose entries are all `class`, `component` or `other_product` cannot be `product` (Afstyla, Kyinsu).
   - Partners are matched against `studiedWith` after canonicalising ("endocrine therapy" covers letrozole and
     fulvestrant; "IVA" is ivacaftor, a component).
   - The 16 rows with no eligible own context or not primary, from the final review's Minor 1, are checked against
     these rules.
3. **Indication from 4.1 (Ines #3).**
   - Read section 4.1 for every product with the same pdfium locate.
   - Haiku reads it, in about 1,550 requests for under $1. What it names adds to `studiedWith` (Myocet: "in
     combination with cyclophosphamide").
4. **Version fields (Ines #7).** `pdfSha256` and `downloadedAt` (the GCS object's creation time) go on `products` and
   the summary. pts computes them from the PDF it already reads; pis is unchanged.
5. **Normalise population and treatment before merging rate entries.**
   - Kalydeco Rash has 27 entries for about 7 facts; the readers counted about 45 rows of unmerged entries.
   - Strip "(n=…)", fold "X-treated patients" and drug-name-only treatment wordings into one key, and drop a leading
     drug name.
   - Merge an `unstated` entry into an `alone` entry that has the same rate and population.
   - Keep the study when the label names one, so a bare "males" no longer holds two rates from different studies.
6. **Collapse term variants within a label**: "ALT increased" / "Increased ALT" / "Aminotransferase increased";
   Keytruda "bilirubin increased" / "blood bilirubin increased"; "severe X" and "immune-mediated X" fold into X as an
   entry with its scope.
   - Within one product only, by a word-order-free key plus a short list of laboratory forms.
   - Cross-label synonyms stay in plan 3.
7. **Mark outvoted entries.** `frequencyByPopulation` entries carry `won` (or an `outvoted` flag), so entries that
   differ only by the vote no longer look like duplicates (final review). Needed before plan 3 or the platform reads
   entries.

## Non-goals

- Anything the extraction loses: these are Part C.
- No new extraction prompt.
- Ines's headline rule (only combination excluded) waits for Part C. Without the treatment carried to every row,
  a combination table's unstated rows would vote, and looser rules leaked 4 in 40 in Part A.
- No MedDRA in outputs.

## How it runs

It is a pts-only rebuild, like Part A's rerun:
- `logic_version` 9;
- extractions reused;
- the judge cap aimed at widened and changed rows.

**Budget:** $6 of Claude spend, under $1 of it Haiku and the rest the judge. Merged entries and terms change more rows for the judge.

## Gates (against Part A, `efc671f659fa-p922902c3`)

- No stored row is lost, unless a reader rule moves it or a variant merge folds it into another row of the same product. Each one is explained, and merges are listed.
- OnSIDES and gold precision no worse (−0.005), and recall no lower.
- Judge weighted precision no worse. The widened stratum is reported on its own.
- 40-row sample of widened quotes: at most 2 that are not the product's rate for that event.
- Entries per row on the 10 reader labels fall, with no rate lost: every rate of a merged entry is still in one entry.
- Re-read 5 of the 10 Part A reader labels (Keytruda, Ibrance, Kalydeco, Rybelsus, Afstyla). The findings in goal 2
  should be fixed.

## Left to the builder

- The sentence boundary for widening: `.` and `;`, or a table row.
- The 4.1 prompt.
- Where `quoteWidened` sits: a context column, rolled up to the summary.
