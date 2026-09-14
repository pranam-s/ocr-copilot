# Architecture — structuredOCR

## Shape

A standard NVDA add-on built on the official
[nvaccess/addonTemplate](https://github.com/nvaccess/addonTemplate)
tooling (scons + buildVars + manifest template):

```
addon/globalPlugins/structuredOCR/
    __init__.py    NVDA glue: gestures, region resolution, OCR orchestration,
                   presentation, BRF export, config spec
    structurer.py  PURE: word boxes -> Document (blocks), linearize(), summarize()
    renderer.py    PURE: Document -> HTML (browse mode)
    brf.py         PURE core + lazy louisHelper import: text -> BRF
tests/             pytest + hypothesis, runs headlessly on any OS
site_scons/        template build tooling (unmodified)
```

The split is the load-bearing decision: everything testable is pure Python
with no NVDA imports. The NVDA-glue module is thin and is exercised
through fake NVDA modules in tests. CI runs the full suite + coverage
gate on Ubuntu without a GUI.

## Data flow

```
gesture -> _resolve_rect(region) -> contentRecog.UwpOcr
    -> LinesWordsResult (lines of {text,x,y,width,height})
    -> words_from_ocr_lines() -> list[Word]
    -> structurer.build_document() -> Document(blocks)
    -> renderer.render_html_fragment() -> ui.browseableMessage(isHtml=True)
    -> structurer.summarize() -> spoken QA summary
    (optional) brf.document_to_brf() -> clipboard / file
```

## The structure pipeline (structurer.build_document)

1. **Noise filter** — drop empty text, zero-sized boxes, and words shorter
   than 0.3× the median word height (OCR debris such as stray
   underscores).
2. **Line clustering** — words sorted by vertical center; a word joins the
   current line when it overlaps the line by ≥50% of the smaller height
   and its height is within 2× of the line's median height (keeps a 28px
   title from absorbing an 11px caption that happens to overlap).
3. **Body height** — median word height across the page; all thresholds
   are expressed in multiples of it (see `Tuning`).
4. **Single pass carving the line stream**, in priority order:
   - *Tables*: two consecutive lines sharing ≥2 "column starts" (a word
     start is a column start only when the gap before it is ≥0.8 body
     heights — ordinary word spaces don't count; this is what keeps prose
     lines from becoming phantom tables). Runs extend while alignment
     holds, gaps stay table-sized, and no heading/list line appears.
     Cells are assigned to column centers clustered from all runs' starts.
     A first row taller than 1.1× body height becomes the header row.
   - *Lists*: consecutive lines whose first token is exactly a marker
     (`-`, `•`, `1.`, `a)`, `(iv)`); capital-letter enumerators ("A.") are
     ambiguous and only count as ordered when a sibling marker is
     unambiguous. A lone ambiguous line ("I. M. Pei …") stays a paragraph.
   - *Headings*: line height ≥1.25× body, or ALL-CAPS lines ≤10 words /
     60 chars. Levels are ranked globally by height (1 = biggest), capped
     at h4.
   - *Paragraphs*: lines with small vertical gaps (≤0.9× body) and similar
     left edges merge; hyphenation is repaired both across lines and
     within one captured line.
5. **Linearization** (`linearize`) — true reading order; table rows are
   `cell | cell`, which is what fixes NVDA #13478 for this output.
6. **QA** (`summarize`) — counts plus warnings (no headings found in a
   multi-paragraph page; empty table cells).

All thresholds live in the frozen `Tuning` dataclass with one-line
comments; tests pin the behavior (golden fixtures + hypothesis property
tests: top-down order, row-major tables, HTML escaping).

## Presentation

`ui.browseableMessage(html_fragment, title=…, isHtml=True, closeButton=True,
copyButton=True)` — verified live in NVDA 2026.2 (spike + smoke runs).
The payload is a *fragment*: nh3's default allowlist strips
html/head/body/title wrapper tags while keeping their inner text, so a
`<title>` would leak into the readable body (measured; ADR-0005).
NVDA's default nh3 sanitizer preserves everything the fragment emits
(h1–h6, table/tbody/th scope/tr/td, ul/ol/li, p) — verified in the
spike; the renderer additionally HTML-escapes all recognized text
itself, so the sanitizer is belt-and-braces, never a correctness
dependency.

## BRF export

`louisHelper.translate` cell conventions differ across liblouis builds
(NVDA 2026.x returns BRF ASCII codepoints; older builds return raw dot
bytes — see ADR-0003). We probe once per export with the word "h" and
pick the decode accordingly, then walk a table fallback chain
(`brfTable` setting → `en-ueb-g1.ctb` → `en-us-g1.ctb`). The `brfTable`
setting is validated at add-on load against the installed tables
(unknown → warning + default); each skipped table is logged with its
error as the chain walks. Translation failure is announced; it never
crashes NVDA.

## Known limits (honest)

- No font semantics: Windows OCR exposes boxes only, so bold/italic and
  exact font sizes are unavailable; heading detection is height- and
  case-based.
- Multi-line table cells land in one row's cells per visual line; wrapped
  cells are split across rows.
- Dense application UIs reconstruct noisier than documents (more tables
  and warnings). Designed for documents/pages.
- Multi-column page layouts read band-by-band, not column-by-column.
- Max 4 heading levels and 3 list indent levels are distinguished.

## Build / test / lint

- `uv sync` creates the dev environment (scons, Markdown, pytest,
  pytest-cov, hypothesis, ruff, mypy).
- `uv run scons` produces `structuredOCR-<version>.nvda-addon`.
- `uv run pytest --cov --cov-branch` gates at ≥90/90 in CI
  (.github/workflows/ci.yml, consolidated 2026-09-09).
- ruff (tabs, line length 110, template conventions) and mypy: strict on
  the pure modules; the plugin glue gets explicit named relaxations
  because NVDA ships no type stubs.
