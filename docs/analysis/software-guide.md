# Software development guide for FDY011-V1.0R (CMS32F0301)

Notes for anyone writing replacement or patched firmware for this board. Complements
[`pinmap.md`](pinmap.md), [`display.md`](display.md), [`firmware-stock.md`](firmware-stock.md)
and the example images under [`firmware/`](../../firmware/).

## 1. Board and MCU quick facts

- MCU: Cmsemicon `CMS32F0301QN32`, ARM Cortex-M0+ r0p1, up to 64 MHz, 64 KB flash at
  `0x00000000`, 8 KB SRAM at `0x20000000`, data flash at `0x00500000`.
- Supply range 1.8–5.5 V; in normal use the board runs directly from the Li-ion cell
  (~3.0–4.2 V). On ST-Link `3.3V` the rail was observed to sag to ~2.6–2.8 V under board load.
- Stock firmware occupies `0x0000..0x355F`; free flash from `0x3560` upward (used for injected
  code in the example images at `0x4000`–`0x41FF`).
- Peripheral bases: SYSCON `0x50000000`, GPIO0 `0x52000000`, GPIO1 `0x52800000`,
  GPIO2 `0x53000000`, GPIO3 `0x53800000`, GPIO4 `0x54000000`, TIMER0 `0x46800000`,
  WDT `0x47800000`, ADC1 `0x4D800000`, FMC `0x49800000`.
- GPIO registers used heavily: `PMS +0x00` (4-bit mode per pin: `1` = push-pull output,
  `4` = Hi-Z/input, `0`/`3` = digital input), `DI +0x0C`, `DOSET +0x30`, `DOCLR +0x34`.
- NVIC ICER `0xE000E180`; SysTick exception used for the display scan; `SCB`/`AIRCR` at
  `0xE000ED00`/`0xE000ED0C`.

## 2. Stock startup, runtime state and useful entry points

Startup chain: Reset vector `0xD9 → 0xD8 → 0xC0` (sets SP `0x200008F8`, calls runtime init
`0x148`) → `0x1E68` (`main`). `main` sets `*0x20000020=1`, calls `0xB08` (system init:
WDT, GPIO `0x1A44`, ADC `0x1890`, TIMER0 `0x0DE0`, clock `0x050C`), calls UI init `0x1718`,
display self-test `0x25C4(0,0,0x4000)`, then loops:

```
0x1E8A 0xEC4 watchdog refresh
0x1E8E 0x2144 battery voltage/charge state machine
0x1E92 0x1E44 every 10th loop: 0x24F4 switch + sensor poll
0x1E96 0x1628 heater enable gate (requires *0x200000A9 sensor == 1 etc.)
0x1E9A 0x1EB4 heater duty / liquid accounting
0x1E9E 0x17D0 UI update → 0x1018 state machine / 0x25C4 display builder
0x1EA2 0x1D28 sleep/activity timer (blanks display, reconfigures GPIO, WFI)
0x1EA6 branch to 0x1E8A
```

Other useful functions: SysTick handler `0x0880` (software timers + display scan
`0x2440` blank + `0x2880`); TIMER0 PWM ISR `0x0BB8`; watchdog refresh `0x0EC4`; battery
measurement `0x17F4(7)` returning mV; SoC table mapping `0x1770` with tables at `0x33E4`
(charging) and `0x340C` (discharge); abort/output-clear `0x3354`; pre-sleep GPIO
`0x18D0`; wake/init `0x0B08`; wake-input setup `0x1A44`.

### Important RAM locations (stock)

