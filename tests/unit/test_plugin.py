# Unit tests for the NVDA plugin glue, against faked NVDA modules.


from conftest import FakeUwpOcr, load_fixture_lines
from nvda_core_chords import DOCUMENTED_NVDA_CORE_CHORDS

MODULE = "structuredOCR"


class TestConfig:
	def test_config_spec_registered(self, fake_nvda):
		assert "structuredOCR" in fake_nvda.config.conf.spec
		spec = fake_nvda.config.conf.spec["structuredOCR"]
		assert "regionMode" in spec
		assert "autoCopyBrf" in spec
		assert "brfTable" in spec

	def test_init_translation_called_at_import(self, fake_nvda):
		# AR-005: the NVDA developer guide requires addonHandler.initTranslation()
		# before any translatable string resolves for the add-on; without it
		# `_` only ever resolves NVDA-core messages.
		assert fake_nvda.addon_handler.init_translation_calls >= 1


class TestBrfTableConfig:
	"""Inventory P1 #22: brfTable is validated at config load, never at export."""

	def test_valid_default_table_is_kept_silently(self, fake_nvda):
		# The fixture constructs GlobalPlugin (which validates) with the
		# default table installed: nothing logged, value untouched.
		assert fake_nvda.config.conf.values["brfTable"] == "en-ueb-g1.ctb"
		assert fake_nvda.log.records == []

	def test_valid_nondefault_installed_table_is_kept(self, fake_nvda):
		import structuredOCR as mod

		fake_nvda.config.conf.values["brfTable"] = "en-us-g1.ctb"
		mod._validate_brf_table()
		assert fake_nvda.config.conf.values["brfTable"] == "en-us-g1.ctb"
		assert fake_nvda.log.records == []

	def test_invalid_table_warns_and_falls_back(self, fake_nvda):
		import structuredOCR as mod

		fake_nvda.config.conf.values["brfTable"] = "bogus.ctb"
		mod._validate_brf_table()
		assert fake_nvda.config.conf.values["brfTable"] == "en-ueb-g1.ctb"
		assert any(
			"bogus.ctb" in str(args) and "not an installed braille table" in str(args)
			for args, _kwargs in fake_nvda.log.records
		)

	def test_empty_table_warns_and_falls_back(self, fake_nvda):
		import structuredOCR as mod

		fake_nvda.config.conf.values["brfTable"] = ""
		mod._validate_brf_table()
		assert fake_nvda.config.conf.values["brfTable"] == "en-ueb-g1.ctb"

	def test_table_only_differing_in_case_is_rejected(self, fake_nvda):
		# Table names are file names; the installed set matches exactly.
		import structuredOCR as mod

		fake_nvda.config.conf.values["brfTable"] = "EN-UEB-G1.CTB"
		mod._validate_brf_table()
		assert fake_nvda.config.conf.values["brfTable"] == "en-ueb-g1.ctb"

	def test_uninstalled_table_reset_at_plugin_construction(self, fake_nvda):
		import structuredOCR as mod

		fake_nvda.config.conf.values["brfTable"] = "bogus.ctb"
		mod.GlobalPlugin()
		assert fake_nvda.config.conf.values["brfTable"] == "en-ueb-g1.ctb"

	def test_enumeration_failure_keeps_value_and_warns(self, fake_nvda, monkeypatch):
		# If the installed set cannot be enumerated, validation degrades to
		# a warning; the export-time chain fallback still protects the user.
		import brailleTables
		import structuredOCR as mod

		def boom():
			raise RuntimeError("no table inventory")

		fake_nvda.config.conf.values["brfTable"] = "bogus.ctb"
		monkeypatch.setattr(brailleTables, "listTables", boom)
		mod._validate_brf_table()  # must not raise
		assert fake_nvda.config.conf.values["brfTable"] == "bogus.ctb"
		assert any("could not enumerate" in str(args) for args, _kwargs in fake_nvda.log.records)


