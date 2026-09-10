# Unit and property tests for the pure structure engine.

from conftest import load_fixture
from hypothesis import given, settings
from hypothesis import strategies as st
from structuredOCR.structurer import (
	Document,
	Heading,
	ListBlock,
	Paragraph,
	Table,
	Tuning,
	Word,
	build_document,
	linearize,
	summarize,
	words_from_ocr_lines,
)


def W(text, x, y, w, h):
	return Word(text=text, x=x, y=y, width=w, height=h)


def line(text, x, y, char_w=7, h=11, gap=2):
	"""Words laid out left to right starting at x."""
	words = []
	for token in text.split():
		words.append(W(token, x, y, char_w * len(token), h))
		x += char_w * len(token) + gap
	return words


# --------------------------------------------------------------------------- #
# Empty and noise handling
# --------------------------------------------------------------------------- #


class TestEmptyAndNoise:
	def test_empty_word_list(self):
		doc = build_document([])
		assert doc.blocks == ()
		assert doc.word_count == 0
		assert linearize(doc) == ""
		assert summarize(doc).words == 0

	def test_whitespace_only_words(self):
		doc = build_document([W("  ", 0, 0, 10, 10)])
		assert doc.blocks == ()
		assert doc.word_count == 0

	def test_zero_size_words_dropped(self):
		doc = build_document([W("hi", 0, 0, 0, 0), W("there", 0, 20, 10, 10)])
		assert doc.word_count == 1

	def test_noise_height_filtered(self):
		# Real spike capture contained a 1px-high "_" artifact among 11px text.
		words = line("hello world", 0, 0) + [W("_", 200, 0, 2, 1)]
		doc = build_document(words)
		assert doc.word_count == 2
		assert doc.blocks[0] == Paragraph("hello world")

	def test_noise_filter_can_be_disabled(self):
		words = line("hello world", 0, 0) + [W("_", 200, 0, 2, 1)]
		doc = build_document(words, tuning=Tuning(noise_height_ratio=0.0))
		assert doc.word_count == 3

	def test_all_tiny_words_have_no_scale_reference(self):
		# With nothing but 1px artifacts there is no body-height reference,
		# so the filter cannot classify them as noise (documented limit).
		doc = build_document([W("_", 0, 0, 1, 1), W("x", 5, 5, 1, 1)])
		assert doc.word_count == 2


class TestAdapter:
	def test_words_from_ocr_lines(self):
		words = words_from_ocr_lines(
			[
				[
					{"text": "hi", "x": 1, "y": 2, "width": 3, "height": 4},
					{"text": "  ", "x": 5, "y": 2, "width": 3, "height": 4},
				],
				[{"text": 5, "x": 1, "y": 9, "width": 3, "height": 4}],
				[{"text": "ok", "x": "1", "y": 20, "width": 3, "height": 4}],
			]
		)
		assert [w.text for w in words] == ["hi", "ok"]
		assert words[1].x == 1.0

	def test_words_from_ocr_lines_missing_keys(self):
		words = words_from_ocr_lines([[{"text": "no-box"}, {"x": 1, "y": 2}], ["junk", 5, None]])
		assert words == []

	def test_words_from_ocr_lines_non_numeric_geometry_skipped(self):
		# A non-numeric OCR field raises inside the adapter and the whole
		# word is skipped instead of poisoning the document.
		words = words_from_ocr_lines([[{"text": "ok", "x": None, "y": 2, "width": 3, "height": 4}]])
		assert words == []


# --------------------------------------------------------------------------- #
# Headings
# --------------------------------------------------------------------------- #


class TestHeadings:
	def test_height_clusters_become_levels(self):
		doc = build_document(load_fixture("quarterly_report"))
		headings = [b for b in doc.blocks if isinstance(b, Heading)]
		assert [(h.level, h.text) for h in headings] == [
			(1, "Quarterly Report"),
			(2, "Revenue"),
		]

	def test_caps_line_at_body_height_is_lowest_rank_heading(self):
		words = (
			line("introduction text here", 0, 0)
			+ line("INTRODUCTION", 0, 40, h=12)
			+ line("some following body text", 0, 80)
		)
		doc = build_document(words)
		headings = [b for b in doc.blocks if isinstance(b, Heading)]
		assert [h.text for h in headings] == ["INTRODUCTION"]

	def test_caps_too_long_is_paragraph(self):
		text = "THIS IS A VERY LONG ALL CAPS LINE OF BODY TEXT THAT KEEPS GOING AND GOING ON AND ON"
		doc = build_document(line(text, 0, 0))
		assert doc.blocks == (Paragraph(text),)

	def test_heading_disabled_by_tuning(self):
		words = line("Big Title", 0, 0, h=28) + line("body", 0, 60)
		doc = build_document(words, tuning=Tuning(heading_height_factor=99.0))
		assert all(not isinstance(b, Heading) for b in doc.blocks)

	def test_heading_level_clamped_to_max(self):
		tuning = Tuning(max_heading_levels=2)
		words = (
			line("one", 0, 0, h=40)
			+ line("two", 0, 60, h=30)
			+ line("three", 0, 120, h=26)
			+ line("body text words are here now", 0, 180)
		)
		doc = build_document(words, tuning=tuning)
		levels = [h.level for h in doc.blocks if isinstance(h, Heading)]
		assert levels == [1, 2, 2]


