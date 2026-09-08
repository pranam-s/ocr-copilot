# Build log

A dated engineering journal, not a report: the problems hit during
development, in the order they were hit, with the evidence that proved each
one and the change that followed. Decisions live in `docs/adr/`
(ADR-0001…0005, one file each, indexed by `DECISIONS.md`); this file records
how the build actually went — a spike that caught NVDA being silent about
failure, two calibration bugs the suite caught before any user could, and an
audit that found a BRF fallback that would have corrupted letters. All times
IST. Every entry cross-references the commit that carries it.

---

## 2026-09-08 — the spike decides, then the build

### Go/no-go spike before any add-on code (`633d3c8`, 22:17)

**What.** Four pillars needed live verification before the design could
commit to them: `ui.browseableMessage(isHtml=True)` for rich browse-mode
output, nh3 sanitization, `contentRecog.UwpOcr` word boxes, and
`louisHelper.translate` for BRF. A temporary spike add-on probed all four in
a live NVDA 2026.2 session; evidence committed under `spike/`
(`report.txt`, `probe_louis*.py`).

**Evidence — all four GO**, plus two pitfalls that would each have cost an
evening later, recorded in ADR-0001:

1. **NVDA fails silently on add-ons without a `manifest.ini`** — no error,
   the add-on just never loads. The spike hit this first and documented it.
2. **Manifest values with unquoted commas break configobj parsing** — the
   template's manifest values must be quoted.

**The sanitizer call.** nh3 with **no custom allowlist**: its defaults
preserve everything the renderer emits (h1–h6, table/th scope/tr/td, ul/ol/li,
p). The renderer HTML-escapes all recognized text itself, so the sanitizer is
defense-in-depth, never a correctness dependency — OCR'd text is untrusted
input by definition.

### The pure-module split was the first structural commit

`235aab3` (22:29) scaffolded the addonTemplate build and the pure structure
engine; `52bfcaa` (23:00) added renderer, BRF export and the plugin shell
with **105 tests and 98.2% branch coverage already in place**. The split
(pure engine, thin NVDA glue exercised through fakes) is why the suite runs
headless on any OS while the product only really runs inside NVDA on Windows.

### A Python exception, fenced (ADR-0002)

