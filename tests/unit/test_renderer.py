# Unit tests for the HTML renderer.

import html as html_module

from conftest import load_fixture
from structuredOCR.renderer import render_html_fragment
from structuredOCR.structurer import (
	Document,
	Heading,
	ListBlock,
	ListItem,
	Paragraph,
	Table,
	build_document,
)


def test_document_renders_paragraph():
	doc = Document(blocks=(Paragraph("hello"),), word_count=1)
	page = render_html_fragment(doc)
	assert page == "<p>hello</p>"


def test_no_document_wrapper_is_emitted():
	# nh3 strips html/head/body/title tags and keeps their inner text, so
	# the fragment must never contain wrapper tags (ADR-0005).
	doc = Document(blocks=(Paragraph("hello"),), word_count=1)
	page = render_html_fragment(doc)
	assert "<html" not in page
	assert "<body" not in page
	assert "<title" not in page
	assert "<head" not in page


def test_heading_levels_rendered():
	doc = Document(
		blocks=(Heading(level=1, text="a"), Heading(level=2, text="b")),
		word_count=2,
	)
	page = render_html_fragment(doc)
	assert "<h1>a</h1>" in page
	assert "<h2>b</h2>" in page


def test_heading_levels_clamped():
	doc = Document(
		blocks=(Heading(level=0, text="low"), Heading(level=9, text="high")),
		word_count=2,
	)
	page = render_html_fragment(doc)
	assert "<h1>low</h1>" in page
	assert "<h6>high</h6>" in page


def test_table_with_header_row():
	doc = Document(
		blocks=(Table(rows=(("Name", "Qty"), ("Apples", "3")), header_rows=1),),
		word_count=3,
	)
	page = render_html_fragment(doc)
	assert '<th scope="col">Name</th>' in page
	assert "<thead>" in page
	assert "<td>Apples</td>" in page
	assert "<td>3</td>" in page


def test_table_without_header_has_no_thead():
	doc = Document(
		blocks=(Table(rows=(("a", "b"), ("c", "d")), header_rows=0),),
		word_count=4,
	)
	page = render_html_fragment(doc)
	assert "<thead>" not in page
	assert "<tbody>" in page
	assert "<td>a</td>" in page


def test_empty_table_renders_empty_structure():
	doc = Document(blocks=(Table(rows=(), header_rows=1),), word_count=0)
	page = render_html_fragment(doc)
	assert "<table><tbody></tbody></table>" in page


def test_lists_use_semantic_tags():
	doc = Document(
		blocks=(
			ListBlock(
				items=(
					ListItem(text="one", ordered=True, marker="1.", level=0),
					ListItem(text="two", ordered=True, marker="2.", level=0),
				),
				ordered=True,
			),
			ListBlock(
				items=(ListItem(text="bullet", ordered=False, marker="-", level=0),),
				ordered=False,
			),
		),
		word_count=3,
	)
	page = render_html_fragment(doc)
	assert "<ol><li>one</li><li>two</li></ol>" in page
	assert "<ul><li>bullet</li></ul>" in page
	# Markers are not duplicated into item text.
	assert "1. one" not in page


def test_nested_items_render_as_nested_lists():
	doc = Document(
		blocks=(
			ListBlock(
				items=(
					ListItem(text="first", ordered=False, marker="-", level=0),
					ListItem(text="child", ordered=False, marker="-", level=1),
					ListItem(text="grandchild", ordered=False, marker="-", level=2),
					ListItem(text="second", ordered=False, marker="-", level=0),
				),
				ordered=False,
			),
		),
		word_count=4,
	)
	page = render_html_fragment(doc)
	assert page == "<ul><li>first<ul><li>child<ul><li>grandchild</li></ul></li></ul></li><li>second</li></ul>"


def test_nested_lists_keep_ordered_tags():
	doc = Document(
		blocks=(
			ListBlock(
				items=(
					ListItem(text="one", ordered=True, marker="1.", level=0),
					ListItem(text="sub", ordered=True, marker="a.", level=1),
				),
				ordered=True,
			),
		),
		word_count=2,
	)
	page = render_html_fragment(doc)
	assert page == "<ol><li>one<ol><li>sub</li></ol></li></ol>"