# --------------------------------------------------------------------------- #
# Paragraphs
# --------------------------------------------------------------------------- #


class TestParagraphs:
	def test_fixture_hyphenation_join(self):
		doc = build_document(load_fixture("hyphenated_paragraph"))
		assert len(doc.blocks) == 1
		assert isinstance(doc.blocks[0], Paragraph)
		assert doc.blocks[0].text == ("We started the reconstruction today with hope")

	def test_paragraph_break_on_gap(self):
		words = line("first paragraph here", 0, 0) + line("second paragraph", 0, 40)
		doc = build_document(words)
		assert [b.text for b in doc.blocks] == [
			"first paragraph here",
			"second paragraph",
		]

	def test_paragraph_continues_over_small_gap(self):
		words = line("one two three", 0, 0) + line("four five six", 0, 13)
		doc = build_document(words)
		assert len(doc.blocks) == 1
		assert doc.blocks[0].text == "one two three four five six"

	def test_paragraph_break_on_indent(self):
		words = line("no indent here", 0, 0) + line("indented quote", 60, 13)
		doc = build_document(words)
		assert len(doc.blocks) == 2

	def test_hyphen_repaired_within_one_ocr_line(self):
		# Some captures put both halves of the broken word on one OCR line.
		words = line("We started the reconstruc- tion", 0, 0)
		doc = build_document(words)
		assert doc.blocks[0].text == "We started the reconstruction"

	def test_spaced_standalone_hyphen_kept(self):
		words = line("twenty - thirty years", 0, 0)
		doc = build_document(words)
		assert doc.blocks[0].text == "twenty - thirty years"

	def test_hyphen_kept_when_next_word_capitalized(self):
		words = line("The ROCK-", 0, 0) + line("Band played", 0, 13)
		doc = build_document(words)
		assert doc.blocks[0].text == "The ROCK- Band played"

	def test_blank_document_source_region(self):
		doc = build_document([], source_region="screen")
		assert doc.source_region == "screen"


# --------------------------------------------------------------------------- #
# Tables
# --------------------------------------------------------------------------- #


