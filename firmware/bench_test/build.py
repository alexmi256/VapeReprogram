#!/usr/bin/env python3
"""Build the mailbox-controlled bench-test image for FDY011-V1.0R."""
from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
STOCK = REPO / "dumps" / "flash_main_0x00000000_64k.bin"
BUILD = HERE / "build"
STOCK_SHA = "958cfc376bb47495675a7156ca10d945cc7893d5f4a6f41e32125ae3f1ef911b"
PATCH_ADDR = 0x1E72


def run(cmd):
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True)


def main():
    stock = STOCK.read_bytes()
    if len(stock) != 0x10000 or hashlib.sha256(stock).hexdigest() != STOCK_SHA:
        print("bad stock dump", file=sys.stderr)
        return 1
    for t in ("clang", "ld.lld", "llvm-objcopy", "llvm-objdump"):
        if not shutil.which(t):
            print("missing", t, file=sys.stderr)
            return 1
    BUILD.mkdir(exist_ok=True)
    cc = ["clang", "--target=arm-none-eabi", "-mcpu=cortex-m0plus", "-mthumb",
          "-ffreestanding", "-fno-builtin", "-nostdlib", "-O2", "-c"]
    run(cc + [str(HERE / "test.c"), "-o", str(BUILD / "test.o")])
    run(cc + [str(HERE / "patch_main.S"), "-o", str(BUILD / "patch.o")])
    run(["ld.lld", "-T", str(HERE / "linker.ld"), str(BUILD / "patch.o"),
         str(BUILD / "test.o"), "-o", str(BUILD / "bench_test.elf")])
    run(["llvm-objcopy", "-O", "binary", "--only-section=.patch_main",
         str(BUILD / "bench_test.elf"), str(BUILD / "patch.bin")])
    run(["llvm-objcopy", "-O", "binary", "--only-section=.text",
         str(BUILD / "bench_test.elf"), str(BUILD / "text.bin")])
    patch = (BUILD / "patch.bin").read_bytes()
    text = (BUILD / "text.bin").read_bytes()
    if len(patch) != 4:
        print("bad patch size", file=sys.stderr)
        return 1
    if len(text) > 0x10000 - 0x4000:
        print("test code too large", file=sys.stderr)
        return 1
    image = bytearray(stock)
    image[PATCH_ADDR:PATCH_ADDR + 4] = patch
    image[0x4000:0x4000 + len(text)] = text
    out = BUILD / "bench_test_64k.bin"
    out.write_bytes(image)
    print(f"output: {out} sha256={hashlib.sha256(image).hexdigest()}")
    run(["llvm-objdump", "-d", "--triple=thumbv6m-none-eabi", str(BUILD / "bench_test.elf")])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
