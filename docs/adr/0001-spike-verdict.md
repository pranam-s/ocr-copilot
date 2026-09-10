# ADR-0001: Spike verdict — browseableMessage HTML, nh3, UwpOcr, louisHelper all GO

Date: 2026-09-08. Status: accepted. Evidence: `spike/report.txt`,
`spike/probe_louis.py`, `spike/probe_louis2.py`, `spike/zzSpike__init__.py`.

## Context

The build plan made the first slice a go/no-go spike with a documented
fallback UX (plain-text browseableMessage with structure markers) if
tables failed. Three questions needed live answers in NVDA:

1. Does `ui.browseableMessage(..., isHtml=True)` accept and render
   headings/tables navigably?
2. Does the default sanitizer (`nh3.clean`, NVDA's default for
   `sanitizeHtmlFunc`) preserve structural markup?
3. Does `contentRecog.UwpOcr` give per-word geometry from add-on code?
4. Does `louisHelper.translate` produce BRF-usable cells?

## Findings (NVDA 2026.2, this machine)

1. **GO.** Exact signature captured:
   `(message, title=None, isHtml=False, closeButton=False, copyButton=False, sanitizeHtmlFunc=<nh3.clean>)`.
   The call with isHtml/close/copy succeeded; the result window is the
   new WebView-based browse-mode dialog (NVDA 2026.1). *Corrected
   2026-09-11: an earlier version of this line credited PR #4908 to the
   2026.1 dialog rework; #4908 is the original introduction of
   `browseableMessage` in NVDA 2016.2 (verified against the installed
   copy's changes.html). The add-on's readme/buildVars version-floor
   wording was fixed in the same pass (AR-006).*
2. **GO.** nh3 preserves `<h1>`–`<h6>`, `<table>`, `<th scope="col">`,
   `<tr>`, `<td>`, `<ul>`, `<li>`, `<p>`; it normalizes tables by adding
   `<tbody>`. No custom sanitizer allowlist needed.
3. **GO.** Real capture returned 10 lines / 20 words with
   `{text,x,y,width,height}` per word, en-US auto-detected, and usable
   height clusters (title 28px, heading 16px, body ~11px).
4. **GO with a wrinkle** — the returned ints are BRF ASCII codepoints on
   the bundled liblouis 3.37.0, not raw dot bytes. See ADR-0003.

## Pitfalls hit (recorded so they are never re-learned)

- An add-on without `manifest.ini` fails **silently** at startup: NVDA
  logs an error but the user sees nothing.
- `configobj`-based manifest parsing **splits unquoted values at commas**
  into lists; a description with commas produces
  `Manifest file has errors`. The template's `"""triple quoted"""` fields
  are the safe pattern.

## Consequences

- Full-GO: no fallback UX needed; the HTML browse-mode path is the
  product.
- The spike plugin (zzSpike) was removed after the run; evidence is
  committed under `spike/`.
