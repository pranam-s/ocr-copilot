# Changelog

## 0.1.0 (2026-09-09)

Initial release.

- OCR the screen (NVDA+Shift+R), the foreground window (NVDA+Shift+W), or
  the configured region (NVDA+Shift+O) using NVDA's built-in Windows OCR.
- Results open in browse mode with real headings, paragraphs, lists
  (including nested sublists) and tables (row-major reading order, header
  rows as column headers).
- A spoken one-line summary after each result: counts of headings,
  paragraphs, lists, tables and words, plus warnings when reconstruction
  looks uncertain.
- BRF export of the last result: NVDA+Shift+B to the clipboard,
  NVDA+Shift+Control+B to a file (UEB grade 1 by default, configurable).
- Settings: region mode, automatic BRF copy, braille table.

### Production-readiness pass (2026-09-09, pre-release audit)

- Fixed: the BRF dot-byte fallback would have decoded letters wrongly
  (dots 1-2-5 produced "3"); it now uses liblouis's own `en-us-brf.dis`
  table (ADR-0003 amendment). Nothing shipped ever observed that
  convention, but the fallback is now correct instead of plausible.
- Fixed: the browse-mode payload is now an HTML fragment; nh3 strips
  wrapper tags but keeps their text, so the `<title>` leaked its content
  into every result (ADR-0005).
- Changed: list indent levels render as real nested lists in browse mode.
- Fixed: a refused clipboard copy is now announced instead of reporting
  success; CI gained Windows test and build jobs (`.github/workflows/ci.yml`).
