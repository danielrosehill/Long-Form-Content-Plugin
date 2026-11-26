# Model ledger (OpenRouter, researched non-fiction)

Which models held up at which job in `or_book.py`, with measured costs. Dated, newest first. **Append, never rewrite:** a
new bench is a new dated section at the top of "Benches", and the "Current picks" table is updated with the date of
the change. Prices and model ids drift; a pick older than about three months should be re-benched before a large run.

Jobs: **write** (drafts a section from its dossier), **read** (copies verbatim quotes into the dossier; flags unsupported
sentences; appeals cuts against full sources; writes the ledger), **judge** (rules on flagged sentences only: keep, cut,
or a correction), **plan** (outline).

How to add a result: run `or_book.py bench <chapter> <out-dir> <model> [...]` on a book whose chapter already has a
dossier (every model writes section 1 from the same facts; the read model flags each), read every output yourself,
then add a section below with the date, the setup, a row per model and a one-line verdict. Numbers alone do not pick a
writer: the flagged count is from a literal-minded reader, so read the text.

## Current picks (2026-11-26)

| Job | Model | Reasoning | Why |
| --- | --- | --- | --- |
| write | `qwen/qwen4-max` | off | Fewest unsupported sentences in the 2026-11-26 bench (6 of 37), clear explanations, about $0.012 a 600-word section. |
| write, candidate (2026-11-26, later) | `qwen/qwen3.8-flash` | off | About 9 times cheaper than qwen4-max ($0.0017 a section), reads naturally, 13 of 51 flagged. New default writer candidate, pending a pilot book; switch only after one. Bench of one section, so noisy. |
| write, cheap | `deepseek/deepseek-v4.1-flash-1017` | off | Lively and readable at $0.0007 a section, but 18 of 43 flagged, so the trim works harder. Use when the writer's price matters more than trim load. |
| read | `openai/gpt-6-luna` | off | About $0.001 a call; verbatim copying works (the script confirms each quote). Too literal to judge alone: flags textbook explanation as unsupported. |
| judge | `google/gemini-3.8-flash` | off | Fair: of 66 flags in one chapter it cut 1 and corrected 2. Too lenient as the only checker (passed every page of a book whose errors a stricter reader found), which is why it judges only what the reader flagged. |
| plan | `qwen/qwen4-max` | off | Concrete outlines that keep close to the source list. Still read and edit the outline by hand: planners spend half a short book on background. |

Measured cost of a whole chapter with these picks (dossier, 4 sections of about 600 words, flag, judge, appeal,
ledger): **about $0.05 to $0.10 for 2,000 to 2,400 words**. Breakdown on 2026-11-26: dossier $0.005 to $0.01, writer
sections $0.035, flag and appeal $0.01, judge about $0.04 (it sees every dossier of the book; trimming that context is
the next saving). Whole books: 8 chapters $0.40 plus outline; 10 chapters $0.67 and $0.68; 10 chapters $0.97 when
chapters were re-judged after the appeal step was added. A 1-chapter, 2-section pilot (2026-11-26) cost $0.02.

## Rejected, and why