class TestGestures:
	def test_gesture_map_present(self, fake_nvda):
		# Class-body "__gestures" is name-mangled; NVDA reads the mangled
		# per-class key when walking the MRO.
		cls_dict = type(fake_nvda.plugin).__dict__
		gestures = next(v for k, v in cls_dict.items() if k.endswith("__gestures"))
		assert gestures["kb:NVDA+Shift+Control+R"] == "ocrScreen"
		assert gestures["kb:NVDA+Shift+Control+W"] == "ocrWindow"
		assert gestures["kb:NVDA+Shift+Control+O"] == "ocrRegion"
		assert gestures["kb:NVDA+Shift+Control+B"] == "copyBrf"
		assert gestures["kb:NVDA+Shift+Control+S"] == "saveBrfFile"

	def test_default_gestures_do_not_shadow_core_bindings(self, fake_nvda):
		# AR-003 regression: the original defaults (NVDA+Shift+R/W/O/B)
		# hijacked live NVDA 2026.2 commands. Every default gesture must be
		# absent from the documented core inventory extracted from the
		# installed NVDA (tests/unit/nvda_core_chords.py).
		cls_dict = type(fake_nvda.plugin).__dict__
		gestures = next(v for k, v in cls_dict.items() if k.endswith("__gestures"))
		assert gestures, "no default gestures defined"
		for key in gestures:
			chord = key.removeprefix("kb:").lower()
			assert chord not in DOCUMENTED_NVDA_CORE_CHORDS, f"{key} shadows a documented core NVDA command"

	def test_scripts_exist_and_documented(self, fake_nvda):
		plugin = fake_nvda.plugin
		for name in ("ocrScreen", "ocrWindow", "ocrRegion", "copyBrf", "saveBrfFile"):
			script = getattr(plugin, f"script_{name}")
			assert script.__doc__, f"script_{name} needs a docstring"


class TestRegionResolution:
	def test_screen_region_uses_desktop(self, fake_nvda):
		plugin = fake_nvda.plugin
		rect = plugin._resolve_rect("screen")
		assert rect == (0, 0, 1920, 1080)

	def test_window_region_uses_foreground(self, fake_nvda):
		rect = fake_nvda.plugin._resolve_rect("window")
		assert rect == (10, 20, 800, 600)

	def test_auto_uses_navigator_object(self, fake_nvda):
		from conftest import FakeNvdaObject, FakeRect

		fake_nvda.api.navigator = FakeNvdaObject(FakeRect(30, 40, 200, 100))
		rect = fake_nvda.plugin._resolve_rect("auto")
		assert rect == (30, 40, 200, 100)

	def test_auto_falls_back_to_window_for_desktop(self, fake_nvda):
		from conftest import FakeNvdaObject, FakeRect

		# Navigator pointing at the desktop is not a usable region.
		fake_nvda.api.navigator = FakeNvdaObject(FakeRect(0, 0, 1920, 1080))
		rect = fake_nvda.plugin._resolve_rect("auto")
		assert rect == (10, 20, 800, 600)

	def test_unusable_region_announces(self, fake_nvda):
		from conftest import FakeNvdaObject

		fake_nvda.api.foreground = FakeNvdaObject(None)
		fake_nvda.plugin._ocr("window")
		assert fake_nvda.ui.messages
		assert "Nothing to OCR" in fake_nvda.ui.messages[-1]


class TestOcrFlow:
	def test_recognize_wires_content_recog(self, fake_nvda):
		plugin = fake_nvda.plugin
		received = []
		plugin._recognize((1, 2, 300, 200), received.append)
		assert len(FakeUwpOcr.calls) == 1
		_pixels, img_info, callback = FakeUwpOcr.calls[0]
		assert (img_info.recogWidth, img_info.recogHeight) == (300, 200)
		assert callback is not None

	def test_full_flow_shows_browse_mode_html(self, fake_nvda):
		plugin = fake_nvda.plugin
		FakeUwpOcr.result_data = load_fixture_lines("quarterly_report")
		plugin._ocr("window")
		assert len(fake_nvda.ui.browse_calls) == 1
		call = fake_nvda.ui.browse_calls[0]
		assert call["isHtml"] is True
		assert call["closeButton"] is True
		assert call["copyButton"] is True
		assert "<h1>Quarterly Report</h1>" in call["message"]
		assert '<th scope="col">Name</th>' in call["message"]
		# QA summary is announced.
		assert any("headings" in m for m in fake_nvda.ui.messages)
		# Document is kept for BRF export.
		assert plugin._last_document is not None
		assert plugin._last_document.word_count == 21

	def test_ocr_error_is_announced(self, fake_nvda):
		plugin = fake_nvda.plugin
		plugin._on_ocr_result("window", RuntimeError("engine exploded"))
		assert any("OCR failed" in m for m in fake_nvda.ui.messages)

	def test_empty_result_announced(self, fake_nvda):
		plugin = fake_nvda.plugin
		plugin._on_ocr_result("window", type("R", (), {"data": []})())
		assert any("No text found" in m for m in fake_nvda.ui.messages)
		assert plugin._last_document is None


