# Evaluation — structuredOCR

Measured: 2026-09-09 ~01:45 IST (initial), 2026-09-11 ~03:50 IST
(adversarial-review fixes, dependency upgrade), 2026-09-12 ~02:00
IST (publication finalization: two hostile-review fixes, dependency
freshness re-check, build/deploy match), 2026-09-16 ~23:35 IST
(migration stamp: full gates re-run at the pushed HEAD), and
2026-09-18 ~17:30 IST (release-readiness stamp: gates re-run after the
dependency refresh and the test fix, packaging re-verified), on the
owner's Windows 11 machine (uv-managed CPython 3.13.15, pytest 9.1.1,
hypothesis 6.168.0). Every number below is from an actual run of this
repo; `docs/STATUS.md` is the session ledger, this file records how the
project is evaluated and what the runs say.

## Test suite

`uv run pytest` — headless on any OS, because the structure engine
(`structurer.py`, `renderer.py`, `brf.py`) is pure Python with zero NVDA
imports and the NVDA-glue module is exercised through fake NVDA modules
(`tests/conftest.py`).

**Result: 146 tests, all passing in ~8 s** (the hypothesis property
runs dominate; unit tests alone stay ~1 s). Re-run at the pushed HEAD
on 2026-09-16: 146 passed, same coverage numbers as the table below.
Re-run 2026-09-18 after the dev-dependency refresh and the
probe-property strategy fix: 146 passed three consecutive times.

| File | Tests | What is actually asserted |
|---|---|---|
| `tests/unit/test_structurer.py` | 59 | The whole reconstruction pipeline: noise filter, line clustering (height-discrimination), body-height-relative headings (level ranking, caps rule), table detection (column-start gaps ≥0.8 body heights, header row, cell assignment, run ended by alignment drift, degenerate single-center cluster degrading to paragraphs), list markers (exact tokens, ambiguous-cap enumeration, runs ended by non-list lines), paragraph merge + hyphenation repair, linearized reading order, `summarize()` warnings; golden fixtures from real capture geometry (`tests/unit/fixtures/`) plus **hypothesis property tests**: top-down block order, row-major table cells, arbitrary text survives HTML escaping; AR-013 adapter-robustness
  properties: arbitrary garbage OCR dicts (wrong types, NaN/inf
  geometry, junk keys) never raise and every output token is an input
  token, and the whole pipeline (build → linearize → summarize →
  render) stays exception-free on the same garbage |
| `tests/unit/test_plugin.py` | 38 | NVDA glue against fakes: gesture scripts, region resolution (`auto`/`screen`/`window`), OCR orchestration, browseableMessage call shape (fragment + title), QA-summary announcement, BRF clipboard/file export incl. clipboard-refusal and write-failure announcements, settings spec + config plumbing, the hardening-pass additions (brfTable validated at plugin load: unknown table warned and reset to the default, unenumerable installed set degrades to a warning, per-table skip callback wired to log.warning), the AR-003 regression: no default gesture may sit on a documented core NVDA chord (pinned against `tests/unit/nvda_core_chords.py`, extracted from the installed NVDA 2026.2 docs), and the finalization-round regression: a structuring failure inside the contentRecog callback is announced and logged, never raised into NVDA |
| `tests/unit/test_brf.py` | 30 | Cell-encoding probe (`brf_ascii` vs `dots_byte`, conservative default), the `en-us-brf.dis` dots table (complete 64-cell map; row-for-row identity with the installed `.dis` when NVDA is present, else skipped), table fallback chain (`brfTable` → `en-ueb-g1.ctb` → `en-us-g1.ctb`) incl. the hardening-pass per-table skip callback, golden BRF from the spike-measured liblouis cell sequence, failure announcement paths (anchored message contracts) — against a
  fake `louisHelper`; AR-013 decode properties: `dots_byte` decode of
  every six-dot cell equals the `.dis`-table lookup, any dots-7/8 cell
  raises, `brf_ascii` decode is `chr` for every byte 0–255, and the
  probe classifies `brf_ascii` only for "h" |
| `tests/unit/test_renderer.py` | 19 | Document → HTML fragment (no wrapper tags — ADR-0005): h1–h4 levels clamped, semantic lists **including nested sublists, level-jump clamping and the finalization regression (an outdented first item must not leak items out of the list)**, `th scope="col"` tables, tables followed by more blocks, escaping of recognized text (also property-tested); golden fixture JSON → exact HTML |

## Coverage

`uv run pytest --cov --cov-branch --cov-report=term-missing` (branch mode;
CI gates the same command at `--cov-fail-under=90`).

