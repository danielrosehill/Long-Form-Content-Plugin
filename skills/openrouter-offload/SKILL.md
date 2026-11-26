---
name: openrouter-offload
description: The supervised route for researched non-fiction - cheap OpenRouter models read the sources, write the chapters and check them through a shipped engine script (or_book.py), with a cost estimate, a hard spend cap per run and a dated model ledger, and Claude spot-checks the result afterwards. Use when many books or long books make Claude subagents too costly, when the user says "offload it", "use the cheap models", "OpenRouter route", "write it with Qwen", or to bench new writer models. For the higher-quality Claude subagent route use skill researched-nonfiction.
---

# OpenRouter offload (supervised route)

Cheap API models do the reading and writing; Claude supervises: sets up the sources and outline, gets a yes on cost,
runs the engine, and reads what comes back. A 2,000-word chapter costs about $0.05 to $0.10 this way, against
hundreds of thousands of subagent tokens on the Claude route.

**Which route.** `researched-nonfiction` (Claude subagents) writes better and invents less: use it for a book that
matters. This route is for volume (a shelf of books, a series kept topped up), for long books where cost decides,
and for drafts a human will rework anyway. The two share the same sources and the same final read.

## The principle

The cheap model **reads and checks**, the good model **only writes**, and **nothing after the draft adds text**.
An earlier engine let the writer repair what a checker doubted; the repairs copied neighbouring paragraphs and bled
the story out. Every stage below either copies verbatim (and the script checks it) or deletes.

| Stage | Model role | What happens |
| --- | --- | --- |
| `sources` | none | Wikipedia titles fetched (one every 6 s), local files copied, into `offload/sources/` |
| `outline` | plan | One question per chapter, sections, sources per chapter (or write `outline.json` by hand, or `from-manifest`) |
| `dossier` | read | Reads every source of a chapter in full, in 24,000-character chunks; copies verbatim quotes; the script keeps only quotes really in the source (60 to 150 a chapter) |
| `draft` | write | One section at a time from the dossier and the chapter so far; every paragraph tagged with the fact numbers it used |
| trim (in `draft`) | read, judge, read | Reader flags unsupported sentences; judge rules on only those (cut, or a correction no longer than the original); before a cut stands the reader must quote the full sources (appeal); sentences repeating an earlier chapter are deleted by word overlap |
| `write` | none | Plain markdown chapters into the workspace's `manuscript/` |

Chapters of one book run in order (each sees the ledger of every earlier chapter); different books can run at once.

## Setup

The engine is `scripts/or_book.py` in this skill's folder: standard-library Python, run with `uv run`. It needs
`OPENROUTER_API_KEY` in the environment (only for the stages that call a model; `sources`, `estimate`, `write` and
`cost` run without it). Run it from the workspace root; state goes in `offload/` (change with `--dir`).

```bash
E=<plugin>/skills/openrouter-offload/scripts/or_book.py
uv run $E init                 # writes offload/book.json to edit
uv run $E sources              # fetch and cache; prints chars per source, errors for bad titles
uv run $E estimate             # cost of the whole book against limit_usd
```

`offload/book.json`:

| Key | Meaning |
| --- | --- |
| `title`, `brief`, `audience`, `style` | Go into every writer call. `brief`: what is covered, what is contested, where it stops. `style`: how it should be a pleasure to read. |
| `chapters`, `sections`, `section_words` | Shape. 4 sections of 600 words is a 2,400-word chapter. |
| `sources` | `[{"key", "wiki": "Exact Title"}]` or `[{"key", "file": "path"}]`; `"role": "angle"` for AI-written or opinion material (podcast transcripts, essays): used for questions and explanations only, never as facts, and never as appeal evidence. |
| `models` | `plan`, `draft`, `read`, `judge`. Defaults are the current picks in `references/models.md`. |
| `limit_usd` | Hard cap. Every call checks the spend so far first and the run stops cleanly at the cap. `--cap` overrides for one run. |
| `est_usd_per_chapter` | Optional override for `estimate` when the ledger's figure is stale. |
| `output`, `section_breaks` | Where chapters are written (default `manuscript`); `true` puts `* * *` between sections. |

