# STATUS — honest state of the project

Latest entry: **2026-09-16 ~23:45 IST** (GitHub migration, see "Migration
pass" below). Earlier: 2026-09-14 ~05:50 IST (config-hardening pass).
Verdict up front: **the add-on works end-to-end** — built, verified in a
live NVDA 2026.2 session, tested, documented, and audited. It is a v0.1
with documented heuristic limits, not a finished product.

## Migration pass (2026-09-16)

The repository moved to GitHub as the private repo
[`pranam-s/ocr-copilot`](https://github.com/pranam-s/ocr-copilot) (owner
authorized the push; nothing public).

1. The addon/packaging URLs in `buildVars.py` and `pyproject.toml` were
   corrected from the old `pranam-b` placeholder to `pranam-s/ocr-copilot`.
   The metadata author string ("Pranam Bhat") was initially left untouched
   pending the owner's choice of display name; the owner decided on
   2026-09-18 and "Pranam Srivastava" now appears everywhere
   (`buildVars.py`, `pyproject.toml`, `docs/PRD.md`).
2. **GitHub Actions is disabled on the repository by owner decision**
   (zero paid CI: the account is billing-blocked and the owner declined
   spend). The workflow files stay in the repo dormant; every quality
   gate was re-verified by local execution at the pushed HEAD (see the
   fresh stamp in EVALUATION.md). A self-hosted runner is the zero-cost
   remote option if that ever changes.
3. Build junk was deleted before the push: caches (`.coverage`,
   `.hypothesis/`, `.mutmut-cache`, `.mypy_cache/`, `.pytest_cache/`,
   `.ruff_cache/`), SCons build outputs (`.sconsign.dblite`, generated
   `addon/manifest.ini`, `spike/manifest.ini`, `addon/doc/`), the
   bytecode caches, and the `structuredOCR-0.1.1.nvda-addon` artifact
   (rebuildable with `uv run scons`; the deployed copy in the owner's
   NVDA is untouched). `.venv/` stays local (ignored; recreated by
   `uv sync`).

## Hardening pass (2026-09-14)

Inventory P1 #22 closed: **`brfTable` is validated at config load and
per-table export skips are logged.**

1. At plugin load the configured `brfTable` is checked against the
   installed liblouis table set (`brailleTables.listTables()`). An
   unknown value logs a warning and the setting is reset to the default
   (`en-ueb-g1.ctb`), mirroring how NVDA itself treats a bad config
   value (log + safe default) — an invalid table can no longer fall
   through the export chain silently. If the installed set cannot be
   enumerated, validation degrades to a logged warning and leaves the
   value alone; the export-time fallback chain still protects the user.
2. `brf.translate_to_brf`/`document_to_brf` gained an injectable
   `on_table_skip(table, exception)` callback — a callback precisely so
   the pure module never imports NVDA logging — and the plugin wires it
   to `log.warning`, so every table skipped while walking the chain is
   logged with which table and why.

**Now 146 tests, 99.8% branch coverage, 0 missed lines** (the two
match-statement partial branches remain the only residue). The
`.nvda-addon` artifact was rebuilt with these changes (2026-09-14) and
extracted over the installed copy in
`%APPDATA%\nvda\addons\structuredOCR` — all four modules verified
byte-identical to the repo afterwards; takes effect at the next NVDA
restart. Gesture/config smoke testing in a live NVDA session has not
been repeated for this pass.

## Finalization pass (2026-09-12)

A publication-readiness pass (hostile code re-read, live-PyPI dependency
check, docs claim verification, build/deploy match) found and fixed two
real defects:

1. **Renderer: an outdented first list item corrupted the HTML tree.**
   List nesting was baselined on the *shallowest* item, so when the first
   item was indented deeper than a later one, the recursion emitted a
   sublist with no parent `<li>` — stray `</li>`s and later items
   rendered *outside* the list (reproduced before the fix). Nesting now
   baselines on the first item; regression test added.
2. **Plugin: exceptions could escape the OCR result callback.**
   `_on_ocr_result` runs inside NVDA's main loop (contentRecog delivers
   via `wx.CallAfter`); a structuring/rendering/auto-copy failure would
   have propagated into NVDA and could abort it. The presentation body is
   now wrapped, logged and announced; failure-path test added.

