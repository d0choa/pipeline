# SDD ledger — plan: docs/side-effects/plans/2026-12-15-plan-a-attribution-and-scoped-rates.md

Spec: docs/side-effects/design/2026-12-15-part-a-summary-design.md (approved 2026-12-15). Execution: subagent-driven in herdr w4 (David, 2026-12-15). Start HEAD f2067dd0.

## Pre-flight scan

| Tasks | Shared | Finding |
|---|---|---|
| 1 → 4 | event_key, severity_scope | consistent |
| 2 → 3 → 4 | type_regimen; read_main_regimens / type_regimens frames | consistent |
| 4 ↔ 6 | products.activeSubstances: 4 consumes, 6 produces; 5 needs it before 6 | conflict → R1 |
| 4 → 5, 6, 8 | summary_frame(contexts, products) | consistent; 8 adds apply_confidence in layers |
| 7 → 8 | fixed OnSIDES scorer and baseline | order fixed in plan (7 before 8) |
| 6 → 9 | logic_version 7, dev image | consistent |
| each task | self-consistency | 1: Step 4 script uncommitted, fine. 3: tests need units with page_text; fake client as test_judge. 5: reads 9 PDFs locally (light). 9: dev-image tag push covered by plan approval |

Ruling R1: active_substances(inn: str | None) -> list[str] lives in labels.py (Task 4); Task 5 and Task 6 call it — avoids Task 5 depending on Task 6 — cost if wrong: a moved helper.

## Tasks
- Task 1: implementer se-a1-impl (sonnet, pane w4:p4F) DONE f5b703ec; review dispatched
- Task 1: complete (commits f2067dd0..f5b703ec, review clean; 4 minor parked: severity/variant test breadth). ⚠️ step 4 counts: controller read the 30 merges, all same concept. 333 merges; severity 'other' 20.6%.
- Task 2: BASE f5b703ec
  impl se-a2-impl pane w4:p4H
Ruling R2: read_main_regimens also takes `contexts` (signature: read_main_regimens(units, products, contexts, *, store_uri, snapshot, config, client=None)); "units with a table" = units of the product whose contexts have a non-null tableLocation; input capped at the first unit plus up to 5 table units, first SmPC first — units carry no table flag — cost if wrong: a missed caption beyond 6 pages.
  Task 2 impl DONE_WITH_CONCERNS 41042b25 (rules type 35.6% of strings; 4,112 pairs None). Review se-a2-rev pane w4:p4J.
Ruling R3: a treatment naming only the product's own substance(s), optionally with dose/schedule, is `alone` (not None) — it names no partner; Xeljanz "tofacitinib 5 mg twice daily" — cost if wrong: a pooled-arms string typed alone (headline vote among alone contexts).
  Task 2 review: APPROVED, 5 minors. Ruling R4: minors 1-3 upgraded to Important — a wrongly typed regimen moves a product's own row to `combination` (hidden by default, D40): "with food" as partner, capitalised cues missed, "patients receiving X in combination with Y" typed pooled — cost if wrong: one fix round. Minors 4-5 deferred (comparator-prefix test; sequence/pooled test breadth).
Task 2: fix round 1/5 (4 addressed, 0 open; commits 41042b25..402abfb4)
Task 2: complete (commits f5b703ec..402abfb4, review clean). Coverage: rules type 42.0% of strings; 3,552 (product,string) pairs left for Task 3's model pass.
Task 2: minor (deferred): comparator-prefix "placebo plus X" test; sequence/pooled test breadth; deny-list exercised by only food/alcohol.
- Task 3: BASE 402abfb4
  impl se-a3-impl pane w4:p4K
  Task 3 impl DONE_WITH_CONCERNS 4281229f (no RED run; type_regimens returns rule rows too)
  review se-a3-rev pane w4:p4M
