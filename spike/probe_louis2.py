import ctypes, os
NVDA_DIR = r"C:\Program Files\NVDA"
os.add_dll_directory(NVDA_DIR)
dll = ctypes.CDLL(os.path.join(NVDA_DIR, "liblouis.dll"))
WCHAR = ctypes.c_uint32
TABLES = os.path.join(NVDA_DIR, "louis", "tables")
T = os.path.join(TABLES, "en-ueb-g1.ctb").encode()

def ts(text, mode):
    text_buf = (WCHAR * (len(text)+1))(*[ord(c) for c in text] + [0])
    inlen = ctypes.c_int(len(text)); outlen = ctypes.c_int(64)
    out_buf = (WCHAR * 64)()
    tf = (WCHAR * len(text))()
    ok = dll.lou_translateString(T, text_buf, ctypes.byref(inlen), out_buf,
        ctypes.byref(outlen), tf, None, None, None, None, ctypes.c_int(mode))
    return ok, [out_buf[i] for i in range(outlen.value)]

for probe in ("h", "Hello"):
    for mode in (0, 0x8000):
        ok, raw = ts(probe, mode)
        hexes = [hex(v) for v in raw]
        print(f"{probe!r} mode={mode:#x} ok={ok} raw={raw} hex={hexes}")
