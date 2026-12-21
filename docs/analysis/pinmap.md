# GPIO pin map and peripheral usage (`FDY011-V1.0R`, CMS32F0301)

Derived from the stock firmware `dumps/flash_main_0x00000000_64k.bin`. Physical pad/pin
numbers are not in the flash dump; pin names below are MCU port bits (`P<port>.<bit>`) as
addressed by the firmware.

## Peripheral address map

| Block | Base | Evidence / use |
| --- | --- | --- |
| `SYSCON` | `0x50000000` | Clock/reset/pin config, `PCON` at `+0x14` used to enter deep sleep with key `0x5A69000A` (write in `0x1D28`), `APBCKSEL`/`APBCKEN` touched from `0x0784`/`0x0854` helpers |
| `GPIO0` | `0x52000000` | Port 0 GPIO |
| `GPIO1` | `0x52800000` | Port 1 GPIO |
| `GPIO2` | `0x53000000` | Port 2 GPIO |
| `GPIO3` | `0x53800000` | Port 3 GPIO (display) |
| `GPIO4` | `0x54000000` | Port 4 GPIO (display/heater) |
| `TIMER0` | `0x46800000` | 100-step heater PWM frame, IRQ19 (vector slot 16+19 = 35, handler `0x0BB8`) |
| `WDT` | `0x47800000` | Watchdog refresh in `0x0EC4`; `WDTLOCK` at `+0x500` uses key constants `0x55AA6699`, `0x55AA55AA`, `0x5A690000`, `0x5A69000A` (not all semantics verified) |
| `ADC1` | `0x4D800000` | Battery voltage measurement; `ADCDATA0` at `+0x80`, reads `ADCDATA7` at `+0x9C` (`0x4D80009C`) |
| `FMC` | `0x49800000` | Per SVD; not referenced by stock code. Data flash at `0x00500000` is all `0x00` |

GPIO register layout used by the stock code (offsets from each `0x52/0x53/0x54` base, from the
CMSIS SVD register names; field semantics below are **inferred** from use):

| Offset | Register | Observed use |
| --- | --- | --- |
| `+0x00` | `GPIOxPMS` | 4 bits per pin. Written `0x44444444` etc. at init; value `4` = Hi-Z/input default, `1` = push-pull output (display scan switches between `4` and `1`), `0`/`3` = digital inputs (switch/supervision/status pins) |
| `+0x04` | `GPIOxDOM` | Output mode (not seen modified) |
| `+0x08` | `GPIOxDO` | Output latch (written at init: port 1 = `0x08`, others `0`) |
| `+0x0C` | `GPIOxDI` | Input read (switch `0x24F4`, supervision checks in `0x0BB8`, battery/charge state `0x2144`) |
| `+0x10` | `GPIOxIMSC` | Interrupt mask; set/cleared by `FUN_00000458`, `FUN_00000460` |
| `+0x14` | `GPIOxRIS` | Raw interrupt status |
| `+0x18` | `GPIOxMIS` | Masked interrupt status read by `FUN_000004F4` in all GPIO IRQ handlers |
| `+0x1C` | `GPIOxICLR` | Interrupt clear (`FUN_0000044C`) |
| `+0x20` | `GPIOxITYPE` | Trigger type (edge/level), written by `FUN_00000460` switch cases |
| `+0x24` | `GPIOxIVAL` | Trigger polarity, written by `FUN_00000460` |
| `+0x28` | `GPIOxIANY` | Both-edge enable, written by `FUN_00000460` |
| `+0x2C` | `GPIOxDIDB` | Debounce (written `1` on GPIO3 and `8` on GPIO4 in `0x274C`) |
| `+0x30` | `GPIOxDOSET` | Atomic output set (display scan, heater ISR) |
| `+0x34` | `GPIOxDOCLR` | Atomic output clear (display scan, heater ISR, `0x3354`) |
| `+0x38` | `GPIOxDR` | Drive strength (not seen modified) |
| `+0x3C` | `GPIOxSR` | Slew rate (not seen modified) |