Task 3 review: NEEDS_FIXES (record key omits pages). Minor deferred: duplicate revision computation; strict zip docstring.
Task 3: fix round 1/5 (3 addressed, 0 open; commits 4281229f..58cf7863)
Task 3: complete (commits 402abfb4..58cf7863, review clean)
Task 3: minor (deferred): revision computed twice; strict zip on duplicate products undocumented.
- Task 4: BASE 58cf7863 (implementer opus: core rules, multi-file judgment)
  impl se-a4-impl pane w4:p4N
  Task 4 impl DONE_WITH_CONCERNS 9ee7dd6b. Rulings on its concerns:
Ruling R5: main-regimen match by partner subset/superset accepted — the read has no and/or structure; Ibrance and Thalidomide need it — cost if wrong: a single-partner context counted as main.
Ruling R6: with no read or failed read, `alone` contexts are primary — they are the drug's own rate — cost if wrong: none visible.
Ruling R7: isSubset and dose in the entry key; comparators stay out of entries; component rule also reads tableLocation (Kyinsu evidence) — accepted.
Ruling R8: dose-only headline gate: Task 5 measures how many full-run rows it nulls; if more than ~1% of rows or a licensed-dose case, revisit (licensed-dose columns must keep a headline) — cost if wrong: lost headlines.
Ruling R9: experiments scripts calling summary_frame(contexts) are updated in Task 7 (scorers).
  review se-a4-rev (opus) pane w4:p4P
Task 4 review: NEEDS_FIXES (page vote family; two max-agreement tests hollowed).
Ruling R10: page vote — within the observed family a page is `product` only when its best `product` context has agreement ≥ its best `combination` context, or the product context is `alone` or the main regimen; else `combination` — the design's best-agreed rule, keeping alone/combination columns on one page apart — cost if wrong: an alone page outvoted (tested).
Ruling R11: the scoped fallback headline (step 3) applies only on `combination` rows; a `product` row whose own rates are all severity-restricted gets a null headline — keeps "default filter = attribution product" the whole filter (design) — cost if wrong: lost scoped band on few rows.
Task 4: minor (deferred): grandparent attribution one level only; map_elements speed; two tie orders to keep in step (comment).
Task 4: fix round 1/5 (5 addressed, 0 open; commits 9ee7dd6b..5d99dd95)
Task 4: complete (commits 58cf7863..5d99dd95, review clean)
Task 4: minor (deferred): compound re-tag sensitive to tableLocation wording across runs.
- Task 5: BASE 5d99dd95 (implementer sonnet; spends ≤ $0.50 Haiku)
  impl se-a5-impl pane w4:p4Q
  Task 5 impl DONE_WITH_CONCERNS 4309de16: Keytruda 106/106, Ibrance, Kyinsu 5 component, lymphocytes, Sjogren PASS; 716/716 rows kept; Thalidomide 14/15 (syncope lost: F1); wording F2; dose gate hides 807 rows (mostly single-dose labels). Haiku < $0.15.
Ruling R12 (amends R11, follows design step 3 "Thalidomide syncope"): on a `product` row whose main-regimen/unstated contexts name the event but none states a band (and it is not a severity-only case), the headline takes the other regimen's band, scoped by frequencyCategoryRegimen. Contexts of a losing family on a page are not discarded: they still feed entries and this fallback. Consumers show a scoped headline with its scope; row filter stays attribution = product — cost if wrong: a few product rows carry a scoped band.
Ruling R13: frequencyCategoryRegimen = "with " + typed partners joined by " and " (fallback to the raw text when no partners); studiedWith: main_regimen prompt asks for the short "with X and Y" / "with X or Y" form (prompt change re-asks; ~$0.01 so far) — design wording.
Ruling R14: dose-only gate applies only when the product states banded rates at two or more distinct doses and all the event's banded contexts are at a dose other than the product's most frequent banded dose (Onbrez tremor 600 µg); single-dose labels keep their headline — 807 rows hidden was too broad — cost if wrong: a few dose-specific bands shown as headline.
Task 4: reopened for fix round 2 (F1, F2, R14) after Task 5's checks.
  review se-a5-rev pane w4:p4R
