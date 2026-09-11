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
	# Browse mode announces list semantics (item numbers, bullets, and
	# since NVDA reads the tree, the nesting level) itself, so no textual
	# markers are added here; the original markers survive in the Document
	# model and in linearize() output. Item indent levels become real
	# nested <ul>/<ol> trees, because a flat list would silently drop the
	# structure the structurer worked out.
	tag = "ol" if block.ordered else "ul"
	items = block.items
	if not items:
		return f"<{tag}></{tag}>"
	# Normalize indent levels: relative to the first item, with jumps
	# clamped to +1 so the HTML stays valid (a sublist must sit inside an
	# <li> of its parent). The first item anchors the baseline rather than
	# the shallowest one: the recursion below must emit an <li> before it
	# can nest, which requires levels[0] == 0 even when a later item
	# outdents the first (OCR geometry is under no such obligation).
	base = items[0].level
	levels = [max(item.level - base, 0) for item in items]
	for i in range(1, len(levels)):
		levels[i] = min(levels[i], levels[i - 1] + 1)

	def render_level(start: int, depth: int) -> tuple[str, int]:
		parts: list[str] = [f"<{tag}>"]
		i = start
		while i < len(items):
			if levels[i] < depth:
				break
			if levels[i] > depth:
				nested, i = render_level(i, depth + 1)
				# Nest the sublist inside the <li> it belongs to.
				parts[-1] = parts[-1][: -len("</li>")] + nested + "</li>"
				continue
			parts.append(f"<li>{html.escape(items[i].text)}</li>")
			i += 1
		parts.append(f"</{tag}>")
		return "".join(parts), i

	html_out, _ = render_level(0, 0)
	return html_out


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
