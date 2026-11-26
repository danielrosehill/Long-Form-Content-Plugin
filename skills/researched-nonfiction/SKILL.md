---
name: researched-nonfiction
description: Write a factual book or long read from sources with staged Claude subagents - sources gathered by the main session, an outline agent that reads only the overviews, one fact-extractor per chapter writing numbered facts with verbatim quotes, parallel chapter writers who may use only their fact file, fact-verifiers that cut or correct and never add, seam review, then a final read checklist and script. Token budgets per stage and lessons learned included. Use for "a well-researched book about X", "deep dive on X", "non-fiction from these sources", history, biography, intelligence, science or technology explainers where accuracy matters. For the cheaper OpenRouter route use skill openrouter-offload.
---

# Researched non-fiction (staged subagent route)

A factual book has the plugin's usual problem (one agent cannot write a long work well) plus a second one: **one
agent cannot read the whole library well either.** An agent handed every source of a 12-chapter book ran to about
300,000 tokens and wrote from a blur. So the reading is split by chapter too, and facts travel between stages as
files of verbatim quotes, never as an agent's memory.

```
main: sources ──► outline-architect ──► fact-extractor × n ──► chapter-writer × n ──► fact-verifier × n/3 ──► seam-reviewer × seams ──► main: final read
     (fetch)      (overviews only)       (one chapter's          (fact file only)        (cut or correct,          (joins)                  (checklist +
                                          sources, in full)                               never add)                                          read_checks.py)
```

This runs inside a normal long-form-content workspace (`/lf-new`), with the spec and style guide settled as usual.
It replaces the `chapter-researcher` step and adds a verification stage; drafting and review otherwise follow the
`drafting` and `review` skills. Every subagent runs on a mid-tier model (`model: sonnet`): it writes as well as the
top tier here at a fraction of the cost, and the stage design, not the model, carries the accuracy.

## Token budgets (measured 2026-11-26, 12-chapter book of about 29,000 words)

| Stage | Agent | Input, each | Notes |
| --- | --- | --- | --- |
| Outline | 1 | under about 100k | Measured 320k when it read the library itself. Give it the 2 or 3 overview sources and the source index only. |
| Fact files | 1 per chapter | 110k to 160k | The heavy reading. Target 120k. |
| Writers | 1 per chapter | 80k to 110k | Brief, style guide, fact file, neighbours' Seams. |
| Verifiers | 1 per 2 or 3 chapters | 130k to 160k | Fact files plus grep. |
| Seams | 1 per join | small | The plugin's `seam-reviewer`. |

Short books are different: when the whole library is under about 350 KB of text (about 90k tokens), one outline
agent can read all of it within budget, and fact extraction can be 2 chapters per agent.

## Steps

### 1. Sources (main session)

The main session gathers and caches; agents only read local files.

- **Overview first:** 2 or 3 sources that cover the whole subject (the main encyclopaedia articles, a survey).
- **Depth:** 5 to 20 more: encyclopaedia articles on each person, event and machine; primary texts; long-form
  journalism and investigations (often the best source on an operation); official reports.
- Fetch to plain text in `research/sources/<key>.txt`. Wikipedia: the `extracts` API with `explaintext=1`, exact
  titles (en dashes included; an empty extract or a redirect to the wrong page means a wrong title), one request
  every 6 seconds, retry the throttled ones after 20 seconds. `curl` has got through when a scripting library's
  requests were throttled. `or_book.py sources` from skill `openrouter-offload` does all of this without an API key.
  Web articles: extract the text (e.g. trafilatura) rather than keeping HTML.
- AI-written material (podcast transcripts, model output, opinion essays) is useful for angles, the order of
  telling and good questions. Mark it `"role": "angle"`: never a fact, and never evidence for a verifier.
- Write `research/sources.json` (`{"<key>": {"path": "research/sources/<key>.txt", "role": "fact" | "angle",
  "kind": "overview" | "depth"}}`) and a row per source in `research/sources.md`.
- Check the workspace or the shelf for an existing book on the subject before starting another.

### 2. Outline (one `outline-architect`, sonnet)

Dispatch the plugin's `outline-architect` with these additions in the prompt:

- Read **only** the overview sources (by range if large) and `research/sources.json`. Do not open the depth sources.
- Each brief also carries: the chapter's **question** (one a curious reader would ask), its **opening** (a person,
  object, moment or puzzle, never background), **key facts** each tagged `[source key]`, the **source keys** the
  fact-extractor will read (3 to 6), and what it **ends on** (in Seams, *Hands off to*).
- In `outline/outline.md`: what is **contested** (so writers attribute) and where the book **stops** (a date or
  event; facts decay, and the last chapter closes at the point the sources reach).

Then read the outline yourself: the subject moves forward from chapter 1 (background takes one chapter at most), no
two chapters on the same ground, Must not cover filled in for every neighbour pair, every source key real.

### 3. Fact files (one `fact-extractor` per chapter, parallel)

