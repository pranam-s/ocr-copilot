# structurer.py — structure reconstruction from OCR word boxes.
#
# Pure Python: no NVDA imports. Everything here is headlessly unit-testable.
#
# Input: the per-word boxes emitted by NVDA's contentRecog.UwpOcr (each word
# carries text plus x, y, width, height). Output: a Document of ordered
# blocks (headings, paragraphs, lists, tables) reconstructed with geometry
# heuristics, a linearized reading-order text form, and a QA summary.
#
# All heuristics are deterministic and tuned for screenshots and scanned
# pages captured through Windows.Media.Ocr. Windows OCR provides no font
# information, only boxes: expectations must stay calibrated to that
# (see docs/ARCHITECTURE.md, "Known limits").

"""Reconstruct document structure from OCR word boxes."""

import re
import statistics
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass


# --------------------------------------------------------------------------- #
# Input model
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Word:
	"""One recognized word with its bounding box (top-left origin)."""

	text: str
	x: float
	y: float
	width: float
	height: float

	@property
	def end_x(self) -> float:
		return self.x + self.width

	@property
	def end_y(self) -> float:
		return self.y + self.height

	@property
	def center_y(self) -> float:
		return self.y + self.height / 2.0


def _to_float(value: object) -> float:
	"""Convert an OCR numeric field, rejecting anything non-numeric."""
	if isinstance(value, bool) or not isinstance(value, (int, float, str)):
		raise ValueError(f"not numeric: {value!r}")
	return float(value)


def words_from_ocr_lines(lines: Iterable[Iterable[Mapping[str, object]]]) -> list[Word]:
	"""Flatten contentRecog LinesWordsResult-style data into Words.

	UwpOcr results are shaped ``[[{"text", "x", "y", "width", "height"}, ...],
	...]`` (lines of word dicts). Malformed entries are skipped rather than
	raised, so one bad OCR record cannot destroy a whole result.
	"""
	words: list[Word] = []
	for line in lines:
		for w in line:
			try:
				text = w["text"]
				if not isinstance(text, str) or not text.strip():
					continue
				words.append(
					Word(
						text=text.strip(),
						x=_to_float(w["x"]),
						y=_to_float(w["y"]),
						width=_to_float(w["width"]),
						height=_to_float(w["height"]),
					)
				)
			except (KeyError, TypeError, ValueError):
				continue
	return words


# --------------------------------------------------------------------------- #
# Output model
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Heading:
	"""A reconstructed heading; level 1 is the most significant."""

	level: int
	text: str


@dataclass(frozen=True)
class Paragraph:
	text: str


@dataclass(frozen=True)
class ListItem:
	text: str
	ordered: bool
	marker: str
	level: int


@dataclass(frozen=True)
class ListBlock:
	items: tuple[ListItem, ...]
	ordered: bool


@dataclass(frozen=True)
class Table:
	"""Reconstructed table; every row has one cell per detected column.

	``header_rows`` is 1 when the first visual row was recognized as a
	header because of its text height, else 0.
	"""

	rows: tuple[tuple[str, ...], ...]
	header_rows: int = 0

	@property
	def column_count(self) -> int:
		return len(self.rows[0]) if self.rows else 0

	@property
	def row_count(self) -> int:
		return len(self.rows)


Block = Heading | Paragraph | ListBlock | Table


@dataclass(frozen=True)
class Document:
	blocks: tuple[Block, ...]
	word_count: int
	source_region: str = ""


@dataclass(frozen=True)
class QaSummary:
	headings: int
	paragraphs: int
	list_blocks: int
	list_items: int
	tables: int
	table_rows: int
	words: int
	warnings: tuple[str, ...] = ()


# --------------------------------------------------------------------------- #
# Tunables
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Tuning:
	"""Geometry thresholds. Units are multiples of the body text height.

	Values were chosen conservatively against real Windows OCR output so
	that a misfire degrades to plain paragraphs instead of losing text.
	"""

	noise_height_ratio: float = 0.3
	line_min_overlap: float = 0.5
	line_max_height_ratio: float = 2.0
	gap_line_factor: float = 0.9
	indent_factor: float = 2.0
	heading_height_factor: float = 1.25
	caps_max_words: int = 10
	caps_max_chars: int = 60
	column_tolerance_factor: float = 0.6
	column_gap_min_factor: float = 0.8
	table_min_columns: int = 2
	table_gap_factor: float = 2.0
	header_height_factor: float = 1.1
	list_gap_factor: float = 1.5
	list_level_factor: float = 1.0
	max_heading_levels: int = 4
	max_list_levels: int = 3


