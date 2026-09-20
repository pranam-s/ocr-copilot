# STATUS

Latest entry: **2026-09-18 ~17:45 IST** (public-release readiness, see
below). Earlier: 2026-09-16 ~23:45 IST (migration), 2026-09-14
~05:50 IST (config hardening). Verdict up front: **the add-on is
release-ready by every gate that can be executed without a live NVDA
session**: built, tested, documented, audited, and packaging-verified.
The gesture and reading experience still need a real-NVDA acceptance
pass by the maintainer, recorded below.

## Public-release readiness (2026-09-18)

1. **Author metadata corrected (maintainer decision, 2026-09-18).** The
   author string "Pranam Bhat" matched neither the git history nor the
   actual author; "Pranam Srivastava" now appears in `buildVars.py`
   (`addon_author`), `pyproject.toml` (maintainers) and `docs/PRD.md`.
   The add-on was rebuilt and the generated `manifest.ini` verified to
   carry the corrected name.
2. **Dev dependencies refreshed** (`uv lock --upgrade`): ruff 0.16.8,
   coverage 7.16.1 (plus transitive ast-serialize 0.11.2). The add-on
   has zero runtime dependencies (it runs on NVDA's embedded CPython
   3.13), so nothing here affects NVDA compatibility; the supported
   floor stays NVDA 2026.1 (developed and spike-validated there, tested
   on 2026.2). Full suite, ruff and mypy re-run green on the new
   resolution.
3. **Zero inline suppressions.** The one `# noqa` in the tree (BLE001 on
   the BRF table-fallback catch) became a named, justified per-module
   ignore in `pyproject.toml`, matching the `__init__.py` NVDA-boundary
   pattern. No suppression was added or hidden; the code is unchanged.
4. **A latent property-test bug fixed.** The probe-defaults strategy in
   `test_brf.py` could generate the exact one-cell "h" probe its
   property excludes; a fresh hypothesis run drew it (the example
   database had been cleared in the migration) and failed the test. The
   strategy now states the exclusion. Production code was never wrong;
   three consecutive full-suite runs are green after the fix.
5. **Packaging verified against the repo.** `uv run scons` builds
   `structuredOCR-0.1.1.nvda-addon`: all four modules SHA-256-identical
   to the working tree, manifest carries the corrected author and
   `pranam-s/ocr-copilot` URLs, and the archive contains only the plugin
   sources, manifest, readme docs and stylesheet; no private files.
   Build outputs deleted after verification (rebuildable).
6. **Installation discrepancy found and recorded.** The add-on is
   *not currently present* in `%APPDATA%\nvda\addons` on the dev machine
   (verified 2026-09-18; only unrelated add-ons are installed). The
   2026-09-14 "extracted over the installed copy" state no longer holds.
   Re-installing into the running screen reader is the maintainer's
   call: build with `uv run scons`, open the
   artifact, restart NVDA, then do the acceptance pass below.
7. **Store-readiness checklist** run against the live NV Access docs
   (see the next section).

## Add-on store readiness checklist (2026-09-18)

Checked against the live submission guide
(`nvaccess/addon-datastore`, `docs/submitters/submissionGuide.md`) and
the metadata schema (`docs/design/jsonMetadata.md`), both fetched
2026-09-18:

| Requirement (store) | This repo | Verdict |
|---|---|---|
| Name: unique, letters/numbers/underscores/hyphens | `structuredOCR`, letters only | Pass (uniqueness re-check due at submission; no clash in the 2026-09-08 catalog scan) |
| Version `major.minor[.patch]` | `0.1.1` | Pass |
| `minimumNVDAVersion`/`lastTestedNVDAVersion` valid API versions | `2026.1.0` / `2026.2.0`, both listed in `nvdaAPIVersions.json` | Pass, with a catch (next row) |
| Channel: tested-against-experimental API versions must be `beta`/`dev` | Both 2026.x entries are marked `"experimental": true` in the official JSON; manifest has `updateChannel = None` | **Open decision**: at submission, either set channel beta/dev or wait until NV Access finalizes the 2026.x API entries |
| All URLs https and correct | `url`/`sourceURL` = `https://github.com/pranam-s/ocr-copilot` in manifest and pyproject | Pass |
| Source URL lets reviewers inspect the code | Repo is currently **private** | **Blocked until the repo goes public** (maintainer action) |
| License field + licenseURL | `GPL version 3 or later` + gnu.org URL; `COPYING.txt` is GPLv3; pyproject/readme consistent | Pass. NVDA is GPLv2 or later, so a GPLv3-or-later add-on is a compatible combination; no license change made or recommended |
| Manifest completeness (summary, description, author, changelog, docFileName) | All present; translated-manifest template in place | Pass |
| VirusTotal scan | Submission-time process | N/A locally |

