# Unit tests for the HTML renderer.

import html as html_module

from structuredOCR.renderer import render_html_document, render_html_fragment
from structuredOCR.structurer import (
	Document,
	Heading,
	ListBlock,
	ListItem,
	Paragraph,
	Table,
)


def test_document_has_doctype_and_title():
	doc = Document(blocks=(Paragraph("hello"),), word_count=1)
	page = render_html_document(doc)
	assert page.startswith("<!DOCTYPE html>")
	assert 'meta charset="utf-8"' in page
	assert "<title>OCR result</title>" in page
	assert "<p>hello</p>" in page


def test_custom_title_is_escaped():
	doc = Document(blocks=(), word_count=0)
	page = render_html_document(doc, title="</title><script>")
	assert "<script>" not in page
	assert html_module.escape("</title><script>") in page


def test_heading_levels_rendered():
	doc = Document(
		blocks=(Heading(level=1, text="a"), Heading(level=2, text="b")),
		word_count=2,
	)
	page = render_html_document(doc)
	assert "<h1>a</h1>" in page
	assert "<h2>b</h2>" in page


def test_heading_levels_clamped():
	doc = Document(
		blocks=(Heading(level=0, text="low"), Heading(level=9, text="high")),
		word_count=2,
	)
	page = render_html_document(doc)
	assert "<h1>low</h1>" in page
	assert "<h6>high</h6>" in page


def test_table_with_header_row():
	doc = Document(
		blocks=(Table(rows=(("Name", "Qty"), ("Apples", "3")), header_rows=1),),
		word_count=3,
	)
	page = render_html_document(doc)
	assert '<th scope="col">Name</th>' in page
	assert "<thead>" in page
	assert "<td>Apples</td>" in page
	assert "<td>3</td>" in page


def test_table_without_header_has_no_thead():
	doc = Document(
		blocks=(Table(rows=(("a", "b"), ("c", "d")), header_rows=0),),
		word_count=4,
	)
	page = render_html_document(doc)
	assert "<thead>" not in page
	assert "<tbody>" in page
	assert "<td>a</td>" in page


def test_empty_table_renders_empty_structure():
	doc = Document(blocks=(Table(rows=(), header_rows=1),), word_count=0)
	page = render_html_document(doc)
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
	page = render_html_document(doc)
	assert "<ol><li>one</li><li>two</li></ol>" in page
	assert "<ul><li>bullet</li></ul>" in page
	# Markers are not duplicated into item text.
	assert "1. one" not in page


def test_text_is_escaped_in_all_blocks():
	doc = Document(
		blocks=(
			Heading(level=1, text="<h1>injection</h1>"),
			Paragraph("fish & <chips>"),
			Table(rows=(("<img>", "&amp;"),), header_rows=0),
		),
		word_count=4,
	)
	page = render_html_document(doc)
	assert "<h1>injection</h1>" not in page  # only the real heading markup
	assert html_module.escape("<h1>injection</h1>") in page
	assert "fish &amp; &lt;chips&gt;" in page
	assert html_module.escape("<img>") in page


def test_fragment_matches_document_body():
	doc = Document(blocks=(Paragraph("hello"),), word_count=1)
	fragment = render_html_fragment(doc)
	page = render_html_document(doc)
	assert fragment in page
	assert fragment == "<p>hello</p>"


def test_empty_document_renders_empty_body():
	page = render_html_document(Document(blocks=(), word_count=0))
	assert "<body></body>" in page
