# Copyright (c) Murr http://github.com/vtstv
"""Windows smoke test of the extracted x64 runtime. No network or GPU required."""
import ctypes as c
import hashlib
from pathlib import Path
import sys
import tempfile
import time

folder = Path(sys.argv[1]).resolve()
path = folder / "libmpv-2.dll"
expected = (folder / "libmpv.sha256").read_text().split()[0]
if path.stat().st_size > 50_000_000 or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
    raise RuntimeError("Unexpected DLL size or digest")
dll = c.CDLL(str(path))


def api(name, result, *args):
    fn = getattr(dll, "mpv_" + name)
    fn.restype = result
    fn.argtypes = args
    return fn


ptr, string = c.c_void_p, c.c_char_p
version = api("client_api_version", c.c_ulong)()
if version >> 16 != 2:
    raise RuntimeError(f"Unexpected client API {version}")
initialize = api("initialize", c.c_int, ptr)
option = api("set_option_string", c.c_int, ptr, string, string)
command = api("command", c.c_int, ptr, c.POINTER(string))
destroy = api("terminate_destroy", None, ptr)
handle = api("create", ptr)()
if not handle:
    raise RuntimeError("mpv_create failed")


def send(*args):
    return command(handle, (string * (len(args) + 1))(*(a.encode() for a in args), None))


try:
    for key, value in [(b"config", b"no"), (b"ao", b"null"), (b"vo", b"null"),
                       (b"hwdec", b"no"), (b"keep-open", b"yes")]:
        if option(handle, key, value) < 0:
            raise RuntimeError(key)
    if initialize(handle) < 0:
        raise RuntimeError("mpv_initialize failed")
    with tempfile.TemporaryDirectory() as temp:
        video = Path(temp) / "bars.y4m"
        png = Path(temp) / "frame.png"
        video.write_bytes(b"YUV4MPEG2 W64 H64 F25:1 Ip A1:1 C420jpeg\n" +
                          (b"FRAME\n" + bytes(range(64, 128)) * 64 + bytes([128]) * 2048) * 50)
        if send("loadfile", str(video)) < 0:
            raise RuntimeError("Load failed")
        for _ in range(100):
            time.sleep(.1)
            if send("screenshot-to-file", str(png), "video") >= 0 and png.exists():
                data = png.read_bytes()
                if data.startswith(b"\x89PNG\r\n\x1a\n") and data[-8:-4] == b"IEND":
                    print(f"PASS: API {version >> 16}.{version & 65535}, {path.stat().st_size} bytes, valid PNG")
                    break
        else:
            raise RuntimeError("No complete PNG screenshot")
finally:
    destroy(handle)
