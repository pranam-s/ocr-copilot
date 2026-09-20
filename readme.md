# Structured OCR Copilot for NVDA

Read the screen with OCR and get structure back instead of a flat word
stream.

Press one gesture and this add-on captures the screen (or the foreground
window) with NVDA's built-in Windows OCR, then reconstructs the text:
headings, paragraphs, lists, and tables with cells in a real reading
order. The result opens in browse mode, so you can navigate it with the
keys you already know: H and the number keys for headings, T for tables,
Ctrl+Alt+Arrows inside table cells. The dialog's Copy button copies the
whole result, and the same text can be exported as computer-braille
(BRF), to the clipboard or to a file.

Free, fully offline, no accounts, no API keys, no cloud.

## Why

Every free OCR add-on for NVDA (and NVDA's own NVDA+R) hands you a flat
stream of recognized text. Columns get read in the wrong order (NVDA core
issue #13478, open since 2022), headings are indistinguishable from body
text, and tables come back as line soup. This add-on takes the same free
Windows OCR engine but reconstructs document structure from the geometry
of every recognized word: text heights become heading levels, aligned
column starts become tables, row-major order becomes the reading order.
It also exports BRF; nobody in the add-on store did that with OCR before
this one.

## How it works

Windows OCR returns word boxes (text plus position and size) and nothing
else: no fonts, no bold, no semantics. Everything below the capture is
deterministic geometry, tuned in units of the page's own median text
height so the same thresholds survive different resolutions and DPI
scaling:

```mermaid
flowchart LR
    G["Gesture<br/>(NVDA+Shift+Control+R / W / O)"] --> C["Windows OCR<br/>via NVDA contentRecog"]
    C --> B["Word boxes:<br/>text, x, y, width, height"]
    B --> S["Structure engine<br/>noise filter, line clustering,<br/>body-height-relative rules"]
    S --> D["Document:<br/>headings, paragraphs,<br/>lists, tables"]
    D --> H["Browse-mode HTML<br/>(semantic headings,<br/>lists, tables)"]
    D --> Q["Spoken QA summary<br/>and warnings"]
    D --> R["BRF export<br/>(clipboard or file)"]
```

All thresholds live in one place (`structurer.Tuning`) and are covered by
golden fixtures built from real capture geometry, plus property tests;
`docs/design.md` documents every rule and why it exists.

## Gestures (all remappable in Input Gestures)

| Gesture | Action |
|---|---|
| NVDA+Shift+Control+R | OCR the whole screen, show structured result |
| NVDA+Shift+Control+W | OCR the foreground window, show structured result |
| NVDA+Shift+Control+O | OCR the region chosen by the "region mode" setting |
| NVDA+Shift+Control+B | Copy the last result to the clipboard as BRF |
| NVDA+Shift+Control+S | Save the last result as a BRF file |

About the choice of layer: releases before 0.1.1 used NVDA+Shift+R,
+W, +O and +B. Those chords are not free: in current NVDA they are core
commands (NVDA+Shift+R = "Set row headers" in Word and Excel tables,
NVDA+Shift+W = "Toggle the magnifier", NVDA+Shift+O = laptop "Report
current object", NVDA+Shift+B = "Report battery status"), and a global
add-on script silently shadows them. 0.1.1 moves every gesture to the
NVDA+Shift+Control layer, which is unused by current NVDA (verified
against the installed 2026.2 documentation and runtime), and kept
the same letters (R/W/O/B) so the muscle memory survives; the save
command moved from NVDA+Shift+Control+B to NVDA+Shift+Control+S. If you
remapped the old gestures in Input Gestures, your remaps follow the
commands; if you never remapped, the four core commands work again
unchanged. The add-on ships a test that fails if a future default
gesture ever lands on a documented core binding again.

## Reading the result

The result opens in a browse-mode window:

- Headings appear as h1-h4; jump with H / Shift+H or 1-4.
- Tables are real tables: T / Shift+T to jump between them,
  Ctrl+Alt+Arrows to move cell by cell, and the column headers repeat in
  speech.
- Lists are real lists with item numbers or bullets, and indented
  sub-items become nested sublists (NVDA announces the nesting level).
- After the window opens, NVDA announces a one-line summary ("2 headings,
  1 paragraphs, 1 lists, 1 tables, 21 words") plus any warnings about
  uncertain reconstruction.

## BRF export

NVDA+Shift+Control+B translates the last result's linearized text with
NVDA's bundled liblouis (UEB grade 1 by default, configurable) and copies the
computer-braille result to the clipboard; paste it into a `.brf` file for
a braille display, a notetaker, or embossing. NVDA+Shift+Control+S saves
it straight to a file. The linearized form reads tables row by row:
`Apples | 3 | 5`.

## Settings

In NVDA's settings dialog, under "Structured OCR Copilot":

- **Region mode** (`auto`, `screen`, `window`): what NVDA+Shift+Control+O OCRs.
  `auto` uses the navigator object when it is a real object, otherwise
  the foreground window.
- **Automatically copy BRF**: also copy the BRF form of every result.
- **Braille table**: liblouis table used for BRF export
  (default `en-ueb-g1.ctb`). The value is checked against the installed
  tables when the add-on loads; an unknown name is logged and reset to
  the default.

## Scope and limits

- Structure is reconstructed with deterministic heuristics from OCR word
  boxes. Windows OCR gives no font names and no bold/italic information:
  only box geometry. Headings are detected by text height relative to the
  body and by ALL-CAPS lines; tables are detected from aligned column
  starts.
- It works best on documents and pages (scanned pages, screenshots of
  articles, slides, forms). Dense application UIs (ribbon toolbars, file
  managers) produce noisier results (more tables, more warnings); the QA
  summary tells you when reconstruction looks uncertain.
- Multi-column magazine layouts and nested tables beyond two levels are
  approximated.
- Not a screen-reader replacement; it reads what you point it at, once,
  on demand.

## Install

No store submission has happened yet, so build the artifact from source
(see the next section). Releases are tagged in this repository
(`v0.1.1`, ...) with notes under `releases/`; the store checklist and its
two open items are in `docs/STATUS.md`. Then:

1. Open the built `structuredOCR-<version>.nvda-addon` (or press Enter
   on it) and confirm the add-on installation.
2. Requires NVDA 2026.1 or later, tested on NVDA 2026.2 (Windows 11).
   The floor is the version family this add-on was developed and
   spike-validated against, not the API itself: HTML
   `ui.browseableMessage` dates to NVDA 2016.2 (#4908), the copy/close
   buttons it passes to the dialog to 2024.2 (#17018), and nh3
   sanitization of `isHtml=True` messages is NVDA default since 2025.1
   (the renderer HTML-escapes on its own, so older builds would still be
   safe; they are just untested).

## Build from source

This repository uses [uv](https://docs.astral.sh/uv/) and the official
NVDA add-on template tooling:

```
uv sync          # dev environment (scons, pytest, hypothesis, ruff, mypy)
uv run scons     # build structuredOCR-<version>.nvda-addon
uv run pytest    # unit + property tests
uv run pytest --cov --cov-branch --cov-report=term-missing
uv run mypy      # strict on pure modules
uv run ruff check .
```

The structure engine (`structurer.py`, `renderer.py`, `brf.py`) is pure
Python with no NVDA imports, so tests run headlessly anywhere.

## Verification status

Measured at the published HEAD (see `docs/EVALUATION.md` for the full
record): 146 tests pass, with 99.8% branch coverage and zero missed lines
(the only residue is two unreachable match-statement fall-through arcs,
reported rather than covered with dead arms); ruff and mypy are clean.
The gesture defaults are pinned by a regression test against an inventory
of documented NVDA core chords, so a future default cannot silently
shadow a core command again.

One caveat: all of that is headless verification of the logic. The
reading experience itself, judged by a blind user pressing
NVDA+Shift+Control+R on real screens, has not been evaluated yet; the
one live NVDA smoke
run (a full-screen capture reconstructed into 52 blocks including 10
tables) predates the latest fixes. `docs/STATUS.md` tracks exactly what
is verified and what is not.

## License

GPL-3.0-or-later. Windows OCR is Microsoft's, accessed through NVDA's own
bundled machinery; liblouis is LGPL and ships inside NVDA; this add-on
packages none of it.

## A note on CI

The workflow files under `.github/workflows/` (lint, types, tests with
the coverage gate on both Linux and Windows, and an add-on build job) are
disabled on the remote repository, so the gates in "Verification
status" were executed locally at the published HEAD rather than on a
runner. A self-hosted runner is the zero-cost path if that ever changes.