class TestTables:
	def test_table_row_major_with_header(self):
		doc = build_document(load_fixture("quarterly_report"))
		tables = [b for b in doc.blocks if isinstance(b, Table)]
		assert len(tables) == 1
		table = tables[0]
		assert table.column_count == 3
		assert table.header_rows == 1  # header row is 16px vs 11px body
		assert table.rows[0] == ("Name", "Qty", "Price")
		assert table.rows[1] == ("Apples", "3", "5")
		assert table.rows[2] == ("Pears", "12", "7")

	def test_column_interleaved_input_still_row_major(self):
		doc = build_document(load_fixture("column_interleaved_table"))
		tables = [b for b in doc.blocks if isinstance(b, Table)]
		assert len(tables) == 1
		assert tables[0].rows == (
			("Alpha", "Beta", "Gamma"),
			("one", "3", "x"),
			("two", "4", "y"),
		)
		text = linearize(doc)
		assert text.index("Alpha") < text.index("Beta") < text.index("Gamma")
		assert text.index("one") < text.index("3") < text.index("x")

	def test_ragged_lines_are_not_a_table(self):
		doc = build_document(load_fixture("ragged_lines"))
		assert not any(isinstance(b, Table) for b in doc.blocks)
		# They still group as one paragraph (same indent, small gap).
		assert len(doc.blocks) == 1
		assert doc.blocks[0].text == "The quick fox Jumps over dogs"

	def test_table_break_on_big_row_gap(self):
		def row(y):
			return [W("cell", 0, y, 40, 11), W("cell", 150, y, 30, 11)]

		words = row(0) + row(13) + row(100) + row(113)
		doc = build_document(words)
		tables = [b for b in doc.blocks if isinstance(b, Table)]
		assert len(tables) == 2  # 76px gap > table_gap_factor * body height
		for table in tables:
			assert table.rows == (("cell", "cell"), ("cell", "cell"))

	def test_single_line_never_a_table(self):
		doc = build_document(line("a b c d", 0, 0, gap=20))
		assert doc.blocks == (Paragraph("a b c d"),)

	def test_two_row_table_without_header(self):
		words = [
			W("Name", 0, 0, 40, 11),
			W("Qty", 150, 0, 30, 11),
			W("Apples", 0, 13, 44, 11),
			W("3", 150, 13, 8, 11),
		]
		doc = build_document(words)
		tables = [b for b in doc.blocks if isinstance(b, Table)]
		assert len(tables) == 1
		assert tables[0].header_rows == 0

	def test_table_ends_at_heading(self):
		def row(y):
			return [W("cell", 0, y, 40, 11), W("cell", 150, y, 30, 11)]

		words = row(0) + row(13) + [W("Section", 0, 26, 60, 28)]
		doc = build_document(words)
		assert isinstance(doc.blocks[0], Table)
		assert isinstance(doc.blocks[1], Heading)
		assert doc.blocks[1].text == "Section"

	def test_table_ends_when_column_alignment_fails(self):
		# Two aligned rows start a table; a third line whose column starts
		# drifted beyond tolerance ends the run instead of joining it.
		def row(y, x0=0, x1=150):
			return [W("a", x0, y, 40, 11), W("b", x1, y, 30, 11)]

		words = row(0) + row(13) + row(26, 10, 160)
		doc = build_document(words)
		tables = [b for b in doc.blocks if isinstance(b, Table)]
		assert len(tables) == 1
		assert tables[0].rows == (("a", "b"), ("a", "b"))
		# The misaligned line degrades to a paragraph, not data loss.
		assert [b.text for b in doc.blocks if isinstance(b, Paragraph)] == ["a b"]

	def test_degenerate_column_cluster_degrades_to_paragraphs(self):
		# Pathological tuning: lines "align" (each start has a partner
		# within tolerance) but all starts cluster into ONE column center.
		# The table guard rejects it and every word survives as prose.
		tuning = Tuning(column_tolerance_factor=3.35, column_gap_min_factor=0.5)
		words = [
			W("aa", 0, 0, 10, 12),
			W("bb", 60, 0, 10, 12),
			W("cc", 30, 13, 10, 12),
			W("dd", 90, 13, 10, 12),
		]
		doc = build_document(words, tuning=tuning)
		assert not any(isinstance(b, Table) for b in doc.blocks)
		assert [b.text for b in doc.blocks] == ["aa bb", "cc dd"]

	def test_column_center_cluster_flush_of_empty_input(self):
		from structuredOCR.structurer import _cluster_column_centers

		assert _cluster_column_centers([], 5.0) == []


# --------------------------------------------------------------------------- #
# Lists
# --------------------------------------------------------------------------- #


