# The six example labels (Opus reader E) — read only, no code changes, no commits, no subagents

Design goal 3 of Part C (`docs/side-effects/design/2026-12-17-part-c-table-structure-extraction-design.md`, in the
repository at `/home/dev/pipeline-side-effects/.worktrees/se-plan-1`): the extraction records the drug given alone,
from the caption, column header, section heading or introducing sentence, on every row of that table and on its
continued pages. The design's examples, from these labels:

| Label | Where the label states the drug alone |
|---|---|
| Capecitabine Accord (002386) | Table 5 caption: "capecitabine monotherapy" |
| Sprycel (000709) | the sentence introducing Table 5: "SPRYCEL used as single-agent therapy" |
| Revlimid (000717) | Table 1: "lenalidomide maintenance therapy" |
| Tecentriq (004143) | Table 3 column header: "Atezolizumab monotherapy" |
| Opdivo (003985) | Table 18: "Nivolumab monotherapy" |
| Akynzeo (003728) | "palonosetron alone" is **one component** of the fixed combination, never the product alone: it stays `component` |

Each packet (`<Label>.md`, PDFs in `../pdf/`, 2026-12-18 intake) holds the summary rows, the entries, a **Scope
blocks** table (contexts grouped by page, `tableNumber`, `regimenType`, `scopedTreatment`, `treatmentFrom` and
`attribution`, with the caption, heading, column and section texts they carry) and the 4.8 page texts. Render the
4.8 pages to PNG (see `../README.md`) and read the tables from the images.

For each label check, block by block:
1. **Drug-alone tables:** every block of the drug-alone table (including continued pages) has `regimenType` `alone`,
   a `scopedTreatment` that is the label's own wording, and the `treatmentFrom` level that states it (caption,
   column, heading, section). Rows from it are `product` and give the headline.
2. **Combination tables and columns:** typed `combination` with the right partners, attribution `combination`, and
   no headline from them on a drug-alone label.
3. **Label-level defaults** (`treatmentFrom` `main_regimen` or `indication`): only where nothing nearer states a
   regimen, and right for the label.
4. **Akynzeo:** every palonosetron-alone context is `component` (not `product`, not `other_product`); the fixed
   combination's own table is `product`.
5. **Source:** `source`/`sourceFrom` from the caption or heading that says clinical trial or post-marketing.

Per label give: blocks checked, blocks right, each wrong block (page, table, what the label says, what we have),
and a one-line verdict READ RIGHT / NOT RIGHT. Write `examples-reading.md` in this folder with a totals table, the
patterns ranked by cost with a proposed fix, and end with `STATUS: DONE`.
