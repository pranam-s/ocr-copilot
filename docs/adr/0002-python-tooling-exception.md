# ADR-0002: Python is the stack, despite the no-Python portfolio rule; uv manages it

Date: 2026-09-08. Status: accepted.

## Context

The owner's portfolio quality bar excludes Python from project stacks.
NVDA add-ons, however, run **inside NVDA's own embedded Python 3.13
runtime** — an NVDA add-on cannot be written in any other language. The
research report pre-flagged this as the one legitimate exception, and the
build proceeded under it.

## Decision

1. Write the add-on in Python (obviously and unavoidably).
2. Keep Python strictly contained: **no system-wide Python installation**.
   The dev/test toolchain is managed entirely with `uv`
   (`uv sync`, `uv run pytest|scons|ruff|mypy`); interpreters live in
   `~\scoop\persist\uv\python\...`, the project env in `.venv/`.
3. Minimize the surface that could ever be reused outside this project
   from Python: the structure engine is three pure modules; the rest is
   glue.

## Consequences

- pytest + hypothesis + coverage (not any other ecosystem's runner) —
  Python's own standard toolchain is used *because* the language is
  forced by the platform, and it is fenced to dev-only usage.
- A future v2 "cross-reader daemon" (the same structurer as a localhost
  service) would reuse the pure modules; that product decision would need
  its own ADR and its own justification for expanding Python's footprint.
