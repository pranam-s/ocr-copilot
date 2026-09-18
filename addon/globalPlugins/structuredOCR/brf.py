# brf.py — BRF (Braille Ready Format) export of reconstructed documents.
#
# Split in two halves:
# - a pure core (cell encoding detection and mapping) that is unit-tested
#   headlessly; and
# - a thin NVDA-runtime wrapper that imports louisHelper lazily, so the
#   pure core never depends on NVDA.
#
# Encoding note (verified empirically on NVDA 2026.2, liblouis 3.37.0 —
# see docs/adr/0003-brf-cell-encoding.md and spike/probe_louis*.py):
# louisHelper.translate() returns ints that on current builds are already
# BRF ASCII codepoints (the classic North American .brf character set).
# If a build ever returns raw liblouis dot bytes instead (bit 0 = dot 1
# ... bit 6 = dot 6), cells are decoded through the dots→character table
# of liblouis's own ``en-us-brf.dis`` BRF display table (bundled with
# NVDA), not through an arithmetic formula — the historical
# ``chr(0x20 + cell)`` guess was wrong for letters (dots 1-2-5 is 'H',
# not '3'; amended in ADR-0003). We probe at runtime with a single-cell
# word and pick the right decode.

"""BRF export for reconstructed OCR documents."""

from collections.abc import Callable, Mapping, Sequence

from .structurer import Document, linearize

# Cell int for the probe word "h": BRF ASCII 'h' is 0x68 (104); a raw
# UEB dot byte for dots 1-2-5 would be 19. Only the 104 comparison is
# load-bearing: everything else conservatively classifies as dots_byte.
_PROBE_WORD = "h"
_BRF_ASCII_H = ord("h")

EncodingName = str
ENCODING_BRF_ASCII: EncodingName = "brf_ascii"
ENCODING_DOTS_BYTE: EncodingName = "dots_byte"

#: Fallback chain for braille tables; the first table that translates wins.
DEFAULT_TABLE_CHAIN: tuple[str, ...] = (
	"en-ueb-g1.ctb",
	"en-us-g1.ctb",
)

# Verbatim dots→character rows of liblouis's ``en-us-brf.dis`` (the BRF
# display table bundled with NVDA and upstream liblouis), in file order.
# Each pair is (dots as written in the .dis file, character); the numeric
# cell value (dot 1 = 1 … dot 6 = 32) is computed by _dots(), so this
# table can be diffed against the .dis file by eye.
_BRF_DOTS_ROWS: tuple[tuple[str, str], ...] = (
	("", " "),  # display \s 0
	("1", "A"),
	("12", "B"),
	("14", "C"),
	("145", "D"),
	("15", "E"),
	("124", "F"),
	("1245", "G"),
	("125", "H"),
	("24", "I"),
	("245", "J"),
	("13", "K"),
	("123", "L"),
	("134", "M"),
	("1345", "N"),
	("135", "O"),
	("1234", "P"),
	("12345", "Q"),
	("1235", "R"),
	("234", "S"),
	("2345", "T"),
	("136", "U"),
	("1236", "V"),
	("2456", "W"),
	("1346", "X"),
	("13456", "Y"),
	("1356", "Z"),
	("356", "0"),
	("2", "1"),
	("23", "2"),
	("25", "3"),
	("256", "4"),
	("26", "5"),
	("235", "6"),
	("2356", "7"),
	("236", "8"),
	("35", "9"),
	("3", "'"),
	("4", "@"),
	("5", '"'),
	("6", ","),
	("16", "*"),
	("34", "/"),
	("36", "-"),
	("45", "^"),
	("46", "."),
	("56", ";"),
	("126", "<"),
	("146", "%"),
	("156", ":"),
	("246", "["),
	("345", ">"),
	("346", "+"),
	("456", "_"),
	("1246", "$"),
	("1256", "\\"),
	("1456", "?"),
	("2346", "!"),
	("3456", "#"),
	("12346", "&"),
	("12356", "("),
	("12456", "]"),
	("23456", ")"),
	("123456", "="),
)


def _dots(dots: str) -> int:
	"""Numeric cell value for a .dis-style dots string ("125" → 19)."""
	return sum(1 << (int(d) - 1) for d in dots)


