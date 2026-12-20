<!-- Copyright (c) Murr http://github.com/vtstv -->

# Maintaining and releasing libmpv Light

Start here when asked to rebuild, shrink, upgrade or publish the Windows x64 DLL.
Use the scripts at the revision you are building. Keep the profile in
[build.sh](build.sh) and the [workflow](../.github/workflows/light.yml) in sync
with this guide. A build request ends at verification. Publish only when requested.

## 1. Choose a baseline

The [first release](https://github.com/vtstv/libmpv-light/releases/tag/light-v0.42.0-1)
used commit `21428a65e4bdf18ac126fc4d57833c0fe7435b41`, mpv v0.42.0,
FFmpeg 8.1.4 and LLVM-MinGW 20261215 UCRT. The stripped DLL was 38,342,144 bytes
with client API 2.6. Its published SHA-256 was
`4f1c58e74f9352e70d819a17f4da6d24cf4132717c28760bcfd4220698089863`.
Use that digest only for the published file. Rebuilds can differ by environment.

For a historical rebuild, clone with `--branch light-v0.42.0-1`. For a new release,
start from `codex/iptv-windows` in `vtstv/libmpv-light`. Record the base commit and
change one component at a time. Compare against the last working package on the
same machine and streams. Keep upstream source changes separate from profile changes.

## 2. Trim at configure and link time

Build from source. Never edit a finished DLL, pack it with UPX or move dependencies
into sidecar DLLs to meet the **50,000,000 byte** limit. Measure the stripped
`libmpv-2.dll` before ZIP compression. This limit measures disk space only.

| Layer | What to cut | What to preserve |
| --- | --- | --- |
| FFmpeg tools | `--disable-autodetect --disable-shared --disable-debug --disable-doc --disable-programs --disable-avdevice` | `--enable-static` and the explicit dependencies below |
| Encoding | `--disable-encoders` then `--enable-encoder=png,mjpeg,bmp,rawvideo,wrapped_avframe` | Image output including PNG screenshots and frame handling |
| Muxing | `--disable-muxers` then `--enable-muxer=image2,image2pipe,matroska,mp4,mpegts,webm` | Image and selected container output |
| mpv | `-Dcplayer=false -Dbuild-date=false -Dwin32-smtc=disabled` and disable manpage, HTML and PDF builds | `-Dlibmpv=true`, Win32 threads, WASAPI and client ABI 2 |
| Rendering | `-Dgl=disabled -Dvulkan=disabled` | `-Dd3d11=enabled -Dd3d-hwaccel=enabled`, gpu-next, libplacebo, shaderc and SPIRV-Cross |
| Optional dependencies | Keep Lua, JavaScript, OSC and optical disc libraries out of the isolated package set | Host controls, libass, FreeType, HarfBuzz, FriBidi, DirectWrite, iconv and uchardet |

Keep FFmpeg's native decoders, demuxers, parsers, bitstream filters, filters and
network protocols available. Do not apply the output allowlists to input formats.
Keep `--enable-zlib --enable-libxml2 --enable-libdav1d --enable-schannel --enable-d3d11va --enable-dxva2 --enable-iconv`
for compressed data, DASH, AV1, HTTPS, hardware acceleration and text conversion.
Keep software decoding available when hardware decoding fails.

**Known regression** — FFmpeg `--enable-small` removed codec descriptions.
The host could stay on “Connecting” with video already playing because
`video-codec` or `audio-codec` was empty. Leave that flag off. Check
`video-format` and `audio-codec-name` and observe actual playback.
With OSC absent, a host setting `osc=no` may receive `MPV_ERROR_OPTION_NOT_FOUND`
(-5). Handle only that specific optional setting. Report other errors.

Compile with `-Oz -ffunction-sections -fdata-sections`. Keep static third-party
linking, `--gc-sections`, `--icf=all` and the final `llvm-strip` step. If size
grows, compare `ff-config.log`, `mp-config.log`, generated FFmpeg component
lists, the Ninja link command and `imports.txt` with the baseline. Check for
newly detected libraries and debug sections before removing features.
Stop if meeting the limit would break required playback.

## 3. Update pins only for an intentional upgrade

1. For mpv, review the upstream tag, `meson.options` and `include/mpv/client.h`.
   Preserve the fork README, notices, build profile and workflow. Check renamed
   options and review the configured feature summary after each upgrade.
2. Verify upstream archive checksums before updating [fetch.py](fetch.py).
   Change the LLVM-MinGW extracted directory in `build.sh` with the toolchain URL.
   Change FFmpeg's URL, digest, extracted directory and source/notice paths in
   `fetch.py`, `build.sh` and [package.py](package.py) together.
3. For MSYS2, use the [CLANG64 database](https://repo.msys2.org/mingw/clang64/clang64.db).
   Copy each selected package's `%SHA256SUM%` and `%FILENAME%` into
   [msys.lock](msys.lock) in the existing format. Inspect its `.PKGINFO` for
   `pkgbase` and `pkgver`. Match each distinct base and version to its
   [source archive](https://repo.msys2.org/mingw/sources/) and record its verified
   SHA-256 and filename in [sources.lock](sources.lock). Split packages can share
   one source, for example gettext-runtime comes from gettext. Review notices
   including [libass.COPYING](libass.COPYING) against the matching sources.
4. Keep CLANG64 static archives and exclude `.dll.a` import libraries. Inspect
   updated `.pc` files before trusting the substitutions in `build.sh`. They
   remove unused GLib and Vulkan requirements and select static shaderc and
   SPIRV-Cross dependencies. A changed pattern can silently skip a substitution.
   Review the resulting link line and Windows imports.
5. On a missing archive or digest mismatch, stop and investigate the pin.
   Never disable verification or silently substitute a newer package.

## 4. Build a committed revision

Use Bash on Ubuntu 24.04 x86-64 or WSL 2 with a Linux home directory.
Run from the repository root. Commit reviewed changes first. The script exports
mpv with `git archive HEAD` but reads scripts, locks and some notices from disk.
A dirty checkout can produce a mismatched source bundle.

```bash
set -euo pipefail
sudo apt-get update
sudo apt-get install -y build-essential pkg-config nasm python3-venv perl git curl tar xz-utils ca-certificates
/usr/bin/python3 -m venv "$HOME/.venvs/libmpv-light"
source "$HOME/.venvs/libmpv-light/bin/activate"
python -m pip install meson==1.12.1 ninja==1.13.2 zstandard==0.26.0
test -z "$(git status --porcelain)"
sha=$(git rev-parse HEAD)
JOBS=8 bash iptv/build.sh
out=out/windows-x64
test "$(cat "$out/source-revision.txt")" = "$sha"
(cd "$out" && sha256sum -c SHA256SUMS)
cat "$out/imports.txt"
stat -c '%s bytes' "$out/libmpv-2.dll"
```

Lower `JOBS` if memory is tight. The printed work directory retains
`ff-config.log`, `ff-build.log`, `mp-config.log` and `mp-build.log`.
After a failure, ignore any stale files under `out/`. Investigate the first
failing stage and rebuild. Only Windows system imports should remain.

## 5. Verify the package

Run this in Windows PowerShell from the matching checkout with 64-bit Python.
Use a fresh extraction directory for each test.

```powershell
$ErrorActionPreference = 'Stop'
$out = 'out/windows-x64'
$runtime = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
Expand-Archive "$out/libmpv-light-windows-x64.zip" $runtime
if ((Get-FileHash "$runtime/libmpv-2.dll").Hash -ne (Get-FileHash "$out/libmpv-2.dll").Hash) {
    throw 'Packaged DLL differs from standalone DLL'
}
if ((Get-Content "$runtime/source-revision.txt" -Raw).Trim() -ne (git rev-parse HEAD)) {
    throw 'Unexpected source revision'
}
python iptv/smoke.py $runtime
if ($LASTEXITCODE) { throw 'Windows smoke test failed' }
```

[smoke.py](smoke.py) checks the checksum, size, API, local video decoding and PNG
capture. Also inspect both ZIP inventories for notices and matching mpv, FFmpeg
and MSYS2 sources. GitHub's automatic source archives omit dependency archives.

Test in the host with known working samples. Record pass, fail or untested for
each group and disclose gaps in release notes.

- HTTPS HLS, DASH, MPEG-TS, RTSP, RTMP and UDP. Switch channels and reconnect.
- H.264, HEVC, VP9, AV1 and MPEG-2. Check D3D11 presentation, hardware decode
  where supported and forced software decode. Confirm playback leaves Connecting.
- WASAPI audio, AAC, AC-3, E-AC-3, MP3 and Opus. Switch tracks, mute and resume.
- SRT and ASS subtitles with non-ASCII text. Save and open a PNG during playback.
  Stop, restart and close the host.

## 6. Publish only a verified candidate

Push the reviewed commit to the fork. Check the [Actions run](https://github.com/vtstv/libmpv-light/actions/workflows/light.yml)
for that SHA. Both Ubuntu and Windows jobs must pass. The workflow builds and
tests only. Its artifact expires after 14 days. If using the CI artifact, extract
the standalone DLL from its runtime ZIP and verify it against the included
`SHA256SUMS`. Never mix local and CI outputs.

Use Bash with GitHub CLI from the same checkout. Choose an unused
`light-v<mpv-version>-<revision>` tag. Increment the revision for a new build
of the same upstream version. Prepare English notes with the changes, size,
API, test results, limitations and source bundle link. Update README measurements
before the final build if needed. Keep the existing latest-download filenames.

```bash
set -euo pipefail
repo=vtstv/libmpv-light
sha=$(git rev-parse HEAD)
out=out/windows-x64
: "${tag:?Set the new Light tag}" "${notes:?Set the release notes file path}"
[[ "$tag" =~ ^light-v[0-9]+\.[0-9]+\.[0-9]+-[1-9][0-9]*$ ]]
test -s "$notes"
test -z "$(git status --porcelain)"
test "$(cat "$out/source-revision.txt")" = "$sha"
remote=$(git ls-remote "https://github.com/$repo.git" refs/heads/codex/iptv-windows "refs/tags/$tag")
test "$remote" = "$sha"$'\t'refs/heads/codex/iptv-windows
(cd "$out" && sha256sum -c SHA256SUMS)
gh release create "$tag" -R "$repo" --target "$sha" --latest \
  --title "libmpv Light $tag — Windows x64" --notes-file "$notes" \
  "$out/libmpv-light-windows-x64.zip" "$out/libmpv-2.dll" \
  "$out/libmpv-light-sources.zip" "$out/SHA256SUMS"
check=$(mktemp -d)
gh release download "$tag" -R "$repo" --dir "$check"
cmp "$out/SHA256SUMS" "$check/SHA256SUMS"
(cd "$check" && sha256sum -c SHA256SUMS)
gh release view "$tag" -R "$repo" --json url,assets,tagName
```

Check the README download links and repeat the Windows test with `$out` pointing
to the downloaded files. Report the URL, commit, byte count, SHA-256 and checks
actually performed. Never overwrite an existing tag or upload the whole output
directory. Keep local agent instructions, logs, credentials and host application
files outside public commits and release assets.