## Migration (2026-09-16)

The repository moved to GitHub at
[`pranam-s/ocr-copilot`](https://github.com/pranam-s/ocr-copilot).

1. The addon/packaging URLs in `buildVars.py` and `pyproject.toml` were
   corrected from the old `pranam-b` placeholder to `pranam-s/ocr-copilot`.
   The metadata author string ("Pranam Bhat") was initially left untouched;
   the correction landed 2026-09-18 and "Pranam Srivastava" now appears
   everywhere (`buildVars.py`, `pyproject.toml`, `docs/PRD.md`).
2. **GitHub Actions is disabled on the repository** (zero paid CI). The
   workflow files stay in the repo dormant; every quality
   gate was re-verified by local execution at the pushed HEAD (see the
   fresh stamp in EVALUATION.md). A self-hosted runner is the zero-cost
   remote option if that ever changes.
3. Build junk was deleted before the push: caches (`.coverage`,
   `.hypothesis/`, `.mutmut-cache`, `.mypy_cache/`, `.pytest_cache/`,
   `.ruff_cache/`), SCons build outputs (`.sconsign.dblite`, generated
   `addon/manifest.ini`, `spike/manifest.ini`, `addon/doc/`), the
   bytecode caches, and the `structuredOCR-0.1.1.nvda-addon` artifact
   (rebuildable with `uv run scons`; the deployed copy in the
   maintainer's NVDA is untouched). `.venv/` stays local (ignored;
   recreated by `uv sync`).

## Hardening (2026-09-14)

The **`brfTable` setting is validated at config load and per-table
export skips are logged.**

1. At plugin load the configured `brfTable` is checked against the
   installed liblouis table set (`brailleTables.listTables()`). An
   unknown value logs a warning and the setting is reset to the default
   (`en-ueb-g1.ctb`), mirroring how NVDA itself treats a bad config
   value (log + safe default), so an invalid table can no longer fall
   through the export chain silently. If the installed set cannot be
   enumerated, validation degrades to a logged warning and leaves the
   value alone; the export-time fallback chain still protects the user.
2. `brf.translate_to_brf`/`document_to_brf` gained an injectable
   `on_table_skip(table, exception)` callback (a callback precisely so
   the pure module never imports NVDA logging), and the plugin wires it
   to `log.warning`, so every table skipped while walking the chain is
   logged with which table and why.

**Now 146 tests, 99.8% branch coverage, 0 missed lines** (the two
match-statement partial branches remain the only residue). The
`.nvda-addon` artifact was rebuilt with these changes (2026-09-14) and
extracted over the installed copy in
`%APPDATA%\nvda\addons\structuredOCR`, all four modules verified
byte-identical to the repo afterwards; takes effect at the next NVDA
restart. Gesture/config smoke testing in a live NVDA session has not
been repeated since these changes.

## Finalization (2026-09-12)

A publication review (hostile code re-read, live-PyPI dependency
check, docs claim verification, build/deploy match) found and fixed two
real defects:

1. **Renderer: an outdented first list item corrupted the HTML tree.**
   List nesting was baselined on the *shallowest* item, so when the first
   item was indented deeper than a later one, the recursion emitted a
   sublist with no parent `<li>`: stray `</li>`s and later items
   rendered *outside* the list (reproduced before the fix). Nesting now
   baselines on the first item; regression test added.
2. **Plugin: exceptions could escape the OCR result callback.**
   `_on_ocr_result` runs inside NVDA's main loop (contentRecog delivers
   via `wx.CallAfter`); a structuring/rendering/auto-copy failure would
   have propagated into NVDA and could abort it. The presentation body is
   now wrapped, logged and announced; failure-path test added.

