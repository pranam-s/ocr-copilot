# ADR-0005: browse-mode payload is an HTML fragment, not a full document

Date: 2026-09-09. Status: accepted. Evidence: local measurement of the
nh3 default configuration (2026-09-09) reproducing NVDA's
`sanitizeHtmlFunc=nh3.clean` default; ADR-0001 for the allowlist
findings.

## Context

The renderer produced a complete HTML document
(`<!DOCTYPE html><html><head>…<title>…</title></head><body>…`) and the
plugin passed it to `ui.browseableMessage(..., isHtml=True)`. The spike
(ADR-0001) had verified that nh3 preserves the *content* tags we emit
(h1–h6, table structures, lists, p) but never checked the *wrapper*
tags. Measuring nh3's defaults directly shows:

- `html`, `head`, `meta`, `title`, `body` and the doctype are NOT in the
  default allowlist and are stripped;
- stripped tags keep their inner text (`nh3.clean("<unknown>hi")` →
  `hi`).

Consequence in the shipped v0.1.0: the sanitized message body began
with the leaked `<title>` text (`OCR result`) as a stray line before
the reconstructed content, announced in browse mode on every OCR.

## Decision

`renderer.render_html_fragment` is the only rendering entry point; the
full-document builder is removed and the plugin passes the fragment to
`browseableMessage`, using its own `title` parameter for the dialog
title. The fragment contains only nh3-allowlisted tags, with all
recognized text HTML-escaped by the renderer (unchanged invariant).

## Consequences

- No stray text in browse mode; the title appears once, in the dialog
  chrome.
- The payload is valid both before and after sanitization, so testing
  does not depend on nh3's exact allowlist (which is not pinned by NVDA
  across releases).
- If a future feature needs a standalone `.html` file export, it should
  reintroduce a wrapper at that boundary, not in the renderer core.