Task 5 review: NEEDS_FIXES (checks too weak: studiedWith endswith, 15 events not named, MPT anti-join missing, r8.py uncommitted). Fix after Task 4 fix 2 lands (same worktree). Minors to fix too: Keytruda denominator assert, Kyinsu five named + null headline, Sjogren attribution, IBRANCE typo, --products guard for Claude.
Task 4: fix round 2/5 (F1, F2, R14 addressed; commit 0564d92f). Syncope product/common "with dexamethasone"; studiedWith short forms; dose gate 420 rows (was 807); headlines changed vs stored 3,859 of 112,113, mostly D41 severity-only (1,132) and non-product rows (1,107).
Ruling R15: R14 with undosed contexts exempt from the dose gate accepted — an undosed band is the label's general rate — cost if wrong: few dose-specific headlines.
Ruling R16: frequencyCategoryRegimen joins partners with " or " when the raw treatment joins them with "or" (Keytruda "with axitinib or lenvatinib"), else " and " — "and" misstates an either/or column — cost if wrong: wording.
Task 4: fix round 3/5 (R16 addressed; commits 0564d92f..74365ca0). Re-review: rounds 2-3 findings ADDRESSED; new Important: outvoted contexts merge into and override winning entries (entry key lacks `won`).
Task 4: minor (deferred): mixed and/or wording renders all-"or"; dose key ignores doseUnit; dose tie picks lexical first; has_combination sees outvoted combination contexts; unnamed pytest warning.
  Task 4 round 4: fresh impl se-a4b-impl (opus) pane w4:p4S
Task 5: fix round 1/5 (all addressed; commits 74365ca0..a38c979a)
Task 5: complete (commits 5d99dd95..a38c979a, review clean). Acceptance on the 9 to be re-run after Task 4 round 4.
Task 4: fix round 4/5 (fresh opus; 2 addressed, 0 open; commits a38c979a..ec4a1b73). 9-label acceptance all PASS incl. Thalidomide 15/15, 716/716 rows kept.
Task 4: complete (commits 58cf7863..ec4a1b73 across rounds, review clean)
- Task 6: BASE ec4a1b73 (implementer sonnet)
  impl se-a6-impl pane w4:p4T
  Task 6 impl done 5a81a5fc; review se-a6-rev pane w4:p4V
- Task 7: BASE 5a81a5fc (implementer sonnet), started while Task 6 is in review; commits only experiments files
  impl se-a7-impl pane w4:p4W
Task 6 review: NEEDS_FIXES (repo-wide reformat of ~80 unrelated files in 5a81a5fc). Ruling R17: restore unrelated files with a new commit (no amend: Task 7 works in the same worktree).
Task 6: fix round 1/5 (reformat undone 5321c2e8; tests 13070bd0)
Task 6: complete (commits ec4a1b73..13070bd0, Important addressed). Task 6: minor (deferred): by_attribution test at test_side_effects_ema.py:735 still a subset check (report claims an exact one elsewhere).
  Task 7 impl DONE_WITH_CONCERNS a2ac333d. BASELINE (old snapshot, summary-based, full=default): OnSIDES majority concept 0.839/0.871 (string 0.820/0.854), union concept 0.850/0.855; 135 labels pooled, Iasibon apart, 167 not-in-text annotations dropped. Gold 8 reactions 0.791/0.851, union 0.821/0.771; category reactions 0.897/0.741; percent 0.890/0.950. Judge precision baseline 0.982.
  review se-a7-rev pane w4:p4X