| Address | Meaning |
| --- | --- |
| `0x20000020` | awake/init state byte (1 main init, 2 after wake, 0 sleeping) |
| `0x2000002A` | heater timeout |
| `0x2000002D` | “heating enabled” flag consumed by `0x1EB4` |
| `0x2000002E` / `0x2F` | status/mode bitfield / previous copy |
| `0x20000031` / `0x32` | activity flag / persistence timer |
| `0x20000038` | 32-bit e-liquid consumption counter |
| `0x2000003C` | e-liquid level index (0..20 → ×5 %) |
| `0x2000003E..41` | active per-channel duty thresholds (0..100) |
| `0x20000042..45` | pending duty thresholds |
| `0x200000AA` | switch state: 0 off, 1 bottom/active, 2 top/active |
| `0x200000A9` | airflow sensor (`P1.6`) flag |
| `0x200000BE` | battery level index (0..20 → ×5 %) |
| `0x200000BC` | SoC table selector / charger state path |
| `0x200000D2` | UI state variable |
| `0x200000E8` | activity/sleep timer (reload `0x1194` = 4500 ticks) |
| `0x200000ED` | display/sleep blank flag (`1` disables scan) |
| `0x200000EE..F2` | 5-byte display shadow buffer |
| `0x200000F3` | display phase counter (0..6) |

## 3. Pin and pad map (bench-confirmed)

| MCU pin | Function | Physical pad / notes |
| --- | --- | --- |
| `P0.1` | heater channel A gate | `O1` |
| `P4.6` | heater channel B gate | `O2` |
| `P2.5` | heater channel C gate | `O3` |
| `P0.5` | heater channel D gate | `O4` |
| `P0.0` | paired supervision input for `P0.1` | high observed with coils removed |
| `P4.7` | paired supervision input for `P4.6` | high observed |
| `P2.6` | paired supervision input for `P2.5` | state varied with load/output |
| `P0.4` | paired supervision input for `P0.5` | high observed |
| `P1.6` | airflow sensor input (`SE` pad) | reads low with sensor removed |
| `P2.1`, `P2.2` | 3-position switch inputs | top: `1,0` (state 2); middle: `0,0` (state 0/off); bottom: `0,1` (state 1) |
| `P4.0` | charger/USB detect (active low inferred) | reads high with no USB |
| `P1.0`, `P1.3` | charger/status-related inputs | observed high; exact role unconfirmed |
| `P3.0/1/2/4/5/6`, `P4.3` | 7-pin charlieplex display | see [`display.md`](display.md) |
| `SCK`, `DAT` | SWD clock/data | dedicated debug function; do not remap |

Output logic: driving a heater gate pin **high** turns its high-side P-channel MOSFET on,
connecting the corresponding `O` pad to the battery rail; `G` pads are ground. On ST-Link
3.3 V the active `O` pad measured ~2.6 V while the rail read ~2.79 V via ADC; with a cell
connected it follows cell voltage.

## 4. Display software reference

Full details are in [`display.md`](display.md). Key facts:

- 5-byte shadow buffer at `0x200000EE..F2`; SysTick scans 7 phases (`*0x200000F3`), one
  cathode low per phase and up to six anodes high. Directly writing the shadow buffer works
  as long as SysTick keeps running and `*0x200000ED == 0`.
- Top readout = bytes 0/1 (battery, tens/units); bottom = bytes 2/3 (liquid, tens/units);
  standard active-high 7-seg font at flash `0x3434` (`0=3F,1=06,2=5B,3=4F,4=66,5=6D,6=7D,7=07,8=7F,9=6F`).
- Byte-4 icon bits: bit 0 = lightning bolt, bit 1 = top `%`, bit 2 = bottom `%`,
  bit 3 = rocket top-left, bit 4 = rocket top-right, bit 5 = rocket bottom-right,
  bit 6 = droplet, bit 7 = rocket bottom-left.
- Leading “1” of the 3-digit 100-capable rows: top segment = byte0 bit7 / byte2 bit7;
  bottom segment = byte1 bit7 / byte3 bit7 (top row bits 7 & 15, bottom row bits 23 & 31).
  Hence 100 % sets both bit7s on the corresponding row.
- Stock builder `FUN_000025C4(battery_pct, liquid_pct, flags)` only exposes icon bits
  0,3,4,5,7; bits 1,2,6 require writing the shadow buffer directly.

## 5. Watchdog, sleep and SWD gotchas