All in one message. Each reads its brief and its chapter's sources and writes `research/facts/<id>.md`: 60 to 120
numbered facts in telling order, each with a verbatim quote and source, plus DISPUTED, ANGLES and HANDOFF. Add the
fact file to the chapter's `research` list in `longform.toml`.

Spot-check two fact files: `grep -F` five quotes each in the sources. Read every gap an extractor reports: fix the
brief (drop the unsupported key fact) before any writer starts.

### 4. Chapters (one `chapter-writer` per chapter, parallel)

The plugin's `chapter-writer`, with these additions in the prompt (or in the style guide, so every writer gets them):

- Facts come **only** from `research/facts/<id>.md`. The writer may `grep` a source to confirm a detail or find one
  small missing fact; it never reads the library and never adds a fact from memory (`[VERIFY: ...]` instead).
- ANGLES explain how things work in general; they are never facts about the subject.
- Read the HANDOFF sections of the neighbouring fact files, so the joins are clean.
- Claims attributed (who says so); losses and views on every side; no construction detail of any weapon.
- Never mention the sources, this book, another book or the next chapter; no first person; no moral at the end.
- **Few hard single-use names.** Name a person, place or organisation only if it matters and comes back; otherwise
  the role ("a nuclear scientist", "the deputy minister"). About 3 hard foreign names a chapter at most. A hard name
  that is used should recur, so the reader's effort pays off.
- Reply with the word count and up to 5 facts it was least sure of, each with the fact-file line behind it.

The batching rule of the `drafting` skill still applies: two chapters drawing on the same source for the same
purpose go in separate batches. With per-chapter fact files that is rarer, but a shared source still produces two
descriptions of the same event.

Writers run over their word target and then cut to fit; that is fine.

### 5. Verify (one `fact-verifier` per 2 or 3 chapters, parallel)

Group adjacent chapters so neighbour repeats are found inside one agent. Each verifier checks every factual
sentence against the fact files (and the sources by grep), cuts or corrects with the fewest words, never adds,
fixes orphans after cuts, removes repeats of the neighbours and meta lines, and logs everything to
`review/reports/<id>-facts.json`.

What verifiers caught on the first books (2026-11-26): writer meta lines ("the sources say", "Chapter 3 ended
with", "one source goes further", "the English Wikipedia biography", "one correction before I go on"); whole scenes
repeated from a neighbour (one chapter lost 8 of its pages, another went from 44 to 23 pages, another lost its
opening to the chapter before); a wrong subject in a sentence (one president's name for three others'). Expect
short books to lose more to neighbour repeats than long ones.

### 6. Seams (one `seam-reviewer` per join)

`/lf-seams` as usual, after verification (cuts change the joins).

### 7. Final read (main session)

Run the script, then read. The script finds the patterns; only reading finds whether it is good.

```bash
python3 <plugin>/skills/researched-nonfiction/scripts/read_checks.py manuscript/ --logs review/reports
```

It exits 1 on unambiguous meta lines and first-person notes (never ship those), marks `meta?` the phrases that are writer meta in some books and journalism in others ("one account", "the sources"; read each), and lists stock phrases, runs of dated
paragraphs, every chapter's last paragraph, every capitalised word used once in the whole book, and every verifier
cut with the sentence that now follows it.

Checklist:

- [ ] **No meta lines.** Nothing about sources, articles, this book, another book, the next or previous chapter, no
      writer's note to the reader.
- [ ] **Orphans after cuts.** Read the `next` sentence of every cut: no "he", "this", "that day" left hanging.
- [ ] **Single-use hard names.** For each name on the script's list: does the story need it? Otherwise replace it
      with the role.
- [ ] **No moralising ending.** Read every last paragraph: it ends on a fact, an action or the open question.
- [ ] **No date recitals.** A run of "On 3 March ... On 4 March ..." paragraphs goes back to its writer.
- [ ] **Openings.** Each chapter opens on a person, object, moment or puzzle, not background.
- [ ] **Handoffs.** Each chapter raises a question the next one answers; no recap at the top of a chapter.
- [ ] **Concrete detail.** Something surprising and specific every page or two; a dry line now and then.
- [ ] **Attribution.** Contested claims say who claims them; politics has not drifted into the narrator's voice.
- [ ] **Spot facts.** 5 per chapter against the sources, weighted to numbers, dates and who-said-what.
- [ ] **The end.** The last chapter closes at the date the sources stop, on what is still open.

Log hand edits (chapter, before, after, why) in `review/reports/hand-edits.json`, then continue with the plugin's
`review` and production stages as for any book.

## Lessons (2026-11-26)

- The outline agent must not read the whole library: 320k tokens and a slower, vaguer outline. Overviews only.
- Facts travel as verbatim quotes in files. Every later stage can grep them; nothing depends on an agent's memory.
- Verifiers that may only cut keep the text honest; verifiers that may rewrite become second authors.
- Grouping 2 or 3 adjacent chapters per verifier finds the neighbour repeats the writers could not see.
- A working title can claim something the sources do not attest. Check the title against the sources too.
- Short books: fewer, smaller sources mean the outline agent can read them whole, and verifiers cut more repeats.
