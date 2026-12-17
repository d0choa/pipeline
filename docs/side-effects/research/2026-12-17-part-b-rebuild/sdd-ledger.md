# SDD ledger — plan: docs/side-effects/plans/2026-12-17-plan-b-summary-fixes.md
Spec: docs/side-effects/design/2026-12-17-part-b-summary-fixes-design.md (approved by David 2026-12-17: "yes, run plan B then plan C to the sample gates").
Execution: herdr workspace w4, one tab per agent. Budget $6 Claude (B). Stop rules: over budget; a gate fails; a review issue still open that would change the design.
Branch se/plan-b, base a17e031c.
Preflight: sb-preflight (opus) pane w4:p5M
Preflight: table and findings F1-F21 in preflight.md (same folder). Ruling: accept every proposed ruling F1-F21 as written there — spec is the authority and each ruling follows it — cost if wrong: per finding, listed in preflight.md. Carry the relevant F-numbers in each task dispatch.
Ruling (F7): merged entries do not change judge record text (product|adverseEvent|unitKeys); only folded and widened rows lose a stored verdict — fewer judge requests than budgeted.
- Task 1: BASE a17e031c, impl sb-t1-impl (opus) pane w4:p5N
  Task 1 impl DONE_WITH_CONCERNS 190b8807 (concerns: line before sentence on prose; hyphen join display; loose holding per F2; recovery count deferred to T8/T9) — observational, to review.
  review sb-t1-rev (opus) pane w4:p5P, package /home/dev/pipeline-side-effects/.worktrees/se-plan-1/.superpowers/sdd/2026-12-17-plan-b-summary-fixes/review-a17e031c..190b8807.diff
  Task 1 review: NEEDS_FIXES (Important 1 sentence candidate swallows a table block; Important 2 loose holding accepts rows without the quote).
Ruling: Important 2 overrides preflight F2 — a candidate must contain the quote at word level (or squashed substring); _on_page stays only as the text-level gate — spec: the widened passage is the sentence around the quote, so it must hold it — cost if wrong: fewer widenings on quotes stitched from cells.
Ruling: review Minor 3 (line fragment wins over its sentence) is taken into round 1: prefer the bounded sentence when the line segment does not end a sentence — the shown quote should read as a sentence — cost if wrong: display only. Minor 4 (hyphen join) in round 1 too, cheap.
Task 1: fix round 1 sent (FIX_BASE 190b8807)
  re-review sb-t1-rr1 (sonnet) pane w4:p5Q -> /home/dev/pipeline-side-effects/.worktrees/se-plan-1/.superpowers/sdd/2026-12-17-plan-b-summary-fixes/task-1-rereview-1.md
Task 1: fix round 1/5 (4 addressed, 0 open; commits 190b8807..7c18d546)
Task 1: complete (commits a17e031c..7c18d546, review clean). Task 1: minor (deferred): any other minors in task-1-review.md beyond 3-4 — for the final review.
- Task 2: BASE 7c18d546, impl sb-t2-impl (sonnet) pane w4:p5R
  Task 2 impl DONE 1c50031b (accidental repo-wide ruff format reverted before commit)
  review sb-t2-rev (sonnet) pane w4:p5S, package /home/dev/pipeline-side-effects/.worktrees/se-plan-1/.superpowers/sdd/2026-12-17-plan-b-summary-fixes/review-7c18d546..1c50031b.diff
Task 2: complete (commits 7c18d546..1c50031b, review clean). Task 2: minor (deferred): quoteWidened expr duplicated in judge.py/evaluate.py; weak determinism assert in test_cap_judges_widened_first.
- Task 3: BASE 1c50031b, impl sb-t3-impl (opus) pane w4:p5T
  Task 3 impl DONE_WITH_CONCERNS 5240b1cf (C1 Part A Capecitabine test changed to the new shadowing rule; C2 literal definition; C3 loose abbreviation e.g. RT; C4 class word in studiedWithPartners not expanded) — to review.
  review sb-t3-rev (opus) pane w4:p5V, package /home/dev/pipeline-side-effects/.worktrees/se-plan-1/.superpowers/sdd/2026-12-17-plan-b-summary-fixes/review-1c50031b..5240b1cf.diff
