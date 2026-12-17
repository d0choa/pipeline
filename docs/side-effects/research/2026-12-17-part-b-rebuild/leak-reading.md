# Part B leak check: reading of the 40 sample rows (Opus reader)

Source: `docs/side-effects/research/2026-12-17-part-b-rebuild/leak_sample.md`. PDFs from
`gs://side_effects_staging/ema/2026-12-10/input/ema/pdf/`, cited pages rendered at scale 1.6 into `png/` and read
from the images. Table captions were checked in the page text where the table starts on an earlier page.
"Alone or in combination" tables count as the drug's own (D46).

| # | Product | Term | Headline | What the page says | Verdict |
|---|---------|------|----------|--------------------|---------|
| 1 | 004556 (pegfilgrastim) | Injection site pain | common | p8 ADR table, General disorders, Common column ("Injection site pain¹") | OWN |
| 2 | 004174 (semaglutide) | Injection site reactions | uncommon | p9 ADR table, General disorders, Uncommon column | OWN |
| 3 | 006427 | Flushing | very common | p10 single ADR table, Vascular disorders, Frequency category "Very common" | OWN |
| 4 | 003982 (Vaxelis) | Hypersensitivity | rare | p6 Table 1 (clinical trials and post-marketing), Immune system disorders, Rare | OWN |
| 5 | 001059 (clopidogrel) | Eosinophilia | uncommon | p10 clopidogrel ADR table, Blood and lymphatic, Uncommon column | OWN |
| 6 | 004076 (bortezomib) | Catheter related complication | uncommon | p19, continuation of Table 7 (MM patients treated with bortezomib in clinical trials plus all post-marketing), General disorders, Uncommon | OWN |
| 7 | 000762 (sitagliptin) | upper respiratory tract infection | common (derived) | p7 prose: AEs "regardless of causal relationship … in at least 5 % and more commonly in patients treated with sitagliptin". Sitagliptin's own population, not combination | OWN (note: ≥5 % is only a lower bound, so the band could also be very common) |
| 8 | 000406 (Glivec) | Haemolytic anaemia | rare | p13 Table 1 tabulated summary, Blood and lymphatic, Rare | OWN |
| 9 | 004163 (Cabometyx) | hypokalaemia | very common | p15 is the end of Table 3 "Adverse reactions with cabozantinib in combination with nivolumab" (p13 caption; p15 footnote: frequencies "may contain contributions … from nivolumab used in a combination"), Investigations, Very common | LEAK (the monotherapy Table 2 on p12 also lists hypokalaemia as very common, so the value happens to match, but it was taken from the combination table) |
| 10 | 002255 (clopidogrel) | Acquired haemophilia A | very rare | p8 / p43 clopidogrel table, "Very rare, not known*" column. No asterisk on the term, so very rare | OWN |
| 11 | 003984 (bortezomib) | Ichthyosis | rare | p18, continuation of Table 7 (MM, bortezomib; p14 caption), Congenital disorders, Rare | OWN |
| 12 | 002024 (levetiracetam) | Toxic epidermal necrolysis | rare | p11 ADR table, Skin, Rare column | OWN |
| 13 | 001134 (clopidogrel) | TTP | very rare | p10 clopidogrel table, "Very rare, not known*", no asterisk | OWN |
| 14 | 002024 (levetiracetam) | Asthenia | common | p11 ADR table, General disorders, Common column ("Asthenia/fatigue") | OWN |
| 15 | 000539 (Velcade) | Fall | uncommon | p18, continuation of Table 7 (MM treated with VELCADE plus post-marketing), Injury, Uncommon | OWN |
| 16 | 004361 (trastuzumab) | Breast inflammation/mastitis | common | p14, continuation of Table 1 "trastuzumab monotherapy or in combination with chemotherapy" (p11), Reproductive, Common | OWN (alone-or-combination table) |
| 17 | 000420 (Neulasta) | Injection site pain | common | p8 ADR table, General disorders, Common (≥1/100 to <1/10) | OWN |
| 18 | 003984 (bortezomib) | Epididymal tenderness | rare | p18 Table 7 (MM), Reproductive, Rare | OWN |
| 19 | 005769 (trastuzumab) | Oedema | common | p14, continuation of Table 1 "monotherapy or in combination" (p11), General disorders, Common | OWN (alone-or-combination table) |
| 20 | 002311 (Votubia) | Erythema | common | p17, footnote c of Table 3 (TSC studies, everolimus): "(common) rash erythematous, erythema" | OWN |
| 21 | 000420 (Neulasta) | Non-cardiac chest pain | common | p8 ADR table, General disorders, Common | OWN |
| 22 | 002316 (levetiracetam) | Liver function test abnormal | uncommon | p11 ADR table, Hepatobiliary, Uncommon column | OWN |
| 23 | 005769 (trastuzumab) | Pyrexia | very common | p14, continuation of Table 1 "monotherapy or in combination", General disorders, Very common | OWN (alone-or-combination table) |
| 24 | 004163 (Cabometyx) | leucopenia | very common | p15, Table 3 "cabozantinib in combination with nivolumab", Investigations, Very common. Leucopenia is not in the monotherapy Table 2 | LEAK |
| 25 | 004775 (givosiran) | increased ALT | very common | p6 Table 1 "Adverse reactions" (single table), Hepatobiliary, "Transaminase elevations Very common"; prose ALT >3×ULN in 14.6 % | OWN |
| 26 | 005209 (trastuzumab) | Oedema | common | p15, continuation of Table 1 "monotherapy or in combination" (p12), Common | OWN (alone-or-combination table) |
| 27 | 002316 (levetiracetam) | Rash | common | p11 ADR table, Skin, Common column | OWN |
| 28 | 001189 (clopidogrel) | aplastic anaemia | very rare | p10 clopidogrel table, "Very rare, not known*", no asterisk | OWN |
| 29 | 000406 (Glivec) | Hyponatraemia | uncommon | p13 Table 1, Metabolism, Uncommon | OWN |
| 30 | 001053 (clopidogrel) | Thrombocytopenia | uncommon | p10 clopidogrel table, Blood, Uncommon column ("severe thrombocytopenia" sits separately under very rare) | OWN |
| 31 | 003984 (bortezomib) | Epididymitis | rare | p18 Table 7 (MM), Reproductive, Rare | OWN |
| 32 | 000975 (clopidogrel) | TTP | very rare | p10 clopidogrel table, "Very rare, not known*", no asterisk | OWN |
| 33 | 000127 (Norvir) | decreased free thyroxin | common | p59 table "Adverse reactions in clinical studies and post-marketing in adult patients"; preamble p57: ritonavir "alone or in combination with other antiretroviral drugs", Investigations, Common | OWN (alone-or-combination table) |
| 34 | 004076 (bortezomib) | Troponin I increased | rare | p19, continuation of Table 7 (MM), Investigations, Rare | OWN |
| 35 | 000783 (irbesartan/HCTZ FDC) | myalgia | not known | p10 Table 1 (placebo-controlled trials and spontaneous reports) for the product itself, Musculoskeletal, Not known | OWN (the fixed combination is the product) |
| 36 | 004844 (Libtayo, cemiplimab) | Arthritis | common | p14 Table 2 has two column groups (p12 caption): "Cemiplimab Monotherapy" gives Uncommon 0.9 %, and "Cemiplimab in Combination with Chemotherapy" gives Common 1.0 %. The headline took the combination group's band | LEAK (own band is uncommon) |
| 37 | 000783 (irbesartan/HCTZ FDC) | arthralgia | not known | p10 Table 1, Musculoskeletal, Not known | OWN |
| 38 | 004313 (ertugliflozin/sitagliptin FDC) | Balanitis candida … | common | p10 Table 1 (placebo- and active-comparator trials plus post-marketing), Infections, Common | OWN |
| 39 | 000406 (Glivec) | Hepatitis B reactivation | not known | p13 Table 1, Infections, Not known | OWN |
| 40 | 002355 (levetiracetam) | Fatigue | common | p11 ADR table, General disorders, Common column ("Asthenia/fatigue") | OWN |

## Counts

- OWN: 37
- LEAK: 3 (Cabometyx hypokalaemia and leucopenia, from Table 3 "cabozantinib in combination with nivolumab";
  Libtayo arthritis, from the combination-with-chemotherapy group of Table 2)
- OTHER-WRONG: 0
- UNCLEAR: 0

Gate (at most 2 LEAK): **fails**, 3 of 40.

Two different leak modes:

- Cabometyx: a separate combination table on its own pages. The caption "Table 3: Adverse reactions with
  cabozantinib in combination with nivolumab" is on p13, and the block split put the p15 continuation in the
  drug-alone vote. That is the caption case in the backlog (D46 follow-up).
- Libtayo: one table with side-by-side monotherapy and combination column groups. The "stated table band" rule took
  the combination group's Common over the monotherapy group's Uncommon. Captions do not separate these; it needs the
  column group header.

Minor note, not counted: row 7 (sitagliptin URTI) is "derived" common from "at least 5 %", which is only a lower
bound.

LEAKS: 3
STATUS: DONE
