# Part C sample: reader packets (Task 12, Steps 2–3)

Prepared 2026-12-18 from the Part C sample snapshot `3c6af1d4089c-pee3513f2`
(`gs://side_effects_staging/ema/2026-12-18/side_effects_sample/`, local copy
`/tmp/claude-1017/s/012408006422/scratchpad/partC-sample-snap/`). PDFs are the 2026-12-18 intake's, in `pdf/`
(20 labels). Readers are Opus Claude Code agents in herdr; they read only, make no Claude API calls, edit nothing
outside their own folder here, and do not commit.

| Reader | Folder | Work | Gate |
|---|---|---|---|
| L | `leak/` then `ines/` | the 40-row leak draw (Step 2), then Ines's open questions | at most 2 of 40 combination bands taken as the drug's own |
| A | `partA-labels/` and `scope/` | Keytruda, Thalidomide BMS, Kyinsu, Onbrez, Afstyla: rows (plan A Task 10), then their scope packets | the 95% scope gate (pooled with B) |
| B | `partA-labels/` and `scope/` | Ibrance, Kaftrio, Ultibro, Kalydeco, Rybelsus: rows, then their scope packets | Kaftrio and Kalydeco attribution at least 90% right; the 95% scope gate |
| E | `examples/` | Capecitabine Accord, Sprycel, Revlimid, Tecentriq, Opdivo: the drug-alone treatment; Akynzeo: its component | read right |

Each folder has its own `INSTRUCTIONS.md`. Render pages with pypdfium2 from the pts venv:

```sh
cd /home/dev/pipeline-side-effects/.worktrees/se-plan-1/pts && uv run --frozen python -I -c "import pypdfium2 as p; d=p.PdfDocument('PDF'); d[PAGE-1].render(scale=1.6).to_pil().save('OUT.png')"
```
