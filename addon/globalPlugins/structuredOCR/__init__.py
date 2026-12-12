# structuredOCR — NVDA global plugin: structured OCR results in browse mode.
#
# Press a gesture to OCR the screen or the foreground window with NVDA's
# built-in Windows OCR (contentRecog.UwpOcr), then read the result in
# browse mode with real headings, lists and navigable tables instead of a
# flat word stream. The result can be exported as computer-braille BRF.
#
# The heavy lifting lives in sibling pure modules:
# - structurer.py: word boxes -> document model (headings/paragraphs/
#   lists/tables), linearized reading order, QA summary
# - renderer.py: document model -> sanitized-safe HTML
# - brf.py: linearized text -> BRF via NVDA's bundled liblouis
#
# This module is NVDA-runtime glue only; it is exercised through mocked
# unit tests (tests/unit/test_plugin.py) because a real GlobalPlugin needs
# a live NVDA process.

"""Structured OCR Copilot NVDA add-on entry point."""

import gettext

import addonHandler
import api
import config
import globalPluginHandler
import gui
import gui.settingsDialogs
import screenBitmap
import ui
import wx
from logHandler import log

from . import brf, renderer, structurer

# Required by the NVDA developer guide before any translatable string is
# looked up: it installs this add-on's translation domain. Without it the
# `_` below would only ever resolve NVDA-core messages, never this
# add-on's. In headless tests `addonHandler` is a fake that records the
# call (tests/unit/conftest.py).
addonHandler.initTranslation()
_ = gettext.gettext

#: Registered configuration section for this add-on.
CONFIG_SPEC = {
	"structuredOCR": {
		# What NVDA+Shift+Control+O OCRs: the foreground window, the whole screen,
		# or auto (navigator object when it is a real object, else window).
		"regionMode": "option(auto, screen, window, default=auto)",
		# Also copy the BRF form of every result to the clipboard.
		"autoCopyBrf": "boolean(default=False)",
		# Braille table used for BRF export (liblouis file name).
		"brfTable": 'string(default="en-ueb-g1.ctb")',
	}
}

_BRF_CHAIN_SUFFIX = brf.DEFAULT_TABLE_CHAIN
#: Table used when the configured one is not installed (first of the chain).
DEFAULT_BRF_TABLE = brf.DEFAULT_TABLE_CHAIN[0]
_TITLE = "Structured OCR result"


def _register_config() -> None:
	try:
		config.conf.spec.update(CONFIG_SPEC)
	except Exception:
		log.exception("Could not register structuredOCR config spec")


def _validate_brf_table() -> None:
	"""Warn and fall back when the configured brfTable is not installed.

	Runs once at plugin load, mirroring NVDA's own treatment of a bad
	config value (log + safe default), so an invalid table can never
	silently ride the fallback chain at export time.
	"""
	try:
		import brailleTables

		installed = {table.fileName for table in brailleTables.listTables()}
	except Exception:
		log.warning(
			"structuredOCR: could not enumerate braille tables; brfTable left unvalidated",
		)
		return
	configured = str(config.conf["structuredOCR"]["brfTable"])
	if configured in installed:
		return
	log.warning(
		f"structuredOCR: brfTable {configured!r} is not an installed braille table; "
		f"using {DEFAULT_BRF_TABLE!r} instead",
	)
	config.conf["structuredOCR"]["brfTable"] = DEFAULT_BRF_TABLE


def _qa_message(summary: structurer.QaSummary) -> str:
	"""Human-readable QA line for the OCR result."""
	text = (
		f"{summary.headings} headings, {summary.paragraphs} paragraphs, "
		f"{summary.list_blocks} lists, {summary.tables} tables, "
		f"{summary.words} words"
	)
	for warning in summary.warnings:
		text += f". {warning}"
	return text


def _table_chain_for_config() -> tuple[str, ...]:
	configured = str(config.conf["structuredOCR"]["brfTable"])
	chain = [configured, *(t for t in _BRF_CHAIN_SUFFIX if t != configured)]
	return tuple(chain)


def _log_brf_table_skip(table: str, exc: Exception) -> None:
	"""Log why one table of the BRF chain was skipped."""
	log.warning(
		f"structuredOCR: braille table {table!r} failed ({exc}); trying the next in the chain",
	)