Also verified this pass: all eight dev dependencies match live PyPI
latest (`uv lock --upgrade` moves nothing across all 28 locked packages);
`uv run scons` rebuilds `structuredOCR-0.1.1.nvda-addon` with all four
modules byte-identical to the repo; the artifact was extracted over the
installed copy in `%APPDATA%\nvda\addons\structuredOCR` (takes effect at
the next NVDA restart); plugin-import smoke passes (all five scripts and
gestures resolve, config spec registers). **Then 135 tests, 99.8% branch
coverage, 0 missed lines** (the two match-statement partial branches
remain the only residue). Docs were reconciled to these numbers.

## Production-readiness pass (2026-09-09)

A full audit (deps, code review, NVDA API re-check, tests, CI, docs)
found and fixed four real defects before any release:

1. **BRF dot-byte fallback would have corrupted letters** (worst bug).
   The fallback mapping `chr(0x20 + cell)` is not the BRF character
   set: dots 1-2-5 (the letter h) would have rendered as `3`. The
   decode now uses the verbatim dots→character table from liblouis's
   `en-us-brf.dis` (bundled with NVDA), and a unit test re-parses the
   installed `.dis` file and asserts identity row for row. ADR-0003
   amended. Note honestly: no real build has ever been observed
   returning dot bytes — the fallback is now *correct*, but both
   conventions remain unverified on braille hardware (owner TODO).
2. **The `<title>` leaked into every browse-mode result.** Measured
   nh3 defaults: wrapper tags (html/head/meta/title/body, doctype) are
   stripped *but their inner text is kept*, so the full-document
   payload began with a stray "OCR result" line. The renderer now
   emits a fragment only (ADR-0005); the dialog title uses
   `browseableMessage(title=…)`.
3. **Nested lists were flattened.** The structurer distinguishes up to
   3 indent levels but the renderer emitted one flat list, dropping
   that structure for browse mode (which announces nesting from real
   nested markup). Levels now render as nested `<ul>/<ol>`, clamped to
   valid HTML.
4. **A refused clipboard copy announced success.** `api.copyToClip`
   returning False was swallowed; it now announces the failure.

Also: two provably unreachable guards were
removed rather than fake-covered; CI was consolidated into
`.github/workflows/ci.yml` with Ubuntu lint/types/tests+coverage, the
same coverage gate on `windows-latest`, and a Windows `scons` build
job uploading the artifact; `build_addon.yml` is now release-only.
**Correction (2026-09-11, AR-001):** this pass originally recorded
"`uv lock --upgrade` re-resolved identical pins (deps were already at
latest)". That was false — the `==` pins made the command a no-op and
all eight pins were in fact stale; see EVALUATION.md for the corrected
record. The real upgrade (2026-09-11) moved all eight, including the
pytest 9 and mypy 2 majors, with the suite green before and after.
The rebuilt `structuredOCR-0.1.1.nvda-addon` has been extracted over
the installed copy in `%APPDATA%\nvda\addons\structuredOCR` — it takes
effect at the next NVDA restart.

## Adversarial-review pass (2026-09-11)

An independent adversarial review (`docs/ADVERSARIAL-REVIEW.md`, 14
findings, no P0) was fixed in priority order:

1. **AR-003 (P1): the 0.1.0 default gestures shadowed four live NVDA
   2026.2 core commands** (NVDA+Shift+R "Set row headers" in Word and
   Excel, +W "Toggle the magnifier", +O laptop "Report current object",
   +B "Report battery status") — a GlobalPlugin script outranks global
   commands, so installing the add-on silently removed them. Every
   default moved to the verified-free NVDA+Shift+Control layer, same
   letters (ADR-0006); a regression test pins defaults against the
   documented core-chord inventory extracted from the installed NVDA.
   The old readme note disclosed only R and misdescribed it as an
   Excel-only "read-only cells" toggle; the readme now tells the real
   story. Version 0.1.1.
