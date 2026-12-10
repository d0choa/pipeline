# Bake-off: PDF pages or parsed text, Haiku or Sonnet (D14)

2026-12-10. Spike code: `experiments/side_effects/bakeoff/` (throwaway). Outputs:
`work/side-effects/bakeoff/` (git-ignored). LLM spend: about $6.40 in total.

## Result

**Send the 4.8 PDF pages to Claude Haiku 5.5.** Over three runs it matches or beats parsed
text on every measure, and beats the prototype's best run (gpt-5.6-luna) everywhere except
event recall, which is equal. It meets the summary-layer bar (D10) on strict scoring.
Sonnet 5.5 is no better and costs 14 times more.

Pooled over the 12 gold labels, recall / precision. Haiku rows are the mean of 3 runs (range
in brackets); Sonnet and the baseline are one run.

| Arm | Events | Frequency category | Frequency % |
| --- | --- | --- | --- |
| Prototype baseline, gpt-5.6-luna, text chunks | 0.86 / 0.79 | 0.59 / 0.64 | 0.82 / 0.80 |
| **Haiku 5.5, PDF pages** | **0.85 / 0.91** (0.85–0.86 / 0.90–0.91) | **0.89 / 0.89** (0.88–0.90 / 0.88–0.91) | **0.79 / 0.86** (0.75–0.84 / 0.85–0.88) |
| Haiku 5.5, parsed text | 0.83 / 0.91 (0.80–0.85 / 0.89–0.93) | 0.87 / 0.90 (0.84–0.88 / 0.89–0.91) | 0.73 / 0.87 (0.71–0.75 / 0.87–0.88) |
| Sonnet 5.5, PDF pages | 0.86 / 0.90 | 0.86 / 0.86 | 0.74 / 0.85 |
| Sonnet 5.5, parsed text | 0.84 / 0.91 | 0.83 / 0.87 | 0.80 / 0.89 |

- **Events:** exact normalised names, as the prototype scores them. A lenient match (parentheses
  dropped, quotes, punctuation and plurals unified) adds about 3 points to both:
  Haiku PDF 0.88 / 0.93. The rest of the gap is naming the gold and the model choose differently
  ("allergic reactions" vs "allergic reactions (hypersensitivity)"), which adjudication (D10) handles.
- **Frequency category and %** are scored separately (`split_score.py`). The prototype's four-field
  tuple counts a correct % and a correct category as two errors when the gold keeps them on
  separate rows and the model puts them in one context: 207 of docetaxel's 331 misses. Under D8
  categories belong to the summary layer and % (with grade, arm, dose) to the contexts layer.
  On the four-field tuple, Haiku PDF scores 0.68 / 0.75 against the baseline's 0.55 / 0.60.
- **Run-to-run noise:** about ±1 point on events and categories, ±5 on percentages. Percentages in
  big multi-arm tables are the unstable part.
- **Cost:** Haiku about $0.01 per label (PDF $0.12 for 12 labels, text $0.10); Sonnet $1.37–1.57.

## Method

- **Units:** section 4.8 of the first SmPC of each PDF, cut into pages (58 units over 12 labels),
  cropped to the section. Each unit is one page plus the previous 4.8 page as context, with the
  instruction to extract only from the last page.
- **A, parsed text:** pymupdf tables as Markdown grids (row numbers, cell line breaks kept as
  `<br>`, no header assumed), other text line by line in reading order.
- **B, PDF pages:** the cropped one- or two-page PDF as a document block.
- **Same for both:** the prototype's system prompt and output schema, unchanged; Message Batches
  through `AnthropicGoogleCloud` as `clinical-staging-llm`; effort `medium`; 32k output tokens
  (none truncated). Page results are merged per label.
- **Scoring:** the prototype's `safety2.evaluation.exact`, unchanged, plus the split scoring above.

## What went wrong on the way

Run 1 found the PDF ahead by 9 points of event recall. Two bugs in the spike's page cutting
explained it, both fixed before run 2:

- The 4.9 heading was located by its text block, whose top can sit far above the heading, so the
  end of 4.8 was cut on every label (both arms).
- The text renderer dropped any block overlapping a table; one block can span a table and every
  paragraph below it. It lost about a sixth of the text (107k → 128k characters once fixed).

Both are the kind of parser defect option A would have to keep fixing. Option B still needs the
4.8 page range, which is a heading search, not table parsing.

## Caveats

- 12 labels, also used to choose the design. The 30 new labels (D13) are the real test.
- Provenance under B is page + verbatim quote, not a table cell. Quotes can be checked against the
  page's text layer; cell addresses are not available.
- Only page units were tried. Subsection units (the prototype's best) were not compared with PDF input.
- Docetaxel's percentages stay near 0.3 in every arm, even scored separately: 15 pages of
  multi-regimen tables. The hardest label is unsolved.
- Gold conventions shape the scores: e.g. vamorolone's gold names "cushingoid features
  (hypercortisolism)" where the model writes "cushingoid features".

## Implications for design

1. Input: the 4.8 PDF pages; no table parser. Keep a light text-layer reader for locating 4.8 and
   for checking quotes.
2. Model: Haiku 5.5 for extraction. Use Sonnet or Opus only as a judge.
3. Run-to-run variation is real on percentages: K runs with agreement is a cheap confidence signal
   (Haiku costs about $0.01 per label per run).
4. Score categories and percentages separately, matching the two layers.
5. Next quality work: big multi-arm tables (docetaxel), and naming consistency with the gold.
