# Part B: summary fixes from Ines's review (short design)

Status: draft for David's approval, 2026-12-17. Follows Part A (D40–D47); review notes checked against the full
data on 2026-12-16 (research note and decision log D44, D45).

## Why

Ines's review found five issues that the full data confirmed. Four lose or blur facts the label states (quotes cut
short, combination tables without a name, joined terms, the indication). The fifth leaves no record of which PDF a
row came from. All five can be fixed in pts on the stored extractions, with no re-extraction.

## Goals

1. **Look for the event in the whole sentence (Ines #5).** `grounding.ground` drops 26,147 extractions as
   `event_not_in_quote`, and 1,116 product–event pairs are lost outright. When the event is missing from the quote,
   widen the quote to the sentence (or table row) around it on the same page and test again. Rows recovered this way
   carry `quoteWidened = true`, and the judge samples them as a stratum of their own.
2. **Table captions from the page text (#2, D46).** Read the caption above each table ("Table 2. ADRs …
   lenalidomide in combination with …") from the unit's page text. Use it as the block key in place of the page
   fallback, and type it like a treatment with the existing Haiku regimen typing. Target: the ~1,700 product rows on
   drug-alone labels that wait for a headline, with a leak sample of 40 at or below 1 in 20.
3. **Joined terms (D44).** Keep the split rows. Each context carries `termAsWritten` ("nausea/vomiting"), and the
   summary entry gets `sharedRate = true` when its rate belongs to a joined term. These are found from the quote at
   summary time: parts with the same quote, the same rate, and a joined form "A/B", "A or B" or "A and B" in the
   quote. Part B adds no row for the whole term.
4. **Indication from 4.1 (#3).** Read section 4.1 for every product, using the same pdfium locate, and add what it
   names to `studiedWith` and `regimenColumns` evidence (Myocet: "in combination with cyclophosphamide"). Haiku reads
   it, about 1,550 requests, under $1.
5. **Version fields (#7).** Add `pdfSha256` and `downloadedAt` (the GCS object's creation time) to `products` and the
   summary, computed in pts from the PDF it already reads. No pis change.

6. **The Part A readers' summary-level findings** (research note, "Readers"):
   - A stated table band outranks a band derived from a prose percentage (Kalydeco, Rybelsus p9).
   - A scoped entry's band comes from its own percentage, or is null (Ibrance "very common 0.1% (grade 4)").
   - An `unstated` context on a page where the same event has a column-typed regimen context does not vote `product`
     (Keytruda's repeated SmPC).
   - A row whose entries are all `class`, `component` or `other_product` cannot be `product` (Afstyla, Kyinsu).
   - Partners are matched against `studiedWith` after canonicalising ("endocrine therapy", "IVA" = ivacaftor).
   - The CFTR labels get a `regimen marks lost` flag until the next extraction.

## Non-goals

- No new extraction prompt. The extraction-side items wait for the next extraction plan: the CFTR asterisk marker,
  footnotes across pages, cells cut at a page break, and terms that carry a condition.
- Withdrawn products (D45) are a separate plan, which needs a budget approval.
- No MedDRA in outputs.

## Approach (my call; the alternative was a re-extraction)

Re-extracting with a prompt that emits the term as written and the caption would cost about $50 for 1,543 labels and
would reopen every rate Part A just checked. All five fixes can be computed from the stored extractions and page
texts, so Part B is a pts-only rebuild like Part A's rerun:

- `logic_version` 9;
- `max_compute` guard unchanged (extractions reused);
- judge capped at about 600 new requests, about $4.7, aimed at the widened and caption-changed rows.

Expected Claude spend is under $6 in all.

## Gates (same as Part A, against the Part A snapshot p922902c3)

- No stored row is lost, apart from rows whose block changes from a caption, each one explained.
- OnSIDES and gold precision no worse than Part A (−0.005), and recall no lower.
- Judge weighted precision no worse, with the widened stratum reported on its own.
- 40-row leak sample for captions: at most 2 leaks.
- 40-row sample of widened quotes: at most 2 that are not the product's rate.

## Left to the builder

- The exact sentence boundary for widening (`.` and `;`, or a table row).
- The caption regex.
- How a caption that spans two lines is joined.