`FUN_00000460(base, mask, mode)` writes `ITYPE`/`IVAL`/`IANY` and sets `IMSC` bit for the mask:
mode bits encode `(IANY, ITYPE, IVAL)` in a small lookup table at `0x0468`; modes 2/5/6/7 are
used for the configured interrupt inputs.

## Board pads and test points (from PCB photos + silkscreen)

Observed on `docs/images/pcb_back_testpads.jpg`, `pcb_front_components.jpg`, and the
assembled photo. Silkscreen code: `FDY011-V1.0R`, `2024/7/15`, `E090`.

| Location | Pads / markings | Notes |
| --- | --- | --- |
| Back, top edge under the metal shield/tab | Row of solder joints labelled `O1`..`O4` and `G` (photo/vision can make `O2`/`O3` look like `02`/`03`) | Coil/output pads and ground returns; `O1..O4` are the high-side switched heater outputs and the intended ESP32 power take-off points. Bench-confirmed mapping: `P0.1→O1`, `P4.6→O2`, `P2.5→O3`, `P0.5→O4` |
| Back, middle-left | `VDD`, `SE`, `GND` round pads | Airflow-sensor interface; `SE` is the sensor signal (likely `P1.6`), sensor is removed in this instance |
| Back, lower-left | `BAT-` (small flat pad + large domed joint) | Negative cell terminal |
| Back, lower-center | `SCK`, `DAT` flat round pads | SWD clock/data (used with `GND` and `VDD`/`3V3` for ST-Link) |
| Back, lower-center-right | `5V` flat round pad plus USB-C footprint pads | USB-C 5 V input / charger side |
| Back, lower-right | `BAT+` large domed joint | Positive cell terminal |
| Front | 7 vertical silver pads with amber adhesive = display FPC ribbon | The 7 display lines to `P3.0/1/2/4/5/6` + `P4.3` |
| Front | Unlabelled SMD pads around USB-C, small passives, and the mounting holes | Component/connector landings, not dedicated test points |
| Both sides | Numerous vias and 4 corner mounting holes | Structural/routing; do not count as test pads |

No other labelled test pads are visible. `O1..O4`/`G` and `BAT+`/`BAT-`/`5V` are the only
power/output pads available for a battery or ESP32 harness; `GND`/`G` are the return points.

## Interrupt vectors actually populated

| Vector | Handler | Role (derived) |
| --- | --- | --- |
| SysTick | `0x0880` | Decrements software timers, advances display charlieplex phase (`0x2440` blank + `0x2880` phase), accounts e-liquid consumption (`*0x20000038`) |
| IRQ0 (`0x0310`) | `0x0310` | GPIO0: checks `P0.0` and `P0.4` |
| IRQ1 (`0x0378`) | `0x0378` | GPIO1: checks `P1.6` |
| IRQ2 (`0x0394`) | `0x0394` | GPIO2: checks `P2.6`, `P2.1`, `P2.2` |
| IRQ4 (`0x03FC`) | `0x03FC` | GPIO4: checks `P4.7` and `P4.0` |
| IRQ12 (`0x02A4`) | `0x02A4` | Calls ADC helper path (`FUN_00000278(7)`, `FUN_00000198(7)`) |
| IRQ19 (`0x0BB8`) | `0x0BB8` | `TIMER0` interrupt: 4-channel heater PWM + supervision |
| IRQ31 (`0x0534`) | `0x0534` | Checks a status function, may call `0x3354` / `0x0770` (role not fully traced) |

## Pin assignments

### Display (charlieplexed, 7 lines) — observed

Configured in `FUN_0000274C` (`GPIO3PMS` pattern `0x01110111`, `GPIO4PMS` nibble 3 = 1,
`GPIO3DIDB=1`, `GPIO4DIDB=8`) and driven by the scan routine `0x2880..0x3348`:

