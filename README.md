<!-- Copyright (c) Murr http://github.com/vtstv -->

# libmpv Light

**A Windows x64 build of libmpv for embedded IPTV players.** One DLL provides
network playback, hardware decoding, GPU rendering, audio, subtitles and PNG
screenshots. The measured build is **38.34 MB**, a **68.90% reduction** from the reference DLL.

[**Download for Windows x64**](https://github.com/vtstv/libmpv-light/releases/latest/download/libmpv-light-windows-x64.zip) · [Release notes](https://github.com/vtstv/libmpv-light/releases/latest) · [SHA256SUMS](https://github.com/vtstv/libmpv-light/releases/latest/download/SHA256SUMS)

Extract the ZIP and place `libmpv-2.dll` next to your 64-bit player. Keep the
license notices when redistributing. This is a shared library, with no standalone
player or installer. To check the archive in PowerShell, compare the result of
`Get-FileHash .\libmpv-light-windows-x64.zip -Algorithm SHA256` with its entry in
`SHA256SUMS`.

[Build from source](#build-from-source) · [Integration](#integration) · [Verification](#verification) · [Upstream README](README.upstream.md)

| Windows x64 runtime | DLL size | MiB |
| --- | ---: | ---: |
| [General-purpose reference build](https://github.com/shinchiro/mpv-winbuild-cmake/releases/tag/20261210) | 123,267,584 bytes | 117.56 |
| **libmpv Light** | **38,342,144 bytes** | **36.57** |
| **Saved** | **84,925,440 bytes** | **80.99** |

The Light result was measured at [`841f8f9`](https://github.com/vtstv/libmpv-light/commit/841f8f98da7a5cb2defb9f246a20ebb3d7f48fc9).
The comparison uses the uncompressed `libmpv-2.dll` files. The reference is
`mpv-dev-x86_64-20261210-git-afd386480c.7z`. The builds use different mpv
revisions. These figures measure disk space only. RAM use, CPU load and startup
time depend on the host application and workload.

## What changed

This fork adds a Windows build profile to [mpv v0.42.0](https://github.com/mpv-player/mpv/tree/v0.42.0).
The upstream C sources and [libmpv client API](include/mpv/client.h) are unchanged.
The profile selects the features and dependencies that go into the DLL.

| Component | Build choices |
| --- | --- |
| mpv | Build the shared client library without the standalone player, man pages, Lua, JavaScript or the built-in on-screen controller. |
| FFmpeg 8.1.4 | Keep native playback decoders and demuxers, add dav1d and libxml2, and omit command-line tools and capture devices. Limit encoders and muxers to the [explicit allowlist](iptv/build.sh). |
| Video | Use D3D11, D3D11VA, DXVA2, libplacebo, shaderc and SPIRV-Cross. Keep GPU shaders and software decoding. Omit OpenGL and Vulkan output backends. |
| Network | Use Windows SChannel for TLS. Include HLS, DASH, HTTP(S), RTSP, RTMP and UDP support. |
| Audio and text | Keep WASAPI, libass, FreeType, HarfBuzz, FriBidi, iconv and uchardet. |
| Linking | Link third-party dependencies statically, optimize for size, discard unused sections, fold identical code and strip symbols. Windows system DLLs remain external. |

Choose this profile when the host draws its own controls and uses D3D11.
Applications that require scripting, other graphics APIs, capture or general
transcoding should use a full build or adjust the profile.

## Build from source

Maintainers and AI agents should start with the [build and release guide](iptv/RELEASING.md)
for the size reductions, dependency updates, regression checks and publication steps.

Use Ubuntu 24.04 x86-64 or WSL 2. Run the following in a Bash shell with Git,
GCC, Make, pkg-config, NASM, Perl, curl, tar, xz-utils and Python 3.12 with
`venv` installed. Keep the build directory on the Linux filesystem.

```bash
git clone https://github.com/vtstv/libmpv-light.git
cd libmpv-light
python3 -m venv "$HOME/.venvs/libmpv-light"
source "$HOME/.venvs/libmpv-light/bin/activate"
python -m pip install meson==1.12.1 ninja==1.13.2 zstandard==0.26.0
JOBS=8 bash iptv/build.sh
(cd out/windows-x64 && sha256sum -c libmpv.sha256)
```

The [build script](iptv/build.sh) exports mpv from the current Git commit.
Commit local changes to mpv before rebuilding. The [fetcher](iptv/fetch.py)
checks SHA-256 digests for LLVM-MinGW, FFmpeg and the [pinned MSYS2 packages](iptv/msys.lock).
It unpacks the toolchain and libraries into a private work directory under
`$HOME`. The script prints that directory and retains the configure and
compiler logs there. Set `JOBS` to control parallelism.

| File under `out/windows-x64/` | Purpose |
| --- | --- |
| `libmpv-2.dll` | Runtime for the 64-bit Windows host |
| `libmpv.sha256` | Checksum of the local build |
| `imports.txt` | Direct DLL imports for dependency review |
| `source-revision.txt` | Git commit used to build mpv |

The build stops if the stripped DLL exceeds **50,000,000 bytes**. Toolchain
paths and build environments can affect the output hash. Use the checksum
generated with your own build to verify copies.

## Continuous integration

[GitHub Actions](https://github.com/vtstv/libmpv-light/actions/workflows/light.yml)
builds the runtime on Ubuntu and tests the packaged DLL on Windows. The workflow
runs on pushes and pull requests to `codex/iptv-windows`, tags matching
`light-v*`, and manual dispatch. The Windows job checks the checksum, size and
client API, then decodes a generated YUV clip and captures a PNG.

Each build produces `libmpv-light-windows-x64.zip`, `libmpv-light-sources.zip`
and `SHA256SUMS`. The source bundle contains this fork at the build revision,
FFmpeg and MSYS2 dependency sources. CI artifacts expire after 14 days.
Publishing a [release](https://github.com/vtstv/libmpv-light/releases) is a separate step.

## Integration

1. Place `libmpv-2.dll` beside the x64 host executable. Keep a backup of the
   previous DLL for comparison.
2. Select `vo=gpu-next`, `gpu-api=d3d11` and `hwdec=auto-safe`. Check
   `hwdec-current` during playback to identify the active decoder.
3. Skip `osc` if the host owns playback controls. A host supporting both builds
   can accept `MPV_ERROR_OPTION_NOT_FOUND` specifically when disabling `osc`.
   Keep error handling for all other initialization failures.
4. Use `video-format` and `audio-codec-name` for short codec identifiers.
   Descriptive codec strings can be empty in size-optimized FFmpeg builds.

## Verification

The IPTV host was tested with this build profile on Windows x64.

| Test | Coverage |
| --- | --- |
| Streaming | Local HLS and DASH over HTTP, public HLS over HTTPS |
| Video | H.264, HEVC, VP9, AV1 and MPEG-2. D3D11VA confirmed for H.264 at 720p. |
| Audio and subtitles | AAC, AC-3, E-AC-3, MP3 and Opus decoding, embedded SubRip track discovery |
| Player | Seeking, PNG screenshots, fullscreen transitions, channel switching and multi-view playback |

RTSP, RTMP and UDP were enabled at build time. Live provider interoperability
for these protocols remains unverified. Review `imports.txt` before deployment
and test the streams and GPU drivers used by your application.

## Upstream and licensing

Based on [mpv-player/mpv](https://github.com/mpv-player/mpv) at
[`b0841e8`](https://github.com/mpv-player/mpv/commit/b0841e8c4d156b8403dc1876c4cbd9011eb583f3).
See the [original documentation](README.upstream.md), [copyright notices](Copyright)
and [GPL license](LICENSE.GPL). This profile uses mpv's default GPL configuration.
The repository contains source and build instructions. Review the licenses and
source distribution requirements of all linked dependencies before distributing binaries.

Windows IPTV build profile © [Murr](http://github.com/vtstv).
