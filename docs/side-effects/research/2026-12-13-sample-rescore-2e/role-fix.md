# Plan 2e role fix report

Rule: a role's weight is the largest single-context `agreement` (max, not sum); ties go to reaction, manifestation, grouping. `logic_version` stays 6. D37 updated.

## Tests
- RED (source reverted): `1 failed, 273 passed`; failed: `test_role_table_reaction_not_outvoted_by_repeated_prose`.
- GREEN: `274 passed`.
- `test_role_by_summed_agreement` renamed `test_role_by_largest_agreement`; it and the tie and grouping tests pass.
- `ruff check` and `ty check` pass. `ruff format --check` flags 4 files I did not touch (indication_corrections.py, mapping.py, drugs_at_fda.py, test_indication_corrections.py).

## Real data (v2e-snap contexts, new code)
Rows: new 8191, summed rule 8186, plan 2d 8029.

Differs from plan 2d (old -> new): reaction -> manifestation 70; reaction -> grouping 19.

Differs from the summed rule: reaction -> manifestation 36; manifestation -> reaction 28; reaction -> grouping 6; grouping -> reaction 6.

Tecartus (EMEA/H/C/005102): Hypotension reaction; Tachycardias reaction; **Hypoxia manifestation; Pyrexia manifestation.**
Hypoxia and Pyrexia stay manifestation under the max rule. Their table reaction agreement is split over two rows by the table-location wording ("Very common" with ";" or ","), at 0.33 and 0.67. The CRS prose has one context at 1.0, so the manifestation max (1.0) beats the reaction max (0.67). The rule as specified cannot fix these two; the split would need merging the table rows first.

Brukinsa (EMEA/H/C/004978): Contusion, Back pain, Ecchymosis and Purpura are all manifestation.
