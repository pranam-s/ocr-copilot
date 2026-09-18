# Unit tests for the BRF exporter (pure core + faked louisHelper).

from pathlib import Path

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st
from structuredOCR import brf
from structuredOCR.structurer import Document, Paragraph


class FakeLouisHelper:
	"""louisHelper stand-in parameterized by the cell convention it fakes."""

	def __init__(self, cells_by_text=None, fail_tables=()):
		self.calls: list[tuple[list[str], str]] = []
		self.cells_by_text = cells_by_text or {}
		self.fail_tables = set(fail_tables)

	def translate(self, table, text):
		self.calls.append((table, text))
		if table[0] in self.fail_tables:
			raise RuntimeError(f"table {table[0]} unavailable")
		cells = self.cells_by_text.get(text)
		if cells is None:
			# Default: BRF-ASCII style like NVDA 2026.x (liblouis 3.37).
			cells = [ord(c) for c in text]
		return (cells, [], [], None)


def test_cells_to_brf_brf_ascii_encoding():
	assert brf.cells_to_brf([44, 104, 105], brf.ENCODING_BRF_ASCII) == ",hi"


def test_cells_to_brf_dots_byte_encoding():
	# Dots decoded via the en-us-brf.dis table: dots 125 -> 'H', dot 1 -> 'A'.
	assert brf.cells_to_brf([19, 1], brf.ENCODING_DOTS_BYTE) == "HA"


def test_cells_to_brf_dots_byte_hello_word():
	# "Hello" in UEB g1: capital sign (dots 6), then h e l l o.
	cells = [32, 19, 17, 7, 7, 21]
	assert brf.cells_to_brf(cells, brf.ENCODING_DOTS_BYTE) == ",HELLO"


def test_cells_to_brf_dots_byte_rejects_8dot_cells():
	# Dots 7-8 have no 6-dot BRF character; corrupting silently is worse
	# than failing loudly (the plugin announces translation failure).
	with pytest.raises(ValueError, match=r"^cell \d+ uses dots 7-8"):
		brf.cells_to_brf([64], brf.ENCODING_DOTS_BYTE)


def test_brf_dots_table_covers_all_6dot_cells():
	# The embedded table must be a complete, unique 6-dot map.
	assert sorted(brf._BRF_FROM_DOTS) == list(range(64))


def test_brf_dots_table_matches_dis_file_on_this_machine():
	# When NVDA's bundled en-us-brf.dis is present (owner's machine, not
	# CI), the embedded table must be identical to it, row for row.
	dis_path = Path(r"C:\Program Files\NVDA\louis\tables\en-us-brf.dis")
	if not dis_path.is_file():
		pytest.skip("NVDA liblouis tables not installed on this machine")
	embedded = dict(brf._BRF_FROM_DOTS)
	from_disk: dict[int, str] = {}
	for raw in dis_path.read_text(encoding="utf-8").splitlines():
		parts = raw.split()
		if len(parts) != 3 or parts[0] != "display":
			continue
		char, dots = parts[1], parts[2]
		value = 0 if dots == "0" else sum(1 << (int(d) - 1) for d in dots)
		char = {"\\s": " ", "\\\\": "\\"}.get(char, char)  # liblouis escapes
		from_disk[value] = char
	assert from_disk == embedded


def test_cells_to_brf_masks_high_bits():
	assert brf.cells_to_brf([0x8068], brf.ENCODING_BRF_ASCII) == "h"


def test_cells_to_brf_unknown_encoding_raises():
	with pytest.raises(ValueError, match=r"^unknown cell encoding"):
		brf.cells_to_brf([1], "nonsense")


@pytest.mark.parametrize(
	("probe", "expected"),
	[
		([104], "brf_ascii"),  # 'h' as BRF ASCII (NVDA 2026.x)
		([19], "dots_byte"),  # raw dots 125 (documented liblouis form)
		([], "dots_byte"),  # empty probe: conservative default
		([104, 19], "dots_byte"),  # multi-cell probe: undecidable
		([0x8068], "brf_ascii"),  # dotsIO flag stripped before compare
	],
)
def test_detect_cell_encoding(probe, expected):
	assert brf.detect_cell_encoding(probe) == expected


