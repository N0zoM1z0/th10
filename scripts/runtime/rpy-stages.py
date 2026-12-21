#!/usr/bin/env python3
"""List the stages of a TH10 v1.00a replay: stage index, start score and input
record count. Start scores are in the game's internal units (displayed score
divided by ten), the value GameRestoreReplayState loads from stage header +0x0C.

The format follows src/ReplayManager.cpp: a 0x24-byte file header, two
FileSystem::Decrypt passes and the 13/4-bit LZSS of src/Decompress.cpp, then a
0x64-byte data header and one 0x1C4-byte header plus payload per stage.
"""
import struct
import sys


def decrypt(data, key, step, block):
    data = bytearray(data)
    size = len(data)
    remainder = size % block
    size -= (size & 1) + (remainder if remainder < block // 4 else 0)
    source = bytes(data)
    out = pos = 0
    while size > 0:
        if size < block:
            block = size
        end = out + block
        for target in (end - 1, end - 2):
            count = (block + 1) // 2 if target == end - 1 else block // 2
            for _ in range(count):
                data[target] = source[pos] ^ key
                target -= 2
                key = (key + step) & 0xFF
                pos += 1
        out = end
        size -= block
    return bytes(data)


def decompress(data, size):
    ring = bytearray(0x2000)
    head = 1
    out = bytearray()
    bit = 0
    def read(count):
        nonlocal bit
        value = 0
        for _ in range(count):
            byte = data[bit >> 3] if (bit >> 3) < len(data) else 0
            value = (value << 1) | ((byte >> (7 - (bit & 7))) & 1)
            bit += 1
        return value
    while len(out) < size:
        if read(1):
            value = read(8)
            out.append(value); ring[head] = value; head = (head + 1) & 0x1FFF
        else:
            offset = read(13)
            if offset == 0:
                break
            length = read(4) + 2
            for i in range(length + 1):
                value = ring[(offset + i) & 0x1FFF]
                out.append(value); ring[head] = value; head = (head + 1) & 0x1FFF
    return bytes(out)


def stages(path):
    raw = open(path, 'rb').read()
    magic, version = struct.unpack_from('<4sH', raw)
    if magic != b't10r' or version != 5:
        raise ValueError(f'{path}: not a TH10 v1.00a replay')
    packed, unpacked = struct.unpack_from('<II', raw, 0x1C)
    payload = decrypt(raw[0x24:0x24 + packed], 0xAA, 0xE1, 0x400)
    payload = decompress(decrypt(payload, 0x3D, 0x7A, 0x80), unpacked)
    count = struct.unpack_from('<i', payload, 0x4C)[0]
    offset = 0x64
    result = []
    for _ in range(min(count, 6) if count < 8 else 6):
        index, _seed, records, size, score = struct.unpack_from('<hHiiI', payload, offset)
        result.append((index, score, records))
        offset += 0x1C4 + size
    return result


if __name__ == '__main__':
    for name in sys.argv[1:]:
        print(name, ' '.join(f'st{index}:{score * 10:,}/{records}' for index, score, records in stages(name)))