- Stock WDT init (`0xEE8`) writes `WDTLOAD` (`0x47800004`) = `2500`; refresh sequence in
  `0xEC4` is: unlock `WDTLOCK` (`0x47800500`) = `0x55AA6699`, write `WDTICLR`
  (`0x47800014`) = `0x55AA55AA`, lock `WDTLOCK=0`. While halted under debugger, either feed
  this sequence or extend `WDTLOAD` to `0xFFFFFFFF`; `flash_fmc.py` does both.
- Stock deep sleep (`0x1D28`) after the ~4500-tick activity timer calls
  `0x25C4(0,0,0x8000)` (blank display), sets `*0x200000ED=1`, turns off TIMER0/ADC, calls
  `0x18D0` which reconfigures GPIOs as wake inputs, sets `SLEEPDEEP`, writes the deep-sleep
  key `0x5A69000A` to `SYSCON+0x14` (`PCON`), and executes `WFI`.
- **With the airflow sensor absent, stock `0x1D28` auto-sleeps after ~4 s while the switch is
  active** because puff activity no longer refreshes the timer. If firmware must keep outputs
  on while the switch is active, skip `0x1D28` in that state (see `stock_ui_always_on`).
- Deep sleep disables SWD clock: OpenOCD gets `init mode failed` / `STLINK_JTAG_GET_IDCODE_ERROR`.
  Catch the boot/wake window by starting the OpenOCD retry loop and power-cycling 3.3 V (or
  wake via switch). Firmware that never sleeps keeps SWD available all the time.
- Display pins should be left to the stock scan or all kept low; no static DC path should be
  left between display pins.

## 6. Build toolchain and image patching

No vendor CMSIS pack was available (vendor pack URL returned HTTP 403/404 and the SVD has no
field descriptions), but LLVM works directly:

```
clang --target=arm-none-eabi -mcpu=cortex-m0plus -mthumb \
      -ffreestanding -fno-builtin -nostdlib -O2 -c file.c -o file.o
ld.lld -T linker.ld file.o -o image.elf
llvm-objcopy -O binary --only-section=.text image.elf text.bin
```

The example `build.py` scripts verify the stock dump SHA-256, link injected code at fixed
addresses (`0x4000`, etc.), and patch the 64 KB stock image in Python. Verify every image by
disassembling the linked ELF and comparing stock-vs-patched byte ranges.

## 7. Flash programming (SWD + FMC)

OpenOCD 0.12 on the host has **no CMS32F0301 flash driver**; `flash write_image` is not
available. The working method is `firmware/always_on/flash_fmc.py`, which drives the FMC
controller directly over SWD (based on the vendor CMS32F030 FLM algorithm):

- `FMC` base `0x49800000`: `FMCCON +0x00` (bit 5 busy), `FMCADR +0x04`, `FMCDAT +0x08`,
  `FMCCMD +0x0C` (`6` = chip erase, `2` = program word, `3` = erase sector, `1` = verify),
  `FMCLOCK +0x10` (unlock key **`0x55AA6699`**, read back must be `1`).
- Stock `APBCKEN` (`0x5000000C`) is `0x08000003` (WDT, TIMER0, ADC); no extra APB bit was
  needed to unlock FMC. `flash_fmc.py` scans bits as a fallback anyway.
- The script extends the watchdog, test-programs word `0x5000` before erasing, erases chip,
  programs non-`0xFF` words, dumps all 64 KB for hash comparison, then resets via AIRCR.
- Usage: `python3 firmware/always_on/flash_fmc.py --yes --image <64k-image>`. Keep
  `dumps/flash_main_0x00000000_64k.bin` as the rollback image.
- Power: with Li-ion battery connected, do **not** tie ST-Link `3.3V` to `VDD`/`BAT+`
  (back-feed risk). Safest is battery positive disconnected for flashing. If battery-powered
  SWD is used, connect only `GND`/`SCK`/`DAT`.

## 8. Example firmware images

