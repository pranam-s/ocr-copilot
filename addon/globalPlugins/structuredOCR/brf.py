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
# BRF ASCII codepoints (the classic North American .brf character set:
# letters a-j double as digits 1-0 after a number sign, the capital sign
# is ","). On older builds the same call returns raw liblouis dot bytes
# (bit 0 = dot 1 ... bit 7 = dot 8), where BRF ASCII = chr(0x20 + cell).
# We probe at runtime with a single-cell word and pick the right decode.

"""BRF export for reconstructed OCR documents."""

from collections.abc import Callable, Sequence

from .structurer import Document, linearize

# Cell int for the probe word "h": BRF ASCII 'h' is 0x68 (104); the raw
# UEB dot byte for dots 1-2-5 is 19.
_PROBE_WORD = "h"
_BRF_ASCII_H = ord("h")
_DOTS_BYTE_H = 0b00010011  # dots 1,2,5

EncodingName = str
ENCODING_BRF_ASCII: EncodingName = "brf_ascii"
ENCODING_DOTS_BYTE: EncodingName = "dots_byte"

#: Fallback chain for braille tables; the first table that translates wins.
DEFAULT_TABLE_CHAIN: tuple[str, ...] = (
	"en-ueb-g1.ctb",
	"en-us-g1.ctb",
)


def cells_to_brf(cells: Sequence[int], encoding: EncodingName) -> str:
	"""Map liblouis output cells to a BRF ASCII string."""
	out: list[str] = []
	for cell in cells:
		value = int(cell) & 0xFF
		if encoding == ENCODING_BRF_ASCII:
			out.append(chr(value))
		elif encoding == ENCODING_DOTS_BYTE:
			out.append(chr(0x20 + value))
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
) -> tuple[str, str]:
	"""Translate text to BRF using NVDA's bundled liblouis.

	Returns ``(brf_text, table_name)``. Raises the last underlying exception
	when no table in the chain can translate; callers present a graceful
	fallback (see the plugin code).

	Only callable inside the NVDA runtime (imports ``louisHelper`` lazily).
	"""
	if not table_chain:
		msg = "empty braille table chain"
		raise ValueError(msg)
	import louisHelper  # noqa: PLC0415 (NVDA runtime only)

	last_error: Exception | None = None
	for table in table_chain:
		try:
			cells = louisHelper.translate([table], text)[0]
			probe_cells = louisHelper.translate([table], _PROBE_WORD)[0]
		except Exception as exc:  # noqa: BLE001 (walking the chain is the point)
			last_error = exc
			continue
		encoding = detect_cell_encoding(probe_cells)
		return cells_to_brf(cells, encoding), table
	assert last_error is not None  # chain is non-empty; some attempt happened
	raise last_error


def document_to_brf(
	document: Document,
	*,
	table_chain: tuple[str, ...] = DEFAULT_TABLE_CHAIN,
	translate: Callable[[str], tuple[str, str]] | None = None,
) -> tuple[str, str]:
	"""Convert a Document to BRF text via its linearized reading order.

	``translate`` is injectable for tests; by default the NVDA-runtime
	:meth:`translate_to_brf` is used with ``table_chain``.

	Returns ``(brf_text, table_name)``; empty text yields ``("", "")``.
	"""
	text = linearize(document)
	if not text.strip():
		return "", ""
	translator: Callable[[str], tuple[str, str]] = translate or (
		lambda t: translate_to_brf(t, table_chain=table_chain)
	)
	return translator(text)
