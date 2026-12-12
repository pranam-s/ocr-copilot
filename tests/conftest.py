# Shared test setup.
#
# - Puts addon/globalPlugins on sys.path so the add-on package imports.
# - Provides fixture loading (word-box JSON files).
# - Installs fake NVDA modules (for test_plugin) BEFORE anything imports
#   the plugin package, since a real GlobalPlugin imports NVDA internals
#   at module level.

import json
import sys
import types
from pathlib import Path
from typing import ClassVar

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
ADDON_GLOBALPLUGINS = REPO_ROOT / "addon" / "globalPlugins"
FIXTURES = Path(__file__).resolve().parent / "unit" / "fixtures"

for path in (str(REPO_ROOT), str(ADDON_GLOBALPLUGINS)):
	if path not in sys.path:
		sys.path.insert(0, path)


def load_fixture(name: str) -> list:
	"""Load a word-box fixture as a list of structurer.Word."""
	from structuredOCR.structurer import Word

	raw = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
	return [
		Word(
			text=w["text"],
			x=float(w["x"]),
			y=float(w["y"]),
			width=float(w["width"]),
			height=float(w["height"]),
		)
		for w in raw["words"]
	]


def load_fixture_lines(name: str) -> list[list[dict]]:
	"""Load a fixture as UwpOcr-style lines of word dicts."""
	raw = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
	return [[dict(w) for w in raw["words"]]]


class FakeRect:
	def __init__(self, left, top, width, height):
		self.left, self.top, self.width, self.height = left, top, width, height

	def __eq__(self, other):
		return isinstance(other, FakeRect) and (
			self.left,
			self.top,
			self.width,
			self.height,
		) == (other.left, other.top, other.width, other.height)

	def __repr__(self):
		return f"FakeRect({self.left}, {self.top}, {self.width}, {self.height})"


class FakeNvdaObject:
	"""Duck-typed stand-in for an NVDAObject with a location."""

	def __init__(self, rect=None):
		self.location = rect


class FakeConfigConf:
	"""config.conf stand-in: .spec dict plus section access."""

	def __init__(self, values=None):
		self.spec = {}
		self.values = values or {
			"regionMode": "auto",
			"autoCopyBrf": False,
			"brfTable": "en-ueb-g1.ctb",
		}

	def __getitem__(self, section):
		return self.values


class FakeUi:
	"""ui module stand-in recording user-facing output."""

	def __init__(self):
		self.reset()

	def reset(self):
		self.messages: list[str] = []
		self.browse_calls: list[dict] = []

	def message(self, text, *args, **kwargs):
		self.messages.append(str(text))

	def browseableMessage(
		self,
		message,
		title=None,
		isHtml=False,
		closeButton=False,
		copyButton=False,
		sanitizeHtmlFunc=None,
	):
		self.browse_calls.append(
			{
				"message": message,
				"title": title,
				"isHtml": isHtml,
				"closeButton": closeButton,
				"copyButton": copyButton,
			}
		)


class FakeApi:
	def __init__(self):
		self.desktop = FakeNvdaObject(FakeRect(0, 0, 1920, 1080))
		self.foreground = FakeNvdaObject(FakeRect(10, 20, 800, 600))
		self.navigator = self.foreground
		self.reset()

	def reset(self):
		self.copied: list[str] = []
		self.copy_result = True
		self.foreground = FakeNvdaObject(FakeRect(10, 20, 800, 600))
		self.navigator = self.foreground
		self.desktop = FakeNvdaObject(FakeRect(0, 0, 1920, 1080))

	def getDesktopObject(self):
		return self.desktop

	def getForegroundObject(self):
		return self.foreground

	def getNavigatorObject(self):
		return self.navigator

	def copyToClip(self, text):
		self.copied.append(text)
		return self.copy_result


class FakeLog:
	def __init__(self):
		self.reset()

	def reset(self):
		self.records: list[tuple] = []

	def _rec(self, *args, **kwargs):
		self.records.append((args, kwargs))

	debugWarning = error = exception = warning = info = debug = _rec


