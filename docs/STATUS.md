# STATUS — honest state of the project

Date: 2026-09-09 ~00:30 IST (overnight build, started 2026-09-08 ~22:00
IST). Verdict up front: **the add-on works end-to-end** — built, verified
in a live NVDA 2026.2 session, tested, documented. It is a v0.1 with
documented heuristic limits, not a finished product.

## What is done and verified

- **Go/no-go spike: PASS** (`spike/report.txt`, `spike/zzSpike__init__.py`,
  `spike/probe_louis*.py`). All four pillars verified in live NVDA:
  browseableMessage(isHtml=True) + nh3 preserving structure, UwpOcr word
  boxes, louisHelper. Two pitfalls documented (ADR-0001): NVDA fails
  silently on add-ons without a manifest.ini, and manifest values with
  unquoted commas break configobj parsing — both cost the previous (dead)
  attempt its spike; the manifest mistake was the reason the first spike
  never ran.
- **Structure engine** (`structurer.py`): noise filter → line clustering →
  body-height-relative heading/paragraph/list/table heuristics →
  Document + linearized reading order + QA summary. 105 tests pass
  (unit + golden fixtures + hypothesis property tests); branch coverage
  **98.2% total** (structurer 97.7, renderer 98.4, brf 100.0, plugin glue
  100.0 via mocks). Measured locally with `uv run pytest --cov
  --cov-branch`; the same gate runs in CI (`--cov-fail-under=90`).
- **Presentation**: browse-mode HTML with h1–h4, semantic lists, tables
  with `th scope="col"`. All text escaped by the renderer; nh3 verified
  as a pass-through for the markup we emit.
- **BRF export**: clipboard and file, with runtime cell-encoding
  detection (ADR-0003 — NVDA 2026.2's liblouis 3.37 returns BRF ASCII,
  not dot bytes; both conventions handled) and a table fallback chain.
  The encoding probe and fallback paths are unit-tested against a fake
  louisHelper; **real-hardware braille output has not been tested** (no
  braille display in the loop tonight) — BRF bytes were verified against
  known liblouis behavior for UEB g1, and a screen-reader user should
  eyeball one exported file before trusting it.
- **Packaging**: `uv run scons` produces `structuredOCR-0.1.0.nvda-addon`
  (bytecode excluded). Built, extracted into NVDA, loaded cleanly.
- **Live smoke test: PASS** (`spike/smoke_report.txt`): a temporary probe
  add-on invoked the real plugin in NVDA 2026.2; a full-screen OCR
  produced 502 words reconstructed into 52 blocks (10 tables, 1 heading,
  1 list block), 5 KB of HTML, and honest QA warnings. The probe has been
  removed; **the built add-on itself is left installed** in
  `%APPDATA%\nvda\addons\structuredOCR` for the owner to try the gestures
  interactively.
- **Toolchain**: uv-managed (no system Python touched); ruff and mypy
  pass (mypy strict on the pure modules; explicit named relaxations for
  the NVDA-boundary plugin module). CI workflows added: unit tests +
  coverage gate on every push/PR, artifact build + release on tags.

## Known limits (also in readme and ARCHITECTURE)

- Heuristics only: heading detection is height/caps-based; tables come
  from column-start alignment; wrapped table cells split across rows;
  multi-column page layouts read band-by-band. Dense app UIs produce
  noisier results than documents; the QA summary warns when uncertain.
- NVDA+Shift+R collides with an Excel-only NVDA gesture (read-only
  toggle); remap via Input Gestures if you use it (readme).
- The default `brfTable` string is not validated against the installed
  table set at config time; an invalid value falls back through the chain
  at export time (logged).

## Honest gaps / owner TODOs

1. **Gesture UX not verified by an actual blind user.** The pipeline is
   smoke-tested programmatically; nobody has pressed NVDA+Shift+R as a
   user and judged the reading experience. Before any public announcement
   (store, r/Blind), 2–3 testers should do exactly that.
2. **`addon_url` is a placeholder** (`https://github.com/pranam-b/ocr-copilot`)
   — confirm the real repository URL in `buildVars.py` before store
   submission.
3. **Store submission not started** — add-on-datastore issue form,
   first-publisher approval can take up to 2 weeks. Run it when the URL
   is fixed and testers have signed off.
4. **BRF on real braille hardware** unverified (see above).
5. `manifest.ini` gets literal `updateChannel = None` from the template
   substitution — harmless for local builds and NVDA loading, but check
   the store validator accepts it, or set a real channel, before
   submission.
6. Property-test corpus is synthetic + one real capture's geometry; a
   larger corpus of real scans would harden the heuristics (v1.1 work).

## How to verify my claims

```
uv run pytest --cov --cov-branch --cov-report=term-missing   # 105 pass, 98.2%
uv run ruff check . && uv run mypy                            # clean
uv run scons                                                  # builds artifact
```
NVDA smoke evidence: `spike/smoke_report.txt`; spike evidence:
`spike/report.txt`. The add-on is installed — press NVDA+Shift+R and read.
