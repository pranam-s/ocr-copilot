# Spike plugin: go/no-go checks for the OCR Copilot add-on.
# Installed as %APPDATA%\nvda\addons\zzSpike\globalPlugins\zzSpike\__init__.py
# Writes findings to spike/report.txt. Removed after the spike; findings are
# committed as evidence (docs/adr/0001-spike-verdict.md).

import inspect
import os
import traceback

import globalPluginHandler
import wx

# Repo-relative at spike time: <repo checkout>\spike\report.txt.
REPORT = os.path.join(os.path.dirname(__file__), "..", "..", "..", "spike", "report.txt")

SAMPLE_HTML = (
	"<h1>Quarterly Report</h1>"
	"<p>Plain paragraph text.</p>"
	"<h2>Revenue</h2>"
	"<h3>By region</h3>"
	"<h4>Note</h4><h5>H5</h5><h6>H6</h6>"
	'<table><tr><th scope="col">Name</th><th scope="col">Qty</th></tr>'
	"<tr><td>Apples</td><td>3</td></tr>"
	"<tr><td>Pears</td><td>12</td></tr></table>"
	"<ul><li>first item</li><li>second item</li></ul>"
)


def _w(line):
	with open(REPORT, "a", encoding="utf-8") as f:
		f.write(line + "\n")


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	def __init__(self, *args, **kwargs):
		super().__init__(*args, **kwargs)
		wx.CallLater(8000, self._runChecks)

	def _runChecks(self):
		_w("=== SPIKE RUN (deferred 8s after plugin load) ===")
		try:
			import ui
			import nh3

			sig = str(inspect.signature(ui.browseableMessage))
			_w("SIG: " + sig)
			clean = nh3.clean(SAMPLE_HTML)
			_w("CLEAN: " + clean)
			for tag in (
				"<h1>", "<h2>", "<h3>", "<h4>", "<h5>", "<h6>",
				"<table>", '<th scope="col">', "<tr>", "<td>", "<ul>", "<li>", "<p>",
			):
				_w(("PRESERVED " if tag in clean else "STRIPPED ") + tag)
			try:
				ui.browseableMessage(
					clean,
					title="OCR Copilot spike",
					isHtml=True,
					closeButton=True,
					copyButton=True,
				)
				_w("BROWSEABLE: OK (no exception)")
			except Exception:
				_w("BROWSEABLE-EXC: " + traceback.format_exc())
		except Exception:
			_w("OUTER-EXC: " + traceback.format_exc())
		wx.CallLater(1500, self._runOcr)

	def _runOcr(self):
		try:
			from contentRecog import RecogImageInfo, uwpOcr
			import api
			import screenBitmap

			obj = api.getForegroundObject()
			loc = obj.location
			_w("OCR-LOC: %r" % (loc,))
			recog = uwpOcr.UwpOcr()
			_w("OCR-LANG: %r" % recog.language)
			imgInfo = RecogImageInfo.createFromRecognizer(
				loc.left, loc.top, loc.width, loc.height, recog,
			)
			sb = screenBitmap.ScreenBitmap(imgInfo.recogWidth, imgInfo.recogHeight)
			pixels = sb.captureImage(loc.left, loc.top, loc.width, loc.height)

			def onResult(result):
				try:
					if isinstance(result, Exception):
						_w("OCR-EXC: %r" % result)
						return
					_w("OCR-LINES: %d" % len(result.data))
					nwords = sum(len(line) for line in result.data)
					_w("OCR-WORDS: %d" % nwords)
					for line in result.data[:3]:
						_w(
							"OCR-LINE-SAMPLE: %r"
							% [(w2["text"], w2["x"], w2["y"], w2["width"], w2["height"]) for w2 in line]
						)
					heights = sorted(
						{w2["height"] for line in result.data for w2 in line},
						reverse=True,
					)
					_w("OCR-DISTINCT-HEIGHTS: %r" % heights[:8])
				except Exception:
					_w("OCR-CB-EXC: " + traceback.format_exc())

			recog.recognize(pixels, imgInfo, onResult)
			_w("OCR-STARTED")
		except Exception:
			_w("OCR-OUTER-EXC: " + traceback.format_exc())
		wx.CallLater(3000, self._runLouis)

	def _runLouis(self):
		try:
			import louisHelper

			result = louisHelper.translate(["en-ueb-g1.ctb"], "Hello world 123")
			_w("LOUIS-RESULT: %r" % (result,))
		except Exception:
			_w("LOUIS-EXC: " + traceback.format_exc())
		_w("=== SPIKE DONE ===")

	def terminate(self):
		super().terminate()