def test_indent_jump_is_clamped_for_valid_html():
	# A level jump of 2 cannot be rendered (a sublist must sit inside an
	# <li> of its parent), so it is clamped to one level.
	doc = Document(
		blocks=(
			ListBlock(
				items=(
					ListItem(text="top", ordered=False, marker="-", level=0),
					ListItem(text="deep", ordered=False, marker="-", level=2),
				),
				ordered=False,
			),
		),
		word_count=2,
	)
	page = render_html_fragment(doc)
	assert page == "<ul><li>top<ul><li>deep</li></ul></li></ul>"


def test_first_item_indent_sets_the_baseline():
	# If the shallowest item is indented (OCR geometry), it becomes the
	# top level rather than emitting an empty parent list.
	doc = Document(
		blocks=(
			ListBlock(
				items=(
					ListItem(text="a", ordered=False, marker="-", level=3),
					ListItem(text="b", ordered=False, marker="-", level=3),
				),
				ordered=False,
			),
		),
		word_count=2,
	)
	page = render_html_fragment(doc)
	assert page == "<ul><li>a</li><li>b</li></ul>"


def test_outdented_later_item_does_not_leak_out_of_the_list():
	# The first item is deeper than the second; the first item anchors the
	# baseline, so both stay inside one list. Basing the tree on the
	# shallowest item instead produced "<ul><li>a</li></ul></li>..." with a
	# stray </li> and "b" outside the list.
	doc = Document(
		blocks=(
			ListBlock(
				items=(
					ListItem(text="a", ordered=False, marker="-", level=1),
					ListItem(text="b", ordered=False, marker="-", level=0),
				),
				ordered=False,
			),
		),
		word_count=2,
	)
	page = render_html_fragment(doc)
	assert page == "<ul><li>a</li><li>b</li></ul>"
	assert page.startswith("<ul>")
	assert page.endswith("</ul>")
	assert page.count("<li>") == page.count("</li>")


def test_text_is_escaped_in_all_blocks():
	doc = Document(
		blocks=(
			Heading(level=1, text="<h1>injection</h1>"),
			Paragraph("fish & <chips>"),
			Table(rows=(("<img>", "&amp;"),), header_rows=0),
		),
		word_count=4,
	)
	page = render_html_fragment(doc)
	assert "<h1>injection</h1>" not in page  # only the real heading markup
	assert html_module.escape("<h1>injection</h1>") in page
	assert "fish &amp; &lt;chips&gt;" in page
	assert html_module.escape("<img>") in page


def test_empty_document_renders_empty_fragment():
	assert render_html_fragment(Document(blocks=(), word_count=0)) == ""


def test_empty_list_block_renders_empty_list():
	doc = Document(blocks=(ListBlock(items=(), ordered=True),), word_count=0)
	assert render_html_fragment(doc) == "<ol></ol>"


def test_table_is_not_the_final_block():
	doc = Document(
		blocks=(
			Paragraph("before"),
			Table(rows=(("a", "b"),), header_rows=0),
			Paragraph("after"),
		),
		word_count=3,
	)
	page = render_html_fragment(doc)
	assert page == "<p>before</p><table><tbody><tr><td>a</td><td>b</td></tr></tbody></table><p>after</p>"


# --------------------------------------------------------------------------- #
# Golden fixtures: word-box JSON in, exact HTML out
# --------------------------------------------------------------------------- #


def test_golden_quarterly_report_html():
	doc = build_document(load_fixture("quarterly_report"))
	assert render_html_fragment(doc) == (
		"<h1>Quarterly Report</h1><h2>Revenue</h2><p>Grew by four percent</p>"
		"<table><thead><tr>"
		'<th scope="col">Name</th><th scope="col">Qty</th><th scope="col">Price</th>'
		"</tr></thead><tbody>"
		"<tr><td>Apples</td><td>3</td><td>5</td></tr>"
		"<tr><td>Pears</td><td>12</td><td>7</td></tr>"
		"</tbody></table><ol><li>first item</li><li>second</li></ol>"
	)


def test_golden_nested_list_html():
	doc = build_document(load_fixture("nested_list"))
	assert render_html_fragment(doc) == ("<ul><li>outer<ul><li>inner</li></ul></li><li>again</li></ul>")