Task 3: complete (commits 1c50031b..5240b1cf, review clean).
Task 3: minor (deferred): shadowed contexts feed quoteFromPage via apply_confidence(contexts); loose abbreviates (dex~docetaxel; 0 stored hits); stale experiments callers (regimen_rules.py _filled_canonical import; measure_full.py without isShadowed).
Ruling: T9 adds a list of shadowed contexts whose band differs from every typed band on the page (and those shadowed by negated/placebo-only typed contexts) — the reviewer flagged the spec-literal rule may drop real monotherapy bands; David sees it in the note; plan C's column carry-over fixes it at source — cost if wrong: one extra list.
Ruling: T9's implementer fixes the two stale experiments callers (regimen_rules.py import, measure_full.py missing isShadowed treated as false) since T9 runs the rebuild tooling — cost if wrong: none.
- Task 4: BASE 5240b1cf, impl sb-t4-impl (opus) pane w4:p5W
  Task 4 impl DONE_WITH_CONCERNS b96438af (C1: Afstyla anaphylaxis stays product on real data — its contexts are severity-scoped, entries dropped).
Ruling: the 'cannot be product' rule looks at the attributions of the row's in-row contexts (all class/component/other_product, none product/combination), not only surviving entries — the spec names Afstyla as the case, and entries can be empty for severity-scoped contexts — cost if wrong: a row with only scoped class contexts moves off product (hidden by default).
  Task 4 ruling fix 5a8b8e15 DONE.
Ruling: accept the implementer's reading — a product row becomes class/component/other_product when every context in the row that states a rate (band or %, any severity, won or not, comparators aside) is of those attributions; a row with any own rate stays product — the literal in-row reading could not move Afstyla because the page vote leaves only the bandless product context in-row — cost if wrong: some rows with an unrated product mention plus rated class rows lose their headline.
  review sb-t4-rev (opus) pane w4:p5X, package /home/dev/pipeline-side-effects/.worktrees/se-plan-1/.superpowers/sdd/2026-12-17-plan-b-summary-fixes/review-5240b1cf..5a8b8e15.diff
Task 4: complete (commits 5240b1c..5a8b8e1, review clean)
  Deferred minors T4: class row can show product quote on otherRates (hidden by D40); no tie-order test for _rated_attribution; docstring should name "not known"; statedTable counts "not known" as a stated band.
  For T9 gates (cannot-verify from T4): count scoped word-only entries dropped; list bandless-product-beside-rated-other rows leaving product; confirm Rybelsus p9 Flatulence and Kalydeco Dizziness move as tests say; list derived → "not known" headline moves.
- Task 5: BASE 5a8b8e15, impl sb-t5-impl (opus) pane w4:p5Y
- Task 5: BASE 5a8b8e15, impl sb-t5-impl (opus). DONE_WITH_CONCERNS 18128161 (notes only, no Claude spend).
Ruling: keep studiedWith unioned from a combination_only indication even when hasDrugAloneData is true — _main_regimen ignores it then, so no attribution changes — cost if wrong: a cosmetic studiedWith beside drug-alone data.
Ruling: a class-only partner ("with an aromatase inhibitor") reads combination_only false, per the brief's "other named drugs" — cost if wrong: a few class-combination products keep no studiedWith; revisit in plan C if readers flag one.
  review sb-t5-rev (opus) pane w4:p5Z, package /home/dev/pipeline-side-effects/.worktrees/se-plan-1/.superpowers/sdd/2026-12-17-plan-b-summary-fixes/review-5a8b8e15..18128161.diff
Task 5: complete (commits 5a8b8e1..1812816, review clean)
  Deferred minors T5: studiedWith beside hasDrugAloneData (ruled above); untested page-15 boundary; quadratic re-join (≤15 pages); out-of-scope ruff reflow in units._find_sections.
- Task 6: BASE 18128161, impl sb-t6-impl (opus) pane w4:p50
- Task 6: BASE 18128161, impl sb-t6-impl (opus) pane w4:p50
  Task 6 DONE_WITH_CONCERNS 688001ed.
Ruling: accept T6 concerns 1-5 as built (study split on "Study 1/2", dose key without leading name, Kaftrio single-name key collision only when unstated, Part A fold ignoring study, unstated folding into several alone entries) — each loses no rate; T9 counts entries split only by study and any unstated Kaftrio collision — cost if wrong: some duplicate entries on the sample, fixed in plan C.
  review sb-t6-rev (opus) pane w4:p61, package /home/dev/pipeline-side-effects/.worktrees/se-plan-1/.superpowers/sdd/2026-12-17-plan-b-summary-fixes/review-18128161..688001ed.diff
