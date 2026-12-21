#!/usr/bin/env python3
"""Build stock-UI always-on image with display blanked in bottom switch position."""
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
MAIN_PATCH_ADDR = 0x1EA2
VECTOR_TIMER0_ADDR = 0x008C
TIMER_STUB_ADDR = 0x4100
NOP_ADDRS = [0x205C, 0x2068, 0x2074, 0x207E, 0x335C, 0x3368, 0x3374, 0x337E]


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
    run(cc + [str(HERE / "stub.S"), "-o", str(BUILD / "stub.o")])
    run(cc + [str(HERE / "patch_main.S"), "-o", str(BUILD / "patch.o")])
    run(["ld.lld", "-T", str(HERE / "linker.ld"), str(BUILD / "patch.o"),
         str(BUILD / "stub.o"), "-o", str(BUILD / "image.elf")])
    for sec, name in ((".hook", "hook.bin"), (".timer", "timer.bin"), (".patch_main", "patch.bin")):
        run(["llvm-objcopy", "-O", "binary", "--only-section=" + sec,
             str(BUILD / "image.elf"), str(BUILD / name)])
    hook = (BUILD / "hook.bin").read_bytes()
    timer = (BUILD / "timer.bin").read_bytes()
    patch = (BUILD / "patch.bin").read_bytes()
    if len(patch) != 4 or len(hook) > 0x100 or len(timer) > 0x10000 - TIMER_STUB_ADDR:
        print("unexpected section sizes", len(patch), len(hook), len(timer), file=sys.stderr)
        return 1
    image = bytearray(stock)
    image[MAIN_PATCH_ADDR:MAIN_PATCH_ADDR + 4] = patch
    image[0x4000:0x4000 + len(hook)] = hook
    image[TIMER_STUB_ADDR:TIMER_STUB_ADDR + len(timer)] = timer
    image[VECTOR_TIMER0_ADDR:VECTOR_TIMER0_ADDR + 4] = (TIMER_STUB_ADDR | 1).to_bytes(4, "little")
    for addr in NOP_ADDRS:
        image[addr:addr + 2] = bytes.fromhex("00bf")
    out = BUILD / "stock_ui_bottom_blank_64k.bin"
    out.write_bytes(image)
    print(f"output: {out} sha256={hashlib.sha256(image).hexdigest()}")
    run(["llvm-objdump", "-d", "--triple=thumbv6m-none-eabi", str(BUILD / "image.elf")])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