| Pin | Use |
| --- | --- |
| `P3.0`, `P3.1`, `P3.2`, `P3.4`, `P3.5`, `P3.6`, `P4.3` | 7-wire segmented LED matrix (6 phases of 6 LEDs + 1 phase of 4 LEDs = 40 LEDs) |

See [`display.md`](display.md) for the exact anode/cathode matrix.

### Heater driver outputs — observed

Each is toggled by the Timer0 ISR `0x0BB8..0x0D98` (set via `DOSET`, clear via `DOCLR`) as one
of four PWM channels. Stock polarity: pin **high** turns the channel on.

| Pin | Channel | Pad | On window (phase counter `*0x20000029`, 0..99) | Reset in `0x3354` |
| --- | --- | --- | --- | --- |
| `P0.1` | A | `O1` | ON while `phase < *0x2000003E` | not forced low there (driven by ISR) |
| `P4.6` | B | `O2` | ON while `phase >= 100 - *0x2000003F` | `GPIO4 DOCLR = 0x40` |
| `P2.5` | C | `O3` | ON while `phase < *0x20000040` | `GPIO2 DOCLR = 0x20` |
| `P0.5` | D | `O4` | ON while `phase >= 100 - *0x20000041` | `GPIO0 DOCLR = 0x20` |

The duty thresholds `*0x2000003E..41` are computed by `FUN_00001EB4`:
`duty = clamp(((360000 / battery_mV) ** 2) / 100, 0, 100)` — a constant-power feed-forward
that raises duty as battery voltage falls. `*0x2000002E` is a status/mode bitfield written
by `0x1628`/`0x3354` and read by the UI; `*0x2000002F` holds its previous value;
`*0x2000002D` is the "heating enabled" flag consumed by `0x1EB4`.

Bench-confirmed pad mapping (2026-12-21, `firmware/bench_test` driving one pin at a time and
measuring `O1..O4` vs `G`): `P0.1 → O1`, `P4.6 → O2`, `P2.5 → O3`, `P0.5 → O4`. With the
board powered only from ST-Link 3.3 V, the active pad measured ~2.6 V (the board rail itself
sags/reads ~2.79 V via the stock ADC); with the Li-ion cell connected it follows battery
voltage (previously measured ~3.7 V).

### Heater supervision inputs — observed behaviour, hardware purpose unknown

The Timer0 ISR checks one GPIO input for each active output. If the input is low while the
corresponding output is on and the per-channel flag (`*0x20000021..24`) is `1`, the ISR calls
`FUN_00003354` (kills heater timing state / clears three outputs). The IRQ handlers also watch
these pins.

| Output | Paired input | ISR check | Flag |
| --- | --- | --- | --- |
| `P0.1` | `P0.0` | `0x0C26..0x0C3A` | `*0x20000021` |
| `P4.6` | `P4.7` | `0x0C96..0x0CA8` | `*0x20000022` |
| `P2.5` | `P2.6` | `0x0CD0..0x0CE2` | `*0x20000023` |
| `P0.5` | `P0.4` | `0x0D3C..0x0D50` | `*0x20000024` |

These are most likely per-channel load/fault/current-sense or coil-presence signals (or sensor
feedback); the stock firmware treats a low level during drive as an abort condition. Because
the original coils/sensor are removed, custom firmware must decide whether to ignore, jumper,
or emulate these inputs; do not assume they are harmless.

### Switch — `P2.1`, `P2.2` — observed

Polled by `FUN_000024F4` (called every 10th main loop via `FUN_00001E44`) and watched by IRQ2.
State stored at `*0x200000AA`:

| Switch state | `P2.1` | `P2.2` | Notes |
| --- | --- | --- | --- |
| `0` | low | low | both contacts low, debounced → "off/center"; used to enter sleep |
| `1` | low | high | one detent (direction relative to board silkscreen unknown) |
| `2` | high | (any; typically low) | other detent; selects the "boost" path in the UI and faster e-liquid accounting |