| Model | Job tried | Date | Why not |
| --- | --- | --- | --- |
| `qwen/qwen3.7-flash` | write | 2026-11-26 | Only 6 of 101 flagged at $0.0004, but choppy 9-word sentences: rejected for reading aloud or for pleasure. |
| `qwen/qwen3.5-flash-02-23` | write | 2026-11-26 | Readable, $0.0008, 11 of 34, but inverted a fact (who did what to whom). Not trusted without heavy trim. |
| `qwen/qwen3.6-35b-a3b` | write | 2026-11-26 | Run-on: 1,308 words for 600 asked, 10 of 130. |
| `qwen/qwen3.8-27b` | write | 2026-11-26 | 46 of 73 unsupported. |
| `qwen/qwen-plus` | write | 2026-11-26 | 26 of 45 unsupported. |
| `qwen/qwen3.7-plus` | write | 2026-11-26 | 15 of 44, $0.0037: no better than qwen3.8-flash at twice the price. |
| `x-ai/grok-4.7` | write | 2026-11-26 | $0.13 a section (reasoning on), 25 of 49 sentences unsupported, 233 s. |
| `anthropic/claude-sonnet-5.5` | write | 2026-11-26 | Good prose, but about 3 times Qwen's price ($0.035 a section) and more invention (14 of 39) under this harness. As a Claude Code subagent with fact files it is the best writer; see skill `researched-nonfiction`. |
| `openai/gpt-6.1-terra` | write | 2026-11-26 | 21 of 33 unsupported at Qwen's price. |
| `z-ai/glm-5.3-prime`, `z-ai/glm-5.3` | write | 2026-11-25, 2026-11-26 | Invents facts (22 of 30), drops required terms. |
| `xiaomi/mimo-v2.6-pro` | write | 2026-11-26 | 22 of 46 unsupported; slow (39 to 78 s). |
| `tencent/hy4` | write | 2026-11-25, 2026-11-26 | Choppy, quips, over-long (956 words for 600), 25 of 53. |
| `meta/muse-spark-open`, `meta/muse-ember` | write | 2026-11-26 | 20 of 39 and 19 of 65; Ember writes 9-word sentences. |
| `motif-technologies/motif-3` | write | 2026-11-25, 2026-11-26 | 20 of 37; dropped required names and terms. |
| `thinkingmachines/inkling-2-small` | write | 2026-11-26 | 15 of 43, flat. |
| `anthropic/claude-haiku-5.5` | write | 2026-11-25, 2026-11-26 | Dropped every required vocabulary term in a constrained passage; 12 of 22 unsupported. |
| `deepseek/deepseek-v4.1-flash` (older id) | write | 2026-11-25 | Invented a biographical detail, list-like. The 1017 build did better (see picks). |
| `mistralai/mistral-large-4-0`, `stepfun/step-5-preview`, `reflection/beam-1.0-501b-a23b`, `nex-agi/nex-n2.6` | write | 2026-11-25 | Reasoning ate the token budget: empty replies (`finish length, 0 chars`). |
| `google/gemini-3.8-flash` | read/verify | 2026-11-25 | As a claim-by-claim verifier with rewrite repairs it cost $0.10 a chapter against $0.03 for gpt-6-luna. Kept as judge only. |

## Lessons that are about the method, not a model

- **A model that rewrites what a checker doubts pads and drifts.** The first engine let the writer repair flagged
  paragraphs; repairs copied neighbouring paragraphs and bled the story out (about a quarter of one book's pages).
  Since 2026-11-26 nothing after the draft adds text: cut, or a correction no longer than the original.
- **The dossier is a sample.** A judge that sees only the chapter's dossier cut true sentences (a casualty figure,
  a percentage) that the full sources carry. Hence `appeal`: before a cut stands, the read model must quote the full
  sources, and the script checks the quote is really there (about $0.01 a chapter).
- **Verbatim or nothing.** Every quote a model claims is checked by the script against the source text (normalised
  to lower-case letters and digits). Quotes that are not in the source are dropped silently.
- **Misspelt source keys vanish.** The planner retypes keys; a misspelt one used to drop a chapter's sources and
  cost a whole first draft. `outline` now reports `lost` keys: fix them before `dossier`.
- **Chapters of one book run in order** (each sees the ledger of every earlier chapter and the last paragraph);
  different books can run side by side.

## Benches

### 2026-11-26 (later): Qwen family writers, same section (8 models)

Setup: the same section and dossier as the 14-model bench below (chapter 2 section 1 of the electronic-warfare
book), `bench` from the private upstream engine, flagged by `openai/gpt-6-luna`. One section each: noisy, so the
counts guide a pilot rather than settle a pick. Cost per section.

| Model | Words | Sentences | Unsupported | Avg sentence | USD | Verdict |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `qwen/qwen4-max` | 616 | 35 | 8 | 17.6 | 0.0157 | Current writer (rerun: 8 here, 6 in the earlier bench). |
| `qwen/qwen3.8-flash` | 659 | 51 | 13 | 12.9 | 0.0017 | Reads naturally, about 9 times cheaper. Candidate default, pending a pilot book. |
| `qwen/qwen3.5-flash-02-23` | 626 | 34 | 11 | 18.4 | 0.0008 | Readable, but one inverted fact. |
| `qwen/qwen3.7-flash` | 924 | 101 | 6 | 9.1 | 0.0004 | Choppy 9-word sentences. Rejected. |
| `qwen/qwen3.7-plus` | 573 | 44 | 15 | 13.0 | 0.0037 | Nothing over 3.8-flash. |
| `qwen/qwen3.6-35b-a3b` | 1308 | 130 | 10 | 10.1 | 0.0025 | Run-on, twice the length asked. |
| `qwen/qwen3.8-27b` | 763 | 73 | 46 | 10.5 | 0.0024 | Rejected. |
| `qwen/qwen-plus` | 787 | 45 | 26 | 17.5 | 0.0030 | Rejected. |

