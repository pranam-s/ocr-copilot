# STATUS — honest state of the project

Latest entry: **2026-09-11 ~03:50 IST** (adversarial-review fix pass,
see "Adversarial-review pass" below). Earlier ledger: 2026-09-09 ~01:45
IST (overnight build started 2026-09-08 ~22:00 IST;
production-readiness pass 01:00–01:45). Verdict up front: **the add-on
works end-to-end** — built, verified in a live NVDA 2026.2 session,
tested, documented, and audited. It is a v0.1 with documented heuristic
limits, not a finished product.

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
  Document + linearized reading order + QA summary. **133 tests pass**
  (unit + golden fixtures + hypothesis property tests); **99.7% branch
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
  encoding probe, both decodes (one measured live, one table-verified
  against `en-us-brf.dis`) and the fallback paths are unit-tested
  against a fake louisHelper; **real-hardware braille output has not
  been tested** (no braille display in the loop).
- **Packaging**: `uv run scons` produces `structuredOCR-0.1.1.nvda-addon`
  (bytecode excluded). Built 2026-09-11 and extracted over the installed
  copy in `%APPDATA%\nvda\addons\structuredOCR` — all four modules
  verified byte-identical to the repo afterwards; takes effect at the
  next NVDA restart.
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
  verified current. **Not yet executed on a remote** (no pushes yet).

## Known limits (also in readme and ARCHITECTURE)

- Heuristics only: heading detection is height/caps-based; tables come
  from column-start alignment; wrapped table cells split across rows;
  multi-column page layouts read band-by-band. Dense app UIs produce
  noisier results than documents; the QA summary warns when uncertain.
- The 0.1.0 default gestures shadowed four core NVDA 2026.2 commands
  (row headers, magnifier, report object, battery status); 0.1.1 moves
  every default to the verified-free NVDA+Shift+Control layer (ADR-0006,
  readme gesture table).
- The default `brfTable` string is not validated against the installed
  table set at config time; an invalid value silently falls through the
  chain at export time — per-table skips are not logged (the pure module
  has no logging plumbing); only exhaustion of the whole chain is
  announced/logged by the plugin.
- The structurer's QA warning strings are English-only (the pure
  module deliberately has no gettext plumbing); the plugin's own
  messages go through `_`.

## Honest gaps / owner TODOs

1. **Gesture UX not verified by an actual blind user.** The pipeline is
   smoke-tested programmatically; nobody has pressed NVDA+Shift+Control+R as a user and judged the reading experience. Restart NVDA to pick up the
   audited build, then have 2–3 testers do exactly that before any
   public announcement.
2. **`addon_url` is a placeholder** (`https://github.com/pranam-b/ocr-copilot`)
   — confirm the real repository URL in `buildVars.py` before store
   submission.
3. **Store submission not started** — add-on-datastore issue form,
   first-publisher approval can take up to 2 weeks. Run it when the URL
   is fixed and testers have signed off; also check the store validator
   accepts `updateChannel = None` in the generated `manifest.ini` (or
   set a real channel).
4. **BRF on real braille hardware** unverified for both cell
   conventions (see above).
5. Property-test corpus is synthetic + one real capture's geometry; a
   larger corpus of real scans would harden the heuristics (v1.1 work).
6. CI has never run on a remote (nothing pushed yet); first push will
   exercise it.

## How to verify my claims

```
uv run pytest --cov --cov-branch --cov-report=term-missing   # 126 pass, 99.7%
uv run ruff check . && uv run mypy                            # clean
uv run scons                                                  # builds artifact
uv run --group mutation mutmut run                            # BRF mutation score
```
NVDA smoke evidence: `spike/smoke_report.txt`; spike evidence:
`spike/report.txt`. The add-on is installed — restart NVDA, press
NVDA+Shift+Control+R and read.
