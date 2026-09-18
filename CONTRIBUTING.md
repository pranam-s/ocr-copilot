# Contributing to structuredOCR

An NVDA add-on that reconstructs document structure from Windows OCR word
boxes. This file gets you a working dev environment and explains the rules
that keep the codebase healthy. Bug reports and patches welcome.

## Setup

You need git and [uv](https://docs.astral.sh/uv/). There is no system
Python prerequisite: uv installs and manages the interpreter the same way
NVDA itself embeds CPython 3.13.

```
git clone https://github.com/pranam-s/ocr-copilot
cd ocr-copilot
uv sync
uv run pytest
```

If that last command prints a green summary, you are set.

## Commands

| Command | What it does |
|---|---|
| `uv run pytest` | the full suite (unit, golden fixtures, property tests) |
| `uv run pytest --cov --cov-branch --cov-report=term-missing` | same, with branch coverage |
| `uv run ruff check . && uv run ruff format .` | lint and format |
| `uv run mypy` | type check (strict on the pure modules) |
| `uv run scons` | build `structuredOCR-<version>.nvda-addon` |
| `uv run --group mutation mutmut run` | mutation tests for `brf.py` (native Windows) |

Patches are expected to keep all of the first four green. Coverage on
`addon/globalPlugins/structuredOCR/` is gated at 90% line and branch; the
code currently sits far above that, so please do not spend the headroom
on untested branches.

## Layout

```
addon/globalPlugins/structuredOCR/
    __init__.py    NVDA glue: gestures, region resolution, OCR calls,
                   presentation, BRF export, config spec
    structurer.py  pure: word boxes -> Document, linearize(), summarize()
    renderer.py    pure: Document -> HTML fragment for browse mode
    brf.py         pure core + lazy louisHelper import: text -> BRF
tests/unit/        pytest + hypothesis; fakes for every NVDA module
site_scons/        official NVDA add-on template build tooling
docs/              PRD, design, ADRs, evaluation, status, style guides
```

## The rules that matter

**Keep the pure/glue split.** `structurer.py`, `renderer.py` and `brf.py`
must not import NVDA; that is what makes the suite run headlessly on any
OS. NVDA imports live only in `__init__.py`, and runtime-only modules
(`louisHelper`) are imported lazily inside functions.

**Thresholds are body-height-relative and centralized.** Every geometry
number lives in `structurer.Tuning` as a multiple of the page's median
text height, never as pixels. If you touch a heuristic, run the full
suite (the golden fixtures carry geometry from real captures), and record
the calibration insight in `docs/adr/0004-geometry-thresholds.md`.

**Escape recognized text.** OCR output is untrusted input. The renderer
HTML-escapes everything; NVDA's nh3 sanitization is defense-in-depth,
never a correctness dependency.

**User-visible strings go through `_`** (gettext). The pure modules'
QA strings are a documented exception; do not add new ones outside the
glue module.

**Suppressions are named, not scattered.** The lint/type relaxations that
the NVDA boundary forces are listed per-module in `pyproject.toml` with
the reason written next to them. Do not add inline `# noqa` or
`# type: ignore`; add a justified per-file entry or fix the code.

**No default gesture may shadow an NVDA core command.**
`tests/unit/nvda_core_chords.py` holds the documented core-chord
inventory extracted from the installed NVDA, and a regression test fails
if any default gesture collides with it. This actually bit once: 0.1.0
shipped four defaults that silently removed live NVDA commands (see
`BUILD_LOG.md`, 2026-09-11).

## Commit style

Conventional commits (`feat:`, `fix:`, `docs:`, `chore:`, `test:`),
present tense, one logical change per commit.

## Where the truth lives

`docs/STATUS.md` is the honest ledger of what is verified and what is
not; `docs/EVALUATION.md` holds the measured numbers and how they were
produced; `docs/adr/DECISIONS.md` indexes the design decisions. If your
patch changes behavior, update the doc that describes it in the same
change.
