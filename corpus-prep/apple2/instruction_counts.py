#!/usr/bin/env python3

"""
Which 6502 instructions are most common on the disks?

Machine code and data are mixed together in a binary file, so every byte can't
just be read as an instruction. Instead, this follows each binary (type B) file
in a DOS 3.3 catalog from its load address, which is where BRUN starts it. It
goes both ways at each branch and into each subroutine that's inside the file,
and counts each instruction it reaches once, however often it would run.

It needs the disk images in `images/dsk` (see README.md).

What it can't see:

- programs that load without being in a DOS 3.3 catalog
- code that a program moves, unpacks or changes before running it
- code reached only through an indirect jump or a pushed return address

Files that lead to a BRK or an undocumented opcode have probably been followed
into data, so they are left out of the main count.

Two versions of a program are both counted, unless their counts are identical.

USAGE:
  ./instruction_counts.py
"""

import json
from collections import Counter
from multiprocessing import Pool
from pathlib import Path
from statistics import median


PARENT_DIR = Path(__file__).parent
DSK_DIR = PARENT_DIR / "images" / "dsk"

DISK_SIZE = 143_360
SECTOR_SIZE = 256
TRACKS = 35
SECTORS = 16

BINARY_FILE = 0x04
MIN_FILE_SIZE = 64  # bytes
MIN_INSTRUCTIONS = 50

PRODOS_MLI = 0xBF00  # a call to this is followed by three bytes of data

# mnemonic: opcodes, with the instruction's length in bytes
OPCODES = """
ADC 69:2 65:2 75:2 6D:3 7D:3 79:3 61:2 71:2
AND 29:2 25:2 35:2 2D:3 3D:3 39:3 21:2 31:2
ASL 0A:1 06:2 16:2 0E:3 1E:3
BCC 90:2
BCS B0:2
BEQ F0:2
BIT 24:2 2C:3
BMI 30:2
BNE D0:2
BPL 10:2
BRK 00:1
BVC 50:2
BVS 70:2
CLC 18:1
CLD D8:1
CLI 58:1
CLV B8:1
CMP C9:2 C5:2 D5:2 CD:3 DD:3 D9:3 C1:2 D1:2
CPX E0:2 E4:2 EC:3
CPY C0:2 C4:2 CC:3
DEC C6:2 D6:2 CE:3 DE:3
DEX CA:1
DEY 88:1
EOR 49:2 45:2 55:2 4D:3 5D:3 59:3 41:2 51:2
INC E6:2 F6:2 EE:3 FE:3
INX E8:1
INY C8:1
JMP 4C:3 6C:3
JSR 20:3
LDA A9:2 A5:2 B5:2 AD:3 BD:3 B9:3 A1:2 B1:2
LDX A2:2 A6:2 B6:2 AE:3 BE:3
LDY A0:2 A4:2 B4:2 AC:3 BC:3
LSR 4A:1 46:2 56:2 4E:3 5E:3
NOP EA:1
ORA 09:2 05:2 15:2 0D:3 1D:3 19:3 01:2 11:2
PHA 48:1
PHP 08:1
PLA 68:1
PLP 28:1
ROL 2A:1 26:2 36:2 2E:3 3E:3
ROR 6A:1 66:2 76:2 6E:3 7E:3
RTI 40:1
RTS 60:1
SBC E9:2 E5:2 F5:2 ED:3 FD:3 F9:3 E1:2 F1:2
SEC 38:1
SED F8:1
SEI 78:1
STA 85:2 95:2 8D:3 9D:3 99:3 81:2 91:2
STX 86:2 96:2 8E:3
STY 84:2 94:2 8C:3
TAX AA:1
TAY A8:1
TSX BA:1
TXA 8A:1
TXS 9A:1
TYA 98:1
"""

INSTRUCTIONS = {}
for line in OPCODES.split("\n"):
    if line:
        mnemonic, *opcodes = line.split()
        for item in opcodes:
            opcode, length = item.split(":")
            INSTRUCTIONS[int(opcode, 16)] = (mnemonic, int(length))

assert len(INSTRUCTIONS) == 151

BRK = 0x00
JSR = 0x20
RTI = 0x40
JMP = 0x4C
RTS = 0x60
JMP_INDIRECT = 0x6C


def is_branch(opcode):
    return opcode & 0x1F == 0x10