class TestBrfExport:
	def test_copy_brf_without_result(self, fake_nvda):
		fake_nvda.plugin.script_copyBrf(None)
		assert any("Run a structured OCR first" in m for m in fake_nvda.ui.messages)
		assert fake_nvda.api.copied == []

	def test_copy_brf_after_ocr(self, fake_nvda, monkeypatch):
		import structuredOCR.brf as brf_module

		monkeypatch.setattr(
			brf_module,
			"translate_to_brf",
			lambda text, table_chain, on_table_skip=None: (text.upper(), table_chain[0]),
		)
		plugin = fake_nvda.plugin
		FakeUwpOcr.result_data = load_fixture_lines("quarterly_report")
		plugin._ocr("window")
		plugin.script_copyBrf(None)
		assert len(fake_nvda.api.copied) == 1
		assert "QUARTERLY REPORT" in fake_nvda.api.copied[0]
		assert any("BRF copied" in m for m in fake_nvda.ui.messages)

	def test_copy_brf_failure_is_graceful(self, fake_nvda, monkeypatch):
		import structuredOCR.brf as brf_module

		def boom(text, table_chain, on_table_skip=None):
			raise RuntimeError("liblouis missing")

		monkeypatch.setattr(brf_module, "translate_to_brf", boom)
		plugin = fake_nvda.plugin
		FakeUwpOcr.result_data = load_fixture_lines("quarterly_report")
		plugin._ocr("window")
		plugin.script_copyBrf(None)
		assert any("Braille translation failed" in m for m in fake_nvda.ui.messages)

	def test_export_logs_each_skipped_table(self, fake_nvda, monkeypatch):
		# Inventory P1 #22: per-table skips are logged with which table and why.
		import structuredOCR.brf as brf_module

		def skip_then_succeed(text, table_chain, on_table_skip=None):
			if on_table_skip is not None:
				on_table_skip(table_chain[0], RuntimeError("table file missing"))
			return text.upper(), table_chain[-1]

		monkeypatch.setattr(brf_module, "translate_to_brf", skip_then_succeed)
		plugin = fake_nvda.plugin
		FakeUwpOcr.result_data = load_fixture_lines("quarterly_report")
		plugin._ocr("window")
		plugin.script_copyBrf(None)
		assert len(fake_nvda.api.copied) == 1  # export still succeeded
		assert any(
			"en-ueb-g1.ctb" in str(args) and "table file missing" in str(args)
			for args, _kwargs in fake_nvda.log.records
		)

	def test_copy_brf_clipboard_locked_is_announced(self, fake_nvda, monkeypatch):
		import structuredOCR.brf as brf_module

		monkeypatch.setattr(
			brf_module,
			"translate_to_brf",
			lambda text, table_chain, on_table_skip=None: (text, table_chain[0]),
		)
		fake_nvda.api.copy_result = False  # clipboard busy
		plugin = fake_nvda.plugin
		FakeUwpOcr.result_data = load_fixture_lines("quarterly_report")
		plugin._ocr("window")
		plugin.script_copyBrf(None)
		assert any("Could not copy" in m for m in fake_nvda.ui.messages)
		assert not any("BRF copied" in m for m in fake_nvda.ui.messages)

	def test_auto_copy_brf_setting(self, fake_nvda, monkeypatch):
		import structuredOCR.brf as brf_module

		monkeypatch.setattr(
			brf_module,
			"translate_to_brf",
			lambda text, table_chain, on_table_skip=None: (text, table_chain[0]),
		)
		fake_nvda.config.conf.values["autoCopyBrf"] = True
		plugin = fake_nvda.plugin
		FakeUwpOcr.result_data = load_fixture_lines("quarterly_report")
		plugin._ocr("window")
		assert len(fake_nvda.api.copied) == 1

	def test_save_brf_to_file(self, fake_nvda, tmp_path, monkeypatch):
		import structuredOCR.brf as brf_module
		from conftest import FakeFileDialog

		monkeypatch.setattr(
			brf_module,
			"translate_to_brf",
			lambda text, table_chain, on_table_skip=None: (text, table_chain[0]),
		)
		target = tmp_path / "out.brf"
		plugin = fake_nvda.plugin
		FakeUwpOcr.result_data = load_fixture_lines("quarterly_report")
		plugin._ocr("window")

		# Patch the plugin's wx reference to our controllable dialog.
		dialog = FakeFileDialog.__new__(FakeFileDialog)
		dialog.outcome_path = str(target)
		dialog.destroyed = False
		dialog.ShowModal = lambda: fake_nvda.wx.ID_OK
		dialog.GetPath = lambda: str(target)
		dialog.Destroy = lambda: setattr(dialog, "destroyed", True)
		monkeypatch.setattr(fake_nvda.wx, "FileDialog", lambda *a, **kw: dialog)
		plugin.script_saveBrfFile(None)
		assert target.read_text(encoding="utf-8").startswith("Quarterly")
		assert any("BRF file saved" in m for m in fake_nvda.ui.messages)

	def test_save_brf_cancelled(self, fake_nvda, tmp_path, monkeypatch):
		import structuredOCR.brf as brf_module
		from conftest import FakeFileDialog

		monkeypatch.setattr(
			brf_module,
			"translate_to_brf",
			lambda text, table_chain, on_table_skip=None: (text, table_chain[0]),
		)
		plugin = fake_nvda.plugin
		FakeUwpOcr.result_data = load_fixture_lines("quarterly_report")
		plugin._ocr("window")

		dialog = FakeFileDialog.__new__(FakeFileDialog)
		dialog.ShowModal = lambda: fake_nvda.wx.ID_CANCEL
		dialog.Destroy = lambda: None
		monkeypatch.setattr(fake_nvda.wx, "FileDialog", lambda *a, **kw: dialog)
		plugin.script_saveBrfFile(None)
		assert not any("BRF file saved" in m for m in fake_nvda.ui.messages)