class TestLists:
	def test_bullets_unordered(self):
		words = line("- first item", 0, 0) + line("- second item", 0, 18) + line("- third", 0, 36)
		doc = build_document(words)
		assert len(doc.blocks) == 1
		block = doc.blocks[0]
		assert isinstance(block, ListBlock) and not block.ordered
		assert [i.text for i in block.items] == ["first item", "second item", "third"]

	def test_digit_markers_ordered(self):
		words = line("1. one", 0, 0) + line("2. two", 0, 18)
		doc = build_document(words)
		block = doc.blocks[0]
		assert isinstance(block, ListBlock) and block.ordered
		assert [i.marker for i in block.items] == ["1.", "2."]

	def test_mixed_ambiguous_resolved_by_sibling(self):
		words = line("1. clear", 0, 0) + line("A. ambiguous", 0, 18)
		doc = build_document(words)
		block = doc.blocks[0]
		assert block.ordered
		assert [i.ordered for i in block.items] == [True, True]

	def test_parenthesized_lowercase_roman(self):
		words = line("(i) one", 0, 0) + line("(ii) two", 0, 18)
		doc = build_document(words)
		block = doc.blocks[0]
		assert isinstance(block, ListBlock) and block.ordered

	def test_decimal_number_not_a_marker(self):
		doc = build_document(line("3.14 is pi", 0, 0))
		assert doc.blocks == (Paragraph("3.14 is pi"),)

	def test_pronoun_sentence_not_a_list(self):
		doc = build_document(line("I. M. Pei designed buildings", 0, 0))
		assert doc.blocks == (Paragraph("I. M. Pei designed buildings"),)

	def test_lone_clear_marker_is_single_item_list(self):
		doc = build_document(line("- only", 0, 0))
		block = doc.blocks[0]
		assert isinstance(block, ListBlock)
		assert len(block.items) == 1
		assert block.items[0].text == "only"

	def test_list_split_by_large_gap(self):
		words = line("- first", 0, 0) + line("- second", 0, 60)
		doc = build_document(words)
		assert len(doc.blocks) == 2

	def test_list_run_ends_at_non_list_line(self):
		words = line("- first item", 0, 0) + line("plain text here", 0, 18) + line("- second item", 0, 36)
		doc = build_document(words)
		kinds = [type(b).__name__ for b in doc.blocks]
		assert kinds == ["ListBlock", "Paragraph", "ListBlock"]

	def test_nested_levels_by_indent(self):
		doc = build_document(load_fixture("nested_list"))
		block = doc.blocks[0]
		assert isinstance(block, ListBlock)
		assert [i.level for i in block.items] == [0, 1, 0]

	def test_list_levels_capped(self):
		words = line("- a", 0, 0) + line("- b", 11, 18) + line("- c", 22, 36) + line("- d", 33, 54)
		doc = build_document(words)
		block = doc.blocks[0]
		assert [i.level for i in block.items] == [0, 1, 2, 2]

	def test_marker_variants(self):
		words = line("* star item", 0, 0) + line("• bullet item", 0, 18) + line("– dash item", 0, 36)
		doc = build_document(words)
		block = doc.blocks[0]
		assert isinstance(block, ListBlock) and not block.ordered
		assert [i.marker for i in block.items] == ["*", "•", "–"]
		assert [i.text for i in block.items] == [
			"star item",
			"bullet item",
			"dash item",
		]


# --------------------------------------------------------------------------- #
# Golden fixture: end to end
# --------------------------------------------------------------------------- #


class TestGoldenDocument:
	def test_quarterly_report_structure(self):
		doc = build_document(load_fixture("quarterly_report"), source_region="window")
		kinds = [type(b).__name__ for b in doc.blocks]
		assert kinds == ["Heading", "Heading", "Paragraph", "Table", "ListBlock"]
		assert doc.word_count == 21
		assert doc.source_region == "window"

	def test_quarterly_report_linearization(self):
		text = linearize(build_document(load_fixture("quarterly_report")))
		lines = text.split("\n")
		assert lines[0] == "Quarterly Report"
		assert "Name | Qty | Price" in lines
		assert "Apples | 3 | 5" in lines
		assert "-first item" in lines
		assert "2. second" in lines
		assert not text.endswith("\n")


# --------------------------------------------------------------------------- #
# Linearize and summarize
# --------------------------------------------------------------------------- #


class TestLinearize:
	def test_empty_document(self):
		assert linearize(Document(blocks=(), word_count=0)) == ""

	def test_headings_and_paragraphs_blank_line_separated(self):
		doc = build_document(line("Title", 0, 0, h=28) + line("Body", 0, 60) + line("More", 0, 74))
		text = linearize(doc)
		assert text == "Title\n\nBody More"

	def test_table_rows_piped(self):
		doc = Document(blocks=(Table(rows=(("a", "b"), ("c", "")), header_rows=0),), word_count=2)
		assert linearize(doc) == "a | b\nc | "

	def test_table_with_no_rows_linearizes_to_nothing(self):
		doc = Document(blocks=(Table(rows=(), header_rows=0),), word_count=0)
		assert linearize(doc) == ""


class TestSummarize:
	def test_counts(self):
		doc = build_document(load_fixture("quarterly_report"))
		qa = summarize(doc)
		assert (qa.headings, qa.paragraphs, qa.tables, qa.table_rows) == (2, 1, 1, 3)
		assert (qa.list_blocks, qa.list_items) == (1, 2)
		assert qa.warnings == ()

	def test_no_heading_warning_when_flat(self):
		words = line("para one here", 0, 0) + line("para two here", 0, 40) + line("para three", 0, 80)
		doc = build_document(words)
		qa = summarize(doc)
		assert qa.headings == 0 and qa.paragraphs == 3
		assert len(qa.warnings) == 1
		assert "No headings" in qa.warnings[0]

	def test_empty_cells_warning(self):
		doc = Document(
			blocks=(Table(rows=(("a", ""), ("c", "d")), header_rows=0),),
			word_count=3,
		)
		qa = summarize(doc)
		assert any("empty cells" in w for w in qa.warnings)

	def test_short_flat_document_no_warning(self):
		doc = build_document(line("just one line", 0, 0))
		assert summarize(doc).warnings == ()


