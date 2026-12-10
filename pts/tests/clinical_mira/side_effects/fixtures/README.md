# Fixtures

PDF slices of EMA product-information documents, built by `build_fixtures.py`
(pypdfium2 page slicing; no content is altered).

- `vaxchora_4_8.pdf`: pages 1-6 of the Vaxchora product information (section 4.8 over two pages).
- `no_section.pdf`: page 1 of the same document (title page, no section 4.8).
- `two_smpcs.pdf`: the opening and 4.8 pages of the first two SmPCs in the Xarelto product information.

Source: European Medicines Agency (EMA), https://www.ema.europa.eu. EMA documents are reused
with acknowledgement of the source.
- `offset_cropbox.pdf`: two section 4.8 pages of an EMA product information whose crop box sits 0.004 points
  above the page's bounding box (the box that made pdfplumber reject the section's page box).