class TestOcrRegionSetting:
	def test_ocr_region_uses_configured_mode(self, fake_nvda, monkeypatch):
		plugin = fake_nvda.plugin
		fake_nvda.config.conf.values["regionMode"] = "screen"
		captured = []
		monkeypatch.setattr(plugin, "_recognize", lambda rect, cb: captured.append(rect))
		plugin.script_ocrRegion(None)
		assert captured == [(0, 0, 1920, 1080)]


class TestFailurePaths:
	def test_qa_message_includes_warnings(self, fake_nvda):
		import structuredOCR as mod
		from structuredOCR.structurer import QaSummary

		summary = QaSummary(
			headings=0,
			paragraphs=4,
			list_blocks=0,
			list_items=0,
			tables=0,
			table_rows=0,
			words=50,
			warnings=("No headings were detected.",),
		)
		text = mod._qa_message(summary)
		assert text.endswith(". No headings were detected.")

	def test_register_config_survives_broken_spec(self, fake_nvda, monkeypatch):
		import structuredOCR as mod

		class BrokenConf:
			@property
			def spec(self):
				raise RuntimeError("config not ready")

		monkeypatch.setattr(mod, "config", type("C", (), {"conf": BrokenConf()}))
		fake_nvda.log.reset()
		mod._register_config()  # must not raise
		assert fake_nvda.log.records, "expected a logged warning"

	def test_auto_handles_desktop_query_failure(self, fake_nvda, monkeypatch):
		from conftest import FakeNvdaObject, FakeRect

		def boom():
			raise RuntimeError("desktop gone")

		fake_nvda.api.getDesktopObject = boom
		fake_nvda.api.navigator = FakeNvdaObject(FakeRect(30, 40, 200, 100))
		# Navigator cannot be validated without a desktop, so the plugin
		# falls back to the foreground window.
		rect = fake_nvda.plugin._resolve_rect("auto")
		assert rect == (10, 20, 800, 600)

	def test_recognize_start_failure_announced(self, fake_nvda, monkeypatch):
		plugin = fake_nvda.plugin

		def boom(rect, cb):
			raise RuntimeError("no recognizer")

		monkeypatch.setattr(plugin, "_recognize", boom)
		plugin._ocr("window")
		assert any("OCR failed to start" in m for m in fake_nvda.ui.messages)

	def test_presentation_failure_is_announced_never_raised(self, fake_nvda, monkeypatch):
		# The contentRecog callback runs inside NVDA's main loop; a raising
		# callback aborts NVDA. Structuring must fail into a message instead.
		import types

		import structuredOCR.structurer as structurer_module

		def boom(words, **kwargs):
			raise RuntimeError("no structure")

		monkeypatch.setattr(structurer_module, "build_document", boom)
		plugin = fake_nvda.plugin
		result = types.SimpleNamespace(data=load_fixture_lines("quarterly_report"))
		plugin._on_ocr_result("window", result)  # must not raise
		assert any("Could not present" in m for m in fake_nvda.ui.messages)
		assert fake_nvda.log.records, "expected the failure to be logged"
		assert fake_nvda.ui.browse_calls == []
		assert plugin._last_document is None

	def test_save_brf_write_failure_announced(self, fake_nvda, monkeypatch):
		import structuredOCR.brf as brf_module
		from conftest import FakeFileDialog

		monkeypatch.setattr(
			brf_module,
			"translate_to_brf",
			lambda text, table_chain, on_table_skip=None: (text, table_chain[0]),
		)
		plugin = fake_nvda.plugin
		FakeUwpOcr.result_data = load_fixture_lines("quarterly_report")
		plugin._ocr("window")

		dialog = FakeFileDialog.__new__(FakeFileDialog)
		dialog.ShowModal = lambda: fake_nvda.wx.ID_OK
		dialog.GetPath = lambda: r"Z:\no-such-dir\out.brf"
		dialog.Destroy = lambda: None
		monkeypatch.setattr(fake_nvda.wx, "FileDialog", lambda *a, **kw: dialog)
		plugin.script_saveBrfFile(None)
		assert any("Could not write" in m for m in fake_nvda.ui.messages)


