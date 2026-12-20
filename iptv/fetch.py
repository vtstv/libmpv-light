# Copyright (c) Murr http://github.com/vtstv
"""Fetch pinned inputs for an isolated x86-64 Windows cross build."""
import hashlib
import subprocess
import tarfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import zstandard


def fetch(url, digest, path):
    if not path.exists():
        temp = path.with_suffix(path.suffix + ".part")
        subprocess.run(["curl", "-fsSL", "--retry", "3", "--proto", "=https",
                        url, "-o", str(temp)], check=True)
        temp.replace(path)
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"SHA256 mismatch for {path}")


def package(spec):
    digest, filename = spec.split()
    path = Path(filename)
    fetch("https://repo.msys2.org/mingw/clang64/" + filename, digest, path)
    with path.open("rb") as stream:
        with zstandard.ZstdDecompressor().stream_reader(stream) as reader:
            with tarfile.open(fileobj=reader, mode="r|") as archive:
                for item in archive:
                    if (item.isfile() and item.name.startswith(
                            ("clang64/include/", "clang64/lib/", "clang64/share/"))
                            and not item.name.endswith(".dll.a")):
                        archive.extract(item, filter="data")


sources = [
    ("llvm.tar.xz", "https://github.com/mstorsjo/llvm-mingw/releases/download/"
     "20261215/llvm-mingw-20261215-ucrt-ubuntu-22.04-x86_64.tar.xz",
     "7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be"),
    ("ff.tar.xz", "https://ffmpeg.org/releases/ffmpeg-8.1.4.tar.xz",
     "8155bdaf6640bfcec206d543a152832d1737a225eb64edf7d9e4f912f0f04bac"),
]

if __name__ == "__main__":
    for name, url, sha in sources:
        fetch(url, sha, Path(name))
        subprocess.run(["tar", "xf", name], check=True)

    lock = Path(__file__).with_name("msys.lock").read_text().splitlines()
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(package, (s for s in lock if s and not s.startswith("#"))))
