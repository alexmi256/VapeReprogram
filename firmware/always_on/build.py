#!/usr/bin/env python3
"""Build the minimal always-on heater-output image for FDY011-V1.0R.

Requires an LLVM toolchain with ARM backend (clang, ld.lld, llvm-objcopy) and a
baseline stock dump. Reuses the stock init at 0xB08 (clock/GPIO/timer/WDT setup)
and patches main() at 0x1E72 to jump to the injected stub at 0x4000.

Usage: python3 build.py
Outputs into ./build/: always_on_64k.bin, always_on.elf, stub.bin, patch.bin
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
STOCK = REPO / "dumps" / "flash_main_0x00000000_64k.bin"
BUILD = HERE / "build"
EXPECTED_STOCK_SHA256 = "958cfc376bb47495675a7156ca10d945cc7893d5f4a6f41e32125ae3f1ef911b"
PATCH_ADDR = 0x1E72
STUB_ADDR = 0x4000
IMAGE_SIZE = 0x10000


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True)


def main() -> int:
    if not STOCK.exists():
        print(f"missing stock dump: {STOCK}", file=sys.stderr)
        return 1
    stock = STOCK.read_bytes()
    if len(stock) != IMAGE_SIZE:
        print(f"stock image has unexpected size {len(stock)}", file=sys.stderr)
        return 1
    digest = hashlib.sha256(stock).hexdigest()
    if digest != EXPECTED_STOCK_SHA256:
        print(f"stock dump sha256 mismatch: {digest}", file=sys.stderr)
        return 1

    for tool in ("clang", "ld.lld", "llvm-objcopy", "llvm-objdump"):
        if not shutil.which(tool):
            print(f"missing required tool: {tool}", file=sys.stderr)
            return 1

    BUILD.mkdir(exist_ok=True)
    stub_o = BUILD / "stub.o"
    patch_o = BUILD / "patch.o"
    elf = BUILD / "always_on.elf"
    stub_bin = BUILD / "stub.bin"
    patch_bin = BUILD / "patch.bin"
    out_bin = BUILD / "always_on_64k.bin"

    common = ["clang", "--target=arm-none-eabi", "-mcpu=cortex-m0plus", "-mthumb",
              "-ffreestanding", "-fno-builtin", "-nostdlib", "-O2", "-c"]
    run(common + [str(HERE / "stub.S"), "-o", str(stub_o)])
    run(common + [str(HERE / "patch.S"), "-o", str(patch_o)])
    run(["ld.lld", "-T", str(HERE / "linker.ld"), str(patch_o), str(stub_o), "-o", str(elf)])
    run(["llvm-objcopy", "-O", "binary", "--only-section=.patch", str(elf), str(patch_bin)])
    run(["llvm-objcopy", "-O", "binary", "--only-section=.text", str(elf), str(stub_bin)])

    stub = stub_bin.read_bytes()
    patch = patch_bin.read_bytes()
    if len(patch) != 4:
        print(f"expected 4-byte branch patch, got {len(patch)} bytes", file=sys.stderr)
        return 1
    if len(stub) > IMAGE_SIZE - STUB_ADDR:
        print(f"stub too large: {len(stub)} bytes", file=sys.stderr)
        return 1

    image = bytearray(stock)
    old = bytes(image[PATCH_ADDR:PATCH_ADDR + 4])
    image[PATCH_ADDR:PATCH_ADDR + 4] = patch
    image[STUB_ADDR:STUB_ADDR + len(stub)] = stub
    out_bin.write_bytes(image)

    print(f"stock:  {STOCK}")
    print(f"patch:  0x{PATCH_ADDR:04X} {old.hex()} -> {patch.hex()}")
    print(f"stub:   0x{STUB_ADDR:04X} ({len(stub)} bytes)")
    print(f"output: {out_bin} sha256={hashlib.sha256(image).hexdigest()}")

    # Show the linked disassembly for verification.
    run(["llvm-objdump", "-d", "--triple=thumbv6m-none-eabi", str(elf)])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
