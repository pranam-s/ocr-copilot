# Evaluation — structuredOCR

Measured: 2026-09-09 ~00:45 IST, on the owner's Windows 11 VM (uv-managed
CPython 3.13.15, pytest 8.4.2, hypothesis 6.142.4). Every number below is
from an actual run of this repo; `docs/STATUS.md` is the session ledger,
this file records how the project is evaluated and what the runs say.

## Test suite

`uv run pytest` — headless on any OS, because the structure engine
(`structurer.py`, `renderer.py`, `brf.py`) is pure Python with zero NVDA
imports and the NVDA-glue module is exercised through fake NVDA modules
(`tests/conftest.py`).

**Result: 105 tests, all passing in 1.17 s.**

| File | Tests | What is actually asserted |
|---|---|---|
| `tests/unit/test_structurer.py` | 51 | The whole reconstruction pipeline: noise filter, line clustering (height-discrimination), body-height-relative headings (level ranking, caps rule), table detection (column-start gaps ≥0.8 body heights, header row, cell assignment), list markers (exact tokens, ambiguous-cap enumeration), paragraph merge + hyphenation repair, linearized reading order, `summarize()` warnings; golden fixtures from real capture geometry (`tests/unit/fixtures/`) plus **hypothesis property tests**: top-down block order, row-major table cells, arbitrary text survives HTML escaping |
| `tests/unit/test_plugin.py` | 26 | NVDA glue against fakes: gesture scripts, region resolution (`auto`/`screen`/`window`), OCR orchestration, browseableMessage call shape, QA-summary announcement, BRF clipboard/file export, settings spec + config plumbing |
| `tests/unit/test_brf.py` | 17 | Cell-encoding probe (`brf_ascii` vs `dots_byte`, conservative default), table fallback chain (`brfTable` → `en-ueb-g1.ctb` → `en-us-g1.ctb`), linearized `cell | cell` rows, failure announcement paths — against a fake `louisHelper` |
| `tests/unit/test_renderer.py` | 11 | Document → HTML: h1–h4 levels clamped, semantic lists, `th scope="col"` tables, escaping of recognized text (also property-tested) |

## Coverage

`uv run pytest --cov --cov-branch --cov-report=term-missing` (branch mode;
CI gates the same command at `--cov-fail-under=90`).

| Module | Stmts | Miss | Branch | Cover |
|---|---|---|---|---|
| `__init__.py` (plugin glue) | 128 | 0 | 24/24 | **100.0%** |
| `brf.py` | 50 | 0 | 16/16 | **100.0%** |
| `renderer.py` | 43 | 0 | 20/21 | 98.4% |
| `structurer.py` | 370 | 5 | 114/122 | 97.3% |
| **Total** | 591 | 5 | 174/183 | **98.2%** |

Residue, line by line rather than hidden:

- `structurer.py` 54 — the `ValueError` arm of `_as_float`, rejecting
  non-numeric OCR fields (defensive; current UwpOcr fakes never feed one).
- `structurer.py` 267, 272 — list-marker guards returning `None` for a
  line that is *only* a marker (`-` / `1.`) with no text after it.
- `structurer.py` 390→392 — final column-centers flush after the last
  clustering loop iteration (no fixture ends a run mid-flush).
- `structurer.py` 418 — a table run extending to a *third* aligned line;
  fixtures pin two-line and failing-extension cases, not three-line runs.
- `structurer.py` 577→581, 588 — the carved-table acceptance arm
  (`len(centers) < table_min_columns` rejection inside the main loop) and
  one ordered-list collection branch.
- `renderer.py` 60→51 — a table as the non-final block (every fixture
  ends with its table).

These are tail/defensive paths, not features; they are listed here
because the quality bar is 90/90 *and* the honest move is to say what is
not covered. The plugin glue's 100% is via mocks — real-NVDA behavior is
separately evidenced (below), not covered by this number.

## Static gates (run 2026-09-09)

| Gate | Command | Result |
|---|---|---|
| Lint | `uv run ruff check .` | All checks passed |
| Format | `uv run ruff format --check .` | 11 files already formatted |
| Types | `uv run mypy` (strict on the pure modules; named relaxations on the NVDA-boundary module) | Success: no issues in 4 source files |

CI (`.github/workflows/unitTests.yml`) runs the same lint + types +
`pytest --cov --cov-branch --cov-fail-under=90` on every push/PR via uv;
`.github/workflows/build_addon.yml` builds and releases the
`.nvda-addon` artifact on tags. **Not yet executed on a remote** (no
pushes yet); every step is verified locally.

## Live verification (beyond unit tests)

- **Go/no-go spike, live NVDA 2026.2** (`spike/report.txt`):
  `browseableMessage(isHtml=True)` renders navigable headings/tables,
  nh3 preserves the emitted markup, `UwpOcr` yields per-word boxes,
  `louisHelper` cell convention measured (→ ADR-0001/0003).
- **End-to-end smoke, live NVDA 2026.2** (`spike/smoke_report.txt`): a
  full-screen OCR of 502 words reconstructed into 52 blocks (10 tables,
  1 heading, 1 list), 5 KB HTML, QA warnings announced; the built
  `structuredOCR-0.1.0.nvda-addon` loads cleanly and is installed.
- **Packaging**: `uv run scons` artifact, bytecode excluded, extracted
  into NVDA and loaded (commit evidence, 2026-09-09).

## What this evaluation does not claim

- **No real braille hardware in the loop.** BRF bytes are verified
  against known liblouis UEB-g1 behavior and the encoding probe handles
  both historical conventions, but no refreshable display or embosser
  has consumed an export. A screen-reader user should eyeball one
  exported `.brf` before trusting it (STATUS.md, owner TODO).
- **No blind-user UX verdict.** The pipeline is smoke-tested
  programmatically; nobody has pressed NVDA+Shift+R as a user and judged
  the reading experience. 2–3 testers before any public posting.
- **Heuristic quality is measured against synthetic + one real
  capture.** The property tests pin invariants, not recall/precision on
  messy real documents; a larger real-scan corpus is v1.1 work.
- **Windows OCR variance** (DPI, zoom, language packs) is addressed by
  design — all thresholds are body-height-relative (ADR-0004) — but only
  en-US captures have been exercised.
