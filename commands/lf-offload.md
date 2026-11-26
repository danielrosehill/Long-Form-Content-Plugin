---
description: Supervised route - cheap OpenRouter models write the book through or_book.py, under a spend cap; Claude spot-checks
argument-hint: "[init | sources | estimate | run | spot-check | bench <chapter> <models...>]"
---

OpenRouter offload: $ARGUMENTS

Follow the `openrouter-offload` skill. The engine is
`skills/openrouter-offload/scripts/or_book.py` in this plugin, run with `uv run`
from the workspace root; it needs `OPENROUTER_API_KEY` for model stages.

Never start `run` without an `estimate` the user has said yes to, and a
`limit_usd` in `offload/book.json` about 25% above it. After a run, do the
spot-check in the skill before calling a chapter done. New bench results are
appended, dated, to `skills/openrouter-offload/references/models.md`.