### 2026-11-26: writers on one section, same dossier (14 models)

Setup: section 1 of chapter 2 of a 10-chapter book on electronic warfare and signals intelligence; the same dossier
for every model; about 600 words asked; flagged by `openai/gpt-6-luna`. Cost is per section.

| Model | Words | Sentences | Unsupported | Avg sentence | Seconds | USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `qwen/qwen4-max` | 614 | 37 | 6 | 16.6 | 23 | 0.0116 |
| `openai/gpt-6-luna` | 590 | 39 | 9 | 15.1 | 9 | 0.0012 |
| `anthropic/claude-haiku-5.5` | 474 | 22 | 12 | 21.5 | 16 | 0.0015 |
| `anthropic/claude-sonnet-5.5` | 664 | 39 | 14 | 17.0 | 17 | 0.0352 |
| `thinkingmachines/inkling-2-small` | 570 | 43 | 15 | 13.3 | 7 | 0.0032 |
| `deepseek/deepseek-v4.1-flash-1017` | 659 | 43 | 18 | 15.3 | 15 | 0.0007 |
| `meta/muse-ember` | 589 | 65 | 19 | 9.1 | 13 | 0.0026 |
| `meta/muse-spark-open` | 515 | 39 | 20 | 13.2 | 11 | 0.0128 |
| `motif-technologies/motif-3` | 538 | 37 | 20 | 14.5 | 12 | 0.0025 |
| `openai/gpt-6.1-terra` | 535 | 33 | 21 | 16.2 | 20 | 0.0113 |
| `z-ai/glm-5.3-prime` | 628 | 30 | 22 | 20.9 | 14 | 0.0147 |
| `xiaomi/mimo-v2.6-pro` | 810 | 46 | 22 | 17.6 | 39 | 0.0038 |
| `x-ai/grok-4.7` | 668 | 49 | 25 | 13.6 | 233 | 0.1324 |
| `tencent/hy4` | 956 | 53 | 25 | 18.0 | 35 | 0.0043 |

Verdict: Qwen writes; DeepSeek 1017 is the cheap alternative; gpt-6-luna reads (cheap and accurate at copying, but
essayistic as a writer, a quip closing every paragraph).

### 2026-11-25: writers on two passages, first engine (19 models)

Setup: two 450-word openings per model, a sourced history passage with four required names, and a constrained
passage with six required foreign words; scored for format faults, missing required terms and stock phrases, then
read. Cost is per 450-word passage.

| Model | History USD | Missing terms | Verdict |
| --- | ---: | --- | --- |
| `qwen/qwen4-max` | 0.0046 | none | Concrete, dry, closest to sources. Picked to write. |
| `openai/gpt-6-luna` | 0.0005 | none | Grounded but essayistic. Picked as cheap writer, later as reader. |
| `google/gemini-3.8-flash` | 0.0029 | none | Picked to check; too lenient alone. |
| `deepseek/deepseek-v4.1-flash` | 0.0003 | none | Invented a detail, list-like. |
| `tencent/hy4-flash` | 0.0003 | none | Cheap, plain; not tried further. |
| `inclusionai/ling-3.1-flash` | 0.0003 | none | Cheap, plain; not tried further. |
| `upstage/solar-pro-4-contributor` | 0.0003 | none | One format fault; not tried further. |
| `minimax/minimax-m3.1-flash` | 0.0006 | one | Over-long (666 words), reasoning on. |
| `z-ai/glm-5.3` | 0.0022 | none | Invents facts. |
| `z-ai/glm-5.3-flash` | 0.0005 | six | Dropped required names and words. |
| `anthropic/claude-haiku-5.5` | 0.0007 | six | Dropped every required foreign word. |
| `xiaomi/mimo-v2.6-pro`, `-flash` | 0.0011, 0.0003 | 0, 3 | Slow; flash dropped terms. |
| `motif-technologies/motif-3` | 0.0009 | five | Dropped terms, stock phrases. |
| `tencent/hy4` | 0.0033 | none | Choppy, quips. |
| `mistralai/mistral-large-4-0`, `stepfun/step-5-preview` | error | | Empty replies. |
| `nex-agi/nex-n2.6`, `reflection/beam-1.0-501b-a23b` | error on one | | Reasoning ate the reply. |