| Module | Stmts | Miss | Branch | BrPart | Cover | Missing |
|---|---|---|---|---|---|---|
| `__init__.py` (plugin glue) | 155 | 0 | 28 | 0 | **100.0%** | |
| `brf.py` | 59 | 0 | 20 | 0 | **100.0%** | |
| `renderer.py` | 58 | 0 | 28 | 1 | 98.8% | 100->91 |
| `structurer.py` | 366 | 0 | 110 | 1 | 99.8% | 654->642 |
| **Total** | 638 | **0** | 186 | **2** | **99.8%** | |

Residue, stated rather than hidden — exactly two partial branches, both
the same compiler artifact: `renderer.py` 100→91 and `structurer.py`
654→642 are the fall-through of the *last* `case` arm of a `match` over
an exhaustive block union. A block that is neither `Table` (after the
earlier arms failed) nor anything else cannot exist in the union, so
the arc is unreachable by construction; adding a dead `case _:` arm to
green the number would be worse than reporting it. Every reachable line
and branch in the package is covered.

## Static gates (re-run 2026-09-18 after the dependency refresh and the test fix; before that 2026-09-16 at the pushed HEAD)

The 2026-09-18 re-run: ruff 0.16.8 all checks passed, 13 files already
formatted, mypy clean (no issues in 4 source files), and the full suite
passed three consecutive times with the coverage table above (146
tests, 99.8% branch, gate at 90%). The 2026-09-16 run before it
(after the URL corrections and doc freshening, before the push) was
identical on the then-current tool versions.

