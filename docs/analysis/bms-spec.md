# Draft BMS / continuous-output specification (custom firmware)

Status: **draft** — decisions marked TBD need bench data or user confirmation. Derived from
the stock firmware behavior in [`firmware-stock.md`](firmware-stock.md) and the board
description (ETA609x switching charger, 4 heater outputs, 3-position switch, 7-pin display,
no airflow sensor/coils fitted in this instance).

## 1. Objective

Use the `FDY011-V1.0R` board + its Li-ion cell as a small BMS/continuous power source:

- keep the ETA609x USB-C charge path functional;
- measure cell voltage and protect the cell (undervoltage cutoff, optionally overcurrent via
  existing supervision or an external fuse);
- provide a **continuous** output on a selected former heater pad (`O1..O4`) to power an
  ESP32 (through an appropriate regulator/load), instead of the stock time-limited puff
  output;
- bypass the stock airflow-sensor gate (`P1.6`) and stock puff timing;
- optionally retain the segmented display for battery %, charge status and switch/mode icons.

## 2. Hardware constraints from stock board

- Heater outputs are high-side P-channel MOSFETs driven by NPN level shifters: MCU pin high
  → output on. Output pins: `P0.1`, `P0.5`, `P2.5`, `P4.6`; mapping to `O1..O4` pads is TBD
  (bench ticket).
- The stock firmware treats outputs as PWM at a 100-step frame and checks paired supervision
  inputs (`P0.0`, `P0.4`, `P2.6`, `P4.7`) that abort heating if low while the channel is on.
  With coils removed, these inputs must be configured/jumpered/ignored deliberately — never
  leave a stock abort check armed against a floating input.
- Charger detect candidate: `P4.0` (active low → charging curve selected). Second status
  input `P1.0` role TBD.
- Battery voltage is measurable via the internal reference (stock: 10-sample ADC
  measurement, returns mV). No true gas gauge; only a voltage-based SoC approximation plus
  the stock smoothed percentage tables (`0x33E4`/`0x340C`).
- No dedicated discharge protection IC was identified; stock protection is software
  (voltage threshold + supervision inputs + watchdog). This firmware must therefore treat
  cell protection as its responsibility.
- Watchdog is enabled in stock firmware; custom firmware must either service it or
  intentionally reconfigure it, and always keep a safe output-off reset state.

## 3. Proposed state machine

| State | Entry conditions | Outputs | Display |
| --- | --- | --- | --- |
| `OFF` (`state 0`) | switch in center/off position; or after low-voltage lockout with no charger | all heater outputs off; MCU can sleep; charger hardware still charges if USB present | blank / off (optional: charging icon if USB present) |
| `STANDBY` | switch in active position(s), no output demand yet | outputs off; monitor cell, charger, switch | battery %; mode/charge icons |
| `ACTIVE_A` (mode 1) | switch state 1, cell voltage above cutoff and no fault | selected output pad on continuously at 100 % (or configured PWM/duty) | battery %, icon set for mode 1 |
| `ACTIVE_B` (mode 2) | switch state 2, same conditions | selected output pad on continuously; optional different output/current limit | battery %, icon set for mode 2 |
| `CHARGING` | `P4.0` low (USB/charger present) | behavior TBD: keep output allowed or pause depending on load/charger current capability | battery %, charge/bolt indicator |
| `FAULT` | supervision input active, watchdog reset cause, over-temperature (if added), or invalid state | all outputs off, latch until switch cycle or fault clears | fault indication (if display driver implemented) |
| `SLEEP` | `OFF` with switch off and no USB for defined time | outputs off; wake on switch or charger/sensor GPIO | off |

**Open decisions:**

- Whether switch state 1 and 2 both permit output, or one is off/one active (stock uses both
  as active modes with different power). User observation: rockets differ between positions.
- Whether the ESP32 load should be on one pad (`O1`) at 100 % DC or on multiple paralleled
  pads/PWM; must be settled after measuring the P-FET Rds(on), pad current rating and load
  current.
- Whether output must pause while charging (ETA609x charge current + ESP32 load may exceed
  USB-C source capability).

## 4. Protection thresholds (proposed starting values)

Li-ion single cell, charger IC configured for 4.2 V class:

| Parameter | Proposed value | Rationale / source |
| --- | --- | --- |
| Cell chemistry / full voltage | 4.20 V max (verify ETA609x setpoint) | Stock SoC table top threshold 4.13 V; charging table up to 4.13 V approximates 100 % |
| Overvoltage / charger fault cutoff | > 4.25 V for > 100 ms → FAULT / disable output | Margin above 4.2 V charge voltage; verify charger IC spec |
| Low-battery warning | 3.50 V (index 0 in charge table; stock 0x340C starts 3.50 V) | Stock table low end |
| Output cutoff (UVLO) | **3.30 V** with debounce (e.g. 1 s) | Below stock table minimum; prevents cell over-discharge. Must be tuned to ESP32 regulator dropout |
| Recovery / restart | 3.60 V if charger present and switch cycled (or 3.50 V autonomous with hysteresis) | Hysteresis prevents oscillation |
| Output overcurrent | Not directly measurable on stock board unless supervision inputs or a shunt are usable; add external fuse/PTC or sense resistor if ESP32 peak > pad rating | TBD after bench measurement; do not rely on P-FET alone |
| Supervision-input abort | Configurable per output; default ignore inputs that are proven unused, or treat as latched FAULT with debounce | Avoid stock floating-input abort; decide after bench §1 |
| Watchdog timeout | Match stock WDT timeout (measure) or shorter, with reset-safe outputs OFF | Measure on bench |

## 5. Output drive policy

- Default for ESP32 power: **100 % DC** on one output pad (or parallel pads if required by
  current) via GPIO high; no PWM unless soft-start/current limit needs it.
- Power-up sequence: verify cell voltage within `[UVLO, OV]`, then wait a short debounce,
  then enable output; on any fault or reset, outputs go high-Z/low-gate immediately (verify
  reset default of GPIO pins is Hi-Z and gate pull-downs exist).
- Do not reproduce stock `0x3354` behavior blindly (it clears state and sets status, but
  stock PWM code also controls outputs every Timer0 ISR); custom firmware should have a
  single owner of the output pins and a deterministic reset state.
- Stock constant-power PWM formula `(3600/mV)^2` is not needed for a DC ESP32 rail; keep the
  100-step/ISR structure only if a controlled output voltage/current by PWM is desired.

## 6. Display behavior (optional phase)

If retaining the display, reuse the documented shadow-builder model:
`battery_pct = smoothed index * 5`, `flags` per state (see [`display.md`](display.md)), and
the 7-phase charlieplex scan. Until the physical icon map is confirmed by bench test, keep
rocket icon meanings provisional. A simpler first milestone is battery % + one status icon.

## 7. Test/acceptance criteria for custom firmware

- With a bench supply substituting the cell (3.0–4.25 V sweep): correct voltage reading,
  UVLO/OV thresholds act with hysteresis, outputs shut down in FAULT.
- With switch in each position and `P1.6` tied to the "puff" level (or ignored): output
  pad(s) turn on/off as specified.
- Charger detection via `P4.0` produces the intended `CHARGING` behavior without corrupting
  SoC or toggling outputs unexpectedly.
- Watchdog and reset behavior verified: pull reset / stall firmware → outputs off, no run-away
  gate drive.
- Only after bench validation: connect ESP32 load and monitor cell voltage droop/heat.
