# Stock firmware & hardware analysis — index

Analysis of the stock `FDY011-V1.0R` (`CMS32F0301QN32`, Cortex-M0+ r0p1) firmware and board.

## Documents

| Document | Scope |
| --- | --- |
| [`pinmap.md`](pinmap.md) | GPIO pin roles recovered from stock firmware, peripheral/register map, observed vs inferred status, bench-confirmed output/switch mapping |
| [`display.md`](display.md) | 7-pin charlieplex display: 40-LED matrix, shadow-buffer format, 7-segment font, UI icon flags, bench-confirmed icon/leading-1 mapping |
| [`firmware-stock.md`](firmware-stock.md) | Boot, main loop, sleep/wake, watchdog, heater PWM, battery/charging and e-liquid accounting |
| [`software-guide.md`](software-guide.md) | Practical guide for writing new firmware: memory/RAM map, pins, display, toolchain, FMC flashing, WDT/sleep pitfalls, example images, BMS notes |
| [`bench-plan.md`](bench-plan.md) | Bench checks needed to resolve remaining hardware unknowns |
| [`bms-spec.md`](bms-spec.md) | Draft BMS / continuous-output state machine and protection thresholds |

## Analysis provenance

- Target: `dumps/flash_main_0x00000000_64k.bin`
  (`sha256 958cfc376bb47495675a7156ca10d945cc7893d5f4a6f41e32125ae3f1ef911b`)
- Tool: REA 7.2.0 (`ghcr.io/alexmi256/rea-agent-ghidra:7.2.0-linux-amd64`), provider Ghidra 12.2
- Raw-binary import: ARM, Thumb, `armv6-m` variant, load base `0x0`, vector table at `0x0`
- Register base map: `CMS32F0301.svd` from the `logsincostan/svdmap` mirror
  (the vendor pack URL in the `.pdsc`, `mcu.com.cn`, returned HTTP 403 at analysis time)
- REA evidence IDs from the first pass:
  - architecture candidates: `ev_d493ab12ae4412c7e9b72001bd8f9fb3d5271a7a8448a256c981e76c9fc224e0`
  - vector table: `ev_01e3310a20d0f6b2c72bb70fc51d6990c778645fef36d91617a3939c2544bc6a`
  - firmware MMIO scan: `ev_54bca7547b3e4e20c0d802627547b46d79013929da703552d527ad0d05e62b6f`
  - reset entry decompile: `ev_4c9463b49db9c6bb326ff282b0bbbc35c279a9dc932850d75c3b37b792f5665f`

## Method and limitations

REA/Ghidra seeds only the Reset vector for a raw image, so the 83 decompiled functions cover
the main flow. IRQ handlers and some helper regions (`0x0880`, `0x0BB8`, `0x1018..0x15E0`,
`0x2880..0x3354`) were recovered by direct Thumb disassembly of the same dump and reading
literal pools. Pseudocode quoted or referenced here is Ghidra output, not recovered source.
All addresses are flash/load addresses (`0x00000000` based) unless prefixed otherwise.
RAM variables are written as `0x2000xxxx`.

Confidence labels used: **observed** (directly visible in instructions/constants),
**derived** (follows from observed control flow/arithmetic), **inferred** (most likely
hardware meaning, needs bench confirmation), **unknown**.
