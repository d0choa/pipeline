# Part C leak check, R4 rescore (reader L), 2026-12-19

## Method

I read each of the 40 rows in `leak_sample.md` against its cited page and the scope text above it. I used the
pngs in `png/` and the pypdfium2 text of the PDFs in `../pdf/`. Where a table's caption or the section's
introducing sentence sat on an earlier page, I read those pages too: Dazublys p11, Mepact p5, Kalydeco p13,
Sprycel p13-14, Revlimid p33, Qarziba p2 and p8, Pioglitazone p9, and Olanzapine p8-9 (the adult table, to compare
with the adolescent bands).

- **LEAK** means the headline band sits under a caption, heading, column or introducing sentence that names a
  partner drug. "Alone or in combination" tables count as the drug's own (D46).
- **OTHER-WRONG** means the band is wrong for some other reason.
- **treatmentFrom ok?** asks whether `treatmentFrom` names the level of the page that actually states the
  regimen.

## Rows

| # | product | term | headline | what the page says (where the band sits) | treatmentFrom ok? | verdict |
|---|---|---|---|---|---|---|
| 1 | Dazublys | Antibodies against trastuzumab | very common (10.1%) | p15 Immunogenicity: "10.1% (30/296) of patients treated with trastuzumab intravenous developed antibodies" (study BO22227). The sentence names no partner. | yes (row = the sentence) | OWN. BO22227 is a neoadjuvant-adjuvant trial in which both arms also got chemotherapy, but the label does not say so here |
| 2 | Mepact | Weight decreased | common | p7 Table 1, Investigations, "Common". p5 introduces it: "Mifamurtide was studied as a single agent in 248 patients… (see table 1)" | yes (section) | OWN |
| 3 | Rybelsus | Increased amylase | common | p9 Table 1 "Frequency of adverse reactions of oral semaglutide", Common column | yes (caption) | OWN |
| 4 | Tecartus | Neurologic adverse reactions | very common (69%) | p13 "Neurologic events and adverse reactions": "occurred in 69% of patients… after Tecartus infusion" | yes | OWN |
| 5 | Mepact | Asthenia | very common | p7 Table 1, General disorders, Very common. p8 gives asthenia 13% in the single-agent studies | yes (section) | OWN |
| 6 | Kalydeco | Breast mass | common | p14 Table 4, row unmarked (no † or *). p13: "Table 4 reflects the adverse reactions observed with ivacaftor monotherapy"; the combination rows carry † or *. p44 (second SmPC), same row unmarked | partly: the regimen is stated by the introducing sentence; the row's missing marker is what keeps it monotherapy | OWN |
| 7 | Tecartus | confusional state | very common (27%) | p13: "most common neurologic adverse reactions… confusional state (27%)"; the 5% is the serious-reaction figure | yes | OWN |
| 8 | Mepact | Malaise | very common | p7 Table 1 Very common; p8 malaise 13% | yes (section) | OWN |
| 9 | Dazublys | Mucosal inflammation | very common | p14 Table 1, unmarked. p11 caption: "Undesirable Effects Reported with Intravenous trastuzumab Monotherapy or in Combination with Chemotherapy" (alone or in combination, D46) | yes (caption) | OWN |
| 10 | Qarziba | Seizures | common (1.6%) | p11 "Central Neurotoxicity": "seizures reported in 1.6%". The section summary (p8) gives the whole safety population: "combined with 13-cis retinoic [acid] in most patients and with IL-2 in 307". So the pool mixes regimens, with and without IL-2. The Table on p10 also has Seizure "Common". | yes (section) | OWN. This is a pooled whole-label population (alone or in combination, D46), and it agrees with the drug's own table band. Note that the context's `regimenType` = combination contradicts its `attribution` = product |
| 11 | Opdivo | nephritis or renal dysfunction | common (2.6%) | p174: "In patients treated with nivolumab monotherapy, the incidence… was 2.6% (121/4646)". The 5.4% (with ipilimumab) and 10.9% (with chemotherapy) figures sit in separate sentences and are attributed `combination`, not taken | yes (row = the sentence) | OWN |
| 12 | Mepact | Respiratory disorders | very common | p7 "Respiratory disorders, including dyspnoea (21%)… were very commonly reported". The sentence names no partner; the single-agent scope comes from p5 | no: says row, but the regimen is stated at section level (p5) | OWN |
| 13 | Rybelsus | Flatulence | common | p9 Table 1 Common | yes | OWN |
| 14 | Mepact | Post-procedural pain | common | p7 Table 1, Surgical and medical procedures, Common | yes | OWN |
| 15 | Rybelsus | Fatigue | common | p9 Table 1 Common | yes | OWN |
| 16 | Kalydeco | Sinus congestion | common | p14 Table 4, unmarked; p44 unmarked | partly (as #6) | OWN |
| 17 | Rybelsus | Weight decreased | uncommon | p9 Table 1 Uncommon | yes | OWN |
| 18 | Rybelsus | Cholelithiasis | uncommon | p9 Table 1 Uncommon | yes | OWN |
| 19 | Sprycel | Decreased appetite | common | p15 Table 5 "appetite disturbances^a" Common; footnote a: "Includes decreased appetite, early satiety, increased appetite". p13: data "reflect the exposure to SPRYCEL as single-agent therapy"; Table 5 covers reactions "with SPRYCEL used as single-agent therapy". The paediatric chemotherapy Table 7 (10.3%) is attributed `combination` and not taken | no: says row, but the regimen is stated by the introducing sentence / caption | OWN |
| 20 | Olanzapine Glenmark Europe | Hallucinations | very common | p11: "In clinical trials in patients with drug-induced (dopamine agonist) psychosis associated with Parkinson's disease, worsening of Parkinsonian symptomatology and hallucinations were reported very commonly…" The dopamine agonist describes the population, not a co-administered regimen | yes (heading/sentence) | OWN (a subpopulation band) |
| 21 | Pioglitazone Accord | elevated liver enzymes | rare | p10 footnote 7: "Rare cases of elevated liver enzymes and hepatocellular dysfunction have occurred in post-marketing experience" | partly: the sentence names no regimen; pioglitazone is implied | OWN |
| 22 | Dazublys | Congestive heart failure | common | p14: "Congestive heart failure (NYHA Class II – IV) is a common adverse reaction associated with the use of trastuzumab". Table 1 (alone or in combination) also has "Cardiac failure (congestive)" Common. The combination figures (2.0% with a taxane, 27% with anthracycline) are separate sentences | no: `treatmentFrom` is blank on the headline, although the sentence names trastuzumab | OWN |
| 23 | Olanzapine Glenmark Europe | Increased GGT | very common | p11, adolescent list ("reported with a greater frequency in adolescent patients"), Investigations: "Very common: … increased GGT". No partner | partly: the regimen is named nowhere (`indication`/"monotherapy" is a default) | OWN for the leak question. Population flag: the adult table (p9) has "High Gamma Glutamyltransferase" as **Common**. The product headline takes the adolescent-only band; the adult row probably did not join because the term string differs |
| 24 | Olanzapine Glenmark Europe | Sedation | very common | p11, adolescent list: "Very common: Sedation (including: hypersomnia, lethargy, somnolence)". The adult table also has Somnolence very common | partly (as #23) | OWN |
| 25 | Kalydeco | Nipple pain | uncommon | p14 Table 4, unmarked; p44 unmarked | partly (as #6) | OWN |
| 26 | Dazublys | Pyrexia | very common | p14 Table 1, unmarked (alone or in combination) | yes | OWN |
| 27 | Kalydeco | Tinnitus | common | p14 Table 4, unmarked; p43 unmarked | partly (as #6) | OWN |
| 28 | Tecartus | Cytopenias | very common | p13: "Cytopenias are very common following prior lymphodepleting chemotherapy and Tecartus therapy". Lymphodepleting conditioning is part of the label's own CAR-T regimen, not a partner drug | yes | OWN (my reading: conditioning is not a combination) |
| 29 | Dazublys | Malaise | common | p14 Table 1 Common, unmarked | yes | OWN |
| 30 | Kalydeco | Tympanic membrane hyperaemia | common | p14 Table 4, unmarked; p43 unmarked | partly (as #6) | OWN |
| 31 | Kalydeco | Pharyngeal erythema | common | p14 Table 4, unmarked; p44 unmarked | partly (as #6) | OWN |
| 32 | Dazublys | Pain | very common | p14 Table 1 Very common, unmarked | yes | OWN |
| 33 | Kalydeco | Ear congestion | uncommon | p14 Table 4, unmarked; p43 unmarked | partly (as #6) | OWN |
| 34 | Rybelsus | Increased lipase | common | p9 Table 1 Common | yes | OWN |
| 35 | Tecartus | agitation | very common (11%) | p13: "…and agitation (11%)", among the neurologic reactions of Tecartus | yes | OWN |
| 36 | Kalydeco | Breast inflammation | uncommon | p14 Table 4, unmarked; p44 unmarked | partly (as #6) | OWN |
| 37 | Olanzapine Glenmark Europe | Worsening of Parkinsonian symptomatology | very common | p11, the Parkinson's psychosis sentence (as #20) | yes | OWN (a subpopulation band) |
| 38 | Kalydeco | Nipple disorder | uncommon | p14 Table 4, unmarked; p44 unmarked | partly (as #6) | OWN |
| 39 | Revlimid | Dysgeusia | common | p34 Table 4 "ADRs reported in clinical trials in patients with mantle cell lymphoma treated with lenalidomide", All ADRs column, Common (spelled "Dysgeuesia"). The MCL trials are monotherapy. The combination bands (Table 2 very common, Table 5 with rituximab common) are attributed `combination` and not taken | yes (caption) | OWN |
| 40 | Pioglitazone Accord | hepatocellular dysfunction | rare | p10 footnote 7, the same sentence as #21 | partly (as #21) | OWN |

## Counts

- OWN: 40. Two of them carry flags, neither of them a combination leak:
  - #23 Olanzapine Increased GGT takes the adolescent-only "very common" while the adult table says "common".
  - #10 Qarziba's context labels its `regimenType` "combination" even though the population is pooled.
- LEAK: 0.
- OTHER-WRONG: 0. If the policy is that a subgroup band should not head the product row when an adult band exists,
  #23 would move here.
- UNCLEAR: 0.
- treatmentFrom names the level that states the regimen:
  - yes: 24
  - partly: 13 (Kalydeco ×9, Olanzapine adolescents ×2, Pioglitazone ×2)
  - no: 3 (#12 Mepact, row instead of section; #19 Sprycel, row instead of caption; #22 Dazublys, blank)

The gate is at most 2 LEAK of 40, so it is met.

LEAKS: 0
