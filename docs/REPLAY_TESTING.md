# Replay testing

The reconstructed Windows product (`build/windows-i386/th10.exe`) is checked
against retail TH10 v1.00a by playing the same `.rpy` files on both and
comparing a per-frame state trace. A replay feeds identical input to both
executables, so any difference in game logic eventually shows up in the
score, RNG or player state.

## Setup

Supply your own `th10.dat` and `thbgm.dat` (the Japanese v1.00a data) and point
`TH10_GAME_DIR` at their folder. Then build the helpers once:

```sh
scripts/runtime/prepare.sh
```

This compiles `tracer.exe` with the pinned VC7.1 compiler, builds the ELF32
`replay-clock.so` pacing library, creates a runtime-test Wine prefix under
`build/runtime/wineprefix` (separate from the compiler prefix) and writes a
windowed `th10.cfg` without the display-mode dialog.

## Running the suite

```sh
TH10_GAME_DIR=/path/to/th10 scripts/repo-python scripts/runtime/replay-suite.py \
  --candidate build/windows-i386/th10.exe --map build/windows-i386/th10.map \
  --replays /path/to/replays --out build/runtime/suite --jobs 8
```

Each replay is started from the replay menu's first row (Extra-only replays
select Extra), so full-game replays play every stage in one run, including
the stage transitions. Retail traces can be reused with `--reference-dir`.
`scripts/runtime/compare-replay-trace.py RETAIL CANDIDATE` compares one pair.

## What the trace records

`tracer.exe` is a small Win32 debugger. It places a breakpoint on
`PlayerUpdateCallbackBody` (retail 0x425730), which runs once per gameplay
frame, and logs the 0x70-byte score block (retail 0x474C40), both RNG views
(0x4918A8), Player +0x3C0..+0x3D0 and Player +0x458. The comparison ignores
the score block's heap pointer, the menu frame counter at +0x64 and the
alternate RNG view, which follow menu and wall-clock activity.

Stage loading runs on a worker thread while the main loop keeps drawing, so
the number of frames spent loading (runtime flag 0x2) and the player's entry
animation that follows differ between runs of the same executable. The
comparison drops those frames; retail-against-retail runs of the same replay
then match exactly.

The tracer also has a hardware write-watch mode (`wADDR` as the breakpoint)
and `s:`/`p:` stack and pointer specs. Watching the RNG seed with
`s:0:24` shows every RNG consumer with its return addresses; this found the
stage-transition bug below in one run.

## Pacing

Following th08's replay harness, `replay-clock.so` scales Wine's
`CLOCK_MONOTONIC_RAW` (the source of QPC, which TH10's frame limiter uses) and
`LP_NO_RAST=true` skips llvmpipe rasterization while draw calls still run.
TH10 needs one change: at high rates the main loop runs hundreds of frames
while the loader thread works, and retail itself then reaches a different
stage-start state. The tracer therefore removes the clock gate file while
flag 0x2 is set, so loading runs at ordinary speed. With that, a 128x retail
run matched the ordinary retail trace for all 76,966 gameplay frames of a
six-stage Normal replay. Throughput is limited by the debugger round trip
and host load; a full game takes about 10 to 16 minutes per run.

## Save files

`scripts/runtime/score-file.py` decodes `scoreth10.dat` (header, decrypt,
LZSS, per-record checksums) and compares two files record by record. Run
both executables from the same starting score file through the same short
flow (start a game, pause, return to title; the file is written on the return
to title), then give each the other's output. Matching files differ only in
the played-frame counter `CR[n] +0x4C4`; a loaded file keeps every record and
only gains a session (+0x4C0).

Replays saved by the product (game over, "save replay", slot 1, default
name) go through the same suite as public replays: `rpy-stages.py` reads the
stage table and both executables must play the file identically.

## Results (2026-12-21)

Public replays from the Gensokyo Replay Archive mirror
(<https://maribelhearn.com/gensokyo>) cover all six shot types, every
difficulty and Extra. See the knowledge base entry
[Windows product runtime validation](KNOWLEDGE_BASE.md#windows-product-runtime-validation-2026-12-21)
for the bugs this found and the current per-replay results.
