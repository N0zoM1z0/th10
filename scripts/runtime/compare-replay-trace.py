#!/usr/bin/env python3
"""Compare two TH10 replay traces frame by frame.

Each trace line comes from tracer.exe with the suite's specs: the 0x70-byte
score block (retail 0x474C40), both RNG views, Player +0x3C0..+0x3D0 and
Player +0x458, sampled at every PlayerUpdateCallbackBody entry. Stage-loading
frames (runtime flag 0x2) and the following entry animation are skipped: their
count depends on loader timing in retail too. Exit status 0 means every common
gameplay frame matched. With --rpy REPLAY it also reports how many recorded
stage transitions the reference reproduced (Wine playback of some public
replays desyncs in retail too).
"""
import importlib.util
from pathlib import Path
import sys

# Score-block pointer, menu frame counter (+0x64), and the alternate RNG view,
# which advances with menu/real-time activity rather than replay input.
IGNORED = {(0, 8), (0, 25), (1, 0), (1, 1)}
NAMES = ['score', 'rng', 'player+3c0', 'player+458']


def load(path):
    rows, tail = [], []
    settling, previous = False, None
    for line in open(path, errors='replace'):
        if '|' not in line:
            tail.append(line.rstrip())
            continue
        head, *groups = line.rstrip().split('|')
        parts = head.split()
        if len(parts) < 29:
            continue
        groups = [parts[1:]] + [group.split() for group in groups[:-1]]
        if [len(group) for group in groups] != [28, 4, 5, 1]:
            continue  # line cut off when the run was stopped
        counter = int(groups[0][18], 16)
        if int(groups[0][24], 16) & 2:
            settling = True
        elif settling and previous is not None and counter < previous and previous >= 30:
            settling = False
        previous = counter
        if settling:
            continue
        key = tuple((g, j, value) for g, group in enumerate(groups)
                    for j, value in enumerate(group) if (g, j) not in IGNORED)
        rows.append((int(parts[0]), key))
    return rows, tail


def synced_stages(trace, rpy):
    """Count stages whose end score in the reference trace equals the next
    stage's recorded start score, i.e. stages the reference played in sync."""
    spec = importlib.util.spec_from_file_location('rpy', Path(__file__).with_name('rpy-stages.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    starts = [score for _index, score, _records in module.stages(rpy)]
    ends, previous = [], None
    for line in open(trace, errors='replace'):
        parts = line.split('|')[0].split()
        if '|' not in line or len(parts) < 29:
            continue
        flags, score = int(parts[25], 16), int(parts[2], 16)
        if previous and flags & 2 and not previous[0] & 2:
            ends.append(previous[1])
        previous = (flags, score)
    synced = 0
    for end, start in zip(ends, starts[1:]):
        if end != start:
            break
        synced += 1
    return synced, len(starts)


def main():
    if len(sys.argv) == 5 and sys.argv[3] == '--rpy':
        synced, total = synced_stages(sys.argv[1], sys.argv[4])
        print(f'reference reproduced {synced} of {total - 1} recorded stage transitions')
    reference, ref_tail = load(sys.argv[1])
    candidate, cand_tail = load(sys.argv[2])
    for index, ((ref_frame, ref), (cand_frame, cand)) in enumerate(zip(reference, candidate)):
        if ref != cand:
            print(f'DIVERGE at gameplay row {index} (reference frame {ref_frame}, candidate frame '
                  f'{cand_frame}); stage={int(ref[15][2], 16)} counter={int(ref[18][2], 16)}')
            for (g, j, x), (_, _, y) in zip(ref, cand):
                if x != y:
                    print(f'  {NAMES[g]}[{j}] reference={x} candidate={y}')
            return 1
    for name, tail in (('reference', ref_tail), ('candidate', cand_tail)):
        faults = [line for line in tail if line.startswith('AV')]
        if faults:
            print(f'{name} fault: {faults[0]}')
            return 1
    # After the replay ends the game idles on frozen state until it returns to
    # the menu; how many idle frames the tracer sees depends on pacing.
    common = min(len(reference), len(candidate))
    extra = reference[common:] + candidate[common:]
    final = int(reference[common - 1][1][1][2], 16) if common else 0
    if len(extra) > 120 or any(row[1][1][2] != reference[common - 1][1][1][2] for row in extra):
        print(f'LENGTH reference={len(reference)} candidate={len(candidate)}; '
              f'the longer trace keeps playing after the common prefix')
        return 1
    print(f'MATCH {common} gameplay rows, final score {final * 10:,}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
