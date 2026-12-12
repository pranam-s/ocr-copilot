# Build customizations for the structuredOCR add-on.
# Change this file instead of sconstruct or manifest files, whenever possible.

from site_scons.site_tools.NVDATool.typings import AddonInfo

# Since some strings in `addon_info` are translatable,
# we need to include them in the .po files.
# Gettext recognizes only strings given as parameters to the `_` function.
from site_scons.site_tools.NVDATool.utils import _

addon_info = AddonInfo(
	# Add-on identifier. Letters only so it stays store-safe.
	addon_name="structuredOCR",
	# Translators: Summary/title for this add-on
	addon_summary=_("Structured OCR Copilot"),
	# Translators: Long description shown in the add-on store.
	addon_description=_(
		"Reads the screen or foreground window with Windows OCR and reconstructs "
		"document structure: headings, paragraphs, lists and tables with real "
		"reading order, shown in browse mode. Can also export the result as "
		"computer-braille BRF. Free and fully offline; no cloud services."
	),
	addon_version="0.1.2",
	# Translators: what's new content for the add-on version.
	addon_changelog=_(
		"A settings panel is now available under Structured OCR Copilot in "
		"NVDA settings: region mode, automatic BRF clipboard copy, and the "
		"braille table for export can be adjusted there instead of by hand. "
		"Empty results no longer announce a successful export, and a failed "
		"OCR no longer leaves the previous document ready to export."
	),
	addon_author="Svarik",
	addon_url="https://github.com/svarik-hq/ocr-copilot",
	addon_sourceURL="https://github.com/svarik-hq/ocr-copilot",
	addon_docFileName="readme.html",
	# 2026.1 is the version family this add-on was developed and
	# spike-validated against (tested on 2026.2), not the API appearance:
	# browseableMessage isHtml dates to 2016.2 (#4908), copy/close buttons
	# to 2024.2 (#17018), nh3 sanitization by default to 2025.1.
	addon_minimumNVDAVersion="2026.1.0",
	# Verified against NVDA 2026.2 on the dev machine.
	addon_lastTestedNVDAVersion="2026.2.0",
	addon_updateChannel=None,
	addon_license="GPL version 3 or later",
	addon_licenseURL="https://www.gnu.org/licenses/gpl-3.0.txt",
)

# All add-on python sources.
pythonSources: list[str] = [
	"addon/globalPlugins/structuredOCR/*.py",
]

# Files that contain strings for translation.
i18nSources: list[str] = pythonSources + ["buildVars.py"]

# Files ignored when building the nvda-addon file.
# Paths are relative to the addon directory; patterns match path components
# from the right (pathlib Path.match semantics), so "*.pyc" excludes
# compiled bytecode anywhere in the tree.
excludedFiles: list[str] = ["*.pyc", "*.pyo"]

# Base language for the add-on documentation.
baseLanguage: str = "en"

# Markdown extensions: tables are used in readme.md.
markdownExtensions: list[str] = ["markdown.extensions.tables"]

brailleTables: dict[str, dict[str, object]] = {}
symbolDictionaries: dict[str, dict[str, object]] = {}
speechDictionaries: dict[str, dict[str, object]] = {}
