# PRD — Structured OCR Copilot (structuredOCR) v0.1

Date: 2026-09-09 (overnight build). Status: v0.1.1 built and packaged;
store submission not started (checklist in docs/STATUS.md). Owner:
Pranam Srivastava (NVDA user, sole maintainer).

## Problem

Blind NVDA users hit image-only or inaccessible content daily: scanned
pages, screenshots, slides, forms. The available tools — NVDA's built-in
OCR (NVDA+R), Nao, xyOCR, tesseractOCR — all return a flat stream of
recognized text:

- Table cells are read column-by-column, not row-by-row (NVDA core issue
  #13478, open since 2022-03, triaged as blocked/needs-external-fix;
  Nao's own issue #34 has sat untouched since 2022).
- Headings are indistinguishable from body text.
- No add-on in the store produces braille (BRF) from OCR; BRF workflows
  today are manual round-trips through third-party tools.

A catalog scan of all 683 store entries on 2026-09-08 found zero add-ons
that reconstruct structure from OCR geometry or export BRF. The closest
competitors (visAware, VisionAssistant Pro) require paid LLM keys and
emit prose, not navigable structure.

## Goal

A free, offline, deterministic add-on that turns OCR word boxes into a
navigable structured document (browse-mode HTML) and a braille-ready
export (BRF), behind one gesture.

## Non-goals (v0.1)

- No cloud/AI tier (planned v2: Mistral OCR + Gemini restructuring behind
  the same gesture, validated separately for store policy).
- No handwriting or math OCR (Nemeth is a v2 candidate).
- No continuous/live OCR loop (LION exists for that, unstructured).
- Not a general layout-analysis engine; heuristic scope is documented in
  ARCHITECTURE.md.

## Users and jobs

1. **Blind professional/student** OCRs a scanned handout; needs the table
   row-by-row and the section headings, in browse mode, right now.
   Job: press gesture, navigate result, move on.
2. **Braille reader** wants the same content on a refreshable display or
   embosser. Job: NVDA+Shift+Control+B, paste into a .brf file.
3. **Maintainer (owner)** wants tests to run headlessly in CI without a
   GUI or NVDA install. Job: `uv run pytest` on Linux.

## Success criteria

- v0.1 functional: all five gestures work; result navigable in browse
  mode; BRF to clipboard/file. **Met** (live smoke test, 2026-09-09).
- Quality bar: ≥90% line AND branch coverage on core packages. **Met**
  (99.8% branch, 0 missed lines; see EVALUATION.md for the exact numbers).
- Adoption signals (post-release, out of scope tonight): 2–3 blind
  testers confirm the result UX before any public posting; store
  listing submitted via addon-datastore issue form.

## Constraints and decisions

- Python is mandatory (it is NVDA's runtime) — documented exception to
  the owner's no-Python portfolio rule (ADR-0002).
- Minimum NVDA 2026.1 — the version family the add-on was developed and
  spike-validated against (API history corrected 2026-09-11, AR-006:
  HTML browseableMessage is 2016.2 #4908, copy/close buttons 2024.2
  #17018, nh3-by-default 2025.1).
- GPL-3.0-or-later; no bundled third-party binaries.
- Deterministic heuristics only in v0.1; no network calls anywhere.

## Risks

- Heuristic misfires on messy scans → degradation is graceful (paragraph
  fallback + QA warnings), never data loss.
- NVDA API churn on browseableMessage/HTML dialog (the API surface is
  old and stable — HTML browseableMessage since 2016.2, copy/close
  buttons since 2024.2, nh3-by-default since 2025.1 — but NVDA-side
  behavior changes are outside this add-on's control) → pinned minimum
  version, tested on 2026.2.
- Default gestures shadowing core NVDA commands (0.1.0 shipped
  NVDA+Shift+R/W/O/B over "Set row headers", "Toggle the magnifier",
  laptop "Report current object", "Report battery status"; this plan's
  original risk note recorded only R and misidentified the command as an
  Excel read-only toggle) → 0.1.1 rebinds to the NVDA+Shift+Control
  layer (ADR-0006).