# --------------------------------------------------------------------------- #
# Internal line model
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class _Line:
	words: tuple[Word, ...]
	x0: float
	y0: float
	x1: float
	y1: float
	height: float  # median word height within the line

	@property
	def text(self) -> str:
		return " ".join(w.text for w in self.words)

	@property
	def word_count(self) -> int:
		return len(self.words)


@dataclass(frozen=True)
class _HeadingDraft:
	"""Heading placeholder; levels are assigned once the whole page is seen."""

	text: str
	height: float


_Intermediate = Paragraph | ListBlock | Table


# --------------------------------------------------------------------------- #
# Text helpers
# --------------------------------------------------------------------------- #

_BULLET_CHARS = frozenset("•●‣▪◦·∙○▸►*+-–—‒")


def _is_bullet_marker(token: str) -> bool:
	"""True when a token is a standalone bullet character."""
	return len(token) == 1 and token in _BULLET_CHARS


_ORDERED_MARKER_RE = re.compile(r"^\(?(?P<label>\d{1,3}|[ivxlcdm]{1,6}|[A-Za-z])[.)\]]:?$")
_CAPS_ENUM_RE = re.compile(r"^\(?[A-Za-z][.)\]]:?$")
_DIGIT_OR_LOWER_RE = re.compile(r"^\(?(?:\d|[ivxlcdm(])")


@dataclass(frozen=True)
class _ListParse:
	text: str
	marker: str
	# True/False when unambiguous; None for ambiguous enumerators
	# (a lone capital letter plus punctuation, e.g. "A." or "I.").
	ordered: bool | None


def _parse_list_marker(line_text: str) -> _ListParse | None:
	"""Detect whether a line starts with a list marker; return item info.

	The first token must be exactly the marker (``-``, ``•``, ``1.``,
	``a)``, ``(iv)``), so prose like ``3.14`` or a bare ``I`` is not eaten.
	A capital-letter enumerator is ambiguous (person initials, the pronoun
	``I.``); it is accepted but marked ``ordered=None`` and only resolved
	when a sibling item in the same run is unambiguously ordered.
	"""
	tokens = line_text.split()
	if len(tokens) < 2:
		return None
	first, rest = tokens[0], tokens[1:]
	if _is_bullet_marker(first):
		if not rest:
			return None
		return _ListParse(text=" ".join(rest), marker=first, ordered=False)
	if not _ORDERED_MARKER_RE.match(first):
		return None
	if not rest:
		return None
	if _CAPS_ENUM_RE.match(first) and not _DIGIT_OR_LOWER_RE.match(first):
		return _ListParse(text=" ".join(rest), marker=first, ordered=None)
	return _ListParse(text=" ".join(rest), marker=first, ordered=True)


def _is_all_caps(text: str) -> bool:
	letters = [c for c in text if c.isalpha()]
	return bool(letters) and all(c.isupper() for c in letters)


# --------------------------------------------------------------------------- #
# Line clustering
# --------------------------------------------------------------------------- #


def _filter_noise(words: Sequence[Word], tuning: Tuning) -> list[Word]:
	usable = [w for w in words if w.text.strip() and w.width > 0 and w.height > 0]
	if not usable:
		return []
	median_h = statistics.median(w.height for w in usable)
	floor = median_h * tuning.noise_height_ratio
	return [w for w in usable if w.height >= floor]


def _cluster_lines(words: Sequence[Word], tuning: Tuning) -> list[_Line]:
	"""Group words into visual lines by vertical overlap.

	Words are visited top to bottom. A word joins the current line when its
	vertical overlap with the line is at least ``line_min_overlap`` of the
	smaller height and the two heights are within ``line_max_height_ratio``
	of each other; otherwise a new line starts.
	"""
	ordered = sorted(words, key=lambda w: (w.center_y, w.x, w.text))
	clusters: list[list[Word]] = []
	for w in ordered:
		if not clusters:
			clusters.append([w])
			continue
		line = clusters[-1]
		line_top = min(x.y for x in line)
		line_bottom = max(x.end_y for x in line)
		line_height = statistics.median(x.height for x in line)
		overlap = min(w.end_y, line_bottom) - max(w.y, line_top)
		smaller = min(w.height, line_height)
		height_ratio = max(w.height, line_height) / min(w.height, line_height)
		if overlap >= smaller * tuning.line_min_overlap and height_ratio <= tuning.line_max_height_ratio:
			line.append(w)
		else:
			clusters.append([w])

	lines: list[_Line] = []
	for group in clusters:
		group.sort(key=lambda w: w.x)
		lines.append(
			_Line(
				words=tuple(group),
				x0=group[0].x,
				y0=min(w.y for w in group),
				x1=max(w.end_x for w in group),
				y1=max(w.end_y for w in group),
				height=statistics.median(sorted(w.height for w in group)),
			)
		)
	return lines