Also verified then: all eight dev dependencies match live PyPI
latest (`uv lock --upgrade` moves nothing across all 28 locked packages);
`uv run scons` rebuilds `structuredOCR-0.1.1.nvda-addon` with all four
modules byte-identical to the repo; the artifact was extracted over the
installed copy in `%APPDATA%\nvda\addons\structuredOCR` (takes effect at
the next NVDA restart); plugin-import smoke passes (all five scripts and
gestures resolve, config spec registers). **Then 135 tests, 99.8% branch
coverage, 0 missed lines** (the two match-statement partial branches
remain the only residue). Docs were reconciled to these numbers.

## Production-readiness audit (2026-09-09)

A full audit (deps, code review, NVDA API re-check, tests, CI, docs)
found and fixed four real defects before any release:

1. **BRF dot-byte fallback would have corrupted letters** (worst bug).
   The fallback mapping `chr(0x20 + cell)` is not the BRF character
   set: dots 1-2-5 (the letter h) would have rendered as `3`. The
   decode now uses the verbatim dots→character table from liblouis's
   `en-us-brf.dis` (bundled with NVDA), and a unit test re-parses the
   installed `.dis` file and asserts identity row for row. ADR-0003
   amended. Note: no real build has ever been observed
   returning dot bytes; the fallback is now correct, but both
   conventions remain unverified on braille hardware (maintainer TODO).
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
**Correction (2026-09-11, AR-001):** the 2026-09-09 audit originally
recorded
"`uv lock --upgrade` re-resolved identical pins (deps were already at
latest)". That was false: the `==` pins made the command a no-op and
all eight pins were in fact stale; see EVALUATION.md for the corrected
record. The real upgrade (2026-09-11) moved all eight, including the
pytest 9 and mypy 2 majors, with the suite green before and after.
The rebuilt `structuredOCR-0.1.1.nvda-addon` has been extracted over
the installed copy in `%APPDATA%\nvda\addons\structuredOCR`; it takes
effect at the next NVDA restart.

## Adversarial-review fixes (2026-09-11)

An independent adversarial review (`docs/ADVERSARIAL-REVIEW.md`; 14
findings, no P0) produced the following fixes, in priority order:

