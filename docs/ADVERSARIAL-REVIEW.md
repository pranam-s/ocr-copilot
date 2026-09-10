# Adversarial review — structuredOCR (ocr-copilot)

Reviewer: independent adversarial pass, 2026-09-11 01:55–03:00 IST.
Scope: dependency audit, security, logic/semantics, code health, test
adequacy. Method: full read of every tracked source, test and doc file;
live PyPI queries; NVDA 2026.2 evidence read from the *installed* copy
(`C:\Program Files\NVDA\documentation\en\userGuide.html`,
`changes.html`, and API signatures extracted from `library.zip`
bytecode); current NVDA developer guide and sources on GitHub; targeted
runs of the project's own suite through the project venv. Suspicions
were tested against real evidence; two initial suspicions (uppercase
dots-table "bug", NaN pipeline crash) were **refuted by measurement** and
are recorded under "Verified-good"/AR-013 accordingly. Nothing was
modified except this file.

## Executive summary

| Severity | Count |
|---|---|
| P0 | 0 |
| P1 | 2 |
| P2 | 2 |
| P3 | 10 |

**Verdict.** The four source modules are clean, DRY, honestly commented,
and do what the docs claim; the headline metrics (124 tests, 99.7%
branch coverage, ruff/mypy clean) were re-run and **all verified exact**;
the BRF `chr(0x20+cell)` regression fix is present, correct against the
installed `en-us-brf.dis`, and actively regression-tested. **No P0
correctness or security defect was found.** The two P1s are:

1. a **falsified verification claim** in the audit trail —
   EVALUATION.md/STATUS.md say `uv lock --upgrade` re-resolved
   "identical pins (already at latest)", but every one of the eight
   pinned dev dependencies was already stale at the time (scons 4.11.1
   had been out since 2026-08-27); and
2. **gesture hijacking** — four of the five default gestures
   (NVDA+Shift+R/W/O/B) shadow *current, general* NVDA 2026.2 commands
   ("Set row headers", "Toggle the magnifier", "Report current object"
   laptop layout, "Report battery status"). GlobalPlugin scripts outrank
   global commands, so installing the add-on silently removes those
   commands; the docs disclose one conflict only, and misdescribe it as
   an Excel-only "read-only cells" toggle.

## Findings

