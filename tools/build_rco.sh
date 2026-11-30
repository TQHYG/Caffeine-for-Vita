#!/usr/bin/env bash
# Regenerate resource/caffeine.rco from resource/caffeine.xml and resource/texture/caffeine.png.
#
# Requirements: cmake, a host C/C++ compiler, git, network access on first run.

set -euo pipefail

PSP2CXML_TAG="d971a9a9892c122b4edef15d335326b2a551fec4"

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
work="${PSP2CXML_WORK_DIR:-$root/build-tools}"
src="$work/psp2cxml-tool"
build="$work/psp2cxml-tool-build"
tool="$build/psp2cxml-tool"

if [[ ! -x "$tool" ]]; then
    mkdir -p "$work"
    if [[ ! -d "$src/.git" ]]; then
        git clone https://github.com/Princess-of-Sleeping/psp2cxml-tool "$src"
    fi
    git -C "$src" fetch --depth 1 origin "$PSP2CXML_TAG" 2>/dev/null || true
    git -C "$src" checkout -f "$PSP2CXML_TAG"
    # Use GitHub's official madler/zlib release mirror (identical SHA-256) so builds do not depend
    # on www.zlib.net availability.
    sed -i 's|https://www.zlib.net/fossils/zlib-1.3.1.tar.gz|https://github.com/madler/zlib/releases/download/v1.3.1/zlib-1.3.1.tar.gz|g' \
        "$src/CMakeLists.txt"
    rm -rf "$build"
    cmake -S "$src" -B "$build" \
        -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_POLICY_VERSION_MINIMUM=3.5
    cmake --build "$build" --parallel "$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)"
fi

cd "$root/resource"
# psp2cxml-tool expects a path with a directory separator, so keep the "./" prefix.
"$tool" ./caffeine.xml
ls -l caffeine.rco
