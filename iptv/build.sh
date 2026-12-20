#!/usr/bin/env bash
# Copyright (c) Murr http://github.com/vtstv
set -euo pipefail
trap 'tail -n 25 "$work"/*.log >&2 || true' ERR
repo=$(cd "$(dirname "$0")/.." && pwd)
destination="$repo/out/windows-x64"
mkdir -p "$destination"
work=$(mktemp -d "$HOME/iptv-build.XXXXXXXX")
echo "Build directory: $work"
cd "$work"
jobs=${JOBS:-$(nproc)}
[[ "$jobs" =~ ^[1-9][0-9]*$ ]] || { echo "Invalid JOBS" >&2; exit 1; }
# Use the committed tree so Git metadata and Windows checkout settings stay out of Meson.
mkdir mpv
git -C "$repo" -c core.autocrlf=false archive HEAD | tar -xf - -C mpv
git -C "$repo" rev-parse HEAD > source-revision.txt
python3 "$repo/iptv/fetch.py"
ln -s llvm-mingw-20261215-ucrt-ubuntu-22.04-x86_64 toolchain
export PATH="$PWD/toolchain/bin:$PATH"
root=$PWD
export PKG_CONFIG_LIBDIR="$root/out/lib/pkgconfig:$root/clang64/lib/pkgconfig"
export PKG_CONFIG_PATH=
mkdir -p out
sed -i "s|^prefix=/clang64|prefix=$root/clang64|" clang64/lib/pkgconfig/*.pc

(
cd ffmpeg-8.1.4
./configure \
    --prefix="$root/out" \
    --target-os=mingw32 \
    --arch=x86_64 \
    --enable-cross-compile \
    --cross-prefix=x86_64-w64-mingw32- \
    --cc=x86_64-w64-mingw32-clang \
    --host-cc=gcc \
    --pkg-config=pkg-config \
    --pkg-config-flags=--static \
    --disable-autodetect \
    --enable-static \
    --disable-shared \
    --disable-debug \
    --disable-doc \
    --disable-programs \
    --disable-avdevice \
    --disable-encoders \
    --enable-encoder=png,mjpeg,bmp,rawvideo,wrapped_avframe \
    --disable-muxers \
    --enable-muxer=image2,image2pipe,matroska,mp4,mpegts,webm \
    --optflags=-Oz \
    --enable-zlib \
    --enable-libxml2 \
    --enable-libdav1d \
    --enable-schannel \
    --enable-d3d11va \
    --enable-dxva2 \
    --enable-iconv \
    --extra-cflags="-I$root/clang64/include -ffunction-sections -fdata-sections -DXML_STATIC" \
    --extra-ldflags="-L$root/clang64/lib -static -Wl,--gc-sections" \
    --extra-libs=-liconv >../ff-config.log 2>&1
make -j"$jobs" >../ff-build.log 2>&1
make install >>../ff-build.log 2>&1
)
# Resolve only static Windows libraries in the private prefix.
pc=clang64/lib/pkgconfig
sed -i 's/glib-2.0 >=  *2.30.0, //g' "$pc/harfbuzz.pc"
sed -i 's/, vulkan,/,/' "$pc/libplacebo.pc"
sed -i 's/-lshaderc_shared/-lshaderc_combined -lglslang -lSPIRV -lMachineIndependent -lOSDependent -lGenericCodeGen -lSPIRV-Tools-opt -lSPIRV-Tools/' "$pc/shaderc.pc"
sed -i 's/-lspirv-cross-c-shared/-lspirv-cross-c -lspirv-cross-hlsl -lspirv-cross-msl -lspirv-cross-cpp -lspirv-cross-reflect -lspirv-cross-glsl -lspirv-cross-util -lspirv-cross-core/' "$pc/spirv-cross-c-shared.pc"
cat > windows.ini <<EOF
[binaries]
c = 'x86_64-w64-mingw32-clang'
cpp = 'x86_64-w64-mingw32-clang++'
ar = 'llvm-ar'
strip = 'llvm-strip'
windres = 'x86_64-w64-mingw32-windres'
pkg-config = 'pkg-config'
[host_machine]
system = 'windows'
cpu_family = 'x86_64'
cpu = 'x86_64'
endian = 'little'
[built-in options]
c_args = ['-Oz','-ffunction-sections','-fdata-sections','-DPL_STATIC','-DASS_STATIC','-DFRIBIDI_LIB_STATIC','-DXML_STATIC','-I$root/clang64/include']
c_link_args = ['-static','-Wl,--gc-sections,--icf=all,--no-insert-timestamp','-L$root/clang64/lib','-lc++','-lc++abi','-lunwind','-lpthread','-lshlwapi','-luserenv','-lntdll','-lbcrypt','-ldwrite','-lws2_32']
EOF
ln -sf "$root/clang64/lib/libiconv.a" toolchain/x86_64-w64-mingw32/lib/libiconv.a
ln -sf "$root/clang64/include/iconv.h" toolchain/x86_64-w64-mingw32/include/iconv.h
meson setup build mpv -Diconv=enabled -Duchardet=enabled --cross-file windows.ini --buildtype=release --prefer-static --wrap-mode=nofallback -Dcplayer=false -Dbuild-date=false -Dlibmpv=true -Dstrip=true -Dgl=disabled -Dvulkan=disabled -Dd3d11=enabled -Dd3d-hwaccel=enabled -Dwasapi=enabled -Dwin32-threads=enabled -Dwin32-smtc=disabled -Dmanpage-build=disabled -Dhtml-build=disabled -Dpdf-build=disabled >mp-config.log 2>&1
ninja -C build -j"$jobs" >mp-build.log 2>&1
llvm-strip -o libmpv-2.dll build/libmpv-2.dll
stat -c%s libmpv-2.dll
sha256sum libmpv-2.dll
llvm-objdump -p libmpv-2.dll | grep 'DLL Name' | tee imports.txt
test "$(stat -c%s libmpv-2.dll)" -le 50000000
cp libmpv-2.dll imports.txt source-revision.txt "$destination/"
sha256sum libmpv-2.dll > "$destination/libmpv.sha256"
python3 "$repo/iptv/package.py" "$work"
echo "Output: $destination"