def test_translate_to_brf_uses_runtime_encoding_probe(monkeypatch):
	fake = FakeLouisHelper()
	monkeypatch.setitem(__import__("sys").modules, "louisHelper", fake)
	text, table = brf.translate_to_brf("Hi")
	assert (text, table) == ("Hi", "en-ueb-g1.ctb")
	assert fake.calls[0] == (["en-ueb-g1.ctb"], "Hi")


def test_translate_to_brf_dots_byte_runtime(monkeypatch):
	# Older liblouis: 'h' probe returns raw dot byte 19.
	def translate(table, text):
		if text == "h":
			return ([19], [], [], None)
		return ([32, 19, 17], [], [], None)  # cap sign + h + e as dot bytes

	fake = type("L", (), {"translate": staticmethod(translate)})()
	monkeypatch.setitem(__import__("sys").modules, "louisHelper", fake)
	text, table = brf.translate_to_brf("He")
	# 32 (dots 6, capital sign) -> ',', 19 (dots 125) -> 'H', 17 (dots 15) -> 'E'
	assert text == ",HE"
	assert table == "en-ueb-g1.ctb"


def test_translate_to_brf_falls_back_to_next_table(monkeypatch):
	fake = FakeLouisHelper(fail_tables=("en-ueb-g1.ctb",))
	monkeypatch.setitem(__import__("sys").modules, "louisHelper", fake)
	_table, table = brf.translate_to_brf("h")
	assert table == "en-us-g1.ctb"


def test_translate_to_brf_reports_skip_then_falls_through(monkeypatch):
	fake = FakeLouisHelper(fail_tables=("en-ueb-g1.ctb",))
	monkeypatch.setitem(__import__("sys").modules, "louisHelper", fake)
	skipped: list[tuple[str, Exception]] = []
	_text, table = brf.translate_to_brf("h", on_table_skip=lambda t, e: skipped.append((t, e)))
	assert table == "en-us-g1.ctb"
	assert [(t, str(e)) for t, e in skipped] == [
		("en-ueb-g1.ctb", "table en-ueb-g1.ctb unavailable"),
	]


def test_translate_to_brf_reports_every_table_before_chain_exhaustion(monkeypatch):
	chain = ("en-ueb-g1.ctb", "en-us-g1.ctb", "custom.ctb")
	fake = FakeLouisHelper(fail_tables=chain)
	monkeypatch.setitem(__import__("sys").modules, "louisHelper", fake)
	skipped: list[tuple[str, Exception]] = []
	with pytest.raises(RuntimeError, match="custom.ctb"):
		brf.translate_to_brf("h", table_chain=chain, on_table_skip=lambda t, e: skipped.append((t, e)))
	assert [t for t, _e in skipped] == list(chain)
	assert all(isinstance(e, RuntimeError) for _t, e in skipped)


def test_document_to_brf_reports_skips_through_default_translator(monkeypatch):
	# The default translator lambda must forward the callback to
	# translate_to_brf, so skips surface even without an injected translator.
	fake = FakeLouisHelper(fail_tables=("custom.ctb",))
	monkeypatch.setitem(__import__("sys").modules, "louisHelper", fake)
	skipped: list[tuple[str, Exception]] = []
	doc = Document(blocks=(Paragraph("Hello"),), word_count=1)
	text, table = brf.document_to_brf(
		doc,
		table_chain=("custom.ctb", "en-ueb-g1.ctb"),
		on_table_skip=lambda t, e: skipped.append((t, e)),
	)
	assert (text, table) == ("Hello", "en-ueb-g1.ctb")
	assert [t for t, _e in skipped] == ["custom.ctb"]


def test_translate_to_brf_raises_after_chain_exhausted(monkeypatch):
	fake = FakeLouisHelper(fail_tables=("en-ueb-g1.ctb", "en-us-g1.ctb", "custom.ctb"))
	monkeypatch.setitem(__import__("sys").modules, "louisHelper", fake)
	with pytest.raises(RuntimeError, match="custom.ctb"):
		brf.translate_to_brf("h", table_chain=("en-ueb-g1.ctb", "en-us-g1.ctb", "custom.ctb"))


def test_translate_to_brf_empty_chain():
	with pytest.raises(ValueError, match=r"^empty braille table chain$"):
		brf.translate_to_brf("h", table_chain=())


def test_document_to_brf_empty_document():
	assert brf.document_to_brf(Document(blocks=(), word_count=0)) == ("", "")