_BRF_FROM_DOTS: Mapping[int, str] = {_dots(d): ch for d, ch in _BRF_DOTS_ROWS}


def cells_to_brf(cells: Sequence[int], encoding: EncodingName) -> str:
	"""Map liblouis output cells to a BRF ASCII string.

	In ``dots_byte`` mode a cell with dots 7-8 set has no 6-dot BRF
	character; that raises rather than silently corrupting the export.
	"""
	out: list[str] = []
	for cell in cells:
		value = int(cell) & 0xFF
		if encoding == ENCODING_BRF_ASCII:
			out.append(chr(value))
		elif encoding == ENCODING_DOTS_BYTE:
			char = _BRF_FROM_DOTS.get(value)
			if char is None:
				msg = f"cell {value} uses dots 7-8; not representable in 6-dot BRF"
				raise ValueError(msg)
			out.append(char)
		else:
			msg = f"unknown cell encoding: {encoding!r}"
			raise ValueError(msg)
	return "".join(out)


def detect_cell_encoding(probe_cells: Sequence[int]) -> EncodingName:
	"""Classify the cell convention from a probe translation of "h".

	``probe_cells`` is the cell sequence louisHelper.translate returned for
	the one-letter word "h". Empty or ambiguous probes conservatively
	default to ``dots_byte`` (the documented liblouis convention).
	"""
	if len(probe_cells) != 1:
		return ENCODING_DOTS_BYTE
	cell = int(probe_cells[0]) & 0xFF
	if cell == _BRF_ASCII_H:
		return ENCODING_BRF_ASCII
	return ENCODING_DOTS_BYTE


def translate_to_brf(
	text: str,
	*,
	table_chain: tuple[str, ...] = DEFAULT_TABLE_CHAIN,
	on_table_skip: Callable[[str, Exception], None] | None = None,
) -> tuple[str, str]:
	"""Translate text to BRF using NVDA's bundled liblouis.

	Returns ``(brf_text, table_name)``. Raises the last underlying exception
	when no table in the chain can translate; callers present a graceful
	fallback (see the plugin code).

	``on_table_skip`` is called with ``(table_name, exception)`` for every
	table that fails, so callers can log per-table skips; it is a callback
	precisely so this pure module never imports NVDA logging.

	Only callable inside the NVDA runtime (imports ``louisHelper`` lazily).
	"""
	if not table_chain:
		msg = "empty braille table chain"
		raise ValueError(msg)
	import louisHelper

	last_error: Exception | None = None
	for table in table_chain:
		try:
			cells = louisHelper.translate([table], text)[0]
			probe_cells = louisHelper.translate([table], _PROBE_WORD)[0]
		except Exception as exc:
			# Walking the chain is the point: one failing table must not
			# abort the walk, so the error is handed to the callback and
			# only re-raised if every table failed. BLE001 is a named
			# per-module relaxation in pyproject.toml.
			last_error = exc
			if on_table_skip is not None:
				on_table_skip(table, exc)
			continue
		encoding = detect_cell_encoding(probe_cells)
		return cells_to_brf(cells, encoding), table
	assert last_error is not None  # chain is non-empty; some attempt happened
	raise last_error


def document_to_brf(
	document: Document,
	*,
	table_chain: tuple[str, ...] = DEFAULT_TABLE_CHAIN,
	on_table_skip: Callable[[str, Exception], None] | None = None,
	translate: Callable[[str], tuple[str, str]] | None = None,
) -> tuple[str, str]:
	"""Convert a Document to BRF text via its linearized reading order.

	``translate`` is injectable for tests; by default the NVDA-runtime
	:meth:`translate_to_brf` is used with ``table_chain`` and
	``on_table_skip`` (see :meth:`translate_to_brf` for the callback contract).

	Returns ``(brf_text, table_name)``; empty text yields ``("", "")``.
	"""
	text = linearize(document)
	if not text.strip():
		return "", ""
	translator: Callable[[str], tuple[str, str]] = translate or (
		lambda t: translate_to_brf(
			t,
			table_chain=table_chain,
			on_table_skip=on_table_skip,
		)
	)
	return translator(text)
