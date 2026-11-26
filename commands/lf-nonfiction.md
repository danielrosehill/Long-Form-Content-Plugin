---
description: Researched non-fiction - sources, overview-only outline, per-chapter fact files, fact-only writers, cut-only verifiers, final read
argument-hint: "[stage: sources | outline | facts | draft | verify | read — or a chapter id; empty for the next stage]"
---

Researched non-fiction: $ARGUMENTS

Follow the `researched-nonfiction` skill. With no argument, find the first stage
not done (`research/sources.json`, briefs, `research/facts/`, `manuscript/`,
`review/reports/*-facts.json`) and run it.

Every subagent runs with `model: sonnet`. Respect the stage budgets: the outline
agent reads only the overview sources; one `fact-extractor` per chapter; writers
use only their fact file; one `fact-verifier` per 2 or 3 adjacent chapters, which
cuts or corrects and never adds. Launch each stage's agents in one message.

Finish with `read_checks.py manuscript/ --logs review/reports` and the checklist,
then `/lf-seams` and `/lf-review`.