| ID | Severity | Category | File:line | Description | Fix direction |
|---|---|---|---|---|---|
| AR-001 | P1 | Docs integrity / audit trail | docs/EVALUATION.md:54, docs/STATUS.md:37-39, commit 614fc64 | "uv lock --upgrade re-resolved identical pins (deps were already at latest)" is false: live PyPI shows all 8 pins stale (AR-002), two released months before the 2026-09-09 audit. The measurement as stated cannot have produced that result. | Re-run `uv lock --upgrade` for real, record actual output, correct EVALUATION/STATUS; never record an unexecuted verification. |
| AR-002 | P2 | Dependencies | pyproject.toml:28-41 | All 8 dev deps pinned below latest (owner bar: latest, no hand-pins): scons 4.10.1→**4.11.1** (2026-08-27), Markdown 3.10→**3.10.3** (2026-07-30), pytest 8.4.2→**9.1.1**, pytest-cov 7.0.0→**7.1.0** (2026-03-21), hypothesis 6.142.4→**6.168.0**, coverage 7.10.7→**7.16.0**, ruff 0.14.5→**0.16.7**, mypy 1.19.0→**2.3.1** (major). | `uv lock --upgrade`; keep resolution in uv.lock rather than `==` hand-pins (or a documented policy for why pins). |
| AR-003 | P1 | Accessibility / security-adjacent UX | addon/globalPlugins/structuredOCR/__init__.py:241-247; readme.md:38-41; docs/STATUS.md:97-98 | Default gestures collide with NVDA 2026.2 built-ins (verified in installed userGuide.html): NVDA+Shift+R = "Set row headers" (Word AND Excel sections), NVDA+Shift+W = "Toggle the magnifier", NVDA+Shift+O = "Report current object" (laptop), NVDA+Shift+B = "Report battery status". GlobalPlugin scripts shadow global commands → these are silently lost. Docs disclose only R, misdescribed as Excel-only "read-only cells" toggle. | Rebind to verified-free gestures; check all five against the current guide; correct readme/STATUS text. |
| AR-004 | P2 | Test adequacy | pyproject.toml (no [tool.mutmut] anywhere) | No mutation testing despite the owner bar (hypothesis exists — good — but mutmut/cosmic-ray absent from deps, config, CI, and docs). See sketch below. | Add mutmut to a `mutation` group; run on pure modules. |
| AR-005 | P3 | NVDA pattern compliance | addon/globalPlugins/structuredOCR/__init__.py:20,34-37 | `_ = gettext.gettext` without `addonHandler.initTranslation()`. Current dev guide: "you must initialize translations at the top of each Python module by calling addonHandler.initTranslation()". Today no locale dirs ship, but the comment claims translations resolve — they never will for this add-on; AGENTS.md's "user-visible strings go through `_`" invariant is hollow without it. | Call `addonHandler.initTranslation()` in the plugin (exists in installed NVDA 2026.2). |
| AR-006 | P3 | Doc accuracy | readme.md:97-98; buildVars.py:34 | "ui.browseableMessage with HTML, introduced in 2026.1" is false: installed changes.html shows browseableMessage introduced 2016.2; `isHtml=True` sanitized by default since 2025.1 (nh3 bumped 0.3.2 in 2026.1). The 2026.1 item is the WebView browse-dialog redesign (ADR-0001 #4908), not the API. | State the real minimum-version driver (WebView dialog) or lower the floor; fix the justification text. |
| AR-007 | P3 | Doc drift | docs/ARCHITECTURE.md:115 | CI referenced as `.github/workflows/unitTests.yml` — file deleted in commit 34795b2 (consolidated into ci.yml). | Update the reference. |
| AR-008 | P3 | Doc accuracy | docs/STATUS.md:99-101 vs brf.py:180-191 | "an invalid [brfTable] value falls back through the chain at export time (logged)" — a successful per-table fallback is silent; logging happens only when the entire chain fails (`log.exception` in `__init__.py:181`). | Either log the fallback in `translate_to_brf` (debug/info per skipped table) or fix the STATUS wording. |
| AR-009 | P3 | Dead code | tests/unit/fixtures/empty.json | Referenced by no test (`grep -rn '"empty"' tests/` → nothing). Dead fixture. | Delete, or use it in the adapter tests. |
| AR-010 | P3 | Code health | addon/globalPlugins/structuredOCR/__init__.py:59 | `except Exception:  # pragma: no cover - defensive` — the branch IS covered: `test_register_config_survives_broken_spec` (tests/unit/test_plugin.py:250-261) drives it. The pragma excludes a tested path and its justification is stale. | Remove the pragma. |
| AR-011 | P3 | Packaging drift | structuredOCR-0.1.0.nvda-addon (mtime 01:19) vs commit 614fc64 (01:22) | The repo artifact and the deployed `%APPDATA%\nvda\addons\structuredOCR\doc\en\readme.md` (5042 B, 23:06) predate the readme refresh — the installed add-on's help lacks the final docs (e.g. nested-list bullet). Code inside is current (verified identical, 4/4 modules). | Rebuild + redeploy before release. |
| AR-012 | P3 | Repo hygiene | LICENSE vs COPYING.txt | Both tracked, byte-identical except a trailing newline. pyproject `license-files` uses COPYING.txt (template convention). | Drop the duplicate. |
| AR-013 | P3 | Test adequacy (property gaps) | structurer.py:51-55, tests/unit/test_structurer.py | `_to_float` accepts `"nan"`/`"inf"` strings (measured: adapter passes them through). Current pipeline degrades gracefully in the cases I tried (median-of-3 sorts NaN last; poisoned word is filtered), but the median/NaN interaction is order-dependent semantics. Adapter robustness (garbage keys, NaN/inf geometry, deep nesting) and BRF decode invariants have no property tests; structurer has only 3 (with fixed wrappers). | Hypothesis: generated OCR dicts → invariant "no exception, output tokens ⊆ input tokens"; generated cell lists 0-255 → "dots_byte decode == dis-table lookup". |
| AR-014 | P3 | CI versions | .github/workflows/ci.yml:17,52,87 | `astral-sh/setup-uv@v10.0.1` exact pin; latest is v10.1.0 (released 2026-09-10 — current when "verified" on 09-09, stale now). checkout@v7 / upload-artifact@v7 are latest majors (verified). | Track the major tag or bump. |

### AR-004 mutation-testing config sketch

```toml
# pyproject.toml
[dependency-groups]
mutation = ["mutmut>=3"]

[tool.mutmut]
paths_to_mutate = [
    "addon/globalPlugins/structuredOCR/structurer.py",
    "addon/globalPlugins/structuredOCR/renderer.py",
    "addon/globalPlugins/structuredOCR/brf.py",
]
# also viable: the plugin glue — conftest's fake NVDA modules make it
# headlessly testable, at ~3x runtime cost
tests_dir = ["tests"]
```

Run: `uv run mutmut run` (mutmut 3.x discovers the pytest runner itself;
keep `--cov` out of `addopts` for speed, or override runner to
`python -m pytest -x -q`). Highest-value targets: `Tuning` threshold
comparisons, `_parse_list_marker` regex alternatives, the
`detect_cell_encoding` boundary values (19/104), `_join_paragraph`
hyphen regex. CI: nightly job, non-gating.

## Verified-good (evidence-backed)

- **Claims re-run and exact:** `uv run pytest --cov --cov-branch` →
  **124 passed in 1.46 s**, branch coverage **99.7%**, 0 missed lines;
  residue is exactly the two documented match-statement fall-throughs
  (renderer 97→88, structurer 655→643) — EVALUATION.md's table matches
  the actual output line for line. `uv run ruff check .` +
  `ruff format --check` + `uv run mypy` → all clean. Tree clean, build
  artifacts properly gitignored.
- **The BRF dots regression is fixed and actively tested.** The
  `chr(0x20 + cell)` bug is replaced by the verbatim
  `en-us-brf.dis` table; `test_brf_dots_table_matches_dis_file_on_this_machine`
  is **not skipped on this machine** (suite green with NVDA installed),
  and I independently verified the installed file maps `display H 125`
  (uppercase is correct for this display table — my initial "uppercase
  bug" suspicion was refuted by the file itself). All 64 six-dot cells
  are covered and unique (`test_brf_dots_table_covers_all_6dot_cells`);
  dots 1-2-5→`H` is directly asserted.
- **NVDA API usage matches installed NVDA 2026.2 exactly** (signatures
  extracted from `library.zip` bytecode):
  `RecogImageInfo.createFromRecognizer(screenLeft, screenTop, screenWidth, screenHeight, recognizer)`
  — plugin's argument order correct; `UwpOcr.recognize(pixels, imgInfo,
  onResult)` correct; `screenBitmap.ScreenBitmap`/`captureImage` exist;
  `louisHelper.translate` returns the 4-tuple the fake models (cells
  first; corroborated by `spike/report.txt` LOUIS-RESULT);
  `ui.browseableMessage(message, title, isHtml, closeButton,
  copyButton, sanitizeHtmlFunc)` matches current master source.
- **Security posture is sound.** OCR text is `html.escape`d per cell
  and NVDA's nh3 sanitization (default since 2025.1, floor is 2026.1)
  is defense-in-depth — no HTML injection path. The speech path
  (`ui.message`) is plain text; NVDA speech has no text-interpreted
  control sequences, so a hostile document cannot inject speech
  commands. BRF goes only to clipboard or a user-chosen save dialog; no
  path traversal or secret handling exists. Exception paths in the glue
  are guarded; script dispatch is NVDA-guarded — no NVDA-crash vector
  found.
- **NaN robustness (refuted suspicion):** a `"nan"` coordinate passes
  `words_from_ocr_lines`, but the pipeline still degrades gracefully
  (poisoned word filtered or page honestly empty) in the cases tested —
  hardening suggestion only (AR-013), not a bug.
- **Code health:** no dead code in the four source modules (except
  AR-009/AR-010); comments are load-bearing and accurate (one exception:
  AR-005's translation comment); naming consistent; structure engine
  stays pure-Python per AGENTS.md invariant; DRY/YAGNI respected
  (config-spec, table chain, and QA strings all single-sourced).
- **Error paths are tested and announced:** recognition failure, empty
  result, unusable region, start failure, clipboard refusal, file-write
  failure, table-chain exhaustion, broken config spec — each has a test
  asserting the user-facing announcement.
- **Docs honesty (beyond the two AR-001/AR-006/AR-008 slips):**
  STATUS/EVALUATION disclose unverified braille hardware, unexecuted
  remote CI, synthetic test corpus, heuristic limits; ADR-0003's
  amendment documents the historical dots bug accurately, including
  that no real build has ever emitted dot bytes.
- **Deployed add-on code matches the repo** (all four modules
  byte-identical to `%APPDATA%\nvda\addons\structuredOCR`).

## Appendix — commands run

- `bash /c/Users/Admin/Documents/Test/tools/preflight-heavy.sh 1500` (OK)
- `uv run pytest --cov --cov-branch --cov-report=term-missing -q`
- `uv run ruff check . && uv run ruff format --check . && uv run mypy`
- targeted `uv run python` probes (NaN adapter/pipeline behavior)
- local evidence greps: installed NVDA `userGuide.html`/`changes.html`,
  `library.zip` bytecode signature extraction, dis-file inspection,
  deployed-copy diff
- live web: PyPI JSON for all 8 pinned packages; NVDA master
  `source/ui.py`; NVDA developer guide (download.nvaccess.org);
  actions/checkout, actions/upload-artifact, astral-sh/setup-uv latest
  releases