The state machine defaults to `2` whenever `P2.1` is high. Bench observation (2026-12-21):
physical **bottommost** position read `P2.1=0, P2.2=1` (state 1); physical **topmost**
position read `P2.1=1, P2.2=0` (state 2). A static reading with the switch in the middle
detent still showed `P2.1=0, P2.2=1` in the bench test firmware; stock off/sleep behavior in
the middle detent should be re-verified with the stock-UI firmware (the stock code requires
both bits low for state 0).

### Puff / airflow sensor input — `P1.6` — high confidence

- `FUN_000024F4` polls `GPIO1DI` bit 6 and writes the result to `*0x200000A9`.
- `FUN_00001628` only enables the heater path when `*0x200000A9 == 1` (along with switch on
  and awake state). When the sensor reads low it clears the active heater mask.
- IRQ1 handler `0x0378` checks `P1.6`; `FUN_000018D0` configures `P1.6` as an edge-interrupt
  wake source (mode 6) before deep sleep.

The 3-pad sensor interface is labelled `VDD`, `SE`, `GND`; `P1.6` is the only otherwise
unassigned wake input matching the sensor signal. Continuity check from pad `SE` to the MCU pin
recommended before layout/firmware changes. The original sensor has been desoldered in this
instance, which floats/removes this gate.

### Battery / charger status inputs

| Pin | Evidence | Status |
| --- | --- | --- |
| `P4.0` | Mode 3 input at `0x18D0`; IRQ4 wake input (`0x18D0` mode 5, IRQ4 checks `P4.7` and `P4.0`); `FUN_00002144` reads `GPIO4DI & 1`. When low: sets `*0x200000BC=1`, uses the charging percentage table (`0x33E4`) and charging state path; when high uses table `0x340C` | **Inferred charger / USB-5V detect**, active low. Verify with USB-C plug test |
| `P1.0` | Mode 3 input at `0x18D0`; `FUN_00002144` reads `GPIO1DI & 1` and debounces its state into `*0x200000BD`/`*0x200000CD` (repeated-high count changes `*0x200000CC` target to 20) | **Unknown status input**; likely charger STAT / charge-complete or a second supply detect. Verify on bench |
| `P4.4` | Configured as IRQ4 wake input (`0x18D0`: `FUN_00000460(&GPIO4, 0x10, 2)`), no other reader found | Wake-only input, role **unknown** |

### Other outputs / unknown

| Pin | Evidence | Status |
| --- | --- | --- |
| `P1.3` | `GPIO1PMS` nibble 3 = 1 (output) and `GPIO1DO = 0x08` (high) at `0x18D0` startup; IRQ1 wakes on `P1.6` | Driven high at boot/sleep init, role unknown (possibly charger enable / mode strap) |

### Pins not referenced by stock firmware

From the QFN-32 port list in the SVD (`IOPxxCFG` entries), the following port bits are not
referenced by the code analyzed: `P0.6`, `P0.7`, `P1.2`, `P1.4`, `P1.5`, `P1.7`, `P2.3`,
`P2.4`. **Caution:** the SWD pins (`SCK`/`DAT` pads) are among the port pins and are not
identified in the firmware; confirm the SWD pin mapping before repurposing any "unused" pin.

## Register notes and unknown semantics

- `GPIOxPMS` nibble meaning (`4` = Hi-Z/input, `1` = output, `0`/`3` = input variants) is
  inferred from the values the firmware writes; the vendor header/SVD field descriptions were
  not available.
- The ADC measurement in `FUN_000017F4` selects channel value `0x1E` in `ADCCON2` and reads
  `ADCDATA7`, then returns `(1200 << 12) / average` — consistent with measuring the battery
  rail in millivolts using an internal 1.2 V reference. The exact ADCCON2 field layout should
  be confirmed against a CMS32F0301 datasheet before writing new ADC code.