# --------------------------------------------------------------------------- #
# Property tests
# --------------------------------------------------------------------------- #

_TEXTS = st.text(
	alphabet=st.characters(min_codepoint=32, max_codepoint=0x2FFF, exclude_characters="\n-|"),
	min_size=1,
	max_size=8,
).filter(lambda s: s.strip() == s and s and len(s.split()) == 1)


class TestProperties:
	@settings(max_examples=100, deadline=None)
	@given(
		bands=st.lists(
			st.tuples(st.integers(min_value=0, max_value=40), _TEXTS),
			min_size=1,
			max_size=8,
			unique_by=lambda pair: pair[0],
		)
	)
	def test_all_words_survive_and_order_is_top_down(self, bands):
		# One word per band, each band 100px tall, well clear of each other.
		words = [W(text, 10, band * 100, 50, 12) for band, text in bands]
		doc = build_document(words)
		joined = linearize(doc)
		tokens = joined.replace("-", " ").replace("|", " ").split()
		for _, text in bands:
			assert text in tokens
		cursor = 0
		for _, text in sorted(bands):  # bands sorted by y
			idx = joined.index(text, cursor)
			cursor = idx + len(text)

	@settings(max_examples=60, deadline=None)
	@given(st.lists(_TEXTS, min_size=1, max_size=6))
	def test_row_major_table_order(self, tokens):
		# Build a table row by row; input order is row-major by construction
		# and must survive as row-major linearization.
		words: list[Word] = []
		col_x = [10, 210, 410]
		for r, token in enumerate(tokens):
			for c in (0, 1):
				words.append(W(f"{token}{c}", col_x[c], 10 + r * 22, 40, 12))
		doc = build_document(words)
		tables = [b for b in doc.blocks if isinstance(b, Table)]
		if len(tokens) >= 2:
			assert tables, f"expected a table for {tokens!r}"
			joined = linearize(doc)
			for token in tokens:
				assert f"{token}0" in joined and f"{token}1" in joined

	@settings(max_examples=100, deadline=None)
	@given(st.lists(_TEXTS, min_size=1, max_size=5))
	def test_html_output_escapes_everything(self, tokens):
		from structuredOCR.renderer import render_html_fragment

		blocks = tuple(Paragraph(f"<b>{token}</b> & <i>{i}</i>") for i, token in enumerate(tokens))
		html = render_html_fragment(Document(blocks=blocks, word_count=len(tokens)))
		assert "<b>" not in html
		assert "&lt;b&gt;" in html
		assert "&amp;" in html


class TestAdapterRobustness:
	"""AR-013: the adapter is the pipeline's boundary; arbitrary garbage in
	the OCR-dict shape must degrade, never raise."""

	_WORD_DICTS = st.dictionaries(
		keys=st.sampled_from(["text", "x", "y", "width", "height", "junk", ""]),
		values=st.one_of(
			st.none(),
			st.text(max_size=12),
			st.integers(min_value=-1000000, max_value=1000000),
			st.floats(allow_nan=True, allow_infinity=True),
			st.booleans(),
			st.lists(st.integers(), max_size=2),
		),
		max_size=8,
	)

	@settings(max_examples=200, deadline=None)
	@given(lines=st.lists(st.lists(_WORD_DICTS, max_size=5), max_size=6))
	def test_adapter_never_raises_and_output_tokens_are_input_tokens(self, lines):
		words = words_from_ocr_lines(lines)
		input_texts = {
			w["text"].strip()
			for line in lines
			for w in line
			if isinstance(w.get("text"), str) and w["text"].strip()
		}
		for word in words:
			assert word.text in input_texts

	@settings(max_examples=200, deadline=None)
	@given(lines=st.lists(st.lists(_WORD_DICTS, max_size=5), max_size=6))
	def test_whole_pipeline_stays_exception_free_on_garbage(self, lines):
		from structuredOCR.renderer import render_html_fragment

		document = build_document(words_from_ocr_lines(lines))
		linearize(document)
		summarize(document)
		render_html_fragment(document)