The owner's portfolio rule excludes Python. This repo exists *because* NVDA's
embedded CPython 3.13 runtime is the platform. ADR-0002 records the exception
and the fence: uv-only toolchain, no system Python touched, pure-module
surface kept minimal. The alternative (a non-Python bridge into NVDA's API)
does not exist in any maintainable form.

### Calibration: two bugs the suite caught before any user could (ADR-0004)

1. **Phantom tables from prose alignment.** Two consecutive paragraph lines
   often "align" at two word starts by chance. The fix that stuck: a word
   start only counts as a *column start* when the gap before it is ≥0.8 body
   heights — ordinary inter-word spaces (≈0.2–0.4 body heights in real
   Windows OCR output) never qualify.
2. **Header rows vetoed their own tables.** A taller first row is precisely
   the header *signal*, but the heading check saw it first and vetoed table
   detection. Fix: heading candidacy does not veto table *starts*; heading
   lines still terminate table *runs*.

**The decision they produced:** every threshold is a multiple of median body
text height (never pixels — a threshold tuned at 1080p must survive a 150%
scaled laptop), and all of them live in one frozen `structurer.Tuning`
dataclass that tests can override. Both bugs are recorded in the ADR itself
because they are the reason the rules look the way they do.

### Packaging and the live smoke test

`19f18cb` (23:06): scons packaging with bytecode exclusion, and the live
smoke test evidence (`spike/smoke_report.txt`): a temporary probe add-on
invoked the real plugin in NVDA 2026.2 — a full-screen OCR produced **502
words reconstructed into 52 blocks (10 tables, 1 heading, 1 list), 5 KB of
HTML, and honest QA warnings**. The probe was removed afterwards. Docs
landed at `85ed838` (23:11) and the measured EVALUATION at `fde31c2` (00:03).

---

## 2026-09-09 — production-readiness pass: the audit round (01:00–01:45)

A full audit (deps, code review, NVDA API re-check, tests, CI, docs) found
and fixed four real defects before any release. Each is a story about an
assumption that had never been executed against reality:

### 1. The BRF fallback would have corrupted letters — the worst bug (`5753465`, 01:06)

**What.** The dot-byte fallback mapping was `chr(0x20 + cell)`.

**Evidence.** That formula is not the BRF character set: dots 1-2-5 — the
letter **h** — would have rendered as `3`. Any older NVDA build returning raw
dot bytes would have shipped corrupted braille.

**Consequence.** The decode now uses the verbatim dots→character table from
liblouis's `en-us-brf.dis` (bundled with NVDA); a unit test re-parses the
installed `.dis` file and asserts identity row for row. ADR-0003 amended.
Stated honestly: no real build has ever been *observed* returning dot bytes —
the fallback is now correct by table, but both conventions remain unverified
on braille hardware (owner TODO).

### 2. The `<title>` leaked into every browse-mode result (`e628bbc`, 01:09)

**What.** Every result began with a stray "OCR result" line.

**Evidence.** Measured nh3 defaults: wrapper tags (`html/head/meta/title/
body`, doctype) are stripped **but their inner text is kept** — so the
full-document payload's `<title>` content survived sanitization into the
readable body.

**Consequence.** The renderer emits a **fragment** only (ADR-0005); the
dialog title uses `browseableMessage(title=…)`. The full-document builder was
removed, not patched.

### 3. Nested lists were flattened (`0e0b280`, 01:10)

**What.** The structurer distinguishes up to 3 indent levels, but the
renderer emitted one flat `<ul>` — dropping, at the last step, structure the
engine had correctly found. Browse mode announces nesting from real nested
markup, so flattening is a real information loss, not cosmetic.

**Consequence.** Levels render as nested `<ul>/<ol>`, clamped to valid HTML
(level-jump clamping is unit-tested).

### 4. A refused clipboard copy announced success (`3ac718a`, 01:17)

**What.** `api.copyToClip` returning `False` was swallowed; the user heard
"copied" with an empty clipboard.

**Consequence.** The failure is announced. The plugin-glue test suite gained
the clipboard-refusal and write-failure announcement paths (now part of
`test_plugin.py`'s 27 tests).

### Dead code deleted rather than fake-covered (`b78aaea`, 01:16)

**What.** Two provably unreachable marker guards sat in the structurer.

**Consequence.** Removed rather than kept-and-covered — coverage numbers must
not be earned by dead arms. The remaining coverage residue is exactly two
partial branches, both the same compiler artifact (the fall-through of the
last `case` arm of a `match` over an exhaustive union), reported in
EVALUATION.md rather than hidden behind a dead `case _:`.

### CI consolidated (`34795b2`, 01:19)

`.github/workflows/ci.yml` now carries Ubuntu lint/types/tests+coverage, the
same coverage gate on `windows-latest` (the add-on's only real platform), and
a Windows `scons` build job uploading the `.nvda-addon` artifact;
`build_addon.yml` is release-only. Both YAML files parse-validated, action
refs verified current — **not yet executed remotely** (no pushes yet), stated
plainly. Dependency refresh (`uv lock --upgrade`) re-resolved identical pins:
everything was already latest. Docs refreshed (`614fc64`, 01:22); the rebuilt
`structuredOCR-0.1.0.nvda-addon` was extracted over the installed copy in
`%APPDATA%\nvda\addons\structuredOCR` (effective at next NVDA restart).

---

## Where the in-flight work stands

`docs/STATUS.md` is the honest ledger. Open items at the time of writing:
braille-hardware verification of both BRF cell conventions (owner TODO with
a display); re-trying the gestures after the rebuilt add-on loads (the smoke
run predates the audit fixes); first remote CI execution; the standing
heuristic limits (multi-column band-by-band reading, wrapped table cells,
ALL-CAPS ambiguity) — documented, warned-about in the QA summary, and not
claimed away. This log and `docs/design.md` were added afterwards, from the
committed history — no source files were touched to write them.
