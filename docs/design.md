# Design — structuredOCR (ocr-copilot)

structuredOCR is an NVDA add-on that turns a screen region OCR'd by Windows
OCR into *structure* — headings, paragraphs, lists, tables in true reading
order — presented in NVDA's browse mode as semantic HTML, with optional BRF
(braille-ready format) export to clipboard or file, and an honest QA summary
spoken after every capture. The problem it solves: OCR output is a stream of
word boxes, and a blind user reading a screenshot or a photographed page gets
word salad unless something reconstructs the document. This document is the
design narrative: the module split, the reconstruction pipeline, and why the
structure is what it is. Decisions are one-file-per-ADR under
[`docs/adr/`](adr/DECISIONS.md) (ADR-0001…0006); measured numbers live in
[`docs/EVALUATION.md`](EVALUATION.md).

## The load-bearing split: pure engine, thin NVDA glue

```
addon/globalPlugins/structuredOCR/
    __init__.py    NVDA glue ONLY: gestures, region resolution, OCR
                   orchestration, presentation, BRF export, config spec
    structurer.py  PURE: word boxes -> Document, linearize(), summarize()
    renderer.py    PURE: Document -> HTML fragment (browse mode)
    brf.py         PURE core + lazy louisHelper import: text -> BRF
```

Everything testable is pure Python with **zero NVDA imports**; the glue module
is thin and is exercised through fake NVDA modules in tests
(`tests/conftest.py`). This is what lets 146 tests run headless on any
OS while the add-on's only real platform is Windows — the workflow files run
the full suite
plus the coverage gate on Ubuntu, then repeat it and build the
`.nvda-addon` on `windows-latest` (dormant since 2026-09-16: Actions are
disabled on the repo by owner decision, gates verified locally). The trade-off is named: the glue module
gets explicit, named mypy relaxations because NVDA ships no type stubs; the
pure modules are held to strict.

Python itself is a fenced exception to the owner's no-Python rule (ADR-0002):
NVDA's embedded CPython 3.13 runtime *is* the platform this product targets,
so the footprint is contained — uv-managed toolchain only, no system Python,
and the pure-module surface kept minimal.

## Data flow

```
gesture → _resolve_rect(auto|screen|window) → contentRecog.UwpOcr
  → LinesWordsResult (lines of {text, x, y, width, height})
  → words_from_ocr_lines() → list[Word]
  → structurer.build_document() → Document(blocks)
      → renderer.render_html_fragment()
          → ui.browseableMessage(isHtml=True, title=…)   [browse mode]
      → structurer.summarize() → spoken QA summary
  (optional) brf.document_to_brf() → clipboard / file
```

Every stage after the OCR call is deterministic and unit-tested; the OCR call
itself is the only impurity, and it sits behind the region-resolution seam in
the glue module.

## The reconstruction pipeline (structurer.build_document)

The design question: with no ground truth per capture, every threshold must
survive different resolutions, zoom levels and DPI scaling. The answer
(ADR-0004): **every threshold is a multiple of the body text height** — the
median word height of the capture — never a pixel count, and all of them live
in one frozen `Tuning` dataclass (one-line comments; `build_document` accepts
a `Tuning` override so tests can exercise extremes). Two calibration bugs the
suite caught shaped the final rules (both recorded in the ADR): prose lines
became phantom tables until a word start only counted as a *column start*
when the gap before it was ≥0.8 body heights (ordinary word spaces are
0.2–0.4); and taller table-header rows tripped the heading check and vetoed
table detection until heading candidacy stopped vetoing *table starts*.

The pipeline, in order:

1. **Noise filter** — empty text, zero-sized boxes, words shorter than 0.3×
   body height (OCR debris such as stray underscores).
2. **Line clustering** — words sorted by vertical center join a line on ≥50%
   overlap of the smaller height, and only when their height is within 2× of
   the line's median (keeps a 28 px title from absorbing an 11 px caption
   that happens to overlap).