1. **AR-003 (P1): the 0.1.0 default gestures shadowed four live NVDA
   2026.2 core commands** (NVDA+Shift+R "Set row headers" in Word and
   Excel, +W "Toggle the magnifier", +O laptop "Report current object",
   +B "Report battery status"); a GlobalPlugin script outranks global
   commands, so installing the add-on silently removed them. Every
   default moved to the verified-free NVDA+Shift+Control layer, same
   letters (ADR-0006); a regression test pins defaults against the
   documented core-chord inventory extracted from the installed NVDA.
   The old readme note disclosed only R and misdescribed it as an
   Excel-only "read-only cells" toggle; the readme now documents all
   four. Version 0.1.1.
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
3. **The remaining P3 findings**: `addonHandler.initTranslation()` added
   per the current
   developer guide (AR-005); the browseableMessage version-history claim
   corrected (AR-006: HTML browseableMessage is 2016.2, copy/close
   buttons 2024.2, nh3-by-default 2025.1; the 2026.1 floor is what the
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
  coverage, 0 missed lines**; the only residue is two
  match-statement exhaustiveness artifacts (the fall-through of the
  last `case` arm of an exhaustive union; unreachable by construction,
  listed in EVALUATION.md). Measured with `uv run pytest --cov
  --cov-branch`; CI gates the same suite at `--cov-fail-under=90`.
- **Presentation**: browse-mode HTML (fragment payload, ADR-0005) with
  h1-h4, nested semantic lists, tables with `th scope="col"`. All text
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
  `%APPDATA%\nvda\addons\structuredOCR`, all four modules verified
  byte-identical to the repo afterwards. (2026-09-18 correction: that
  installed copy is no longer present in `%APPDATA%\nvda\addons`; the
  readiness pass above records the re-verification of a fresh build
  instead.) Repeated builds produce module-identical artifacts (the zip
  container itself carries build timestamps, so only module-level
  reproducibility is claimed).
- **Live smoke test: PASS** (`spike/smoke_report.txt`): a temporary
  probe add-on invoked the real plugin in NVDA 2026.2; a full-screen
  OCR produced 502 words reconstructed into 52 blocks (10 tables, 1
  heading, 1 list block), 5 KB of HTML, and QA warnings. The
  probe has been removed. Note: that smoke run predates the audit
  fixes; the gestures should be re-tried after an NVDA restart.
- **Toolchain**: uv-managed (no system Python touched); ruff and mypy
  pass (mypy strict on the pure modules; explicit named relaxations
  for the NVDA-boundary plugin module). CI: `.github/workflows/ci.yml`
  (lint, types, tests+coverage on Ubuntu and Windows, Windows artifact
  build); `.github/workflows/build_addon.yml` builds and publishes
  releases on tags. Both YAML files validated by parse; action refs
  verified current. **Disabled remotely by maintainer decision** (2026-09-16,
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

## Open gaps and pending items

1. **Real-NVDA acceptance pass (still pending).** The
   pipeline is smoke-tested programmatically; nobody has pressed
   NVDA+Shift+Control+R as a user and judged the reading experience.
   The recorded install is also gone from `%APPDATA%\nvda\addons` (see
   the readiness pass above), so the sequence is: `uv run scons`, open
   the artifact, confirm the install, restart NVDA, press the gestures.
   Then 2-3 blind testers do the same before any public announcement.
2. **Store submission not started**: add-on-datastore issue form,
   first-publisher approval can take up to 2 weeks. The repository URL
   (`https://github.com/pranam-s/ocr-copilot`, corrected from the
   `pranam-b` placeholder during the 2026-09-16 migration) is consistent
   across `pyproject.toml`, `buildVars.py` and the generated manifest.
   Two prerequisites recorded in the checklist above: the repo must go
   public (reviewers inspect the source), and the channel must become
   `beta`/`dev` (or NV Access must finalize the 2026.x API entries)
   because the tested API versions are marked experimental. Run the
   store process when testers have signed off.
3. **BRF on real braille hardware** unverified for both cell
   conventions (see above).
4. Property-test corpus is synthetic + one real capture's geometry; a
   larger corpus of real scans would harden the heuristics (v1.1 work).
5. Remote CI does not exist (GitHub Actions has been disabled on the
   repo since 2026-09-16); the gates run locally instead.
   The zero-cost remote option is a self-hosted runner.

## How to verify my claims

```
uv run pytest --cov --cov-branch --cov-report=term-missing   # 146 pass, 99.8%
uv run ruff check . && uv run mypy                            # clean
uv run scons                                                  # builds artifact
uv run --group mutation mutmut run                            # BRF mutation score
```
NVDA smoke evidence: `spike/smoke_report.txt`; spike evidence:
`spike/report.txt`. Install a fresh build (see the readiness section
above), restart NVDA, press NVDA+Shift+Control+R and read.

## Release engineering pass (2026-09-20)

- **Baseline re-verified at as-found HEAD** (`5f3346c`): 146 tests
  passed, 99.8% branch coverage / 0 missed lines, ruff + formatter +
  mypy clean, `uv run scons` builds `structuredOCR-0.1.1.nvda-addon`
  with a complete manifest and docs. Matches the recorded numbers.
- **Artifact integrity checked**: the `.nvda-addon` zip contains the
  manifest (0.1.1, API 2026.1.0/2026.2.0, corrected author), all four
  plugin modules, and `doc/en`.
- **Dependency audit**: pip-audit over the full locked environment
  (build+test+lint+mutation groups): no known vulnerabilities.
- **Release stamped**: `changelog.md` 0.1.1 loses its "(unreleased)"
  marker (2026-09-20), notes in `releases/NOTES-0.1.1.md`, README
  Install section points at the tag/notes convention. The store
  checklist above stays authoritative; its two open items (repo
  visibility, update channel) remain the owner's.
