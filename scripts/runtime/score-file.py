#!/usr/bin/env python3
"""Decode and compare TH10 v1.00a scoreth10.dat files.

  score-file.py FILE            list the records and whether the game accepts them
  score-file.py FILE OTHER      also list byte differences per record

The format follows src/GameStatisticsLoad.cpp: a 0x18-byte header ('TH10',
version 3), FileSystem::Decrypt(0xAC, 0x35, 0x10) and the 13/4-bit LZSS, then
0x437C-byte "CR" records (one per shot type, byte-sum checksum over +8..) and
one 0x448-byte "ST" tail. The tail's 512 random words (+0x46..+0x446) are
reseeded on every save and are reported separately.
"""
import importlib.util
from pathlib import Path
import struct
import sys

spec = importlib.util.spec_from_file_location('rpy', Path(__file__).with_name('rpy-stages.py'))
rpy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rpy)

RECORD, TAIL = 0x5243, 0x5453
SIZES = {RECORD: 0x437C, TAIL: 0x448}
TAIL_RANDOM = range(0x46, 0x446)


def decode(path):
    raw = open(path, 'rb').read()
    magic, file_size, version, _, _, packed, unpacked = struct.unpack_from('<IIHHIii', raw)
    if magic != 0x30314854 or version != 3:
        raise ValueError(f'{path}: not a TH10 score file')
    payload = rpy.decompress(rpy.decrypt(raw[0x18:0x18 + packed], 0xAC, 0x35, 0x10), unpacked)
    records, offset = {}, 0
    while offset + 12 <= len(payload):
        kind, flag, checksum, size = struct.unpack_from('<HHII', payload, offset)
        if kind not in SIZES:
            break
        body = payload[offset:offset + SIZES[kind]]
        valid = flag == 0 and size == SIZES[kind] and sum(body[8:size]) & 0xFFFFFFFF == checksum
        key = ('CR', struct.unpack_from('<I', body, 12)[0]) if kind == RECORD else ('ST', 0)
        records[key] = (body, valid)
        offset += SIZES[kind]
    return {'file_size': file_size, 'stored_size': len(raw), 'records': records}


def ranges(offsets):
    out = []
    for o in offsets:
        if out and o == out[-1][1] + 1:
            out[-1][1] = o
        else:
            out.append([o, o])
    return ', '.join(f'{a:#x}' if a == b else f'{a:#x}-{b:#x}' for a, b in out)


def main():
    first = decode(sys.argv[1])
    for key, (body, valid) in sorted(first['records'].items()):
        print(f'{key[0]}[{key[1]}] {"ok" if valid else "REJECTED"}')
    if len(sys.argv) < 3:
        return 0
    second = decode(sys.argv[2])
    status = 0
    for key in sorted(set(first['records']) | set(second['records'])):
        a, b = first['records'].get(key), second['records'].get(key)
        if a is None or b is None:
            print(f'{key[0]}[{key[1]}] present in only one file'); status = 1; continue
        if not (a[1] and b[1]):
            print(f'{key[0]}[{key[1]}] rejected checksum in {"first" if not a[1] else "second"} file'); status = 1
        diff = [i for i in range(max(len(a[0]), len(b[0]))) if a[0][i:i + 1] != b[0][i:i + 1]]
        if key[0] == 'ST':
            noise = [i for i in diff if i in TAIL_RANDOM or i in (4, 5, 6, 7)]
            diff = [i for i in diff if i not in noise]
            if noise:
                print(f'ST: {len(noise)} bytes differ in the reseeded random words/checksum')
        else:
            diff = [i for i in diff if i not in (4, 5, 6, 7)]
        if diff:
            shown = ranges(diff).split(', ')
            more = f' (+{len(shown) - 8} more ranges)' if len(shown) > 8 else ''
            print(f'{key[0]}[{key[1]}] {len(diff)} bytes differ: {", ".join(shown[:8])}{more}')
    return status


if __name__ == '__main__':
    sys.exit(main())
