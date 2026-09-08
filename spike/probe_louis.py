"""Probe NVDA's bundled liblouis.dll directly via ctypes to resolve the
cell-encoding mystery seen in the spike report (spike: 'h' cell == 104,
expected UEB g1 dots 1,2,5 == 19).

Ground truth needed for the BRF exporter design. Run with the project venv:
    .venv/Scripts/python.exe spike/probe_louis.py
"""

import ctypes
import ctypes.util
import os

NVDA_DIR = r"C:\Program Files\NVDA"
os.add_dll_directory(NVDA_DIR)
os.add_dll_directory(os.path.join(NVDA_DIR, "lib"))

dll = ctypes.CDLL(os.path.join(NVDA_DIR, "liblouis.dll"))

dll.lou_version.restype = ctypes.c_char_p
print("liblouis version:", dll.lou_version().decode())

# Determine widechar size: NVDA builds liblouis with 16-bit or 32-bit widechar.
# lou_charSize() exists in liblouis >= 3.14.
if hasattr(dll, "lou_charSize"):
    dll.lou_charSize.restype = ctypes.c_int
    print("widechar size:", dll.lou_charSize())

WCHAR = ctypes.c_uint32

TABLE = os.path.join(NVDA_DIR, "louis", "tables", "en-ueb-g1.ctb").encode()
MODE_DOTS_IO = 0x8000


def translate(table: bytes, text: str):
    text_buf = (WCHAR * (len(text) + 1))(*[ord(c) for c in text] + [0])
    inlen = ctypes.c_int(len(text))
    outlen = ctypes.c_int(len(text) * 4 + 16)
    out_buf = (WCHAR * outlen.value)()
    typeform = (WCHAR * len(text))()  # all zero = plain text
    ok = dll.lou_translateString(
        table,
        text_buf,
        ctypes.byref(inlen),
        out_buf,
        ctypes.byref(outlen),
        typeform,
        None,  # mapping
        None,  # outputPositions
        None,  # inputPositions
        None,  # cursorPos
        ctypes.c_int(MODE_DOTS_IO),
    )
    if not ok:
        return None, "translate failed"
    cells = [out_buf[i] & 0xFF for i in range(outlen.value)]
    return cells, None


TABLES_DIR = os.path.join(NVDA_DIR, "louis", "tables")
for name in ("en-ueb-g1.ctb", "en-us-g1.ctb"):
    t = os.path.join(TABLES_DIR, name).encode()
    for probe in ("Hello world 123", "h", "e", "a", "123", "Revenue"):
        cells, err = translate(t, probe)
        print(f"{name} {probe!r} -> {cells} {err or ''}")
print("done")