Task 7: complete (commits 13070bd0..a2ac333d, review clean). Pre-existing: sample/test_recall_judge.py hangs (not this plan's change; note for final review).
- Task 8: BASE a2ac333d (implementer sonnet)
  impl se-a8-impl pane w4:p4Y
Task 7: minor (deferred): label_text cache keyed by nothing (None cached); shifted mentions skip the phrase check; per_run_arm passes manifest without inn; majority/median untested; recall_judge test hang (pre-existing).
  Task 8 impl DONE_WITH_CONCERNS (a2ac333d..73de6000). Held-out AUC 0.640 (agreement alone 0.616); bottom two deciles 0.54/0.77 precision, rest flat ~0.84-0.93. Weak but monotone at the bottom; acceptable as a first version (design: refit on current-label gold).
  review se-a8-rev pane w4:p4Z
Task 8: complete (commits a2ac333d..73de6000, review clean)
Task 9: dev9 image failed CI (logic_version test, fixed d440867a); dev10 tag pts@v27.3.0rc10.dev10.se-plan-1.bfd3533 pushed; pinned in both DAG configs
Task 9: sample DAG started 2026-12-16T01:41:16Z in pane w4:p40
Final review: se-a-final-rev (opus) pane w4:p51, diff f2067dd0..6684dd2a
Final review: NEEDS_FIXES (1 Critical judge drops non-product rows; 2 Important 'patients receiving <own>' typed pooled; 3 measure on the real snapshot). Fix wave base 6684dd2a.
Ruling: the judge sees only product and combination rows; other attributions keep a null verdict and stay in summary — the judge question is about this medicine's own reactions — cost if wrong: class/other_product rows go unjudged (they are hidden by default anyway).
Ruling: on a drug-alone label, an event with no alone or unstated eligible context takes its headline from pooled contexts through the existing fallback (as combination does), scoped and named in frequencyCategoryRegimen — D40 anti-goal "losing what the label states" outranks purity — cost if wrong: some headlines come from mixed-population rates, visible in the regimen column.
Ruling: Important 3 is a Task 10 step (measure_full.py and checks.py rerun on the rebuilt snapshot); the earlier 420 / 3,859 figures are marked reads-free.
  fix se-a-final-fix (opus) pane w4:p52
Final fix wave DONE_WITH_CONCERNS 6684dd2a..568306f4; 1042 pass; 9-label checks pass. Ruling: the pooled-only fallback may also take combination contexts (same order as the existing fallback) — consistent with D40's keep-what-the-label-states — cost if wrong: 2 of 12 such rows scoped to a partner.
Final re-review: APPROVED (6684dd2a..568306f4). Minors parked: pooled-with-partners name ("with dabrafenib" for a mixed rate), null attribution read as pooled (unreachable), population entry won flag, confidence keys before termCanonical fill, comparator-only product rows, duplicate _substances. Refit items: attribution as a confidence feature.
Ruling: the recall_judge test hang is skipped (with a reason) before merge, not fixed — it is pre-existing and experiments-only — cost if wrong: one experiments test stays unrun.
Task 9: dev11 image pts@v27.3.0rc10.dev11.se-plan-1.473e5b6 built (fix wave included); pinned. Full run waits for the dev10 sample cost check.
Final fix 2: recall_judge tests no longer hang (27e8c20e), experiments suite finishes.
Task 9: dev10 sample DAG ran 01:41-02:29 UTC, all tasks succeeded. Claude cost $4.67 (Sonnet judge $4.66 for 600 rows = sample max_judge 600; Haiku $0.015 for 347 reads/typing). STOPPED: over David's $2 sample limit, and the full run as configured (max_judge 2000, ~$0.0078/row ≈ $15.5) would take the plan over $20. Full run NOT started; waiting on David.
Task 9: David approved the full run as configured (max_judge 2000, ~$16 more, plan ~$21), 2026-12-16. Full DAG started 2026-12-16T09:11:42Z pane w4:p54
Task 9: full DAG run finished 14:38 UTC (snapshot efc671f659fa-p6b979e00); local Airflow died with the session, VM deleted by hand after exit status 0. Gate FAILED: 4,351 product rows on 879 drug-alone labels lost a headline vs the old snapshot (Isentress 9→199/200, Capecitabine Accord 6→145). Causes: (1) on drug-alone labels unstated votes only when the event has no won combination context anywhere in the label; (2) "X (alone or in combination with ...)" undecided by rules, typed combination by Haiku (964 contexts, 39 products). David: fix this next (2026-12-16).
Ines review recorded: D44 (joined terms), D45 (formerly authorised medicines). Plan B items follow after Part A.
- Post-run fix: BASE ca44ecdb (implementer opus)
  impl se-a-postrun (opus) pane w4:p55
Task 9 cost: full run $12.84 (Sonnet judge $12.64 for 2,000 new rows; Haiku $0.20 for 4,158 reads/typing). Plan total so far ~$17.7 (sample $4.67 + full $12.84 + small checks).
Ruling: the post-fix rerun sets max_judge 0 for side_effects_ema (stored verdicts kept, no new judge requests; the cap counts only new requests) — keeps the plan under David's $20 — cost if wrong: rows whose judge text changed go unjudged in this rebuild; judge precision rests on the 4,617 stored verdicts.
Post-run fix DONE_WITH_CONCERNS (ca44ecdb..16a0efe4): lost vs old 5,355 → 4,173 (1,180 D41 severity-only by design, 339 dose rule, 1,930 combination-only in a combination block). Isentress 199→8. Open: block rule over-blocks (Docetaxel Kabi page fallback, mixed tables); majority variant gives 2,495. Leakage check requested before choosing.
Post-run fix round 2: leak samples (40 each, seed 11): majority 4/40 leaks, pages-only 4/40; both over 1-in-20.
Ruling: keep the committed block rule (any won combination context and no alone context) — a wrong headline is worse than a missing one, and the band stays in frequencyByPopulation — cost if wrong: ~1,700 rows (≈85% correct by sample) stay without a headline until plan B reads table captions from page text.
  review se-a-postrun-rev pane w4:p56
Post-run fix review: APPROVED (ca44ecdb..16a0efe4). Minors parked: lost side (1,472) not sampled; alone in block ignores won/severity; postrun_measure duplicates headline logic; ALTERNATIVES comma wording; Mekinist partner unnamed (by brief). Minors 2,3,5 fixed in round 3 with the rerun settings.
Post-run round 3 DONE (ccaaf567 tests, ae902b4f logic_version 8 + max_judge 0).
Task 9 rerun: dev12 publish failed (registry login, transient; token cannot rerun); dev13 tag pts@v27.3.0rc10.dev13.se-plan-1.ed97294 pushed and pinned.
Task 9 rerun BLOCKED: dev12/dev13 publish fail at docker/setup-buildx (anonymous docker.io/moby/buildkit pull: failed to fetch oauth token), 3 tries 20:27-20:52 UTC incl. David's rerun of 49897993948. Tests pass; Docker/GitHub status operational. dev13 stays pinned; retry later.
Faster PDF reading: David approved building it now, before the Part A rerun (2026-12-16). BASE 7e817aba (implementer opus).
Ruling: no unit cache in this change (pdfium locate + process pool should bring reading to minutes; a cache adds store state for little gain) — cost if wrong: reruns still re-read every PDF.
Ruling: the full-scale equivalence check is the DAG rerun itself, guarded by max_compute on side_effects_ema (fails before any request if units shifted) — no full local read on the devbox (David: no compute on this VM).
  impl se-reading (opus) pane w4:p57
Faster reading DONE_WITH_CONCERNS (7e817aba..6e33cd77): sample 98/98 non-six identical (533 units), six gain 56 units, ~4x per PDF, est. 12-15 min for 1,543 on 8 cores; max_compute 400 on the full step.
Ruling: after the rerun, compare each product's unit count with the old snapshot's products.units (a unit lost through a missed pdfium heading costs nothing, so max_compute cannot see it) — part of Task 10's checks.
  review se-reading-rev (opus) pane w4:p58
Reading review: NEEDS_FIXES (Important 1: empty subset skips the full read). Fix round 1 sent: Important 1 + minors 2-5. Minor 6 parked (config pickled per task, harmless).
Ruling: the post-run check compares per product the set of (smpcId, page) and unit keys in contexts, old vs new snapshot, not only unit counts (review minor 1: smpc_index can shift without changing unit keys).
Faster reading: complete (commits 7e817aba..27ec0bc5, review fixed, re-review clean).
Task 9 rerun: dev14 pts@v27.3.0rc10.dev14.se-plan-1.db4a7a7 built and pinned; full DAG (pts only) started 2026-12-16T21:59:03Z pane w4:p5A (logic_version 8, max_judge 0, max_compute 400, faster reading).
Task 9 rerun: done 21:59-23:11 UTC (1 h 12 min; step 4,155 s). Snapshot efc671f659fa-p922902c3. Units 7,407 = 7,351 + the six's 56; extraction computed 56 per run (only the six); no_section 0; extracted 1,536, failed 7. Claude $0.44 (Haiku 3,683: re-typing 3,507 after the prompt change, reads, the six). Plan total ~$18.2. Judge max_judge 0: judged 4,161 (stored), 15,274 dropped by cap.
Unit check vs p6b979e00: only the six changed counts; outside them one product (EMEA/H/C/006302) has identical pages, unit keys and 512 contexts but smpcId #1 → #0 (pdfium missed its SmPC start: review minor 1).
Ruling: park the 006302 smpcId shift (cosmetic, one product, no rate changes) with a backlog item (count SmPC starts with pdfplumber on page 1 / fall back when pdfium finds none before the first 4.8) — cost if wrong: one product's smpcIds read #0.
- Task 10: dispatched (implementer opus)
  impl se-a10-impl (opus) pane w4:p5B
Task 10 Step 1 BLOCKED (gates): gold reactions-only P 0.8455 vs 0.8505 (-0.00503; R +0.033; cause D40 class/other_product rows kept: 16 TP, 7 FP); judge weighted precision 0.970 vs 0.982 (sample stratum 103 rows re-drawn with max_judge 0, 2 no; 2,420 rows judged in both: identical verdicts). OnSIDES all PASS (+0.007 R), checks ALL PASS, 0 stored rows lost, lost headlines 4,102 all explained.
Ruling: per David's stop rule, no merge and no artifact update; finish Steps 2-4 (default view, reader packets, readers, note with both gates as FAIL) and leave David the decision (accept the D40 gold trade-off; ~$2.7 fresh judge sample over the $20 budget).
  reader se-read-A (opus) pane w4:p5C
  reader se-read-B (opus) pane w4:p5D
Ruling-free: David accepted decision 1 (D40 gold trade-off) and approved ~$2.7 fresh judge sample (2026-12-17); merge Part A after it.
  impl se-judge (opus) pane w4:p5E
Final whole-branch review dispatched (f34c9401..9076903f); review se-final-rev (opus) pane w4:p5F
Final review: NEEDS_FIXES (Important 1 config max_judge 0 / max_compute 400 standing on main + stale backlog; Important 2 acceptance record incomplete). 8 minors parked per reviewer triage. Fix wave after the judge sample lands (same worktree).
Task 10 judge fresh sample (2026-12-17): 350 sample rows (seed 20261217 of 4,604 unstored) judged in 3 batches 07:45-07:56 UTC, $2.55 Sonnet; 348 yes / 2 no; sample group 449/453; weighted 0.979 (95% 0.971-0.986) vs 0.982: gate FAIL by 0.003, inside intervals (diff 95% -0.013..+0.007); verdicts in gs://side_effects_staging/store/side_effects_judge. Note + Decision updated (recommend accept 0.979, merge). Plan total ~$20.8.
Readers had not started (uppercase agent names refused); restarted as se-read-a (w4:p5C), se-read-b (w4:p5D) 2026-12-17.
Judge fresh sample DONE (e5d2833d, 68940563): 0.979 vs 0.982, -0.003 (CI -0.013..+0.007), $2.55. Ruling: record as accepted under David's 'accept and merge Plan A as it stands' (D48) — cost if wrong: David reopens the judge gate.
Fix wave (Important 1, 2 minus readers, Minor 2 digest test): fixer se-final-fix2 (sonnet) pane w4:p5G, base 68940563
Fix wave DONE (f4047bae, 5f25bd72; 1077 tests). Re-review se-final-rerev2 (sonnet) pane w4:p5H
Final re-review: APPROVED (68940563..5f25bd72). Remaining before merge: readers section (controller).