| Gate | Command | Result |
|---|---|---|
| Lint | `uv run ruff check .` | All checks passed (ruff 0.16.7's broadened default rule set adopted; every new finding fixed or justified in `pyproject.toml`) |
| Format | `uv run ruff format --check .` | all files already formatted |
| Types | `uv run mypy` (strict on the pure modules; named relaxations on the NVDA-boundary module) | Success: no issues in 4 source files (mypy 2.3.1) |
| Mutation | `uv run --group mutation mutmut run` (brf.py) | 186 mutants: 183 equivalent-to-killed (98.4%) — details in "Mutation testing" below |
| Dependency freshness | `uv lock --upgrade` (2026-09-18) | moved three: ruff 0.16.7→**0.16.8**, coverage 7.16.0→**7.16.1**, ast-serialize 0.11.1→**0.11.2** (transitive); everything else already at live-PyPI latest (scons 4.11.1, Markdown 3.10.3, pytest 9.1.1, pytest-cov 7.1.0, hypothesis 6.168.0; mutmut pinned `<3` for native Windows, latest such release 2.5.1). The 2026-09-12 run had moved nothing |
| Build/deploy match | `uv run scons` + zip compare (re-done 2026-09-18) | fresh artifact's four modules SHA-256-identical to the repo; manifest carries the corrected author/URLs; no private files in the archive. The 2026-09-12 artifact had been extracted over the installed NVDA copy, which is no longer present in `%APPDATA%\nvda\addons` (recorded in STATUS) |

## Mutation testing (brf.py, run 2026-09-11)

First mutation pass, on the BRF module (encode/decode invariants), with
mutmut 2.5.1 — the last mutmut release that runs on native Windows;
3.x requires `fork()` and refuses Windows without WSL (upstream
boxed/mutmut#397), so it is pinned `>=2.5.1,<3` in the `mutation`
dependency group.

**Result: 186 mutants — 179 killed, 4 suspicious, 3 survived.**

The 4 "suspicious" classifications were verified by hand: each mutant
was applied and the full suite run against it — all 4 are caught (3, 2,
4 and 1 failing tests respectively; one crashes module import, as
expected for a corrupted `_BRF_DOTS_ROWS` key). Counting them as caught,
**183/186 (98.4%) of mutants are killed**.

The 3 genuine survivors were also applied and run individually (126
passed each time); all three mutate **type annotations/aliases only**
(`EncodingName = str` → `None`; `last_error: Exception | None` →
`Exception & None` / `= ""`), which have no runtime behavior in this
module — the mutated initial value of `last_error` is provably
unreachable (`raise last_error` only executes after every chain entry
raised, so a real exception always overwrote it). Excluding the
annotation-only mutations, **every behavior-bearing mutant was killed
(100%)**.

The run paid for itself before it was even recorded: it surfaced
`_DOTS_BYTE_H` as an unused constant (only `ord("h")` is load-bearing
in the probe) — removed — and three exception-message tests that
matched substrings un-anchored, letting wording mutations slip through;
they now use anchored regexes.

**Not yet mutated:** `structurer.py` and `renderer.py` — both use
`match` statements, which mutmut 2.x cannot parse for mutation
generation on this platform (verified: parso `ParserSyntaxError` on
`match block:`). Extending mutation testing to them requires mutmut 3.x
on WSL or Linux CI (owner TODO, non-gating).

### Dependency audit correction (2026-09-11) — AR-001

The 2026-09-09 audit recorded here that `uv lock --upgrade`
"re-resolved identical pins (deps were already at latest: scons 4.10.1,
…, mypy 1.19.0)". **That claim was false**, and this file carried it
until 2026-09-11: live PyPI shows all eight pins were stale at that
moment (two had newer releases dating from months earlier), and the
`==` pins in `pyproject.toml` made `uv lock --upgrade` structurally
unable to move anything — a no-op whose output was then misdescribed as
verification of "already at latest". The correct fix has two parts:

1. Dev dependencies are now `>=` ranges; the tested resolution lives in
   `uv.lock`, and `uv lock --upgrade` can actually move.
2. The real upgrade was run on 2026-09-11 and moved all eight:
   scons 4.10.1→**4.11.1**, Markdown 3.10→**3.10.3**, pytest
   8.4.2→**9.1.1** (major), pytest-cov 7.0.0→**7.1.0**, hypothesis
   6.142.4→**6.168.0**, coverage 7.10.7→**7.16.0**, ruff
   0.14.5→**0.16.7**, mypy 1.19.0→**2.3.1** (major). Fallout: none in
   the suite (125 passed unchanged); ruff's new default rules produced
   22 findings, all fixed at the code level (import order, a
   `TypeError` for the wrong-type branch of `_to_float`, dead `int()`
   cast, generator in `all()`, `ClassVar` annotations, unused-variable
   renames) or explicitly justified as NVDA-boundary relaxations in
   `pyproject.toml` (blind excepts, the `__gestures` mapping, the
   add-on-fixed module name, the build-date stamp).

CI (`.github/workflows/ci.yml`) runs lint + types + `pytest --cov
--cov-branch --cov-fail-under=90` on ubuntu-latest, repeats the
coverage gate on windows-latest (the add-on's only real platform), and
builds the `.nvda-addon` there with `uv run scons`; action refs were
verified current and both YAML files parse. `.github/workflows/
build_addon.yml` is release-only (tags). The workflows are **disabled
on GitHub by owner decision (2026-09-16, no paid Actions)**; every step
is verified locally instead, including the gettext-free Windows build.

## Live verification (beyond unit tests)

- **Go/no-go spike, live NVDA 2026.2** (`spike/report.txt`):
  `browseableMessage(isHtml=True)` renders navigable headings/tables,
  nh3 preserves the emitted markup tags, `UwpOcr` yields per-word
  boxes, `louisHelper` cell convention measured (→ ADR-0001/0003).
- **nh3 wrapper behavior** (measured 2026-09-09, not in the spike):
  `html/head/meta/title/body` and doctype are stripped and their inner
  text kept — the measured fact behind ADR-0005's fragment decision.
- **liblouis `en-us-brf.dis`** (read from the installed NVDA): the
  authoritative dots→BRF table, mirrored verbatim into `brf.py` and
  asserted identical by a test → ADR-0003 amendment.
- **End-to-end smoke, live NVDA 2026.2** (`spike/smoke_report.txt`): a
  full-screen OCR of 502 words reconstructed into 52 blocks (10
  tables, 1 heading, 1 list), 5 KB HTML, QA warnings announced. The
  probe has been removed. **Predates the audit fixes** — the
  gestures should be re-tried after NVDA restarts onto the deployed
  build.
- **Packaging**: `uv run scons` artifact, bytecode excluded; the
  0.1.1 bundle (rebuilt 2026-09-12 with the rebind, corrected docs and
  finalization fixes)
  has been extracted over the installed add-on and verified
  byte-identical module-for-module. Re-verified 2026-09-18 on a fresh
  build (four modules SHA-256-identical, corrected author in the
  manifest, no private files in the archive); the previously recorded
  install in `%APPDATA%\nvda\addons` no longer exists on this machine,
  so re-install + restart is part of the pending owner acceptance pass.

## What this evaluation does not claim

- **No real braille hardware in the loop.** The primary (brf_ascii)
  convention is verified against measured liblouis output; the
  dots_byte decode is verified against liblouis's own display table,
  but no refreshable display or embosser has consumed an export, and
  no NVDA build emitting dot bytes has ever been observed. A
  screen-reader user should eyeball one exported `.brf` before
  trusting it (STATUS.md, owner TODO).
- **No blind-user UX verdict.** The pipeline is smoke-tested
  programmatically; nobody has pressed NVDA+Shift+Control+R as a user and
  judged the reading experience. 2–3 testers before any public
  posting.
- **Heuristic quality is measured against synthetic + one real
  capture.** The property tests pin invariants, not recall/precision
  on messy real documents; a larger real-scan corpus is v1.1 work.
- **Windows OCR variance** (DPI, zoom, language packs) is addressed by
  design — all thresholds are body-height-relative (ADR-0004) — but
  only en-US captures have been exercised.
- **No remote CI execution.** GitHub Actions is disabled on the
  repository by owner decision (no paid Actions); every workflow step
  runs locally at the pushed HEAD, but the workflows themselves have
  never executed on a runner. A self-hosted runner is the zero-cost
  path if that changes.
