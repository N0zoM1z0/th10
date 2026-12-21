#!/usr/bin/env bash
# Build the replay-test helpers under build/runtime/:
#   tracer.exe        frame/watch tracer (pinned VC7.1 cl.exe)
#   replay-clock.so   ELF32 LD_PRELOAD pacing library
#   wineprefix/       runtime-test prefix template (separate from the build prefix)
#   th10.cfg          windowed configuration without the startup dialog
set -euo pipefail
repo=$(cd -- "$(dirname -- "$0")/../.." && pwd)
out=$repo/build/runtime
mkdir -p "$out"
wine_bin=$(dirname "$("$repo/scripts/shared_runtime.py" --describe wine -- |
  python3 -c 'import json,sys; print(json.load(sys.stdin)["executable"])')")

# Compile the tracer with the pinned compiler through the repository's Wine.
msvc=$repo/.tools/msvc710-sp1
w() { WINEPREFIX="$repo/.tools/wineprefix-msvc710-sp1" "$wine_bin/winepath" -w "$1" 2>/dev/null | tr -d '\r'; }
cp "$repo/scripts/runtime/tracer.cpp" "$out/"
(cd "$out" && INCLUDE="$(w "$msvc/Vc7/include");$(w "$msvc/Vc7/PlatformSDK/Include")" \
  LIB="$(w "$msvc/Vc7/lib");$(w "$msvc/Vc7/PlatformSDK/Lib")" \
  nice -n 10 timeout 300s "$repo/scripts/run-headless-wine.sh" wine "$msvc/Vc7/bin/cl.exe" \
  /nologo /MT /O1 tracer.cpp /link /SUBSYSTEM:CONSOLE /OUT:tracer.exe > tracer-build.log)
rm -f "$out/tracer.cpp" "$out/tracer.obj"

gcc -m32 -shared -fPIC -nostdlib -O2 "$repo/scripts/runtime/replay-clock.c" -o "$out/replay-clock.so"

if [ ! -f "$out/wineprefix/system.reg" ]; then
  WINEARCH=win32 WINEPREFIX="$out/wineprefix" WINEDEBUG=-all WINEDLLOVERRIDES=mscoree,mshtml= \
    "$wine_bin/wine" reg add 'HKCU\Software\Wine\WineDbg' /v ShowCrashDialog /t REG_DWORD /d 0 /f > /dev/null
  WINEPREFIX="$out/wineprefix" "$wine_bin/wineserver" -k || true
fi

# Format 0x100003, windowed (+0x1D), options 0 (no display-mode dialog).
echo 030010000000010002000300ffffffffffffffff0400580258020001010100026450000000000000000000000000000000000000 |
  xxd -r -p > "$out/th10.cfg"
ls -la "$out/tracer.exe" "$out/replay-clock.so" "$out/th10.cfg"
