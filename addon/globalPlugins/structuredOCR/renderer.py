# renderer.py — turn a reconstructed Document into an accessible HTML
# browse-mode page, for presentation through
# ui.browseableMessage(..., isHtml=True).
#
# Pure Python: no NVDA imports. The output must survive NVDA's default
# nh3 sanitization (verified: h1-h6, table/th scope/tr/td, ul/ol/li and p
# are preserved; see docs/adr/0001-spike-verdict.md).

"""Render a Document as browse-mode HTML."""

import html

from .structurer import Document, Heading, ListBlock, Paragraph, Table


def _render_table(table: Table) -> str:
	parts: list[str] = ["<table>"]
	if table.header_rows > 0 and table.rows:
		parts.append("<thead><tr>")
		for cell in table.rows[0]:
			parts.append(f'<th scope="col">{html.escape(cell)}</th>')
		parts.append("</tr></thead>")
		body_rows = table.rows[1:]
	else:
		body_rows = table.rows
	parts.append("<tbody>")
	for row in body_rows:
		parts.append("<tr>")
		for cell in row:
			parts.append(f"<td>{html.escape(cell)}</td>")
		parts.append("</tr>")
	parts.append("</tbody></table>")
	return "".join(parts)


def _render_list(block: ListBlock) -> str:
	# Browse mode announces list semantics (item numbers, bullets) itself,
	# so no textual markers are added here; the original markers survive
	# in the Document model and in linearize() output.
	tag = "ol" if block.ordered else "ul"
	parts: list[str] = [f"<{tag}>"]
	for item in block.items:
		parts.append(f"<li>{html.escape(item.text)}</li>")
	parts.append(f"</{tag}>")
	return "".join(parts)


def render_html_fragment(document: Document) -> str:
	"""Render the document blocks as an HTML fragment (no wrapper)."""
	parts: list[str] = []
	for block in document.blocks:
		match block:
			case Heading():
				level = min(max(block.level, 1), 6)
				parts.append(f"<h{level}>{html.escape(block.text)}</h{level}>")
			case Paragraph():
				parts.append(f"<p>{html.escape(block.text)}</p>")
			case ListBlock():
				parts.append(_render_list(block))
			case Table():
				parts.append(_render_table(table=block))
	return "".join(parts)


def render_html_document(
	document: Document,
	*,
	title: str = "OCR result",
) -> str:
	"""Render a complete HTML document suitable for browseableMessage."""
	fragment = render_html_fragment(document)
	return (
		'<!DOCTYPE html><html><head><meta charset="utf-8">'
		f"<title>{html.escape(title)}</title></head><body>"
		f"{fragment}</body></html>"
	)