# --------------------------------------------------------------------------- #
# Table reconstruction
# --------------------------------------------------------------------------- #


def _column_starts(line: _Line, body_height: float, tuning: Tuning) -> list[float]:
	"""X positions where a column plausibly starts in this line.

	A word start is a column boundary when the gap before it is at least
	``column_gap_min_factor`` body heights; a mere word space is not. The
	first word always starts a (leftmost) column. Without this rule, prose
	lines align at ordinary word starts by chance and get mistaken for
	tables.
	"""
	min_gap = body_height * tuning.column_gap_min_factor
	starts = [line.words[0].x]
	prev = line.words[0]
	for w in line.words[1:]:
		if w.x - prev.end_x >= min_gap:
			starts.append(w.x)
		prev = w
	return starts


def _count_aligned(a: Sequence[float], b: Sequence[float], tol: float) -> int:
	"""Count positions in ``a`` that have a partner in ``b`` within tol."""
	return sum(1 for x in a if any(abs(x - y) <= tol for y in b))


def _aligned(
	line_a: _Line,
	line_b: _Line,
	tol: float,
	min_shared: int,
	body_height: float,
	tuning: Tuning,
) -> bool:
	starts_a = _column_starts(line_a, body_height, tuning)
	starts_b = _column_starts(line_b, body_height, tuning)
	return _count_aligned(starts_a, starts_b, tol) >= min_shared


def _cluster_column_centers(xs: Sequence[float], tol: float) -> list[float]:
	"""Cluster x start positions (runs within tol) into column centers."""
	centers: list[float] = []
	current: list[float] = []
	for x in sorted(xs):
		if current and x - current[-1] > tol:
			centers.append(statistics.fmean(current))
			current = []
		current.append(x)
	if current:
		centers.append(statistics.fmean(current))
	return centers


def _table_run_end(
	lines: Sequence[_Line],
	start: int,
	body_height: float,
	tuning: Tuning,
	is_heading: Callable[[_Line], bool],
	is_list: Callable[[_Line], bool],
) -> int:
	"""Index one past the last line of a table run starting at ``start``.

	The run continues while consecutive lines keep sharing at least
	``table_min_columns`` column starts, the vertical gap stays table-sized,
	and the line is not a heading or a list item.
	"""
	tol = body_height * tuning.column_tolerance_factor
	end = start + 1
	while end < len(lines):
		line = lines[end]
		if is_heading(line) or is_list(line):
			break
		if line.y0 - lines[end - 1].y1 > body_height * tuning.table_gap_factor:
			break
		if not _aligned(lines[end - 1], line, tol, tuning.table_min_columns, body_height, tuning):
			break
		end += 1
	return end


def _build_table(run: Sequence[_Line], body_height: float, tuning: Tuning) -> Table:
	tol = body_height * tuning.column_tolerance_factor
	all_starts = [x for line in run for x in _column_starts(line, body_height, tuning)]
	centers = _cluster_column_centers(all_starts, tol)
	rows: list[tuple[str, ...]] = []
	for line in run:
		cells: list[list[str]] = [[] for _ in centers]
		for w in line.words:
			idx = min(range(len(centers)), key=lambda i: abs(w.x - centers[i]))
			cells[idx].append(w.text)
		rows.append(tuple(" ".join(parts) for parts in cells))
	header_rows = 1 if run[0].height >= body_height * tuning.header_height_factor else 0
	return Table(rows=tuple(rows), header_rows=header_rows)


# --------------------------------------------------------------------------- #
# Heading, paragraph and list logic
# --------------------------------------------------------------------------- #


def _make_heading_check(body_height: float, tuning: Tuning) -> Callable[[_Line], bool]:
	def is_heading(line: _Line) -> bool:
		if line.height >= body_height * tuning.heading_height_factor:
			return True
		return (
			_is_all_caps(line.text)
			and line.word_count <= tuning.caps_max_words
			and len(line.text) <= tuning.caps_max_chars
			and line.height >= body_height
		)

	return is_heading


