# 0006 — Default gestures move to the NVDA+Shift+Control layer

Date: 2026-09-11. Status: Accepted.

## Context

The 0.1.0 defaults (NVDA+Shift+R/W/O/B) shadow live NVDA core commands.
A GlobalPlugin script outranks global commands, so with the add-on
installed those four chords stopped reaching NVDA itself (adversarial
review AR-003, verified against the installed NVDA 2026.2
documentation and `library.zip`):

| Chord | Lost core command (NVDA 2026.2) |
|---|---|
| NVDA+Shift+R | Set row headers (Word and Excel table headers) |
| NVDA+Shift+W | Toggle the magnifier |
| NVDA+Shift+O | Report current object (laptop layout) |
| NVDA+Shift+B | Report battery status |

The readme disclosed only R, and misdescribed it as an Excel-only
"read-only cells" toggle. The 0.1.0 save chord (NVDA+Shift+Control+B)
was free.

## Decision

Every default gesture moves to the NVDA+Shift+Control layer, keeping the
letters, plus S for the save command:

| Gesture | Action |
|---|---|
| NVDA+Shift+Control+R | OCR screen |
| NVDA+Shift+Control+W | OCR foreground window |
| NVDA+Shift+Control+O | OCR configured region |
| NVDA+Shift+Control+B | Copy BRF |
| NVDA+Shift+Control+S | Save BRF file |

Rationale: the layer is unused by NVDA 2026.2 (verified: zero
occurrences of NVDA+Shift+Control+R/W/O/B/S in the installed 2026.2
`userGuide.html`/`keyCommands.html` and in `library.zip` bytecode), it
works in both desktop and laptop key layouts, and keeping R/W/O/B
preserves the 0.1.0 muscle memory — only the Control key is added.

## Guard

`tests/unit/nvda_core_chords.py` holds the documented core gesture
inventory, extracted verbatim from the installed NVDA's documentation
(regenerable via `tests/unit/gen_core_chords.py` after an NVDA
upgrade), and `test_default_gestures_do_not_shadow_core_bindings` fails
if any future default gesture lands on one of those chords.

## Consequences

- Users who never remapped get the four core commands back.
- Users who remapped the 0.1.0 gestures in Input Gestures keep their
  remaps (NVDA binds remaps to the script, not the chord).
- The save chord changes from NVDA+Shift+Control+B to
  NVDA+Shift+Control+S; this is the only muscle-memory break and it is
  called out in the readme and changelog.