3. **Body height** — median word height; the unit everything else is
   measured in.
4. **Single pass carving the line stream**, in priority order:
   - *Tables*: two consecutive lines sharing ≥2 column starts; runs extend
     while alignment holds, gaps stay table-sized, and no heading/list line
     appears. Cells assign to column centers clustered from all runs' starts;
     a first row taller than 1.1× body height becomes the header row.
   - *Lists*: consecutive lines whose first token is *exactly* a marker
     (`-`, `•`, `1.`, `a)`, `(iv)`). Capital-letter enumerators (`A.`) are
     ambiguous and only count when a sibling marker is unambiguous — a lone
     "I. M. Pei…" stays a paragraph.
   - *Headings*: height ≥1.25× body, or ALL-CAPS ≤10 words / 60 chars;
     levels ranked globally by height (1 = biggest), capped at h4.
   - *Paragraphs*: small vertical gaps (≤0.9× body) and similar left edges
     merge; hyphenation is repaired across lines and within one captured
     line.
5. **Linearization** (`linearize`) — true reading order; table rows as
   `cell | cell`, which is what fixes NVDA #13478 for this output.
6. **QA** (`summarize`) — counts plus warnings (no headings in a
   multi-paragraph page; empty table cells) spoken after the capture: the
   add-on tells the user when it is unsure instead of staying silent.

Defaults are chosen so a misfire degrades gracefully toward paragraphs — no
data loss. Known trade-offs, stated in the ADR and readme: ALL-CAPS body
lines can read as headings; multi-column layouts read band-by-band; wrapped
table cells split across rows; dense app UIs reconstruct noisier than
documents.

## Presentation: a fragment, sanitized by the platform, escaped by us

Browse mode shows `ui.browseableMessage(html, title=…, isHtml=True)` —
verified live in NVDA 2026.2 during the spike. Two decisions came from
measured NVDA behaviour, not documentation:

- **The payload is an HTML *fragment*** (ADR-0005): nh3's default allowlist
  strips `html/head/body/title` wrapper tags *while keeping their inner text*
  (measured), so the original full-document payload began with a stray "OCR
  result" line — the `<title>` leaking into the readable body. The builder
  was removed; the dialog title goes through `browseableMessage(title=…)`.
- **nh3 with no custom allowlist** (ADR-0001): NVDA's bundled sanitizer
  preserves everything the fragment emits (h1–h6, table/tbody/th scope/tr/td,
  ul/ol/li, p) — verified in the spike. The renderer additionally HTML-escapes
  all recognized text itself, so the sanitizer is defense-in-depth, never a
  correctness dependency — OCR'd text is untrusted input by definition.

Nested list indent levels (up to 3, distinguished by the structurer) render
as real nested `<ul>/<ol>` — browse mode announces nesting from real nested
markup, so a flat list would silently drop structure the engine had found
(audit-round fix).

## BRF export: probing an unknowable convention (ADR-0003)

`louisHelper.translate`'s cell convention cannot be known at build time: NVDA
2026.x returns BRF ASCII codepoints, older builds return raw dot bytes (two
independent measurement paths agreed on this). The design: probe once per
export with the word "h", default conservative to the documented `dots_byte`
convention, and walk a table fallback chain (`brfTable` setting →
`en-ueb-g1.ctb` → `en-us-g1.ctb`). The `brfTable` setting itself is
validated once at add-on load against the installed table set (unknown
value → logged warning + reset to the default), and every table skipped
while walking the chain is logged via an injectable callback, so a bad
or failing table can never fall through silently. The probe, both decodes,
and the fallback paths are unit-tested against a fake `louisHelper`.