def _starts_paragraph(prev: _Line, line: _Line, body_height: float, tuning: Tuning) -> bool:
	"""True when ``line`` begins a new paragraph instead of continuing."""
	gap = line.y0 - prev.y1
	if gap > body_height * tuning.gap_line_factor:
		return True
	return abs(line.x0 - prev.x0) > body_height * tuning.indent_factor


def _join_paragraph(lines: Sequence[_Line]) -> str:
	"""Join line texts, repairing hyphenation.

	Hyphen repair covers two OCR realities: a word broken across lines
	(``reconstruc-`` ending one line, ``tion`` starting the next) and the
	same break captured within one OCR line (``reconstruc- tion``). Only a
	lowercase-letter hyphen before a lowercase continuation is joined.
	"""
	text = lines[0].text
	for line in lines[1:]:
		if text.endswith("-") and line.text[:1].islower():
			text = text[:-1] + line.text
		else:
			text = text + " " + line.text
	# Intra-line break: "reconstruc- tion" -> "reconstruction".
	return re.sub(r"(?<=[a-z])-\s+(?=[a-z])", "", text)


def _assign_heading_levels(drafts: Sequence[_HeadingDraft], tuning: Tuning) -> list[int]:
	"""Rank heading lines by height; return a level per draft (1 = biggest)."""
	if not drafts:
		return []
	distinct = sorted({d.height for d in drafts}, reverse=True)
	rank = {h: min(i + 1, tuning.max_heading_levels) for i, h in enumerate(distinct)}
	return [rank[d.height] for d in drafts]


def _list_levels(x0s: Sequence[float], body_height: float, tuning: Tuning) -> list[int]:
	"""Bucket item indentations into at most ``max_list_levels`` levels."""
	threshold = body_height * tuning.list_level_factor
	min_x = min(x0s)
	return [min(int(round((x0 - min_x) / threshold)), tuning.max_list_levels - 1) for x0 in x0s]


def _build_list_block(
	items: Sequence[tuple[_Line, _ListParse]], body_height: float, tuning: Tuning
) -> ListBlock:
	unambiguous = [p.ordered for _, p in items if p.ordered is not None]
	# A run is ordered when any sibling is unambiguously ordered
	# (e.g. "1." mixed with ambiguous "A."); otherwise unordered.
	block_ordered = any(unambiguous) if unambiguous else False
	x0s = [line.x0 for line, _ in items]
	levels = _list_levels(x0s, body_height, tuning)
	return ListBlock(
		items=tuple(
			ListItem(
				text=p.text,
				ordered=p.ordered if p.ordered is not None else block_ordered,
				marker=p.marker,
				level=level,
			)
			for (_, p), level in zip(items, levels, strict=True)
		),
		ordered=block_ordered,
	)


# --------------------------------------------------------------------------- #
# Main entry point
# --------------------------------------------------------------------------- #


