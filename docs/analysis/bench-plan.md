# Bench verification plan (pin map, display, heater outputs)

> **Status (2026-12-21):** output-to-`O1..O4` mapping, display icon/leading-1 mapping, and
> physical switch positions are completed and recorded in [`pinmap.md`](pinmap.md),
> [`display.md`](display.md) and [`software-guide.md`](software-guide.md) using
> `firmware/bench_test`. Still open: charger status pins (`P4.0`/`P1.0`/`P1.3`) with USB
> toggling, supervision-input hardware purpose, and battery-connected ADC/UVLO validation.

Everything below was written before the bench session and is kept as a reference procedure.
Perform checks **without a Li-ion cell installed** and with a current-limited
lab supply (start at 3.3 V / 50 mA limit for logic tests). The board's stock firmware is
assumed to be present until the custom firmware ticket is ready.

## 0. Safety and setup

- Keep the battery disconnected; power the MCU rail from a current-limited supply at the
  `VDD`/`BAT+`/`GND` pads (respect polarity) or via SWD `3.3V` only for logic-level work.
- Do not connect an ESP32 or any load to the former coil pads until the output voltage,
  polarity, and current limit are verified in §3.
- Keep SWD (`SCK`/`DAT`) accessible; do not repurpose those pins.
- Have a logic analyzer or scope if possible (7 display lines + 4 gate outputs).

## 1. Pin continuity and role confirmation

| Check | Method | Expected |
| --- | --- | --- |
| `P1.6` ↔ airflow sensor pad `SE` | Continuity from the now-empty sensor pad `SE` to the MCU pin (if accessible) or verify the pad trace; probe the pin during a puff while stock firmware runs | Confirm `P1.6` is the sensor signal; stock header comments call the pad `SE`. With sensor removed, measure its idle level (floating/pull-down) |
| `P2.1`/`P2.2` ↔ 3-position slide switch | Continuity to switch terminals; toggle switch through all 3 positions and measure each pin to GND/VDD | Confirm the two contacts and which position gives both-low / low-high / high-x; record physical up/down/center mapping |
| `P4.0` ↔ USB-C 5 V / charger detect | Continuity/probe at USB-C `5V` pad and charger IC pins; plug/unplug USB-C while measuring `P4.0` | Verify active-low when USB-C 5 V present (inferred charger detect); note level at no USB |
| `P1.0` ↔ charger IC STAT or second supply signal | Probe `P1.0` with USB-C plugged/unplugged and battery simulator on `BAT+`/`BAT-` | Record which condition drives it low/high; update `pinmap.md` |
| `P4.4` | Probe during boot/sleep and with USB plugged/unplugged; check continuity to nearby components | Identify role (wake-only input in stock firmware) |
| `P0.1`, `P0.5`, `P2.5`, `P4.6` ↔ `O1..O4` gate drivers | Continuity from each MCU pin to the corresponding `E23`/`R1` gate-driver input; confirm which test pad `O1..O4` each MOSFET switches | Produce the definitive `output pin → O pad` table. Also confirm gate polarity: driving MCU pin high should turn the P-channel MOSFET on |
| `P0.0`, `P0.4`, `P2.6`, `P4.7` supervision inputs | Continuity to the paired MOSFET/coil node or other components; measure idle levels and with a dummy load on the corresponding `O` pad | Identify whether they are coil/load detection, current-sense comparators, or other feedback; determine what level is "safe" with no coil attached |
| `P1.3` | Measure at reset/wake; trace connected net | Identify why stock init drives it high |
| SWD pin identification | Confirm `SCK`/`DAT` pads go to the debug port pins (likely dedicated SWD pins on the MCU) | Never repurpose |

## 2. Display mapping

Goal: resolve which logical shadow bit is which physical icon/segment, especially the 4
rockets, two `%` signs, droplet, lightning bolt, and the four digit-bit-7 LEDs.

Stock firmware already drives the matrix; two approaches:

1. **Halt-and-patch SRAM while running:** halt the core with SWD after boot (before
   deep sleep), write test values to the 5-byte shadow buffer at `0x200000EE..0x200000F2` in
   SRAM, and let SysTick keep scanning (do not leave the core halted if the watchdog is
   active; use breakpoints/single-step or a small patch stub). Start with walking-1 bits
   across global indices 0..39. Compare with the matrix in `display.md`.
2. **Custom test firmware (preferred once the toolchain ticket is done):** build a minimal
   `main` that writes arbitrary patterns to a local buffer and reproduces the 7-phase
   charlieplex scan. Safer than patching live SRAM.

Record:

- For each of global bits 32..39: which icon lights (rocket 1..4, `%` left/right, droplet,
  bolt, or none).
- For each digit slot byte 0..3: which physical digit position lights and whether the bit-7
  LED is a decimal point or a separate icon.
- Confirm that digit bytes 0/1 are battery and 2/3 are e-liquid on the actual overlay.
- Confirm the shadow-buffer bytes observed in `dumps/sram_0x20000000_8k.bin` at `0xEE`:
  `00 3F BF BF FF` produce the expected startup pattern.

Then update `docs/analysis/display.md` §3 with the confirmed artwork map.

## 3. Heater output characterization (dummy load first)

1. With USB disconnected/power off, confirm each heater output pin/pad is high-impedance
   (or pulled off) and find its series load path to the `O1..O4` pads.
2. Power the board from the current-limited supply; attach a **resistive dummy load**
   (e.g. 10–100 Ω, rated for expected power) from each `O` pad to the corresponding return
   pad `G`. Do not attach an ESP32 yet.
3. Install a jumper/emulation on `P1.6` to fake a puff sensor (pull high at the correct
   idle level) so the stock gate sees a puff, or defer to custom firmware. Observe:
   - output voltage at the `O` pad when the channel is on (should be near battery/3.3 V
     supply if the P-FET is fully on);
   - pulse/PWM frequency and duty from the Timer0 ISR with a scope/logic analyzer;
   - which output pin corresponds to which `O1..O4` pad;
   - what happens when `P0.0/P0.4/P2.6/P4.7` read low/high (do not force a short; use a
     series resistor if injecting a level).
4. Measure the actual Timer0 ISR/PWM frequency and SysTick period to anchor the software
   timers in `firmware-stock.md`.

## 4. Battery/charger path

- With the battery still disconnected, apply a variable bench supply through a suitable
  battery-simulator/diode network to `BAT+`/`BAT-` (or monitor the ETA609x output) and log
  the ADC reading vs supply voltage to verify the `1200*4096/avg` millivolt formula and the
  two `0x33E4`/`0x340C` threshold tables.
- Plug USB-C 5 V in and measure charger IC behavior, `P4.0`/`P1.0` levels, and charge
  current into a bench battery simulator (with care for the charger IC's expected battery
  presence).
- Only after confirming safe output levels on the coil pads should the ESP32 and then a
  real cell be connected.

## 5. Deliverables

- Updated `pinmap.md` with `output pin → O pad` and confirmed input roles.
- Updated `display.md` with physical artwork mapping.
- Measured timing table (SysTick, Timer0 PWM) and any stock-firmware safety thresholds
  observed; results linked from issues #1, #2, #6.
