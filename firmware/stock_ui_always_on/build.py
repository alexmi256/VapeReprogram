#!/usr/bin/env python3
"""Build the minimal stock-preserving always-on coil-output image.

Only changes relative to the stock dump:
  * vector slot 35 (TIMER0, at 0x008C) -> injected timer_isr_stub at 0x4100
  * main loop call at 0x1EA2 (bl FUN_00001d28) -> bl main_hook at 0x4000
  * eight 2-byte GPIO clear stores NOPed:
      FUN_00001EB4: 0x205C, 0x2068, 0x2074, 0x207E
      FUN_00003354: 0x335C, 0x3368, 0x3374, 0x337E
  * injected code at 0x4000 (main_hook + literals) and 0x4100 (timer stub)
All display/UI/switch/BMS/charging/sleep/airflow stock code remains intact.
The hook forces the four gate outputs high only while stock switch state
*0x200000AA != 0, and low in switch-off state; stock sleep still runs via
FUN_00001d28.
"""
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
STOCK_SHA256 = "958cfc376bb47495675a7156ca10d945cc7893d5f4a6f41e32125ae3f1ef911b"
VECTOR_TIMER0_ADDR = 0x008C
TIMER_STUB_ADDR = 0x4100
NOP_ADDRS = [0x205C, 0x2068, 0x2074, 0x207E, 0x335C, 0x3368, 0x3374, 0x337E]
MAIN_PATCH_ADDR = 0x1EA2


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True)


def main() -> int:
    stock = STOCK.read_bytes()
    if len(stock) != 0x10000:
        print("bad stock size", file=sys.stderr)
        return 1
    if hashlib.sha256(stock).hexdigest() != STOCK_SHA256:
        print("stock sha256 mismatch", file=sys.stderr)
        return 1
    for tool in ("clang", "ld.lld", "llvm-objcopy", "llvm-objdump"):
        if not shutil.which(tool):
            print("missing tool:", tool, file=sys.stderr)
            return 1

    BUILD.mkdir(exist_ok=True)
    stub_o = BUILD / "stub.o"
    patch_o = BUILD / "patch_main.o"
    elf = BUILD / "stock_ui_always_on.elf"
    hook_bin = BUILD / "hook.bin"
    timer_bin = BUILD / "timer.bin"
    main_patch_bin = BUILD / "patch_main.bin"
    out_bin = BUILD / "stock_ui_always_on_64k.bin"

    common = ["clang", "--target=arm-none-eabi", "-mcpu=cortex-m0plus", "-mthumb",
              "-ffreestanding", "-fno-builtin", "-nostdlib", "-O2", "-c"]
    run(common + [str(HERE / "stub.S"), "-o", str(stub_o)])
    run(common + [str(HERE / "patch_main.S"), "-o", str(patch_o)])
    run(["ld.lld", "-T", str(HERE / "linker.ld"), str(patch_o), str(stub_o), "-o", str(elf)])
    for sec, out in ((".hook", hook_bin), (".timer", timer_bin), (".patch_main", main_patch_bin)):
        run(["llvm-objcopy", "-O", "binary", "--only-section=" + sec, str(elf), str(out)])

    hook = hook_bin.read_bytes()
    timer = timer_bin.read_bytes()
    main_patch = main_patch_bin.read_bytes()
    if len(main_patch) != 4:
        print("bad main patch size", len(main_patch), file=sys.stderr)
        return 1
    if len(hook) > (0x4100 - 0x4000):
        print("hook too large", len(hook), file=sys.stderr)
        return 1
    if len(timer) > (0x10000 - TIMER_STUB_ADDR):
        print("timer stub too large", len(timer), file=sys.stderr)
        return 1

    image = bytearray(stock)
    # main loop trampoline
    image[MAIN_PATCH_ADDR:MAIN_PATCH_ADDR + 4] = main_patch
    # injected code
    image[0x4000:0x4000 + len(hook)] = hook
    image[TIMER_STUB_ADDR:TIMER_STUB_ADDR + len(timer)] = timer
    # vector slot 35 -> timer stub (Thumb bit set)
    image[VECTOR_TIMER0_ADDR:VECTOR_TIMER0_ADDR + 4] = (TIMER_STUB_ADDR | 1).to_bytes(4, "little")
    # NOP the stock GPIO clear stores
    for addr in NOP_ADDRS:
        old = image[addr:addr + 2]
        if old not in (bytes.fromhex("4863"), bytes.fromhex("5063"), bytes.fromhex("4160")):
            # Don't silently patch an unexpected instruction; print it.
            print(f"warning: unexpected instruction at 0x{addr:04X}: {old.hex()}")
        image[addr:addr + 2] = bytes.fromhex("00bf")

    out_bin.write_bytes(image)
    print(f"output: {out_bin} sha256={hashlib.sha256(image).hexdigest()}")
    run(["llvm-objdump", "-d", "--triple=thumbv6m-none-eabi", str(elf)])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