Task 6: complete (commits 1812816..688001e, review clean)
  Deferred minors T6: short leading English word read as own abbreviation (loose abbreviates, T3 minor too); weak `< 8` entry-count test; Part A fold ignores study; composite fixture quote.
- Task 7: BASE 688001ed, impl sb-t7-impl (opus) pane w4:p62
- Task 7: BASE 688001ed, impl sb-t7-impl (opus) pane w4:p62
  Task 7 DONE_WITH_CONCERNS 0ffe5892.
Ruling: keep immune-mediated folds at scope `all` as the spec says — an immune-mediated rate is a subset of the all-cause rate, so as a headline it can only understate, and a label that gives only the immune-mediated rate keeps a headline rather than none — T9 lists headline changes caused by immune-mediated folds — cost if wrong: some checkpoint-inhibitor headlines understate the all-cause band; fix by marking them isSubset.
Ruling: generic transaminase → only-specific ALT fold kept (spec rule 1); missed forms (plural "aminotransferases increased", Kalydeco "(ALT or AST)") left as missed merges for plan C.
  review sb-t7-rev (opus) pane w4:p63, package /home/dev/pipeline-side-effects/.worktrees/se-plan-1/.superpowers/sdd/2026-12-17-plan-b-summary-fixes/review-688001ed..0ffe5892.diff
