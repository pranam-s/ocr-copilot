# Evaluation — structuredOCR

Measured: 2026-09-09 ~01:45 IST, on the owner's Windows 11 VM (uv-managed
CPython 3.13.15, pytest 8.4.2, hypothesis 6.142.4), after the
production-readiness pass. Every number below is from an actual run of
this repo; `docs/STATUS.md` is the session ledger, this file records how
the project is evaluated and what the runs say.

## Test suite

`uv run pytest` — headless on any OS, because the structure engine
(`structurer.py`, `renderer.py`, `brf.py`) is pure Python with zero NVDA
imports and the NVDA-glue module is exercised through fake NVDA modules
(`tests/conftest.py`).

**Result: 124 tests, all passing in ~1 s.**

| File | Tests | What is actually asserted |
|---|---|---|
| `tests/unit/test_structurer.py` | 57 | The whole reconstruction pipeline: noise filter, line clustering (height-discrimination), body-height-relative headings (level ranking, caps rule), table detection (column-start gaps ≥0.8 body heights, header row, cell assignment, run ended by alignment drift, degenerate single-center cluster degrading to paragraphs), list markers (exact tokens, ambiguous-cap enumeration, runs ended by non-list lines), paragraph merge + hyphenation repair, linearized reading order, `summarize()` warnings; golden fixtures from real capture geometry (`tests/unit/fixtures/`) plus **hypothesis property tests**: top-down block order, row-major table cells, arbitrary text survives HTML escaping |
| `tests/unit/test_plugin.py` | 27 | NVDA glue against fakes: gesture scripts, region resolution (`auto`/`screen`/`window`), OCR orchestration, browseableMessage call shape (fragment + title), QA-summary announcement, BRF clipboard/file export incl. clipboard-refusal and write-failure announcements, settings spec + config plumbing |
| `tests/unit/test_brf.py` | 22 | Cell-encoding probe (`brf_ascii` vs `dots_byte`, conservative default), the `en-us-brf.dis` dots table (complete 64-cell map; row-for-row identity with the installed `.dis` when NVDA is present, else skipped), table fallback chain (`brfTable` → `en-ueb-g1.ctb` → `en-us-g1.ctb`), golden BRF from the spike-measured liblouis cell sequence, failure announcement paths — against a fake `louisHelper` |
| `tests/unit/test_renderer.py` | 18 | Document → HTML fragment (no wrapper tags — ADR-0005): h1–h4 levels clamped, semantic lists **including nested sublists and level-jump clamping**, `th scope="col"` tables, tables followed by more blocks, escaping of recognized text (also property-tested); golden fixture JSON → exact HTML |

## Coverage

`uv run pytest --cov --cov-branch --cov-report=term-missing` (branch mode;
CI gates the same command at `--cov-fail-under=90`).

| Module | Stmts | Miss | Branch | Cover |
|---|---|---|---|---|
| `__init__.py` (plugin glue) | 129 | 0 | 26/26 | **100.0%** |
| `brf.py` | 58 | 0 | 18/18 | **100.0%** |
| `renderer.py` | 58 | 0 | 27/28 | 98.8% |
| `structurer.py` | 366 | 0 | 109/110 | 99.8% |
| **Total** | 611 | **0** | 180/182 | **99.7%** |

Residue, stated rather than hidden — exactly two partial branches, both
the same compiler artifact: `renderer.py` 97→88 and `structurer.py`
655→643 are the fall-through of the *last* `case` arm of a `match` over
an exhaustive block union. A block that is neither `Table` (after the
earlier arms failed) nor anything else cannot exist in the union, so
the arc is unreachable by construction; adding a dead `case _:` arm to
green the number would be worse than reporting it. Every reachable line
and branch in the package is covered.

## Static gates (run 2026-09-09)

| Gate | Command | Result |
|---|---|---|
| Lint | `uv run ruff check .` | All checks passed |
| Format | `uv run ruff format --check .` | all files already formatted |
| Types | `uv run mypy` (strict on the pure modules; named relaxations on the NVDA-boundary module) | Success: no issues in 4 source files |
| Deps | `uv lock --upgrade` | re-resolved identical pins (already latest: scons 4.10.1, Markdown 3.10, pytest 8.4.2, pytest-cov 7.0.0, hypothesis 6.142.4, coverage 7.10.7, ruff 0.14.5, mypy 1.19.0) |

CI (`.github/workflows/ci.yml`) runs lint + types + `pytest --cov
--cov-branch --cov-fail-under=90` on ubuntu-latest, repeats the
coverage gate on windows-latest (the add-on's only real platform), and
builds the `.nvda-addon` there with `uv run scons`; action refs were
verified current and both YAML files parse. `.github/workflows/
build_addon.yml` is release-only (tags). **Not yet executed on a
remote** (no pushes yet); every step is verified locally, including
the gettext-free Windows build.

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
  rebuilt bundle has been extracted over the installed add-on.

## What this evaluation does not claim

- **No real braille hardware in the loop.** The primary (brf_ascii)
  convention is verified against measured liblouis output; the
  dots_byte decode is verified against liblouis's own display table,
  but no refreshable display or embosser has consumed an export, and
  no NVDA build emitting dot bytes has ever been observed. A
  screen-reader user should eyeball one exported `.brf` before
  trusting it (STATUS.md, owner TODO).
- **No blind-user UX verdict.** The pipeline is smoke-tested
  programmatically; nobody has pressed NVDA+Shift+R as a user and
  judged the reading experience. 2–3 testers before any public
  posting.
- **Heuristic quality is measured against synthetic + one real
  capture.** The property tests pin invariants, not recall/precision
  on messy real documents; a larger real-scan corpus is v1.1 work.
- **Windows OCR variance** (DPI, zoom, language packs) is addressed by
  design — all thresholds are body-height-relative (ADR-0004) — but
  only en-US captures have been exercised.
- **CI is unexecuted remotely.** YAML parses, action versions are
  current, and every step runs locally, but the first push is the real
  test.