def build_document(
	words: Sequence[Word],
	*,
	source_region: str = "",
	tuning: Tuning | None = None,
) -> Document:
	"""Reconstruct a structured document from OCR word boxes.

	The pipeline: noise filter, line clustering, body-height estimation,
	then a single pass that carves the line stream into tables, lists,
	headings and paragraphs. Heading levels are ranked in a final step
	because they depend on the global set of heading heights.
	"""
	t = tuning or Tuning()
	filtered = _filter_noise(words, t)
	if not filtered:
		return Document(blocks=(), word_count=0, source_region=source_region)
	lines = _cluster_lines(filtered, t)
	body_height = statistics.median(w.height for w in filtered)
	is_heading = _make_heading_check(body_height, t)
	tol = body_height * t.column_tolerance_factor

	def is_list(line: _Line) -> bool:
		return _parse_list_marker(line.text) is not None

	def table_starts(i: int) -> bool:
		if i + 1 >= len(lines):
			return False
		a, b = lines[i], lines[i + 1]
		# Two consecutive lines sharing at least table_min_columns column
		# starts are overwhelmingly tabular. Heading-sized lines are NOT a
		# veto here: a table's first row is often taller than the body (it
		# becomes the header row). Runs still end at headings/lists (see
		# _table_run_end).
		return not is_list(a) and not is_list(b) and _aligned(a, b, tol, t.table_min_columns, body_height, t)

	intermediate: list[_Intermediate] = []
	heading_slots: set[int] = set()  # indexes into intermediate
	heading_drafts: list[_HeadingDraft] = []
	i = 0
	n = len(lines)
	while i < n:
		line = lines[i]
		if table_starts(i):
			end = _table_run_end(lines, i, body_height, t, is_heading, is_list)
			run = lines[i:end]
			centers = _cluster_column_centers(
				[x for ln in run for x in _column_starts(ln, body_height, t)],
				tol,
			)
			if len(centers) >= t.table_min_columns:
				intermediate.append(_build_table(run, body_height, t))
				i = end
				continue
		parsed = _parse_list_marker(line.text)
		if parsed is not None:
			items: list[tuple[_Line, _ListParse]] = [(line, parsed)]
			j = i + 1
			while j < n:
				next_parse = _parse_list_marker(lines[j].text)
				if next_parse is None:
					break
				gap = lines[j].y0 - lines[j - 1].y1
				if gap > body_height * t.list_gap_factor:
					break
				items.append((lines[j], next_parse))
				j += 1
			if len(items) == 1 and parsed.ordered is None:
				# A lone line whose marker is merely ambiguous ("I. M. Pei")
				# stays a paragraph; lists need a sibling item or a clear
				# marker.
				intermediate.append(Paragraph(line.text))
				i = j
				continue
			intermediate.append(_build_list_block(items, body_height, t))
			i = j
			continue
		if is_heading(line):
			heading_slots.add(len(intermediate))
			heading_drafts.append(_HeadingDraft(text=line.text, height=line.height))
			intermediate.append(Paragraph(line.text))  # placeholder position
			i += 1
			continue
		plain: list[_Line] = [line]
		j = i + 1
		while j < n and not is_heading(lines[j]) and not is_list(lines[j]) and not table_starts(j):
			if _starts_paragraph(lines[j - 1], lines[j], body_height, t):
				break
			plain.append(lines[j])
			j += 1
		intermediate.append(Paragraph(_join_paragraph(plain)))
		i = j

	levels = iter(_assign_heading_levels(heading_drafts, t))
	blocks: list[Block] = []
	for idx, item in enumerate(intermediate):
		if idx in heading_slots and isinstance(item, Paragraph):
			blocks.append(Heading(level=next(levels), text=item.text))
		else:
			blocks.append(item)

	return Document(
		blocks=tuple(blocks),
		word_count=len(filtered),
		source_region=source_region,
	)


# --------------------------------------------------------------------------- #
# Linearization and QA summary
# --------------------------------------------------------------------------- #


def linearize(document: Document) -> str:
	"""Render the document as plain text in true reading order.

	Tables are read row by row (fixing the column-by-column order that
	NVDA issue #13478 complains about), with cells separated by `` | ``.
	"""
	out: list[str] = []
	for block in document.blocks:
		match block:
			case Heading():
				out += [block.text, ""]
			case Paragraph():
				out += [block.text, ""]
			case ListBlock():
				for item in block.items:
					prefix = "-" if not item.ordered else f"{item.marker} "
					indent = "  " * item.level
					out.append(f"{indent}{prefix}{item.text}")
				out.append("")
			case Table():
				for row in block.rows:
					out.append(" | ".join(row))
				out.append("")
	while out and out[-1] == "":
		out.pop()
	return "\n".join(out)


def summarize(document: Document) -> QaSummary:
	"""Counts plus plain-language warnings about reconstruction quality."""
	warnings: list[str] = []
	headings = sum(isinstance(b, Heading) for b in document.blocks)
	paragraphs = sum(isinstance(b, Paragraph) for b in document.blocks)
	list_blocks = [b for b in document.blocks if isinstance(b, ListBlock)]
	tables = [b for b in document.blocks if isinstance(b, Table)]
	list_items = sum(len(b.items) for b in list_blocks)
	table_rows = sum(b.row_count for b in tables)
	if document.word_count and headings == 0 and paragraphs > 2:
		warnings.append(
			"No headings were detected; the document may be flat, or the "
			"text sizes may be too uniform to distinguish headings."
		)
	for idx, table in enumerate(tables, start=1):
		if any(not cell for row in table.rows for cell in row):
			warnings.append(f"Table {idx} has empty cells; some column positions may be wrong.")
	return QaSummary(
		headings=headings,
		paragraphs=paragraphs,
		list_blocks=len(list_blocks),
		list_items=list_items,
		tables=len(tables),
		table_rows=table_rows,
		words=document.word_count,
		warnings=tuple(warnings),
	)
