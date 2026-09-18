# AGENTS.md — working rules for this repository

NVDA add-on "structuredOCR" (Structured OCR Copilot). See `docs/` for the
PRD, architecture, ADRs (index: `docs/adr/DECISIONS.md`), evaluation
(`docs/EVALUATION.md`) and style guides; `readme.md` is the user-facing
document.

## Environment

- **Python only via uv.** Never install system-wide Python. Everything
  runs through `uv run` from the project `.venv` (created by `uv sync`).
- Toolchain: scons + Markdown (build), pytest + pytest-cov +
  hypothesis + coverage (test), ruff + mypy (lint/types). Declared as
  `>=` ranges in `pyproject.toml` dependency groups with the tested
  resolution in `uv.lock` (regenerate with `uv lock --upgrade`); bump
  deliberately.

## Commands

```
uv sync                                                # set up env
uv run pytest                                          # tests
uv run pytest --cov --cov-branch --cov-report=term-missing
uv run scons                                           # build .nvda-addon
uv run ruff check --fix . && uv run ruff format .      # lint + format
uv run mypy                                            # types
```

## Quality bar

- Coverage gate: **≥90% line AND branch** on
  `addon/globalPlugins/structuredOCR/`. CI enforces `--cov-fail-under=90`.
- `ruff` and `mypy` must pass. mypy is strict on the pure modules
  (structurer/renderer/brf); the NVDA-glue module (`__init__.py`) has
  *explicitly named* relaxations (NVDA ships no stubs) — do not loosen
  further without an ADR.
- No stubs-as-done, no fabricated results. If something is incomplete,
  say so in `docs/STATUS.md`.

## Architecture invariants (do not break without an ADR)

- `structurer.py`, `renderer.py`, `brf.py` must stay **pure Python with
  zero NVDA imports** (headless-testable). NVDA imports live only in
  `__init__.py`, and `louisHelper` is imported lazily inside `brf.py`.
- All geometry thresholds are body-height-relative and live in
  `structurer.Tuning`.
- Recognized text is always HTML-escaped by the renderer; sanitization is
  defense-in-depth, never a correctness dependency.
- User-visible strings go through `_` (gettext).

## Testing conventions

- Golden fixtures are word-box JSON files in `tests/unit/fixtures/`,
  including geometry copied from real captures.
- Property tests (hypothesis) cover reading order, row-major tables and
  HTML escaping.
- NVDA modules are faked in `tests/conftest.py` (stable module objects,
  reset per test — do not re-import the plugin per test; module identity
  matters to the tests).
- When changing heuristics: run the full suite; update fixtures/ADRs if
  behavior shifts; record calibration insights in ADR-0004.

## Commit style

Conventional commits (`feat:`, `fix:`, `docs:`, `chore:`, `test:`),
present tense, one logical change per commit. The history is the audit
trail: docs that describe behavior change in the same commit as the
behavior.
