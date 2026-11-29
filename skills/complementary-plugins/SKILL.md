---
name: complementary-plugins
description: List and install plugins that complement long-form-content: kdp-publishing. Use on "what goes with this plugin", "related plugins".
---

# Complementary plugins

Plugins that split a job with `long-form-content` or hand work to and from it.

| Plugin | Marketplace | What it adds | Repo |
|--------|-------------|--------------|------|
| `kdp-publishing` | `danielrosehill` | Amazon KDP paperback production with Typst — choose a standard trim, typeset the interior with gutter-aware margins and an even page count, build the… | https://github.com/danielrosehill/KDP-Publishing-Plugin |

## Procedure

1. Show the table above. Mark any plugin already installed (`claude plugins list`).
2. For each one the user wants, install it:
   ```bash
   claude plugins marketplace add danielrosehill/Claude-Code-Plugins   # once per machine
   claude plugins install kdp-publishing@danielrosehill
   ```
3. If the user's setup discovers skills on demand instead of installing plugins (a skills catalogue or
   gateway), say so and don't install: search the catalogue for the plugin name instead.

## How they fit

- long-form-content writes the book, kdp-publishing typesets and packages it for Amazon KDP.