class StructuredOCRSettingsPanel(gui.settingsDialogs.SettingsPanel):
	"""Settings panel for the structuredOCR configuration section."""

	title = _("Structured OCR Copilot")

	# Display labels and config values for the region-mode choice, in order.
	_REGION_MODES = ("auto", "screen", "window")
	_REGION_LABELS = (_("Auto"), _("Screen"), _("Window"))

	def makeSettings(self, sizer):
		from gui.guiHelper import BoxSizerHelper

		settingsSizerHelper = BoxSizerHelper(self, sizer=sizer)
		region = str(config.conf["structuredOCR"]["regionMode"])
		self._regionModeChoice = settingsSizerHelper.addLabeledControl(
			_("Region mode:"),
			wx.Choice,
			choices=list(self._REGION_LABELS),
		)
		self._regionModeChoice.SetSelection(
			self._REGION_MODES.index(region) if region in self._REGION_MODES else 0
		)
		self._autoCopyBrfCheckBox = wx.CheckBox(
			self,
			label=_("Also copy the BRF form of every result to the clipboard"),
		)
		self._autoCopyBrfCheckBox.SetValue(bool(config.conf["structuredOCR"]["autoCopyBrf"]))
		settingsSizerHelper.addItem(self._autoCopyBrfCheckBox)
		try:
			import brailleTables

			installed = [table.fileName for table in brailleTables.listTables()]
		except Exception:
			installed = []
		currentTable = str(config.conf["structuredOCR"]["brfTable"])
		self._brfTableChoices = installed if installed else [currentTable]
		if currentTable not in self._brfTableChoices:
			self._brfTableChoices = [currentTable, *self._brfTableChoices]
		self._brfTableChoice = settingsSizerHelper.addLabeledControl(
			_("Braille table for BRF export:"),
			wx.Choice,
			choices=list(self._brfTableChoices),
		)
		self._brfTableChoice.SetSelection(self._brfTableChoices.index(currentTable))

	def onSave(self):
		regionIndex = self._regionModeChoice.GetSelection()
		if 0 <= regionIndex < len(self._REGION_MODES):
			config.conf["structuredOCR"]["regionMode"] = self._REGION_MODES[regionIndex]
		config.conf["structuredOCR"]["autoCopyBrf"] = bool(self._autoCopyBrfCheckBox.IsChecked())
		tableIndex = self._brfTableChoice.GetSelection()
		if 0 <= tableIndex < len(self._brfTableChoices):
			config.conf["structuredOCR"]["brfTable"] = self._brfTableChoices[tableIndex]


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	"""Adds structured-OCR gestures to NVDA."""

	scriptCategory = "Structured OCR Copilot"

	def __init__(self, *args, **kwargs):
		super().__init__(*args, **kwargs)
		_register_config()
		_validate_brf_table()
		if StructuredOCRSettingsPanel not in gui.settingsDialogs.NVDASettingsDialog.categoryClasses:
			gui.settingsDialogs.NVDASettingsDialog.categoryClasses.append(StructuredOCRSettingsPanel)
		self._last_document: structurer.Document | None = None

	def terminate(self):
		try:
			gui.settingsDialogs.NVDASettingsDialog.categoryClasses.remove(StructuredOCRSettingsPanel)
		except ValueError:
			pass

	# ------------------------------------------------------------------
	# OCR capture
	# ------------------------------------------------------------------

	def _resolve_rect(self, region: str):
		"""Return (left, top, width, height) for the requested region."""
		if region == "screen":
			obj = api.getDesktopObject()
		elif region == "auto":
			obj = api.getNavigatorObject()
			try:
				desktop = api.getDesktopObject()
			except Exception:
				desktop = None
			if obj is None or desktop is None or obj.location == desktop.location or not obj.location:
				obj = api.getForegroundObject()
		else:  # "window" and any unknown value
			obj = api.getForegroundObject()
		location = obj.location
		if not location or not location.width or not location.height:
			raise ValueError(f"region {region!r} has no usable rectangle")
		return location.left, location.top, location.width, location.height

	def _recognize(self, rect, on_result) -> None:
		"""Capture the rectangle and run UwpOcr (NVDA runtime only)."""
		from contentRecog import RecogImageInfo, uwpOcr

		left, top, width, height = rect
		recog = uwpOcr.UwpOcr()
		img_info = RecogImageInfo.createFromRecognizer(left, top, width, height, recog)
		bitmap = screenBitmap.ScreenBitmap(img_info.recogWidth, img_info.recogHeight)
		pixels = bitmap.captureImage(left, top, width, height)
		recog.recognize(pixels, img_info, on_result)

	def _ocr(self, region: str) -> None:
		try:
			rect = self._resolve_rect(region)
		except Exception:
			log.debugWarning("structuredOCR: no region to OCR", exc_info=True)
			ui.message(_("Nothing to OCR in this region."))
			return
		ui.message(_("Recognizing..."))
		try:
			self._recognize(rect, lambda result: self._on_ocr_result(region, result))
		except Exception:
			log.exception("structuredOCR: OCR could not start")
			ui.message(_("OCR failed to start."))

	def _on_ocr_result(self, region: str, result) -> None:
		"""Callback from contentRecog; runs on the main thread."""
		if isinstance(result, Exception):
			log.error("structuredOCR: recognition error", exc_info=result)
			ui.message(_("OCR failed."))
			return
		try:
			self._present_result(region, result)
		except Exception:
			# This callback runs inside NVDA's main loop (contentRecog
			# delivers through wx.CallAfter); an escaping exception aborts
			# NVDA, so it is caught, logged and announced instead.
			self._last_document = None
			log.exception("structuredOCR: could not present the OCR result")
			ui.message(_("Could not present the OCR result."))

	def _present_result(self, region: str, result) -> None:
		"""Structure, render and announce one successful OCR result."""
		words = structurer.words_from_ocr_lines(result.data)
		if not words:
			self._last_document = None
			ui.message(_("No text found."))
			return
		document = structurer.build_document(words, source_region=region)
		self._last_document = document
		# A fragment, not a full HTML document: nh3 strips wrapper tags and
		# keeps their text, so a <title> would leak into the readable body
		# (ADR-0005). The dialog title is browseableMessage's own parameter.
		page = renderer.render_html_fragment(document)
		ui.browseableMessage(
			page,
			title=_TITLE,
			isHtml=True,
			closeButton=True,
			copyButton=True,
		)
		ui.message(_qa_message(structurer.summarize(document)))
		if bool(config.conf["structuredOCR"]["autoCopyBrf"]):
			self._export_brf(to_file=False)

	# ------------------------------------------------------------------
	# BRF export
	# ------------------------------------------------------------------

	def _export_brf(self, to_file: bool) -> None:
		document = self._last_document
		if document is None:
			ui.message(_("Run a structured OCR first."))
			return
		try:
			brf_text, table = brf.document_to_brf(
				document,
				table_chain=_table_chain_for_config(),
				on_table_skip=_log_brf_table_skip,
			)
		except Exception:
			log.exception("structuredOCR: braille translation failed")
			ui.message(_("Braille translation failed."))
			return
		if not brf_text:
			ui.message(_("Nothing to export."))
			return
		if to_file:
			if not self._save_brf_file(brf_text):
				return
			ui.message(_("BRF file saved."))
		elif not api.copyToClip(brf_text):
			# copyToClip returns False when the clipboard is locked.
			ui.message(_("Could not copy to the clipboard."))
		else:
			ui.message(_("BRF copied to clipboard ({table}).").format(table=table))

	def _save_brf_file(self, brf_text: str) -> bool:
		dialog = wx.FileDialog(
			gui.mainFrame,
			message=_("Save BRF file"),
			defaultFile="structured-ocr.brf",
			wildcard=_("BRF files (*.brf)|*.brf|All files (*.*)|*.*"),
			style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT,
		)
		try:
			if dialog.ShowModal() != wx.ID_OK:
				return False
			path = dialog.GetPath()
		finally:
			dialog.Destroy()
		try:
			with open(path, "w", encoding="utf-8", newline="\r\n") as f:
				f.write(brf_text)
		except OSError:
			log.exception("structuredOCR: could not write BRF file")
			ui.message(_("Could not write the BRF file."))
			return False
		return True

	# ------------------------------------------------------------------
	# Scripts
	# ------------------------------------------------------------------

	def script_ocrScreen(self, gesture):
		"""OCR the whole screen and show a structured result."""
		self._ocr("screen")

	def script_ocrWindow(self, gesture):
		"""OCR the foreground window and show a structured result."""
		self._ocr("window")

	def script_ocrRegion(self, gesture):
		"""OCR the region chosen by the region mode setting."""
		self._ocr(str(config.conf["structuredOCR"]["regionMode"]))

	def script_copyBrf(self, gesture):
		"""Copy the last structured OCR result to the clipboard as BRF."""
		self._export_brf(to_file=False)

	def script_saveBrfFile(self, gesture):
		"""Save the last structured OCR result as a BRF file."""
		self._export_brf(to_file=True)

	# Default gestures live on the NVDA+Shift+Control layer: the plain
	# NVDA+Shift+R/W/O/B layer is taken by current core commands ("Set row
	# headers", "Toggle the magnifier", laptop "Report current object",
	# "Report battery status"), and a GlobalPlugin script would silently
	# shadow them. Every chord below is verified absent from the installed
	# NVDA 2026.2 documentation and runtime; tests/unit/test_plugin.py
	# asserts that against the extracted core-gesture inventory, and
	# everything remains remappable in Input Gestures.
	__gestures = {
		"kb:NVDA+Shift+Control+R": "ocrScreen",
		"kb:NVDA+Shift+Control+W": "ocrWindow",
		"kb:NVDA+Shift+Control+O": "ocrRegion",
		"kb:NVDA+Shift+Control+B": "copyBrf",
		"kb:NVDA+Shift+Control+S": "saveBrfFile",
	}
