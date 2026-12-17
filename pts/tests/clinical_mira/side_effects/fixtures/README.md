# Fixtures

PDF slices of EMA product-information documents, built by `build_fixtures.py`
(pypdfium2 page slicing; no content is altered).

- `vaxchora_4_8.pdf`: pages 1-6 of the Vaxchora product information (section 4.8 over two pages).
- `no_section.pdf`: page 1 of the same document (title page, no section 4.8).
- `two_smpcs.pdf`: the opening and 4.8 pages of the first two SmPCs in the Xarelto product information.
- `no_4_9.pdf`: two pages drawn by `build_fixtures.py` (not an EMA slice): a 4.8 that runs into
  `5. PHARMACOLOGICAL PROPERTIES` with no 4.9 heading.
- `near_duplicate_smpcs.pdf`: the `1. NAME` page and 4.8 to section 5 of the 5 mg and 10 mg SmPCs in the
  Olanzapine Glenmark product information (EMEA/H/C/001086); their 4.8 texts differ in page numbers only
  (word 5-gram Jaccard 0.90).
- `pdfplumber_blind.pdf`: the tablets SmPC's `1. NAME` page and its 4.8 to 4.9 pages in the Norvir product
  information (EMEA/H/C/000127), from which pdfplumber reads no characters and pdfium reads them all.

Source: European Medicines Agency (EMA), https://www.ema.europa.eu. EMA documents are reused
with acknowledgement of the source.
- `offset_cropbox.pdf`: two section 4.8 pages of an EMA product information whose crop box sits 0.004 points
  above the page's bounding box (the box that made pdfplumber reject the section's page box).
