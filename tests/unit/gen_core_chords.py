# One-shot generator for tests/unit/nvda_core_chords.py.
#
# Reads the documentation of the installed NVDA this add-on targets and
# writes the verbatim inventory of documented core NVDA gestures, which
# test_plugin.py uses to assert the add-on's default gestures never
# shadow a core command. Kept in the tree (not run by the suite) so the
# next NVDA upgrade can refresh the inventory with one command:
#
#   uv run python tests/unit/gen_core_chords.py
#
# "C:/Program Files/NVDA" is the standard install location on Windows;
# override with NVDA_DOC_DIR when NVDA lives elsewhere.

import html
import os
import re
from pathlib import Path

DOC_DIR = Path(os.environ.get("NVDA_DOC_DIR", "C:/Program Files/NVDA/documentation/en"))
OUT = Path(__file__).parent / "nvda_core_chords.py"

PROVENANCE = """# The documented core NVDA gesture inventory for the NVDA version this
# add-on targets, extracted verbatim from the installed copy's
# documentation (userGuide.html + keyCommands.html). GlobalPlugin scripts
# outrank global commands, so an add-on default gesture that appears here
# silently removes a core NVDA command for every user who has not
# remapped it. tests/unit/test_plugin.py asserts this add-on's defaults
# never collide with this set.
#
# Regenerate after an NVDA upgrade:  uv run python tests/unit/gen_core_chords.py

"""


def documented_chords(doc_dir: Path) -> set[str]:
	chords: set[str] = set()
	for name in ("userGuide.html", "keyCommands.html"):
		src = (doc_dir / name).read_text(encoding="utf-8")
		text = html.unescape(re.sub(r"<[^>]+>", " ", src))
		chords.update(t.lower() for t in re.findall(r"\bNVDA(?:\+[A-Za-z0-9]+)+\b", text))
	return chords


def main() -> None:
	chords = documented_chords(DOC_DIR)
	lines = [PROVENANCE, "DOCUMENTED_NVDA_CORE_CHORDS = frozenset({"]
	lines += [f'\t"{chord}",' for chord in sorted(chords)]
	lines.append("})\n")
	OUT.write_text("\n".join(lines), encoding="utf-8", newline="\n")
	print(f"wrote {OUT} ({len(chords)} chords)")


if __name__ == "__main__":
	main()
