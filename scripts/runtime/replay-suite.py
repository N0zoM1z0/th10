#!/usr/bin/env python3
"""Play every replay in a folder on retail TH10 and on a candidate build, then
compare the frame traces. Requires scripts/runtime/prepare.sh and TH10_GAME_DIR.

Example:
  TH10_GAME_DIR=/path/to/th10 scripts/repo-python scripts/runtime/replay-suite.py \\
    --candidate build/windows-i386/th10.exe --map build/windows-i386/th10.map \\
    --replays /path/to/rpy --out build/runtime/suite --jobs 8
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / 'scripts/runtime/run-replay.sh'
COMPARE = ROOT / 'scripts/runtime/compare-replay-trace.py'
# Retail: PlayerUpdateCallbackBody, score block, RNG views, runtime flags.
RETAIL = dict(bp=0x425730, score=0x474C40, rng=0x4918A8)


def map_layout(path):
    symbols = {}
    for line in path.read_text(errors='replace').splitlines():
        parts = line.split()
        if len(parts) >= 3 and re.fullmatch(r'[0-9a-f]{8}', parts[2]):
            symbols.setdefault(parts[1], int(parts[2], 16))
    def find(prefix):
        return next(address for name, address in symbols.items() if name.startswith(prefix))
    return dict(bp=find('?PlayerUpdateCallbackBody@@'), score=find('?_score_slot_00474C40@@'),
                rng=find('?g_AlternateRngView@@'))


def command(out, exe, replay, layout, minutes):
    specs = [f"{layout['bp']:x}", f"g:{layout['score']:x}:28", f"g:{layout['rng']:x}:4",
             'a:3c0:5', 'a:458:1']
    return [str(RUN), str(out), str(exe), str(replay), '0', str(minutes), *specs]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--map', type=Path, required=True)
    parser.add_argument('--retail', type=Path, default=ROOT / 'resources/th10.exe')
    parser.add_argument('--replays', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--reference-dir', type=Path, help='reuse retail traces <dir>/<replay>/trace.txt')
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--rate', type=int, default=128, help='QPC pacing multiplier; 1 = real time')
    parser.add_argument('--minutes', type=int, default=45)
    args = parser.parse_args()
    if 'TH10_GAME_DIR' not in os.environ:
        parser.error('set TH10_GAME_DIR')
    replays = sorted(args.replays.glob('*.rpy'))
    reference_root = args.reference_dir or args.out / 'retail'
    jobs = []
    for replay in replays:
        name = replay.stem
        if not (reference_root / name / 'done.txt').exists():
            jobs.append((args.out / 'retail' / name, args.retail, replay, RETAIL))
        jobs.append((args.out / 'candidate' / name, args.candidate, replay, map_layout(args.map)))
    running = []
    while jobs or running:
        running = [process for process in running if process.poll() is None]
        while jobs and len(running) < args.jobs:
            out, exe, replay, layout = jobs.pop(0)
            env = dict(os.environ)
            if args.rate != 1:
                env.update(REPLAY_CLOCK_RATE=str(args.rate), REPLAY_FLAGS_ADDR=f"{layout['score'] + 0x60:x}")
            out.parent.mkdir(parents=True, exist_ok=True)
            print(f'start {out.relative_to(args.out)}', flush=True)
            running.append(subprocess.Popen(command(out, exe, replay, layout, args.minutes), env=env,
                                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
            time.sleep(4)
        time.sleep(10)
    failures = 0
    for replay in replays:
        name = replay.stem
        reference = reference_root / name
        if not (reference / 'done.txt').exists():
            reference = args.out / 'retail' / name
        result = subprocess.run([sys.executable, str(COMPARE), str(reference / 'trace.txt'),
                                 str(args.out / 'candidate' / name / 'trace.txt'), '--rpy', str(replay)],
                                capture_output=True, text=True)
        failures += result.returncode != 0
        print(f'{name:40} {result.stdout.strip()}')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
