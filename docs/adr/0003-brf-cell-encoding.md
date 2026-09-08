# ADR-0003: BRF cell encoding must be detected at runtime

Date: 2026-09-08. Status: accepted. Evidence: `spike/probe_louis.py`,
`spike/probe_louis2.py`, `spike/report.txt` (LOUIS-RESULT line).

## Context

The plan assumed `louisHelper.translate` returns raw liblouis dot bytes
(bit 0 = dot 1 … bit 7 = dot 8) and that BRF ASCII is `chr(0x20 + cell)`.
The first live probe broke that assumption: translating
`"Hello world 123"` with `en-ueb-g1.ctb` returned
`[44, 104, 101, 108, 108, 111, 32, …, 35, 97, 98, 99]` — literally the
ASCII codes of `,hello world #abc`, i.e. **already-encoded BRF**
(capital sign `,`, number sign `#`, digits rendered as letters a–j).

Independent reproduction via `ctypes` against NVDA's bundled
liblouis 3.37.0 (`lou_translateString`, with and without
`dotsIO = 0x8000`, 32-bit widechars) produced identical values for both
`en-ueb-g1.ctb` and `en-us-g1.ctb`, and NVDA's in-process spike produced
the same sequence. Two measurement paths agree: on current builds the
cells coming out of `louisHelper.translate` are BRF ASCII codepoints.

## Decision

- Treat the cell convention as **unknowable at build time** and probe at
  runtime: translate the single word `"h"`.
  - one cell `0x68` (104) → `brf_ascii` mapping: `chr(cell & 0xFF)`;
  - anything else → `dots_byte` mapping: `chr(0x20 + (cell & 0xFF))`
    (the documented liblouis convention, where UEB `h` = dots 1-2-5 =
    19);
  - empty or multi-cell probes default to `dots_byte` (conservative).
- Walk a table fallback chain — the configured `brfTable`, then
  `en-ueb-g1.ctb`, then `en-us-g1.ctb` — so a missing/renamed table
  degrades instead of erroring; if the whole chain fails, announce the
  failure and keep the last result usable.

## Consequences

- BRF output is correct on this machine today and stays correct if a
  future NVDA/liblouis changes the convention again (the probe re-decides
  every export; it costs one extra translate of a 1-character string).
- The probe's ambiguity handling is deliberately conservative: an
  undecidable probe picks the convention that is *documented*, not the
  one that happens to be installed here.