In a long-form-content workspace whose outline is done, `from-manifest` builds `outline.json` from `longform.toml`
and the briefs instead of `outline`: each brief's text goes to the writer, and its sources are the `book.json`
keys the brief names (list them under the brief's Sources section). Output file names then match the manifest.

## Steps

1. **Sources (Claude).** Choose them as in `researched-nonfiction` step 1: 5 to 15 exact Wikipedia titles, primary
   texts and long-form journalism extracted to plain text files, AI-written material marked `angle`. Run `sources`;
   an empty or redirected title is a wrong title (titles are exact, en dashes included). Throttled: wait and rerun,
   cached sources are kept.
2. **Estimate and yes.** `estimate`, then tell the user the models, the route and the figure. Their yes for that
   book is the approval. Set `limit_usd` about 25% over the estimate and stop to ask before going past it. Bulk runs
   (several books) need one yes on the total.
3. **Outline.** `outline` (or by hand). Read `outline.json` before spending more: the subject must move forward
   (planners spend half a short book on background), no two chapters on the same ground, every chapter with 3 to 6
   sources, `lost` empty (a misspelt key drops a chapter's sources silently).
4. **Run.** `uv run $E run` (dossier, draft and trim per chapter, then write). Resumable at every step: rerun the same
   command after a failure or a cap. Over about 8 minutes, run it in the background. `--to N` stops after chapter N:
   run chapter 1 alone first on a new kind of book and read it before the rest.
5. **Spot-check (Claude).** Below. Fix by editing the markdown in `manuscript/`, log each change, then run the
   plugin's normal review (`/lf-seams`, `/lf-review`) if the book is going further.
6. **Cost.** `cost` prints the spend by stage and model. Add whole-book figures to `references/models.md` when they
   differ from the ledger's.

## Spot-check after a run

The checks miss what a reader notices. For each chapter:

- `offload/chNN.json` → `cut`: read each cut sentence and the `next` sentence after it. A cut leaves orphans: a
  "he", "this", "that day" with nothing before it. Fix the next sentence, never restore the cut.
- `fixed`: read each correction against the source.
- `kept_on_appeal`: the quote should really say what the sentence says.
- Sample 5 facts a chapter against the sources (`grep -i` the cached text in `offload/sources/`). Weight it to
  numbers, dates and who-said-what.
- Run the final read of `researched-nonfiction` (its `scripts/read_checks.py` on `manuscript/`): meta lines
  ("the sources say", "another book", "one correction before I go on"), first-person writer notes, single-use hard
  names, a moral at the end, runs of dated sentences, the opening (a person, object or puzzle, not background).
- Politics and contested subjects drift: check attributions are kept ("X said", "Y claims") rather than stated as fact.

A chapter that reads like an encyclopaedia entry is not finished: send it back with `rm offload/chNN.json
offload/draft-NN.json offload/flags-NN.json` and a sharper `style` or outline line, then rerun.

## Benching a new model

`uv run $E bench <chapter> <out-dir> <model> [...]` writes section 1 of a chapter by every model from the same
dossier, flags each, and records words, unsupported sentences, stock phrases and cost in `<out-dir>/results.json`.
Read every output, then append a dated section to `references/models.md` (and change "Current picks" only with a
date and a reason). Re-bench when a strong new writer appears or a pick is more than about three months old.

## Lineage

`or_book.py` is a generic port of an engine first developed for a private project (2026-11-25 and 2026-11-26),
where book-specific layers (page splitting for read-aloud, house style, an app export) stay. The method, the
measurements and the ledger were taken from it; improvements to the trim logic should be made here.