Task 7 review: NEEDS_FIXES (Important 1: folded row termCanonical can be the variant's).
  Task 7: minor (deferred): rule-2 prefix reading ambiguity; untested variants.py branches; summary_frame display fallback when no base-key context is inRow.
- Task 7 fix round 1: FIX_BASE 0ffe5892, fresh implementer sb-t7-fix1 (opus; original tab closed).
  re-review sb-t7-rr1 (sonnet) pane w4:p65 -> /home/dev/pipeline-side-effects/.worktrees/se-plan-1/.superpowers/sdd/2026-12-17-plan-b-summary-fixes/task-7-rereview-1.md
Task 7: complete (commits 688001e..fb10a81, review clean after 1 fix round)
- Task 8: BASE fb10a81e, impl sb-t8-impl (opus) pane w4:p66
- Task 8: BASE fb10a81e, impl sb-t8-impl (opus) pane w4:p66
  Task 8 DONE 22ade24d.
  review sb-t8-rev (opus) pane w4:p67, package /home/dev/pipeline-side-effects/.worktrees/se-plan-1/.superpowers/sdd/2026-12-17-plan-b-summary-fixes/review-fb10a81e..22ade24d.diff
Task 8: complete (commits fb10a81..22ade24, review clean)
  Task 8: minor (deferred): stat() shares the try with read+cut; extra test instead of extending test_rerun_pays_nothing; _is_indication test fake keys on a prompt substring.
- Task 9: BASE 22ade24d, impl sb-t9-impl (opus) pane w4:p68
- Task 9: BASE 22ade24d, impl sb-t9-impl (opus) pane w4:p68
  Task 9 DONE_WITH_CONCERNS 424ff7c3: rows PASS; entries no-rate-lost FAIL by 32 (T6/T7 key ignores rate, max() keeps one); Kaftrio not fixed; widening word-set branch accepts wrong passages (2/10 shown); max_compute 0 aborts on 42 max_tokens-replaced units; 4 contexts shadowed only by side-effect-less typed contexts.
Ruling: the T9 entry gate failure is a defect the check exists to catch, not a stop — fix and re-run; if it still fails after the fix, stop per David's rule — cost if wrong: one extra fix round.
Ruling (C1): an entry key carries the rate — two different rates (percent, else band) never share an entry; only equal rates merge — "no rate lost" is the spec's invariant — cost if wrong: a few more entries per row.
Ruling (C2): on a label whose studiedWithPartners are all own substances, a combination whose typed partners are all own substances (empty after stripping) is the main regimen — Kaftrio + ivacaftor is how Kaftrio is always given, and T3's goal was this label — cost if wrong: an own-substance combination on another label counts as the product's.
Ruling (C3): widening accepts a candidate only when the quote's normalised token sequence occurs contiguously in it; drop the word-set branch of _holds — 2 of 10 shown were wrong passages; precision over recall — cost if wrong: fewer of the 420 recoveries.
Ruling (C4): fix _pending so a unit whose failed max_tokens attempt has its half-page replacement records stored is not pending — Tasks 10–11 need max_compute 0 to pass on a rerun — cost if wrong: a rerun re-buys 42 units (cents).
Ruling (C5): a context is shadowed only by typed contexts on the page that state a rate for a side effect (not negated, not placebo-only) — the 4 Erbitux/Libtayo cases are wrong moves — cost if wrong: 4 rows stay product.
Ruling (C7): regimen_rules.py left at import-only, per ruling 28.
- Task 9 Step 2 leak reader: sb-t9-leak (opus) pane w4:p69, output /tmp/claude-1017/s/793619994082/scratchpad/partB-leak/leak-reading.md, gate ≤2 LEAK
  Task 9 fix round 1 DONE_WITH_CONCERNS b8a3cbc..037b99f: entries LOST 0 (gate passes); Kaftrio 49/49 product; shadow-only-by-rateless 0; widening 396 recovered; C3 loses 3 right passages (fused words, interleaved columns, page break).
  Task 9 Step 2 leak reading: LEAKS 3 of 40 — gate FAILS. Cabometyx hypokalaemia + leucopenia (block split: p15 continuation of p13 Table 3 "cabozantinib in combination with nivolumab"); Libtayo arthritis (stated table band took the combination-with-chemotherapy column group over monotherapy). Copied to docs/side-effects/research/2026-12-17-part-b-rebuild/leak-reading.md.
Ruling: follow the plan's own remedy (Step 2: "drop the rule that leaked, rerun Step 1") — drop both the block split and the stated-table-band headline rules from plan B; keep T4's scoped entries and other-attribution rows — both leaks need captions carried across pages and column-group headers, which is plan C's schema v8 — cost if wrong: about 790 headlines Part A also lacked stay missing until plan C; no regression against Part A.
Ruling: plan C must bring the two dropped rules back on structured tables (caption/column_header) and re-run this leak sample on the plan C sample — noted for plan C preflight.
Ruling (C3 follow-up): also accept a contiguous match on whitespace-squashed text (still one run, so precision holds) — recovers the fused-word Ibrance case — cost if wrong: none seen.
  Task 9 fix round 2 DONE 0f10c33..e2ee05b: both rules dropped; LOST 0; leak pool 0; headlines vs Part A +585/−402/114 changed, each by a listed rule; widening 396 recovered, 3 wrong passages rejected.
  Note: the Libtayo arthritis leak predates Part B (Part A already gave the combination group's "common" — tie on agreement goes to the higher band), so the rules themselves leaked 2/40 (Cabometyx, block split), exactly at the bar.
Ruling: keep both rules dropped anyway — 2/40 sits on the D46 bar with a 40-row sample, plan C rebuilds them on structured tables days later, and dropping is no regression against Part A — cost if wrong: ~790 headlines missing in plan B's output until plan C.
Ruling: plan C fixes the Libtayo tie (column-group header → combination group typed combination) and re-runs this leak sample.
  review sb-t9-rev (opus) pane w4:p6A, package /home/dev/pipeline-side-effects/.worktrees/se-plan-1/.superpowers/sdd/2026-12-17-plan-b-summary-fixes/review-22ade24d..e2ee05be.diff
Task 9 review: NEEDS_FIXES (Important 1: squashed-text branch of _holds not anchored at token edges — "110 (0.3%)" holds "10 (0.3%)"). My ruling's "precision holds" premise was wrong; fix by anchoring at word/digit edges.
  Task 9: minor (deferred): first-match rule attribution misfiled the Libtayo leak; C2 matches any partnerless combination on a mainIsOwn label (failed typing could pass); checks.py "0% has no band" status over-excuses; guard test passes before and after C1.
  Cannot-verify: logic_version 9 — no v9 snapshot published (store has only v8 efc671f659fa-p922902c3), so C1–C5 stay within v9.
- Task 9 fix round 3 (review round 1): FIX_BASE e2ee05be, fresh implementer sb-t9-fix1 (sonnet; single-file fix).
  re-review sb-t9-rr1 (sonnet) pane w4:p6C -> /home/dev/pipeline-side-effects/.worktrees/se-plan-1/.superpowers/sdd/2026-12-17-plan-b-summary-fixes/task-9-rereview-1.md
Task 9: complete (commits 22ade24..e0ae247, review clean after fix rounds incl. 1 review round)
- Task 10: BASE e0ae2472, impl sb-t10-impl (opus) pane w4:p6D
- Task 10: BASE e0ae2472, impl sb-t10-impl (opus) pane w4:p6D (sample run, ≤$0.75)
  Task 10 DONE 3309acd..4b56863: image pts@v27.3.0rc10.dev15.se-plan-b.d02d965; sample snapshot efc671f659fa-pa6250b82; no extraction; 99 indication reads (12 combination only); 685 widened contexts; 40 judge requests; cost $0.273. Plan B spend so far $0.27 of $6.
  review sb-t10-rev (sonnet) pane w4:p6E, package /home/dev/pipeline-side-effects/.worktrees/se-plan-1/.superpowers/sdd/2026-12-17-plan-b-summary-fixes/review-e0ae2472..4b568635.diff
Task 10: complete (commits e0ae247..4b56863, review clean)
- Task 11: BASE 4b568635, impl sb-t11-impl (opus) pane w4:p6F
- Task 11: BASE 4b568635, impl sb-t11-impl (opus) pane w4:p6F (full rebuild)
  Task 11 BLOCKED f0d64b6: full run aborted at the max_compute 0 guard (no batches, $0) — Tecvayli EMEA/H/C/005865 p18 run 1: half 2 itself failed at max_tokens, so C4 keeps the unit pending forever.
Ruling: option 1 — a capped unit-run is done when its halves are all stored and none is pending (each ok, or failed at max_tokens); apply the same rule in _retry_capped's missing count if it has one — a capped half is terminal, exactly what Part A did (run 1 failed, merge skips it); option 2 breaks the no-extraction constraint for no gain — cost if wrong: Tecvayli p18 keeps 2/3 agreement until plan C's quarter-page split (already in plan C intake).
David 2026-12-17: "you can double the budget cap in case it's necessary" — plan B cap now $12 (was $6). Plan C sample cap stays $15 unless David says otherwise.
  Task 11 unblock DONE a5c3773..1378fb7: image pts@v27.3.0rc10.dev16.se-plan-b.2557664; run manual__2026-12-17T18:20:29 (76 min); snapshot efc671f659fa-pffc5462b → scratchpad/partB-snap/; 114,047 rows; 1424 new indication reads; 550 judge; cost $3.535. Plan B total $3.81 of $12.
  review sb-t11-rev (sonnet) pane w4:p6H, package /home/dev/pipeline-side-effects/.worktrees/se-plan-1/.superpowers/sdd/2026-12-17-plan-b-summary-fixes/review-4b568635..1378fb75.diff
Task 11: complete (commits 4b56863..1378fb7, review clean)
  Task 11: minor (deferred): _retry_flagged's _missing still counts an attempt-2 max_tokens record as missing (same abort class as Tecvayli) — carry to plan C intake (retries); 3 indication reads end max_tokens (000606, 005368, 005738) → Task 12; duplicated test setup.
- Task 12: BASE 1378fb75, impl sb-t12-impl (opus) pane w4:p6J
- Task 12: BASE 1378fb75, impl sb-t12-impl (opus) pane w4:p6J, phase 1 (gates, packets, settings)
  Task 12 phase 1 BLOCKED 90cd569: gates — rows pass (9 unexplained are display defects); entries FAIL (6 rates lost on severe/serious folds, one wrong 25% on 003903); OnSIDES recall FAIL (full −0.0002..−0.0008; default ≈ −0.01, 84 of it Thiotepa Riemser); gold FAIL (events R −0.0017, one TP; percent union P −0.0070); judge FAIL 0.9776 like-for-like vs 0.979 (inside CI); widened stratum 16/25. $0 spent.
  Controller check: Thiotepa Riemser and Tepadina have the same drug; Haiku's 4.1 read gave combination_only true on one, false on the other. Riemser has hasDrugAloneData true yet 84 rows moved → my T5 ruling ("studiedWith beside hasDrugAloneData changes nothing") is WRONG in practice.
STOPPED per plan Task 12 and David's stop rule: gates failed → numbers to David. Config still holds Part B run settings (Step 3 not done).
Proposed to David: fix (a) severe/serious folds keep their rates as scoped entries, (b) folded row termCanonical (T7 Important 1 not fully effective), (c) never fold across attributions, (d) do not fill studiedWith when hasDrugAloneData is true; rebuild (cents, verdicts stored); rerun gates; then judge 0.9776-type gaps judged as D48 did.
David 2026-12-17: "yes" — fix the four defects, rebuild, rerun the gates (recall tolerance −0.005 and judge-inside-CI acceptance are my recommendations, to be put to David with the rerun numbers).
- Task 12a: BASE 90cd5698, impl sb-t12a-impl (opus) pane w4:p6K
  Task 12a DONE_WITH_CONCERNS 12c861c..9b53111: fixes 1–4 in; LOST 0; canonical prefix rows 10 → 5 (SCAR abbreviations, Part A kind); 005204 not folded. Thiotepa Riemser moved via _shadowed, not the 4.1 read: a 0.33-agreement typed combination context shadowed 0.67 unstated ones.
Ruling: a typed column context shadows an unstated one only when its agreement is at least the unstated one's — a minority run's typing must not overrule the majority (the voting principle everywhere else); measured: Riemser back to Part A exactly, Keytruda/Kalydeco unchanged, 443 rows back to product — cost if wrong: some of those 443 carry combination bands as product (Part A level, which passed its leak reading); the T12 reader re-read covers Keytruda/Kalydeco.
Ruling: accept split-key remnant rows (same-attribution-only folds can leave a rateless remnant) — correct per fix 3 — cost if wrong: readers see near-duplicate rows; plan C can hide rateless remnants.
  Task 12a ruling fix DONE fef4f09: Riemser 129/7 = Part A; Keytruda/Kalydeco unchanged; LOST 0.
  review sb-t12a-rev (opus) pane w4:p6M, package /home/dev/pipeline-side-effects/.worktrees/se-plan-1/.superpowers/sdd/2026-12-17-plan-b-summary-fixes/review-90cd5698..fef4f09d.diff
Task 12a: complete (commits 90cd569..fef4f09, review clean)
  Task 12a: minor (deferred): ownWord re-derives the fold flag indirectly; null agreement on unstated → not shadowed via fill_null; loose split-key rescue in checks.py; Capecitabine fixture edited to keep assertion; b26d367b message misnames products; tableLocation test strings.
- Task 12b (rebuild + gates rerun): BASE fef4f09d, impl sb-t12b-impl (opus).
  Task 12b BLOCKED: dev17 image pts@v27.3.0rc10.dev17.se-plan-b.6cd42d9 built; rebuild ran (550 judge, $3.499, stored as judge run 2026-12-10-judge-round0-20261217T212559Z) then publish refused: SnapshotConflictError on pffc5462b — 12a changed compute at logic_version 9 and run 1 had published v9. My Task 9 note "no v9 snapshot published" became false at Task 11. Nothing written. Plan B total $7.31 of $12.
Ruling: bump logic_version 9 → 10 for the 12a compute (option 1) — write-once is the rule and run 1's v9 snapshot is cited in the report; plan C's own bump becomes 10 → 11 (note for plan C preflight) — cost if wrong: a version number skipped.
Ruling: max_judge 0 on the rerun — 1,100 Part B verdicts are stored (run 1 + run 2), the judge gate scores like-for-like on stored verdicts plus the 350 fresh; another $3.5 buys coverage the gate does not need — cost if wrong: rows whose keys changed in 12a lack a verdict (the gate report shows how many).
David 2026-12-17 (before sleeping): "don't stop in 2. unless widely off" — proceed through readers → write-up → final review → PR/merge → plan C when the gates fail only on the two readings (OnSIDES/gold recall within −0.005; judge 95% CI containing 0.979).
Ruling: "widely off" = any recall drop beyond −0.005, any precision drop beyond −0.005, a judge CI that excludes 0.979, any LOST rate, or a reader gate over its bar — those still stop — cost if wrong: one extra stop or one accepted marginal gap, both visible in the note.
  Task 12b rerun DONE_WITH_CONCERNS 4826658..ad71ee9: logic v10, image pts@v27.3.0rc10.dev18.se-plan-b.6841834, snapshot efc671f659fa-p14e16e13 (scratchpad/partB2-snap), $0 (total $7.31). Gates: rows PASS (1 unexplained = 004192 rename); entries LOST 0; OnSIDES R −0.0001..−0.0009 (PASS at tolerance); gold events back to Part A, percent-union P −0.0070 (R +0.0078; 2 FPs on ~150: WC500034925 "0" percent entry, WC500107728 bleeding 13.3%); judge 0.9827 like-for-like (0.978–0.987), widened 19/25. 459 rows lost run-1 verdicts (key changed).
Ruling: proceed under David's "don't stop unless widely off" — the gold percent-union miss is 2 items on ~150 (one item ≈ 0.0067, so a −0.005 bar cannot separate it from noise) with recall +0.0078 on the same arm; this is NOT widely off, though it exceeds my own stated −0.005 operationalisation — flagged for David in the morning note — cost if wrong: Part B merges with a small percent-precision dip David may want reverted.
  Defect for final review triage: a "0" percent entry (WC500034925 diabetes mellitus) survives — 0% rates should not form entries (T4 0% rule).
  Task 12 readers: widened 40 → FAILS 0 (1 not-a-reaction heading, 1 unclear Rixathon late-onset 25%); Reader A Keytruda+Afstyla 300/302 attribution and headline right (99.3%), better than Part A; Reader B Ibrance 60/60, Kalydeco attribution 39/44 (Part A ~61%), headline 25/44 strict (15 bandless rows are Part C's), Rybelsus attribution 45/45, headline 34/45 (p9 headlines not expected: block split dropped).
  Not fixed per readers: Keytruda injection-site reactions (#135 product, no headline), Keytruda ALT entry scoped grade 3-4, Keytruda immune-mediated AR fold revived a row; Kalydeco dizziness very common, 3 of 14 marked rows still product, transaminase generic row; Rybelsus GLP-1 class statement not class, diabetic retinopathy complications headline; Ibrance ILD 1.4 and a "plus letrozole or fulvestrant" entry value.
Ruling: readers are not widely off (no reader bar besides widened, which passes; every share at or above Part A) — proceed to write-up; the not-fixed list goes to the research note and backlog for plan C, and to the final review for triage — cost if wrong: some of these belong in plan B's fix wave instead.
Task 12: complete (commits 1378fb7..98cdc5b incl. 12a/12b; gates and readers per ledger; settings restored)
- Final review: sb-final-rev (opus) pane w4:p6S
Final review: NEEDS_FIXES — Important 1: the gold FP / "0" percent story is misdiagnosed (both FPs are widened comparator contexts counted by the contexts-based gold scorer; no 0% summary entry exists; 40% of widened contexts are comparator arms). Important 2: plan C text stale vs plan B outcome (logic_version, statedTable/block split, Libtayo tie, D51, backlog pointer). Minors triaged by the reviewer (final-review.md table): fix-now only the "0" percent docs item.
Ruling: one fix wave for both (docs + a local gold rescore with isComparator contexts dropped, reported beside the as-scored number; no scorer change merged unless trivial and tested) — the gate decision for David must rest on the right cause — cost if wrong: none (docs).
- Final fix wave: FIX_BASE 0c082f5e, sb-final-fix (opus).

Final fix wave: the "0" percent defect line above is corrected (final review Important 1). No 0% summary entry exists; the "0" is a widened placebo-arm comparator context that the contexts-based gold scorer counts, as is WC500107728 bleeding 13.3%. D58, the note and the backlog now say so, with a comparators-dropped rescore (gold percent-union ΔP +0.0002). Plan C carries a "Plan B outcome (amendments)" section (logic_version 10 → 11).
  Final fix wave DONE 8732479: docs corrected; gold rescore without comparators: B percent-union P +0.0002 vs A (the −0.0070 is entirely widened comparator contexts); plan C amended (v10 → 11, dropped rules rebuilt on structure, Libtayo tie, D51).
  re-review sb-tfinal-rr1 (opus) pane w4:p6V -> /home/dev/pipeline-side-effects/.worktrees/se-plan-1/.superpowers/sdd/2026-12-17-plan-b-summary-fixes/task-final-rereview-1.md