def trace(code, origin):
    """
    Follow `code`, loaded at the address `origin`, from its first byte.

    Returns a Counter of the instructions reached, and the number of times the
    trail led to a BRK or an undocumented opcode.
    """
    seen = {}
    dead_ends = 0
    todo = [origin]

    while todo:
        address = todo.pop()
        while address not in seen:
            offset = address - origin
            if not 0 <= offset < len(code):
                break

            opcode = code[offset]
            if opcode == BRK or opcode not in INSTRUCTIONS:
                dead_ends += 1
                break

            mnemonic, length = INSTRUCTIONS[opcode]
            if offset + length > len(code):
                break
            seen[address] = mnemonic

            if opcode in (RTS, RTI, JMP_INDIRECT):
                break
            if opcode in (JSR, JMP):
                target = code[offset + 1] + code[offset + 2] * 0x100
                if opcode == JMP:
                    address = target
                    continue
                todo.append(target)
                if target == PRODOS_MLI:
                    address += 3
            elif is_branch(opcode):
                distance = code[offset + 1]
                if distance >= 0x80:
                    distance -= 0x100
                todo.append(address + 2 + distance)

            address += length

    return Counter(seen.values()), dead_ends


def read_sector(image, track, sector):
    start = (track * SECTORS + sector) * SECTOR_SIZE
    return image[start:start + SECTOR_SIZE]


def on_disk(track, sector):
    return 0 < track < TRACKS and sector < SECTORS


def read_file(image, track, sector):
    """
    The contents of a file, given where its track/sector list starts.
    """
    contents = b""
    visited = set()
    while on_disk(track, sector) and (track, sector) not in visited:
        visited.add((track, sector))
        ts_list = read_sector(image, track, sector)
        for i in range(0x0C, SECTOR_SIZE, 2):
            if ts_list[i] == 0 and ts_list[i + 1] == 0:
                continue
            if not on_disk(ts_list[i], ts_list[i + 1]):
                break
            contents += read_sector(image, ts_list[i], ts_list[i + 1])
        track, sector = ts_list[1], ts_list[2]
    return contents


def binary_files(image):
    """
    Yield the load address and code of each binary file in the catalog.
    """
    vtoc = read_sector(image, 0x11, 0x00)
    track, sector = vtoc[1], vtoc[2]
    visited = set()
    while on_disk(track, sector) and (track, sector) not in visited:
        visited.add((track, sector))
        catalog = read_sector(image, track, sector)
        for i in range(0x0B, SECTOR_SIZE, 0x23):
            entry = catalog[i:i + 0x23]
            if entry[0] in (0x00, 0xFF):  # never used, or deleted
                continue
            if entry[2] & 0x7F != BINARY_FILE:  # the high bit means locked
                continue
            contents = read_file(image, entry[0], entry[1])
            if len(contents) > 4:
                origin = contents[0] + contents[1] * 0x100
                size = contents[2] + contents[3] * 0x100
                yield origin, contents[4:4 + size]
        track, sector = catalog[1], catalog[2]


def count_disk(path):
    image = (DSK_DIR / path).read_bytes()
    if len(image) != DISK_SIZE:
        return []
    return [
        trace(code, origin)
        for origin, code in binary_files(image)
        if len(code) >= MIN_FILE_SIZE
    ]


def report(title, programs):
    total = sum(programs, Counter())
    first = Counter(counts.most_common(1)[0][0] for counts in programs)
    print(f"\n{title}")
    print(f"  {len(programs):,} programs, {total.total():,} instructions")
    print("  share of all instructions, and of programs where it comes first:")
    for mnemonic, count in total.most_common(10):
        print(f"    {mnemonic} {count / total.total():6.1%} {first[mnemonic] / len(programs):6.1%}")
    share = median(counts["LDA"] / counts.total() for counts in programs)
    print(f"  share that is LDA in the middle program: {share:.1%}")


if __name__ == "__main__":
    with open(PARENT_DIR / "tags.json") as f:
        paths = [disk["path"] for disk in json.load(f) if disk.get("catalog_files")]

    # files with exactly the same counts are taken to be the same program
    programs = {}
    with Pool() as pool:
        for results in pool.imap(count_disk, paths, chunksize=32):
            for counts, dead_ends in results:
                programs.setdefault(frozenset(counts.items()), (counts, dead_ends))

    enough = [
        (counts, dead_ends) for counts, dead_ends in programs.values()
        if counts.total() >= MIN_INSTRUCTIONS
    ]
    print(f"{len(paths):,} disks")
    report(
        f"At least {MIN_INSTRUCTIONS} instructions, and no dead ends",
        [counts for counts, dead_ends in enough if dead_ends == 0],
    )
    report(
        f"At least {MIN_INSTRUCTIONS} instructions, dead ends or not",
        [counts for counts, dead_ends in enough],
    )
    report(
        "At least 500 instructions, and no dead ends",
        [counts for counts, dead_ends in enough if dead_ends == 0 and counts.total() >= 500],
    )
