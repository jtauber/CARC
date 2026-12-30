# CARC
Corpus Analysis of Retro Code

The results are written up on the site: <https://jtauber.github.io/CARC/>

## Background

While there has been digital humanities work on old code, I'm not aware of any straight up application of corpus linguistic approaches to its study.

The idea for this project came about when I read a discussion of whether `LDA` was the most common 6502 instruction and it occurred to me that this, along with a lot of subtleties, is a very "corpus linguistics" question to ask.

The acronym is a Tolkien reference, "Carc" being a legendary raven from the past in _The Hobbit_.

## Initial Scope

- 6502 and Z80 machine code

## The Apple II Disk Corpus

So far the corpus is **12,450 different Apple II disk images** from the [Asimov archive](https://www.apple.asimov.net/). The images themselves aren't in this repo, but it has the scripts that choose, download and dedupe them (see [`corpus-prep/apple2/`](corpus-prep/apple2/)).

[`corpus-prep/apple2/tags.json`](corpus-prep/apple2/tags.json) describes every disk, so you can ask some questions without downloading any:

- `path`: where the disk is in the archive
- `boot_first_six`: the first six bytes of its boot sector
- `vtoc_03_27`, `vtoc_34_35_36_37`, `vtoc_volume_number`, `vtoc_catalog_loc`: details of its volume table of contents (VTOC), if it has a regular DOS 3.3 one
- `catalog_files`: the type, name and size in sectors of each file, for the 6,998 disks with a normal DOS 3.3 catalog

The scripts `some_counts.py`, `4am_counts.py` and `basic_counts.py` in [`corpus-prep/apple2/tagging/`](corpus-prep/apple2/tagging/) need only this file. [`instruction_counts.py`](corpus-prep/apple2/instruction_counts.py) needs the disk images too.

## Results So Far

- **Bytes:** the most common byte values are `00`, `20` and `A0` ([post](https://jtauber.github.io/CARC/2025/10/10/ranking-byte-values-in-the-apple-ii-disk-corpus/)).
- **Boot sectors:** 7,476 disks start like DOS 3.3 and 2,653 like ProDOS ([post](https://jtauber.github.io/CARC/2025/10/12/boot-sector-types-in-the-apple-ii-disk-corpus/)).
- **Files:** the 6,998 disks with a normal catalog hold 150,588 files. 55% are binary and 23% are Applesoft BASIC ([post](https://jtauber.github.io/CARC/2025/10/20/what-is-in-the-catalog-of-each-disk/)).
- **Applesoft BASIC:** in 25,464 different programs, the most common tokens are `=`, `PRINT` and `IF` ([post](https://jtauber.github.io/CARC/2025/11/06/most-frequent-applesoft-basic-tokens/)).
- **Instructions:** on a first count, `LDA` is the most common 6502 instruction. It makes up 20.6% of the 1,868,940 instructions reached in 3,765 programs (some of them versions of each other), ahead of `STA` (16.0%) and `JSR` (11.9%), and comes first in 69% of the programs. [`instruction_counts.py`](corpus-prep/apple2/instruction_counts.py) says how they were counted and what was left out.

## Still To Do

- count the instructions in programs that aren't in a DOS 3.3 catalog, or that move or unpack themselves before they run, to see whether `LDA` is still the most common
- add Z80 machine code