class FakeAddonHandler(types.ModuleType):
	"""addonHandler stand-in recording initTranslation calls."""

	def __init__(self):
		super().__init__("addonHandler")
		self.init_translation_calls = 0

	def initTranslation(self):
		self.init_translation_calls += 1


class FakeBrailleTablesModule(types.ModuleType):
	"""brailleTables stand-in with a controllable installed-table set."""

	DEFAULT_TABLES: ClassVar[list[str]] = ["en-ueb-g1.ctb", "en-us-g1.ctb"]
	table_names: ClassVar[list[str]] = list(DEFAULT_TABLES)

	def listTables(self):
		return [types.SimpleNamespace(fileName=name) for name in type(self).table_names]


class FakeSizer:
	def __init__(self):
		self.items = []

	def Add(self, item, *args, **kwargs):
		self.items.append(item)


class FakeChoice:
	def __init__(self, parent=None, choices=None, **kwargs):
		self.parent = parent
		self.choices = list(choices or [])
		self.selection = -1

	def SetSelection(self, index):
		self.selection = index

	def GetSelection(self):
		return self.selection


class FakeCheckBox:
	def __init__(self, parent=None, label=""):
		self.parent = parent
		self.label = label
		self._value = False

	def SetValue(self, value):
		self._value = bool(value)

	def GetValue(self):
		return self._value

	def IsChecked(self):
		return self._value


class FakeBoxSizerHelper:
	def __init__(self, parent, sizer=None):
		self.parent = parent
		self.sizer = sizer
		self.labeled = []
		self.items = []

	def addLabeledControl(self, label, control_class, **kwargs):
		control = control_class(self.parent, **kwargs)
		self.labeled.append((label, control))
		return control

	def addItem(self, item):
		self.items.append(item)


class FakeSettingsPanel:
	"""SettingsPanel stand-in: builds via makeSettings like the real base."""

	title = ""

	def __init__(self, parent=None):
		self.parent = parent
		self.settingsSizer = FakeSizer()
		self.makeSettings(self.settingsSizer)

	def makeSettings(self, sizer):
		raise NotImplementedError

	def onSave(self):
		raise NotImplementedError


class FakeFileDialog:
	"""wx.FileDialog stand-in whose outcome the test controls."""

	def __init__(self, parent, message="", defaultFile="", wildcard="", style=0):
		self.parent = parent
		self.message = message
		self.defaultFile = defaultFile
		self.wildcard = wildcard
		self.style = style
		self.outcome_path = None  # None => user cancels
		self.destroyed = False

	def ShowModal(self):
		if self.outcome_path:
			return FakeWxModule.ID_OK
		return FakeWxModule.ID_CANCEL

	def GetPath(self):
		return self.outcome_path

	def Destroy(self):
		self.destroyed = True


class FakeWxModule(types.ModuleType):
	"""Minimal wx stand-in with just what the plugin touches."""

	ID_OK = 5101
	ID_CANCEL = 5102
	FD_SAVE = 0x0004
	FD_OVERWRITE_PROMPT = 0x0200
	FileDialog = FakeFileDialog
	Choice = FakeChoice
	CheckBox = FakeCheckBox


class FakeRecogResult:
	def __init__(self, data):
		self.data = data


class FakeUwpOcr:
	language = "en-US"
	# Deliberately shared across instances so tests can inspect the last
	# call without holding the fake object (reset in the fixture).
	calls: ClassVar[list] = []
	result_data: ClassVar[list] = []

	def recognize(self, pixels, img_info, on_result):
		type(self).calls.append((pixels, img_info, on_result))
		on_result(FakeRecogResult(type(self).result_data))


