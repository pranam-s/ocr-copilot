# structuredOCR 0.1.1

Released 2026-09-20. Tag: `v0.1.1` (local; pushing and add-on store
submission are owner-gated). Previous release: 0.1.0 (2026-09-09).

## What this fixes

A safety release built around one apology: 0.1.0's default gestures
shadowed five live NVDA core commands, and installing it silently removed
them. 0.1.1 moves every default to the unused NVDA+Shift+Control layer
(OCR screen / window / configured region, BRF to clipboard / to file) and
keeps any remaps you already made in Input Gestures. Full mapping in
ADR-0006 and the changelog.

Alongside the gesture fix:

- The Braille table setting is validated when NVDA loads the add-on: a
  value that is not an installed liblouis table logs a warning and resets
  to `en-ueb-g1.ctb` instead of falling through the export-time fallback
  chain. Every table skipped during a BRF export is logged with its name
  and reason.
- A list whose first item was indented deeper than a later item rendered
  as malformed browse-mode HTML (stray `</li>`, items escaping the list);
  nesting now baselines on the first item's geometry.
- An unexpected failure while presenting an OCR result is now logged and
  announced instead of escaping the contentRecog callback into NVDA's
  main loop.
- Author metadata corrected everywhere (packaged manifest, store entry,
  repository).

## Quality gates at this tag

All executed locally at the tagged HEAD (GitHub Actions is disabled on
this repository):

- 146 tests passing; coverage 99.8% branch with 0 missed lines on the
  add-on package (gate 90/90).
- ruff clean, formatter clean, mypy clean on the pure modules.
- `uv run scons` builds `structuredOCR-0.1.1.nvda-addon`; the package
  contains the manifest (0.1.1, API 2026.1.0-2026.2.0), the four plugin
  modules, and the English documentation.
- pip-audit over the locked development environment: no known
  vulnerabilities (the add-on itself has zero runtime dependencies).

## Store submission checklist (owner-gated)

The full requirement-by-requirement table lives in `docs/STATUS.md`
(checked against NVAccess's submission guide and metadata schema on
2026-09-18). Two items stay open and both are the owner's:

1. **Repository visibility**: reviewers must be able to read the source;
   the GitHub repo is still private.
2. **Update channel**: the 2026.x NVDA API versions are flagged
   experimental in NVAccess's `nvdaAPIVersions.json`, so at submission
   the add-on needs `updateChannel = beta` (or `dev`) until those entries
   finalize.

Mechanics: `uv run scons` produces the `.nvda-addon`; submission runs
through the add-on-datastore issue form, with a VirusTotal scan at
submission time.
