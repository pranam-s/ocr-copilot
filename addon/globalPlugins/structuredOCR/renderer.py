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
	"""Render the document blocks as an HTML fragment (no wrapper).

	The payload for ``ui.browseableMessage(..., isHtml=True)`` must be a
	fragment: NVDA's default nh3 sanitizer strips ``html/head/body/title``
	tags (and keeps their inner text, so a ``<title>`` would leak its
	content into the readable body — measured 2026-09-09, see
	docs/adr/0005-fragment-payload.md). The dialog title belongs in
	``browseableMessage``'s ``title`` parameter instead. All recognized
	text is HTML-escaped here; every tag emitted is in nh3's allowlist
	(ADR-0001), so sanitization stays defense-in-depth.
	"""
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