The audit amended this ADR for the worst bug of the pass: the dot-byte
fallback mapped `chr(0x20 + cell)`, which is **not** the BRF character set —
dots 1-2-5 (the letter *h*) would have rendered as `3`. The decode now uses
the verbatim dots→character table from liblouis's `en-us-brf.dis` (bundled
with NVDA), and a unit test re-parses the installed `.dis` file and asserts
identity row for row. Stated honestly in the ADR and STATUS: no real build
has ever been observed returning dot bytes, and neither convention has been
verified on braille hardware — the fallback is now *correct by table*, not
verified by device.

## Gestures, configuration and the capture seam

Five scripts, all remappable in Input Gestures, all on the
NVDA+Shift+Control layer: OCR screen (`R`), OCR foreground window (`W`),
OCR configured region (`O`), copy last result as BRF (`B`), save last
result as BRF file (`S`). The layer choice is load-bearing: the original
0.1.0 defaults sat on plain NVDA+Shift+R/W/O/B, all four of which are
live NVDA 2026.2 core commands (row headers, magnifier, report object,
battery status), and a GlobalPlugin script outranks core commands, so
every install silently removed them. ADR-0006 records the move; the
regression test pins every default against the extracted core-chord
inventory in `tests/unit/nvda_core_chords.py`, so the collision cannot
come back unnoticed.

Three settings register under the add-on's config section:

- **Region mode** (`auto`/`screen`/`window`, default `auto`) selects what
  the region gesture captures. `auto` uses the navigator object when it
  is a real object distinct from the desktop, else the foreground
  window; a region with no usable rectangle is announced ("Nothing to
  OCR in this region") rather than failing silently.
- **Automatically copy BRF** (default off) exports every result's BRF to
  the clipboard alongside the browse-mode presentation.
- **Braille table** (default `en-ueb-g1.ctb`) is validated once at plugin
  load against the installed liblouis tables (unknown value: logged
  warning + reset to the default) and again per export through the
  fallback chain.

The capture itself is the one impurity in the system and it sits behind a
deliberate seam: `_resolve_rect` produces a rectangle, `_recognize` runs
`contentRecog.UwpOcr` on it, and everything downstream (structuring,
rendering, summarizing, export) consumes plain data. That seam is why the
whole pipeline is testable headlessly with only the callback faked.

## Testing posture and honest limits

146 tests, headless: 59 structurer (golden fixtures from real capture
geometry plus hypothesis property tests — top-down block order, row-major
table cells, arbitrary text survives HTML escaping, and adapter
robustness: garbage OCR dicts never raise and every output token is an
input token), 38 plugin-glue (against fake NVDA modules, including
clipboard-refusal and write-failure announcements, callback exception
containment, and the brfTable validation at plugin load), 30 brf (including
decode properties over arbitrary cell sequences), 19 renderer. Coverage (branch mode): **99.8% total,
0 missed statements** — the only residue is two partial branches that are
the same compiler artifact (the fall-through of the last `case` arm of a `match`
over an exhaustive union; unreachable by construction, reported rather than
fake-covered with a dead arm). CI gates the same command at
`--cov-fail-under=90` on both Ubuntu and Windows and builds the add-on
artifact; `ruff` and `mypy` (strict on pure modules) pass.

What is *not* claimed: real-hardware braille output untested (no display in
the loop); the live NVDA smoke run (502 words → 52 blocks incl. 10 tables,
5 KB HTML, honest QA warnings — `spike/smoke_report.txt`) predates the audit
fixes, so gestures should be re-tried after the rebuilt add-on is loaded at
next NVDA restart; GitHub Actions is disabled on the repo by owner decision
(no paid CI), so the gates were verified by local execution at the pushed
HEAD; heuristics remain heuristics —
the QA summary warns when a capture looks unreliable. The 0.1.0 default
gestures shadowed four core NVDA 2026.2 commands (row headers, magnifier,
report object, battery status); 0.1.1 moves them to the NVDA+Shift+Control
layer (ADR-0006). An earlier draft of this paragraph understated the
conflict as Excel-only.
