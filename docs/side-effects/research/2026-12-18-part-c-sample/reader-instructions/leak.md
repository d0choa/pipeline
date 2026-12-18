# Part C leak check (Opus reader L) — read only, no code changes, no commits, no subagents

Goal: 40 summary rows that waited for table structure in Part A (product rows on drug-alone labels whose unstated
contexts sat in a combination block, D46) now have a **product** headline. Check each against the label page and
decide whether the headline band is the drug's OWN band or a combination band taken as the drug's own (a LEAK).

Input, in this folder:
- `leak_sample.md` (and `.parquet`): the 40 rows (seed 11): product, term, headline band, its source, `treatmentFrom`,
  `sourceFrom`, pages and quote.
- `leak_contexts.md`: for each row, the contexts behind it: page, band, percent, `tableNumber`, caption, column
  header, `regimenType`, `scopedTreatment`, `treatmentFrom`, source, footnote ruling, attribution.
- `png/`: every cited page, rendered at scale 1.6. PDFs are in `../pdf/` (render other pages yourself when a table's
  caption or a scope sentence sits on an earlier page).

"Alone or in combination" tables count as the drug's own (D46). A band from a table whose caption, heading, column or
introducing sentence names a partner is a LEAK.

For each row record: product, term, headline, what the page says (the column, caption, heading or sentence the band
sits under), whether `treatmentFrom` names the level that states the regimen, and a verdict: OWN / LEAK /
OTHER-WRONG (say why) / UNCLEAR.

Write `leak-reading.md` in this folder: a method note, the table of the 40 rows, then the counts. Gate: at most 2
LEAK. End with a line `LEAKS: <n>`. Then go on to `../ines/INSTRUCTIONS.md`.