class TestScriptDelegation:
	def test_script_ocr_screen_delegates(self, fake_nvda, monkeypatch):
		captured = []
		monkeypatch.setattr(fake_nvda.plugin, "_ocr", lambda region: captured.append(region))
		fake_nvda.plugin.script_ocrScreen(None)
		assert captured == ["screen"]

	def test_script_ocr_window_delegates(self, fake_nvda, monkeypatch):
		captured = []
		monkeypatch.setattr(fake_nvda.plugin, "_ocr", lambda region: captured.append(region))
		fake_nvda.plugin.script_ocrWindow(None)
		assert captured == ["window"]


class TestSettingsPanel:
	def test_panel_registered_on_plugin_init(self, fake_nvda):
		import gui.settingsDialogs as settings_dialogs
		import structuredOCR

		assert structuredOCR.StructuredOCRSettingsPanel in settings_dialogs.NVDASettingsDialog.categoryClasses

	def test_terminate_unregisters_panel(self, fake_nvda):
		import gui.settingsDialogs as settings_dialogs
		import structuredOCR

		classes = settings_dialogs.NVDASettingsDialog.categoryClasses
		assert structuredOCR.StructuredOCRSettingsPanel in classes
		fake_nvda.plugin.terminate()
		assert structuredOCR.StructuredOCRSettingsPanel not in classes

	def test_make_settings_reflects_config(self, fake_nvda):
		import structuredOCR

		fake_nvda.config.conf.values["regionMode"] = "window"
		fake_nvda.config.conf.values["autoCopyBrf"] = True
		fake_nvda.config.conf.values["brfTable"] = "en-us-g1.ctb"
		panel = structuredOCR.StructuredOCRSettingsPanel(parent=None)
		assert panel._regionModeChoice.GetSelection() == 2
		assert panel._autoCopyBrfCheckBox.IsChecked() is True
		assert panel._brfTableChoices[panel._brfTableChoice.GetSelection()] == "en-us-g1.ctb"

	def test_on_save_persists_choices(self, fake_nvda):
		import structuredOCR

		panel = structuredOCR.StructuredOCRSettingsPanel(parent=None)
		panel._regionModeChoice.SetSelection(1)
		panel._autoCopyBrfCheckBox.SetValue(True)
		panel._brfTableChoice.SetSelection(0)
		panel.onSave()
		values = fake_nvda.config.conf.values
		assert values["regionMode"] == "screen"
		assert values["autoCopyBrf"] is True
		assert values["brfTable"] == "en-ueb-g1.ctb"


class TestExportHonesty:
	def test_empty_document_export_announces_nothing_to_export(self, fake_nvda):
		import structuredOCR

		fake_nvda.plugin._last_document = structuredOCR.structurer.build_document([])
		fake_nvda.plugin.script_copyBrf(None)
		assert any("Nothing to export" in m for m in fake_nvda.ui.messages)
		assert fake_nvda.api.copied == []

	def test_no_text_result_clears_last_document(self, fake_nvda):
		plugin = fake_nvda.plugin
		FakeUwpOcr.result_data = load_fixture_lines("quarterly_report")
		plugin._ocr("window")
		assert plugin._last_document is not None
		FakeUwpOcr.result_data = []
		plugin._ocr("window")
		assert any("No text found" in m for m in fake_nvda.ui.messages)
		assert plugin._last_document is None
