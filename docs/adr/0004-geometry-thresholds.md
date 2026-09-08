# ADR-0004: Geometry thresholds are body-height-relative and live in Tuning

Date: 2026-09-08. Status: accepted.

## Context

Structure reconstruction has no ground truth per capture: OCR output
varies with resolution, zoom and quality. Absolute pixel thresholds would
break between a 1080p screenshot and a 150% scaled laptop. The initial
implementation also had two concrete calibration bugs found by the test
suite, both worth recording because they shaped the final rules:

1. **Prose lines became phantom tables.** Two consecutive paragraph lines
   often "align" at two word starts by chance. Fix: a word start only
   counts as a *column start* when the gap before it is ≥0.8 body
   heights; ordinary inter-word spaces (≈0.2–0.4 body heights in real
   Windows OCR output) never qualify.
2. **Taller table-header rows tripped the heading check**, which vetoed
   table detection. Fix: heading candidacy does not veto *table starts* —
   two column-aligned lines are overwhelmingly tabular, and a taller
   first row is precisely the header signal. Heading lines still
   terminate table *runs*.

## Decision

- Every threshold is expressed as a multiple of the **body text height**
  (median word height of the capture), never as pixels.
- All thresholds live in one frozen `structurer.Tuning` dataclass with
  inline comments; `build_document` accepts an optional `Tuning` so tests
  can exercise extremes without pixel gymnastics.
- Defaults are chosen so that a misfire degrades gracefully toward
  paragraphs (no data loss), and property/golden tests pin the behavior
  on geometry copied from real captures (`tests/unit/fixtures/`).

## Consequences

- The same capture works at any DPI/zoom; only *relative* text sizes
  matter.
- Tuning changes are one-file diffs with test-visible effects.
- Known accepted trade-offs: ALL-CAPS body lines can read as headings;
  a document with genuinely uniform text sizes has no heading signal at
  all (the QA summary says so).