| Directory | What it does | Image SHA-256 |
| --- | --- | --- |
| `firmware/always_on` | Minimal prototype: stock init then stub at `0x4000`; disables IRQs/TIMER0, drives all four outputs high forever, feeds watchdog. No display/UI/sleep/BMS; SWD stays alive. | `43c2bd11e52ca62dc727703efef05ceaa498b349220520c5684ec28a4a63b8f3` |
| `firmware/stock_ui_always_on` | Stock-preserving variant: UI/display/switch/BMS/charging/sleep intact. `main` hook at `0x1EA2` calls `0x4000`, forces four outputs high when switch != 0 and skips `0x1D28` while active; off clears outputs and calls stock sleep. TIMER0 vector 35 -> ack-only stub at `0x4100`; GPIO-clear stores in `0x1EB4` and `0x3354` NOPed. | `7ad7a943bd0c07ebdb39b4a6ebe28201c73c87b736600a54241ee964dcf15d96` |
| `firmware/stock_ui_bottom_blank` | Same as above, plus when switch is **bottom** (state 1) the hook zeroes the 5-byte display shadow buffer every loop (display dark, outputs still on); top (state 2) leaves stock UI/display running; middle/off unchanged. **Currently flashed on the board.** | `5ef9641ae2477f07b054d11823cce0984fe897ef24612e9559ae99b0a0232d54` |
| `firmware/bench_test` | Temporary mailbox-controlled test firmware: display mode 0 blank / 1 single bit / 2 raw shadow bytes / 3 live switch state; per-output mask; raw GPIO/ADC readback via mailbox at `0x20000400`. | `ca41a2aa20ad75086a465ffac4131cac040e2b5a02e93c30104b6a1a11a09272` |

## 9. Designing a software BMS / continuous-output firmware

- The `ETA609x` charger IC handles the Li-ion CC/CV charge profile; the MCU monitors USB/
  charger state and SoC but cannot adjust charge current/voltage without hardware changes.
- No dedicated discharge-protection IC or low-side battery disconnect was identified. The
  four output P-FETs (`O1..O4`) are the only controllable load disconnect; the MCU and
  charger remain tied to the cell. Software UVLO is therefore not fail-safe; an external
  protection IC/fuse is advised for real over-discharge/short/overcurrent protection.
- Suggested software cutoff: measure cell via `FUN_000017F4(7)` (10 ADC samples, min/max
  dropped, average → `(0x4B0000 / avg) & 0xFFFF` mV); cut all four outputs below ~3.3 V with
  debounce, recover with hysteresis ~3.6 V; keep outputs off in reset/fault/sleep; maintain
  stock charger-detect behavior (`P4.0` active-low suspected). Stock SoC tables cover
  3.50–4.13 V.
- Charger status inputs `P4.0`, `P1.0` and supervision inputs `P0.0/P0.4/P2.6/P4.7` need
  confirmation with the battery connected/USB toggled before relying on them for fault or
  overcurrent detection.

## 10. Bench results recorded (2026-12-21)

- Output mapping: `P0.1→O1`, `P4.6→O2`, `P2.5→O3`, `P0.5→O4`.
- Display mapping: see [`display.md`](display.md) (icons and leading-1 segments confirmed).
- Switch: top = state 2 (`P2.1=1,P2.2=0`), middle = state 0/off (`0,0`), bottom = state 1
  (`0,1`).
- Raw inputs at test time: `P1.6=0` (sensor removed), `P4.0=1` (no USB), `P0.0/P0.4/P4.7=1`,
  `P1.0/P1.3=1`.
- On ST-Link 3.3 V: ADC read ~2792–2700 mV; active `O` pad ~2.6 V. With battery: ~3.7 V
  observed before. This is supply-rail sag, not output logic polarity.

## 11. Known unknowns

- Exact `ETA609x` part/revision and its charge current/termination/OVP behavior.
- Exact roles of `P4.0`, `P1.0`, `P1.3` charger/status signals.
- Hardware purpose of the paired supervision inputs (`P0.0`, `P0.4`, `P2.6`, `P4.7`).
- Stock low-battery behavior details beyond the SoC tables/status bits.
- No official CMS32F0301 CMSIS pack/headers on hand; register field descriptions were
  inferred from stock disassembly and the SVD address map.