2. **AR-001/AR-002 (P1/P2): the falsified dependency-audit record was
   corrected** (see EVALUATION.md) and the real upgrade applied with
   `>=` ranges: scons 4.11.1, Markdown 3.10.3, pytest 9.1.1,
   pytest-cov 7.1.0, hypothesis 6.168.0, coverage 7.16.0, ruff 0.16.7,
   mypy 2.3.1. Ruff's broadened default rule set surfaced 22 findings;
   all were fixed in code or explicitly justified as NVDA-boundary
   relaxations. Mutation testing now runs on the BRF module (mutmut,
   first score 98.4% equivalent-to-killed incl. hand-verified
   suspicious mutants; EVALUATION.md); structurer/renderer await
   mutmut 3.x on WSL/Linux CI because mutmut 2.x cannot parse `match`
   on Windows (verified).
3. **P3 wave**: `addonHandler.initTranslation()` added per the current
   developer guide (AR-005); the browseableMessage version-history claim
   corrected (AR-006: HTML browseableMessage is 2016.2, copy/close
   buttons 2024.2, nh3-by-default 2025.1 — the 2026.1 floor is what the
   add-on was developed and spike-validated against); the dead
   `unitTests.yml` CI pointer and the "fallback is logged" misstatement
   fixed (AR-007/AR-008); dead fixture and dead probe constant removed,
   a stale pragma-no-cover dropped (AR-009/AR-010, the latter plus two
   more from the mutation run); duplicate LICENSE removed (AR-012);
   setup-uv bumped to v10.1.0 (AR-014). AR-013 property tests added:
   adapter robustness (garbage OCR dicts never raise; output tokens ⊆
   input tokens; whole pipeline exception-free) and BRF decode
   invariants over arbitrary cell sequences.
4. **AR-011 (packaging)**: the rebuilt `structuredOCR-0.1.1.nvda-addon`
   was extracted over the installed add-on and verified byte-identical
   module-for-module; the deployed help now matches the repo docs.

## What is done and verified

- **Go/no-go spike: PASS** (`spike/report.txt`, `spike/zzSpike__init__.py`,
  `spike/probe_louis*.py`). All four pillars verified in live NVDA:
  browseableMessage(isHtml=True) + nh3, UwpOcr word boxes, louisHelper.
  Two pitfalls documented (ADR-0001): NVDA fails silently on add-ons
  without a manifest.ini, and manifest values with unquoted commas
  break configobj parsing.
- **Structure engine** (`structurer.py`): noise filter → line clustering →
  body-height-relative heading/paragraph/list/table heuristics →
  Document + linearized reading order + QA summary. **146 tests pass**
  (unit + golden fixtures + hypothesis property tests); **99.8% branch
  coverage, 0 missed lines** — the only residue is two
  match-statement exhaustiveness artifacts (the fall-through of the
  last `case` arm of an exhaustive union; unreachable by construction,
  listed in EVALUATION.md). Measured with `uv run pytest --cov
  --cov-branch`; CI gates the same suite at `--cov-fail-under=90`.
- **Presentation**: browse-mode HTML (fragment payload, ADR-0005) with
  h1–h4, nested semantic lists, tables with `th scope="col"`. All text
  escaped by the renderer; nh3 verified as pass-through for everything
  the fragment emits.
- **BRF export**: clipboard and file, with runtime cell-encoding
  detection (ADR-0003, amended) and a table fallback chain. The
  configured table is validated against the installed set at add-on
  load (unknown → warning + default), and each table skipped while
  walking the chain is logged with its error; only exhaustion of the
  whole chain is announced to the user. The encoding probe, both
  decodes (one measured live, one table-verified against
  `en-us-brf.dis`) and the fallback paths are unit-tested
  against a fake louisHelper; **real-hardware braille output has not
  been tested** (no braille display in the loop).
