# Deferred ideas

Things worth doing that are deliberately not in the current release.
Each entry says why it waits. Nothing here is promised.

## Product

- **Add-on store submission.** The gates that matter are recorded in
  `docs/STATUS.md` (store checklist). Waits on: 2–3 blind testers
  signing off on the reading experience, the repo going public, and a
  channel decision (NV Access marks the 2026.x API versions
  experimental, which pushes a 2026.2-tested submission to beta/dev).
- **Cloud/AI tier (v2).** Same gesture, optional backend: Mistral OCR
  for capture quality and an LLM pass for structure on documents the
  heuristics mangle. Waits because v0.1 is deliberately deterministic,
  offline and store-policy-simple; a networked tier needs its own
  privacy story and validation.
- **Handwriting and math OCR.** Nemeth output is the interesting half;
  liblouis math tables are not there yet. Revisit when the braille-math
  groundwork (tracked in the owner's research notes) matures.
- **Continuous OCR mode.** Live re-capture of a region. LION exists for
  this unstructured; doing it structured is interesting but changes the
  add-on from on-demand to ambient, with real performance questions.
- **Column-by-column reading of multi-column pages.** Currently
  band-by-band. Real column detection needs page geometry the OCR boxes
  only hint at; worth a spike against real magazine scans.
- **Nested tables beyond two levels.** Detected tables are flat grid
  reconstructions; deeply nested layouts approximate badly and the QA
  summary says so.

## Engineering

- **Real-scan test corpus.** The property tests and five golden fixtures
  carry real capture geometry, but a larger corpus of messy real scans
  (forms, magazines, handwriting-adjacent prints) would harden the
  heuristics and measure precision/recall honestly. v1.1 work.
- **Mutation testing for structurer/renderer.** Both use `match`
  statements, which mutmut 2.x cannot parse on Windows; mutmut 3.x needs
  `fork()` (WSL or Linux). The tooling path is recorded in
  `pyproject.toml`; `brf.py` is covered meanwhile.
- **Braille hardware verification.** Both cell-encoding conventions are
  correct by table and measurement, but no refreshable display has
  consumed an export. One session with a display closes this.
- **Translations.** The template ships Crowdin support for `.po` and
  docs; there are no locale dirs yet. The pure module's QA strings are
  English-only by design (no gettext plumbing in pure code), so i18n
  starts with a decision about that split.
- **Real screenshots for the docs.** The readme intentionally ships no
  images; capture real NVDA browse-mode screenshots later rather than
  faking one now.

## Release engineering

- **Remote CI.** Actions are disabled on the repo by owner decision (no
  paid CI). The workflows are dormant in-repo; a self-hosted runner is
  the zero-cost option if the owner wants remote enforcement back.
