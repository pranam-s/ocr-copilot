# Style guides (summarized)

Authoritative sources this repo follows, condensed for daily use. Full
texts at the linked sources; enforcement lives in `pyproject.toml` and CI.

## 1. PEP 8 + PEP 257 — python.org/dev/peps/pep-0008, pep-0257

- The naming core still applies even where formatting deviates:
  `snake_case` functions/modules, `CapWords` classes, `UPPER_CASE`
  module constants, `_leading_underscore` for module-privates; one import
  per line, grouped stdlib / third-party / local.
- Docstrings: one-line imperative summary on every public function and
  every NVDA script method (this repo keeps them one line; no
  reStructuredText field lists).
- Line length 110 (ruff-enforced; PEP 8's 79 is not used). Line breaks
  follow Black/ruff-format style where wrapping is needed.

## 2. ruff — docs.astral.sh/ruff (lint + format, one toolchain)

- **Tabs, not spaces** (`[tool.ruff.format] indent-style = "tab"`): the
  official NVDA add-on template and NVDA core itself are tab-indented;
  consistency with the host codebase wins (PEP 8's spaces rule is
  consciously overridden, `W191` ignored).
- `line-length = 110`; `line-ending = "lf"` (enforced by `.gitattributes`
  too).
- McCabe `max-complexity = 15` — the carving loop in `structurer.py` is
  the most complex code allowed; refactor before raising it.
- Per-file ignores are named and justified, not blanket: `F821` for
  `sconstruct` (build-script names) and for the plugin glue `__init__.py`
  (names that exist only inside the NVDA runtime). Everything else passes
  clean — do not add ignores without a comment saying why.
- Format is checked in CI (`ruff format --check`); run
  `uv run ruff format .` before committing.

## 3. mypy strict — mypy.readthedocs.io (typed Python)

- `strict = true` on the pure modules (`structurer`, `renderer`, `brf`):
  full annotations, no implicit `Any`, no untyped defs.
- The NVDA-boundary module (`__init__.py`) gets **explicitly named**
  relaxations via a `[[tool.mypy.overrides]]` block (NVDA ships no type
  stubs): untyped defs/calls allowed, `check_untyped_defs = true` keeps
  the bodies checked. Loosening further requires an ADR.
- NVDA/wx/liblouis module names are listed per-module with
  `ignore_missing_imports` — extend that list, never use a bare
  `# type: ignore` escape hatch in pure modules.
- Shape modeling: frozen `@dataclass` block types (`Heading`,
  `Paragraph`, `ListBlock`, `Table`) + `match` statements; `X | None`
  unions instead of sentinel strings; `Literal`/`Enum` for closed sets
  (region modes).

## 4. NVDA add-on development — nvaccess/addonTemplate,
github.com/nvaccess/addonwiki, NVDA source (nvaccess/nvda)

- Build on the official template tooling (scons + `buildVars.py` +
  manifest templates); **manifest string fields must be `"""triple
  quoted"""`** — unquoted values with commas are split into lists by
  configobj and break loading (spike-found pitfall, ADR-0001). An add-on
  without a packed `manifest.ini` fails *silently* at startup.
- Pure/glue split: NVDA imports live only in the GlobalPlugin
  `__init__.py`; everything else must import cleanly headless (this is
  what makes `uv run pytest` work on any OS, CI included).
- Import runtime-only modules lazily *inside* functions
  (`louisHelper` in `brf.py`) so importing the module outside NVDA never
  crashes.
- Version-gate new NVDA APIs: `ui.browseableMessage(..., isHtml=True)`
  needs NVDA 2016.2 (#4908) for the HTML dialog, 2024.2 (#17018) for the
  copy/close buttons used here; nh3 sanitization of `isHtml=True` is
  NVDA default since 2025.1. The `manifest.ini` `minimumNVDAVersion`
  records the family the add-on was developed and spike-validated
  against (2026.1).
- HTML shown to users goes through `ui.browseableMessage` with the
  renderer's own escaping first; NVDA's nh3 sanitize is
  defense-in-depth, never relied on for correctness (ADR-0001).
- User-visible strings go through gettext `_()`; translated-name
  manifests come from `manifest-translated.ini.tpl`.
- Gestures are plain `script` methods mapped in
  `__gestures`; users remap in Input Gestures — never hardcode
  alternatives that fight core bindings (see the gesture-layer note in
  the readme and ADR-0006; the inventory in
  `tests/unit/nvda_core_chords.py` backs the collision test).

## 5. Testing practice — docs.pytest.org, hypothesis.readthedocs.io

- Golden fixtures are committed word-box JSON under
  `tests/unit/fixtures/`, including geometry copied from **real
  captures** — synthetic-only fixtures hide calibration bugs (ADR-0004
  records two such bugs).
- Property tests (hypothesis) pin the invariants that must never break:
  reading order is top-down, table cells are row-major, arbitrary
  recognized text is HTML-escaped.
- NVDA modules are faked as stable module objects in `tests/conftest.py`,
  reset per test; **do not re-import the plugin per test** — module
  identity is load-bearing.
- Calibration insights discovered while fixing heuristics get recorded
  in ADR-0004 so thresholds are never magic numbers.