def test_document_to_brf_uses_linearized_text(monkeypatch):
	seen: list[str] = []

	def fake_translate(text):
		seen.append(text)
		return text.upper(), "fake.ctb"

	doc = Document(blocks=(Paragraph("Hello world"),), word_count=2)
	text, table = brf.document_to_brf(doc, translate=fake_translate)
	assert seen == ["Hello world"]
	assert (text, table) == ("HELLO WORLD", "fake.ctb")


def test_document_to_brf_default_chain_passed(monkeypatch):
	captured: dict = {}

	def fake_translate(text, **kwargs):
		captured["text"] = text
		captured["chain"] = kwargs.get("table_chain")
		return text, "en-ueb-g1.ctb"

	monkeypatch.setattr(brf, "translate_to_brf", fake_translate)
	doc = Document(blocks=(Paragraph("Hello"),), word_count=1)
	brf.document_to_brf(doc, table_chain=("custom.ctb",))
	# The default translator lambda closes over the requested chain.
	assert captured["text"] == "Hello"
	assert captured["chain"] == ("custom.ctb",)


def test_golden_brf_from_measured_liblouis_cells(monkeypatch):
	# Golden: the cell sequence here was measured live from NVDA 2026.2's
	# liblouis 3.37.0 for en-ueb-g1.ctb (ADR-0003 / spike probe), i.e.
	# real BRF ASCII: ",hello world #abc" for "Hello world 123".
	measured = [44, 104, 101, 108, 108, 111, 32, 119, 111, 114, 108, 100, 32, 35, 97, 98, 99]
	fake = FakeLouisHelper(cells_by_text={"Hello world 123": measured})
	monkeypatch.setitem(__import__("sys").modules, "louisHelper", fake)
	doc = Document(blocks=(Paragraph("Hello world 123"),), word_count=3)
	brf_text, table = brf.document_to_brf(doc)
	assert (brf_text, table) == (",hello world #abc", "en-ueb-g1.ctb")


class TestBrfDecodeProperties:
	"""AR-013: decode invariants over arbitrary cell sequences."""

	@settings(max_examples=200, deadline=None)
	@given(st.lists(st.integers(min_value=0, max_value=63), max_size=64))
	def test_dots_byte_decode_matches_dis_table_for_all_six_dot_cells(self, cells):
		expected = "".join(brf._BRF_FROM_DOTS[c] for c in cells)
		assert brf.cells_to_brf(cells, brf.ENCODING_DOTS_BYTE) == expected

	@settings(max_examples=100, deadline=None)
	@given(st.lists(st.integers(min_value=64, max_value=255), min_size=1, max_size=16))
	def test_dots_byte_decode_raises_on_any_dots_7_8_cell(self, cells):
		with pytest.raises(ValueError, match="dots 7-8"):
			brf.cells_to_brf(cells, brf.ENCODING_DOTS_BYTE)

	@settings(max_examples=100, deadline=None)
	@given(st.lists(st.integers(min_value=0, max_value=255), max_size=64))
	def test_brf_ascii_decode_is_chr_for_every_byte(self, cells):
		assert brf.cells_to_brf(cells, brf.ENCODING_BRF_ASCII) == "".join(chr(c) for c in cells)

	@settings(max_examples=100, deadline=None)
	@given(cell=st.integers(min_value=0, max_value=255))
	def test_probe_detects_brf_ascii_only_for_h(self, cell):
		expected = brf.ENCODING_BRF_ASCII if cell == brf._BRF_ASCII_H else brf.ENCODING_DOTS_BYTE
		assert brf.detect_cell_encoding([cell]) == expected

	@settings(max_examples=50, deadline=None)
	@given(cells=st.lists(st.integers(min_value=0, max_value=255), min_size=0, max_size=3))
	def test_probe_defaults_to_dots_byte_on_any_non_single_cell(self, cells):
		# The strategy's only input outside the property's domain is the
		# probe match itself, [104]: a one-cell "h" classifies as
		# brf_ascii (exhaustively covered by
		# test_probe_detects_brf_ascii_only_for_h). Everything else must
		# default conservatively to dots_byte.
		assume(cells != [brf._BRF_ASCII_H])
		assert brf.detect_cell_encoding(cells) == brf.ENCODING_DOTS_BYTE