- **Packaging**: `uv run scons` produces `structuredOCR-0.1.1.nvda-addon`
  (bytecode excluded). Rebuilt 2026-09-12 with the finalization fixes and
  extracted over the installed copy in
  `%APPDATA%\nvda\addons\structuredOCR` — all four modules verified
  byte-identical to the repo afterwards; takes effect at the next NVDA
  restart. Repeated builds produce module-identical artifacts (the zip
  container itself carries build timestamps, so only module-level
  reproducibility is claimed).
- **Live smoke test: PASS** (`spike/smoke_report.txt`): a temporary
  probe add-on invoked the real plugin in NVDA 2026.2; a full-screen
  OCR produced 502 words reconstructed into 52 blocks (10 tables, 1
  heading, 1 list block), 5 KB of HTML, and honest QA warnings. The
  probe has been removed. Note: that smoke run predates the audit
  fixes; the gestures should be re-tried after an NVDA restart.
- **Toolchain**: uv-managed (no system Python touched); ruff and mypy
  pass (mypy strict on the pure modules; explicit named relaxations
  for the NVDA-boundary plugin module). CI: `.github/workflows/ci.yml`
  (lint, types, tests+coverage on Ubuntu and Windows, Windows artifact
  build); `.github/workflows/build_addon.yml` builds and publishes
  releases on tags. Both YAML files validated by parse; action refs
  verified current. **Disabled remotely by owner decision** (2026-09-16,
  no paid Actions); the steps were verified by local execution instead.

## Known limits (also in readme and ARCHITECTURE)

- Heuristics only: heading detection is height/caps-based; tables come
  from column-start alignment; wrapped table cells split across rows;
  multi-column page layouts read band-by-band. Dense app UIs produce
  noisier results than documents; the QA summary warns when uncertain.
- The 0.1.0 default gestures shadowed four core NVDA 2026.2 commands
  (row headers, magnifier, report object, battery status); 0.1.1 moves
  every default to the verified-free NVDA+Shift+Control layer (ADR-0006,
  readme gesture table).
- The structurer's QA warning strings are English-only (the pure
  module deliberately has no gettext plumbing); the plugin's own
  messages go through `_`.

## Honest gaps / owner TODOs

1. **Gesture UX not verified by an actual blind user.** The pipeline is
   smoke-tested programmatically; nobody has pressed NVDA+Shift+Control+R as a user and judged the reading experience. Restart NVDA to pick up the
   audited build, then have 2–3 testers do exactly that before any
   public announcement.
2. **Store submission not started** — add-on-datastore issue form,
   first-publisher approval can take up to 2 weeks. The repository URL
   (`https://github.com/pranam-s/ocr-copilot`, corrected from the
   `pranam-b` placeholder during the 2026-09-16 migration) is consistent
   across `pyproject.toml`, `buildVars.py` and the generated manifest; run the
   store process when testers have signed off; also check the store
   validator accepts `updateChannel = None` in the generated
   `manifest.ini` (or set a real channel). The repo is private; the store
   process will need it public (or the source otherwise visible).
3. **BRF on real braille hardware** unverified for both cell
   conventions (see above).
4. Property-test corpus is synthetic + one real capture's geometry; a
   larger corpus of real scans would harden the heuristics (v1.1 work).
5. Remote CI does not exist (GitHub Actions is disabled on the private
   repo by owner decision, 2026-09-16); the gates run locally instead.
   The zero-cost remote option is a self-hosted runner.

## How to verify my claims

```
uv run pytest --cov --cov-branch --cov-report=term-missing   # 146 pass, 99.8%
uv run ruff check . && uv run mypy                            # clean
uv run scons                                                  # builds artifact
uv run --group mutation mutmut run                            # BRF mutation score
```
NVDA smoke evidence: `spike/smoke_report.txt`; spike evidence:
`spike/report.txt`. The add-on is installed — restart NVDA, press
NVDA+Shift+Control+R and read.