class FakeContentRecogModule(types.ModuleType):
	"""contentRecog stand-in good enough for the plugin flow."""

	def __init__(self):
		super().__init__("contentRecog")

		class RecogImageInfo:
			def __init__(self, recog_width, recog_height):
				self.recogWidth = recog_width
				self.recogHeight = recog_height

			@staticmethod
			def createFromRecognizer(left, top, width, height, recognizer):
				return RecogImageInfo(width, height)

		self.RecogImageInfo = RecogImageInfo
		self.uwpOcr = types.SimpleNamespace(UwpOcr=FakeUwpOcr)


def _module(name: str, **attrs):
	"""Build a real module instance (hypothesis hashes sys.modules values)."""
	mod = types.ModuleType(name)
	for key, value in attrs.items():
		setattr(mod, key, value)
	return mod


FAKES: dict = {}


def _build_and_install_fakes() -> None:
	"""Create the fake NVDA module set ONCE and pin it in sys.modules.

	The plugin package binds these modules at import time, so the objects
	must stay stable across tests (per-test isolation comes from reset()).
	"""
	FakeUwpOcr.calls = []
	FakeUwpOcr.result_data = []
	ui = FakeUi()
	api = FakeApi()
	conf = FakeConfigConf()
	log = FakeLog()
	addon_handler = FakeAddonHandler()
	braille_tables = FakeBrailleTablesModule("brailleTables")
	gui_module = _module("gui", mainFrame=object())
	settings_dialogs = _module(
		"gui.settingsDialogs",
		SettingsPanel=FakeSettingsPanel,
		NVDASettingsDialog=types.SimpleNamespace(categoryClasses=[]),
	)
	gui_helper = _module("gui.guiHelper", BoxSizerHelper=FakeBoxSizerHelper)
	gui_module.settingsDialogs = settings_dialogs
	gui_module.guiHelper = gui_helper
	fakes = {
		"globalPluginHandler": _module(
			"globalPluginHandler",
			GlobalPlugin=type("GlobalPlugin", (), {"__init__": lambda self, *a, **kw: None}),
		),
		"addonHandler": addon_handler,
		"brailleTables": braille_tables,
		"logHandler": _module("logHandler", log=log),
		"ui": ui,
		"api": api,
		"config": _module("config", conf=conf),
		"screenBitmap": _module(
			"screenBitmap",
			ScreenBitmap=lambda w, h: types.SimpleNamespace(captureImage=lambda *a: object()),
		),
		"contentRecog": FakeContentRecogModule(),
		"wx": FakeWxModule("wx"),
		"gui": gui_module,
		"gui.settingsDialogs": settings_dialogs,
		"gui.guiHelper": gui_helper,
	}
	for name, module in fakes.items():
		sys.modules[name] = module
	FAKES.update(fakes)


@pytest.fixture()
def fake_nvda():
	"""Reset the fake NVDA environment; yield fakes plus a fresh plugin."""
	FAKES["ui"].reset()
	FAKES["api"].reset()
	FAKES["logHandler"].log.reset()
	FAKES["brailleTables"].table_names = list(FakeBrailleTablesModule.DEFAULT_TABLES)
	FAKES["config"].conf.values = {
		"regionMode": "auto",
		"autoCopyBrf": False,
		"brfTable": "en-ueb-g1.ctb",
	}
	FAKES["config"].conf.spec.clear()
	settings_dialogs = sys.modules.get("gui.settingsDialogs")
	if settings_dialogs is not None:
		settings_dialogs.NVDASettingsDialog.categoryClasses.clear()
	FakeUwpOcr.calls = []
	FakeUwpOcr.result_data = []
	import structuredOCR

	yield types.SimpleNamespace(
		ui=FAKES["ui"],
		api=FAKES["api"],
		config=FAKES["config"],
		log=FAKES["logHandler"].log,
		wx=FAKES["wx"],
		content_recog=FAKES["contentRecog"],
		addon_handler=FAKES["addonHandler"],
		plugin=structuredOCR.GlobalPlugin(),
	)


# The add-on package imports NVDA modules at its top level, so the fakes
# must exist before ANY test module imports structuredOCR.* (conftest is
# imported by pytest before collecting test modules).
_build_and_install_fakes()
