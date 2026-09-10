# Architecture Decision Records — structuredOCR

This repo records ADRs as one numbered file per decision
(`NNNN-short-name.md`); this file is the index. Evidence lives in the
linked files and under `spike/`. Next free number: **0007**.

| ADR | Decision (one line) | Status |
|---|---|---|
| [0001 — Spike verdict](0001-spike-verdict.md) | All four pillars GO after live NVDA probing: `browseableMessage(isHtml=True)` HTML dialog, **nh3 as the sanitizer with no custom allowlist** (it preserves h1–h6/table/th scope/tr/td/ul/li/p — the renderer's own escaping makes it defense-in-depth, not a correctness dependency), `contentRecog.UwpOcr` word boxes, `louisHelper.translate`; no fallback UX needed | Accepted 2026-09-08 |
| [0002 — Python tooling exception](0002-python-tooling-exception.md) | Python is unavoidable (NVDA's embedded 3.13 runtime is the platform); footprint fenced — uv-only toolchain, no system Python, pure-module surface minimized | Accepted 2026-09-08 |
| [0003 — BRF cell encoding](0003-brf-cell-encoding.md) | `louisHelper.translate` cell convention is unknowable at build time (NVDA 2026.x returns BRF ASCII, older builds raw dot bytes — two measurement paths agree); probe at runtime with the word "h", default conservative to the documented `dots_byte`, walk a table fallback chain. **Amended:** dots_byte cells decode via the `en-us-brf.dis` table, not `chr(0x20+cell)` | Accepted 2026-09-08; amended 2026-09-09 |
| [0004 — Geometry thresholds](0004-geometry-thresholds.md) | All reconstruction thresholds are multiples of median body-text height (never pixels) and live in one frozen `structurer.Tuning`; records the two calibration bugs the suite caught (phantom tables from prose alignment; table headers vetoing table detection) | Accepted 2026-09-08 |
| [0005 — Fragment payload](0005-fragment-payload.md) | The browse-mode payload is an HTML *fragment*: nh3's default allowlist strips html/head/body/title wrapper tags while keeping their inner text (measured), so the full-document builder is removed and the dialog title uses `browseableMessage(title=…)` | Accepted 2026-09-09 |
| [0006 — Gesture layer](0006-gesture-layer.md) | The 0.1.0 defaults (NVDA+Shift+R/W/O/B) shadowed live NVDA 2026.2 core commands (row headers, magnifier, report object, battery status); all defaults move to the verified-free NVDA+Shift+Control layer with the same letters, and a test pins them against the extracted core-gesture inventory | Accepted 2026-09-11 |

Rules (mirroring AGENTS.md): architecture invariants — the pure-module
split, `Tuning` as the single threshold home, escaping-before-sanitize —
change only with a new ADR here.
