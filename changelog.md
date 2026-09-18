# Changelog

## 0.1.1 (unreleased)

- Corrected the author metadata (the packaged manifest, the add-on
  store entry and this repository now credit the right name).
- Hardened: the **Braille table** setting is now validated when NVDA
  loads the add-on. A value that is not an installed liblouis table is
  logged as a warning and reset to the default (`en-ueb-g1.ctb`),
  instead of silently falling through the export-time fallback chain.
  Also: every table skipped during a BRF export is now logged with the
  table name and the reason.
- Fixed: a list whose first item was indented deeper than a later item
  (OCR geometry) rendered as malformed browse-mode HTML: stray `</li>`
  and items escaping the list. Nesting now baselines on the first item.
- Hardened: an unexpected failure while presenting an OCR result
  (structuring, rendering, automatic BRF copy) is now logged and
  announced; previously it could escape the contentRecog callback into
  NVDA's main loop.
- Changed: default gestures moved to the NVDA+Shift+Control layer:
  NVDA+Shift+Control+R (OCR screen), +W (OCR window), +O (OCR configured
  region), +B (BRF to clipboard), +S (BRF to file). The 0.1.0 defaults
  shadowed current core NVDA commands (NVDA+Shift+R = "Set row headers"
  in Word and Excel, +W = "Toggle the magnifier", +O = laptop "Report
  current object", +B = "Report battery status"); installing 0.1.0
  silently removed them. Remaps made in Input Gestures are kept. See
  ADR-0006.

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
