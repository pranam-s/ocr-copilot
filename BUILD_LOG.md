# Build log

A dated engineering journal, not a report: the problems hit during
development, in the order they were hit, with the evidence that proved each
one and the change that followed. Decisions live in `docs/adr/`
(ADR-0001…0006, one file each, indexed by `DECISIONS.md`); this file records
how the build actually went — a spike that caught NVDA being silent about
failure, two calibration bugs the suite caught before any user could, an
audit that found a BRF fallback that would have corrupted letters, and a
gesture set that turned out to be sitting on top of four NVDA core
commands. All times IST. Every entry cross-references the commit that
carries it.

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

## 2026-09-11 — the adversarial round: four core commands, silently gone (02:00–04:00)

### The gesture collision, the finding that forced 0.1.1 (`239502e`, ADR-0006)

**What.** 0.1.0's default gestures were NVDA+Shift+R (OCR screen), +W
(window), +O (region) and +B (BRF copy). An independent adversarial review
(AR-003, the round's only P1) checked those chords against what NVDA
2026.2 itself binds and found all four taken:

| Chord | NVDA 2026.2 core command it shadowed |
|---|---|
| NVDA+Shift+R | "Set row headers" in Word and Excel tables |
| NVDA+Shift+W | "Toggle the magnifier" |
| NVDA+Shift+O | "Report current object" (laptop layout) |
| NVDA+Shift+B | "Report battery status" |

**Why it mattered.** A GlobalPlugin script outranks global core commands,
so every install of 0.1.0 silently removed those four commands. No error,
no warning; the row-header command just stops working for anyone who has
the add-on loaded. For an accessibility tool, shipping a regression into
the screen reader it extends is the worst way to grow.

**The fix, and what stayed.** Every default moved to the NVDA+Shift+Control
layer, verified unused by the installed 2026.2 documentation and runtime.
The letters stayed (R/W/O/B) so 0.1.0 muscle memory survives the move. One
command changed key entirely: file save had been NVDA+Shift+Control+B in
0.1.0 (an overload on top of the then-plain-B copy), and it moved to
NVDA+Shift+Control+S so B keeps its copy meaning on the new layer and each
action has one chord. The readme's earlier note about the collision had
disclosed only the R conflict and misdescribed it as an Excel-only
read-only toggle; it now tells the real story.

**Keeping it fixed.** A regression test (`test_default_gestures_do_not_shadow_core_bindings`)
pins every default chord against `tests/unit/nvda_core_chords.py`, an
inventory of documented core bindings extracted from the installed NVDA
2026.2 (`tests/unit/gen_core_chords.py` regenerates it). Any future default
that lands on a documented core command fails the suite instead of
shipping.

### The rest of the round

- **AR-001 (P1): a dependency-audit record was false, and got corrected.**
  The 2026-09-09 entry below claimed `uv lock --upgrade` moved nothing
  because "everything was already latest". That was wrong twice over: the
  `==` pins made the command a structural no-op, and all eight pins were
  stale on live PyPI. The record in EVALUATION.md now carries the
  correction, the pyproject ranges are `>=` with the tested resolution in
  `uv.lock`, and the real upgrade was run (pytest 9, mypy 2 and six more).
- **AR-002: mutation testing landed on brf.py** (mutmut 2.5.1, the last
  native-Windows release; 3.x needs `fork()`): 186 mutants, 98.4%
  equivalent-to-killed, and the three survivors mutate type annotations
  only. The run paid for itself immediately: one unused constant removed,
  three unanchored exception-message assertions tightened.
- **P3 wave:** `addonHandler.initTranslation()` per the current developer
  guide, a browseableMessage version-history correction, dead fixture and
  dead constants removed, AR-013 property tests (adapter robustness, BRF
  decode invariants).

---

## 2026-09-12 — finalization: the last two hostile-review fixes

1. **An outdented first list item corrupted the HTML tree.** Nesting was
   baselined on the *shallowest* item, so a first item indented deeper
   than a later one emitted a sublist with no parent `<li>` and pushed
   later items outside the list. Reproduced before the fix; nesting now
   baselines on the first item (`a39931c`).
2. **Exceptions could escape the OCR result callback.** contentRecog
   delivers through `wx.CallAfter`, inside NVDA's main loop; a
   structuring or rendering failure would have propagated into NVDA and
   could abort it. The presentation body is now wrapped, logged and
   announced (`a39931c`).

Dependency freshness was re-checked against live PyPI (nothing moved),
the add-on rebuilt, and the artifact's four modules verified byte-identical
to the repo before being extracted over the installed copy in the owner's
NVDA.

---

## 2026-09-14 — hardening: the braille table stops trusting its config (`4347e3d`)

P1 #22 from the inventory: a `brfTable` setting that named a table NVDA
does not have installed could ride the export-time fallback chain
silently. The configured value is now checked once at plugin load against
`brailleTables.listTables()`; an unknown name logs a warning and resets to
the default, mirroring how NVDA itself treats bad config values. If the
installed set cannot be enumerated, validation degrades to a logged
warning and leaves the value alone. Each table skipped during an export is
now logged too, through an injectable callback so the pure module never
imports NVDA logging. Eleven tests added; 146 total.

---

## 2026-09-16 — GitHub migration (`6b14bfd`, `dbb28ba`, `03b1b2f`)

The repository moved to `github.com/pranam-s/ocr-copilot` (private). The
addon and packaging URLs had pointed at a `pranam-b` placeholder that
would 404; both were corrected. Build junk (caches, generated manifests,
the `.nvda-addon` artifact) was deleted before the push. GitHub Actions is
disabled on the repo by owner decision (no paid CI); every gate runs
locally instead, and the workflows stay in the repo dormant.

---

## 2026-09-18 — public-release readiness pass

- **Author metadata corrected (owner decision):** the author string was
  "Pranam Bhat", which matched neither the git history nor the owner.
  `buildVars.py`, `pyproject.toml` and `docs/PRD.md` now carry
  "Pranam Srivastava"; the packaged manifest was rebuilt and verified to
  carry the corrected name.
- **Dev dependencies refreshed:** `uv lock --upgrade` moves ruff to
  0.16.8 and coverage to 7.16.1; the suite, ruff and mypy re-run green.
- **Zero inline suppressions:** the one `# noqa` in the tree (BLE001 on
  the BRF chain walk) became a named, justified per-module ignore in
  `pyproject.toml`, matching how the NVDA-boundary module already
  documents its relaxations.
- **A latent property-test bug surfaced and was fixed:** the
  probe-defaults strategy could generate the exact one-cell "h" probe it
  excludes by contract; hypothesis drew that example on a fresh run
  (its example database had been cleared in the migration) and the
  strategy now states the exclusion with `assume()`. The production code
  was never wrong.
- **Packaging verified against the repo:** `uv run scons` builds
  `structuredOCR-0.1.1.nvda-addon`; all four modules are byte-identical
  to the working tree, the manifest carries the corrected author and
  URLs, and the archive contains no private files (no docs, tests, or
  spike material).
- **Store-readiness checklist** run against the live NV Access submission
  docs; results recorded in `docs/STATUS.md`, including one real finding:
  NVDA 2026.1/2026.2 are marked experimental in the official
  `nvdaAPIVersions.json`, which makes `beta`/`dev` the required channel
  for a submission tested at 2026.2.

`docs/STATUS.md` remains the honest ledger for open items; EVALUATION.md
carries the measured numbers.
