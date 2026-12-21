#!/usr/bin/env bash
# Play one replay under the frame tracer in a private Xvfb and Wine prefix.
# Usage: run-replay.sh OUT_DIR GAME_EXE REPLAY STAGE_INDEX MAX_MINUTES BP SPEC...
#   STAGE_INDEX: replay-menu row (0 = Stage 1; Extra-only replays select Extra).
#   BP/SPEC: see tracer.cpp. Environment:
#   TH10_GAME_DIR      directory holding th10.dat and thbgm.dat (required)
#   REPLAY_CLOCK_RATE  optional QPC pacing multiplier (needs REPLAY_FLAGS_ADDR)
#   REPLAY_FLAGS_ADDR  hex address of the runtime flags word (0x474CA0 in retail);
#                      pacing pauses while bit 0x2 (stage loading) is set
#   FIXED_TIME=1       run for MAX_MINUTES instead of stopping when frames end
set -u
repo=$(cd -- "$(dirname -- "$0")/../.." && pwd)
rt=$repo/build/runtime
if [ "${1:-}" = "--inner" ]; then inner_mode=1; shift; else inner_mode=0; fi
dir=$(realpath -m "$1"); exe=$(realpath "$2"); replay=$(realpath "$3"); stage=$4; minutes=$5; shift 5
wine_bin=$(dirname "$("$repo/scripts/shared_runtime.py" --describe wine -- |
  python3 -c 'import json,sys; print(json.load(sys.stdin)["executable"])')")
if [ $inner_mode = 0 ]; then
  : "${TH10_GAME_DIR:?set TH10_GAME_DIR to the folder with th10.dat and thbgm.dat}"
  [ -x "$rt/tracer.exe" ] || { echo "run scripts/runtime/prepare.sh first" >&2; exit 2; }
  rm -rf "$dir"; mkdir -p "$dir/replay"
  ln -s "$TH10_GAME_DIR/th10.dat" "$dir/th10.dat"; ln -s "$TH10_GAME_DIR/thbgm.dat" "$dir/thbgm.dat"
  cp "$rt/th10.cfg" "$dir/"; cp "$exe" "$dir/game.exe"; cp "$rt/tracer.exe" "$dir/"
  cp "$replay" "$dir/replay/th10_01.rpy"
  # TH10 holds a single-instance mutex: each concurrent run gets its own
  # wineserver through a hard-linked copy of the template prefix.
  cp -al "$rt/wineprefix" "$dir/prefix"
  exec xvfb-run -a -s '-screen 0 1024x768x24 -nolisten tcp' \
    bash "$0" --inner "$dir" "$exe" "$replay" "$stage" "$minutes" "$@"
fi

# Shared Factory Wine, called directly (no repository build lock).
export PATH="$wine_bin:$PATH" WINEARCH=win32 WINEPREFIX="$dir/prefix" WINEDEBUG=-all \
  WINEDLLOVERRIDES=mscoree,mshtml=
cd "$dir"
if [ -n "${REPLAY_CLOCK_RATE:-}" ]; then
  # From th08's replay harness: scale only CLOCK_MONOTONIC_RAW (Wine's QPC)
  # and skip llvmpipe rasterization. The tracer owns the gate file.
  export LD_PRELOAD="$rt/replay-clock.so" TH10_REPLAY_CLOCK_RATE="$REPLAY_CLOCK_RATE" \
    TH10_REPLAY_CLOCK_GATE="$dir/clock-ready" GALLIUM_DRIVER=llvmpipe LIBGL_ALWAYS_SOFTWARE=true \
    LP_NO_RAST=true LP_NUM_THREADS=0
  export TH10_TRACE_GATE="$(winepath -w "$dir/clock-ready" 2>/dev/null)" \
    TH10_TRACE_FLAGS="${REPLAY_FLAGS_ADDR:?REPLAY_FLAGS_ADDR is required with REPLAY_CLOCK_RATE}"
fi
wine tracer.exe game.exe trace.txt "$@" > wine.log 2>&1 &
pid=$!
tap() { xdotool keydown "$1"; sleep 0.12; xdotool keyup "$1"; sleep "${2:-0.7}"; }
sleep 12
win=$(xdotool search --name Mountain | head -1)
xdotool windowactivate "$win" 2>/dev/null; xdotool windowfocus "$win" 2>/dev/null
# Title -> Replay -> slot 1 -> stage row.
tap z 1.5; tap Down; tap Down; tap z 1.5; tap z 1.5
for ((i = 0; i < stage; i++)); do tap Down 0.4; done
import -window root -crop 640x480+0+30 menu.png
tap z 3
start=$(date +%s); last=-1; still=0
while kill -0 "$pid" 2>/dev/null && [ $(( $(date +%s) - start )) -lt $(( minutes * 60 )) ]; do
  sleep 10
  n=$(wc -l < trace.txt 2>/dev/null || echo 0)
  if [ "$n" = "$last" ] && [ "$n" -gt 0 ]; then still=$((still + 10)); else still=0; fi
  last=$n
  [ -z "${FIXED_TIME:-}" ] && [ "$still" -ge 30 ] && break
done
import -window root -crop 640x480+0+30 end.png
echo "elapsed=$(( $(date +%s) - start )) lines=$(wc -l < trace.txt)" > done.txt
kill "$pid" 2>/dev/null; sleep 1
wineserver -k 2>/dev/null
rm -rf "$dir/prefix"
