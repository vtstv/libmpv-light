# Copyright (c) Murr http://github.com/vtstv
"""Package only runtime files and the corresponding source inputs."""
import hashlib
from pathlib import Path
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile

from fetch import fetch

repo = Path(__file__).resolve().parents[1]
work = Path(sys.argv[1]).resolve()
out = repo / "out/windows-x64"
revision = (out / "source-revision.txt").read_text().strip()
sources = work / "dist-src"
sources.mkdir(exist_ok=True)
lock = repo / "iptv/sources.lock"
archives = []
for line in lock.read_text().splitlines():
    if not line or line.startswith("#"):
        continue
    digest, filename = line.split()
    archive = sources / filename
    fetch("https://repo.msys2.org/mingw/sources/" + filename, digest, archive)
    archives.append(archive)

mpv = sources / "mpv-light.tar.gz"
subprocess.run(["git", "-C", str(repo), "archive", "--prefix=mpv-light/",
                "-o", str(mpv), revision], check=True)

with ZipFile(out / "libmpv-light-sources.zip", "w") as bundle:
    bundle.write(mpv, mpv.name)
    bundle.write(work / "ff.tar.xz", "ffmpeg-8.1.4.tar.xz")
    bundle.write(lock, "msys2/sources.lock")
    for archive in archives:
        bundle.write(archive, "msys2/" + archive.name)

with ZipFile(out / "libmpv-light-windows-x64.zip", "w", ZIP_DEFLATED, compresslevel=9) as bundle:
    for name in ("libmpv-2.dll", "libmpv.sha256", "imports.txt", "source-revision.txt"):
        bundle.write(out / name, name)
    for name in ("Copyright", "LICENSE.GPL", "LICENSE.LGPL", "README.md"):
        bundle.write(repo / name, name)
    bundle.write(repo / "iptv/libass.COPYING", "licenses/libass/COPYING")
    bundle.write(work / "toolchain/LICENSE.TXT", "licenses/llvm-mingw/LICENSE.TXT")
    for path in (work / "ffmpeg-8.1.4").glob("COPYING*"):
        bundle.write(path, "licenses/ffmpeg/" + path.name)
    licenses = work / "clang64/share/licenses"
    for path in sorted(licenses.rglob("*")):
        if path.is_file():
            bundle.write(path, "licenses/" + path.relative_to(licenses).as_posix())

with (out / "SHA256SUMS").open("w") as sums:
    for name in ("libmpv-2.dll", "libmpv-light-windows-x64.zip", "libmpv-light-sources.zip"):
        with (out / name).open("rb") as binary:
            digest = hashlib.file_digest(binary, "sha256").hexdigest()
        sums.write(f"{digest}  {name}\n")
